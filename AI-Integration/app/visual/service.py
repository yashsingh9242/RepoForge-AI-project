"""Business logic for the visual-benchmark workflow (framework independent)."""
from __future__ import annotations

import base64
import csv
import io
import json
import random
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app import config
from concurrent.futures import ThreadPoolExecutor

from app.visual import llm
from app.visual import scene as S
from app.visual.store import Store, new_id, now


class ServiceError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


# ------------------------------------------------------------------ serialisers
def image_out(row: dict, base_url: str) -> dict:
    return {
        "id": row["id"], "name": row["name"], "category": row["category"], "prompt": row["prompt"],
        "url": f"{base_url}/media/{row['file']}", "datasetId": row["dataset_id"] or "",
        "source": row["source"], "createdAt": row["created_at"],
    }


def task_out(row: dict) -> dict:
    return {
        "id": row["id"], "imageId": row["image_id"], "datasetId": row["dataset_id"] or "", "type": row["type"],
        "question": row["question"], "answer": row["answer"], "status": row["status"],
        "verification": row["verification"], "createdAt": row["created_at"],
    }


def eval_out(row: dict) -> dict:
    return {
        "id": row["id"], "model": row["model"], "engine": row["engine"], "note": row["note"] or "",
        "datasetId": row["dataset_id"], "datasetName": row["dataset_name"], "status": row["status"],
        "accuracy": row["accuracy"], "correct": row["correct"], "incorrect": row["incorrect"],
        "total": row["total"], "createdAt": row["created_at"],
    }


class VisualService:
    def __init__(self, store: Store, media_dir: Path | None = None):
        self.store = store
        self.media_dir = Path(media_dir or config.MEDIA_DIR)
        self.media_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ images
    def list_images(self, base_url: str) -> dict:
        rows = self.store.q("SELECT * FROM images ORDER BY created_at DESC, rowid DESC")
        return {"items": [image_out(r, base_url) for r in rows]}

    def generate_images(self, category: str, prompt: str, quantity: int, base_url: str) -> dict:
        category, prompt = (category or "").strip(), (prompt or "").strip()
        if not category or len(category) > 60:
            raise ServiceError("Category is required (max 60 characters).", 422)
        if len(prompt) < 3 or len(prompt) > 500:
            raise ServiceError("Prompt must be between 3 and 500 characters.", 422)
        quantity = max(1, min(12, int(quantity or 1)))
        ds = self.store.ensure_dataset(category)
        existing = self.store.one("SELECT COUNT(*) AS n FROM images WHERE dataset_id=?", (ds["id"],))["n"]
        created = []
        for i in range(quantity):
            file_id = new_id("img")
            if config.IMAGE_PROVIDER == "openai":
                if not config.OPENAI_API_KEY:
                    raise ServiceError("IMAGE_PROVIDER=openai but OPENAI_API_KEY is not set.", 400)
                fname = f"{file_id}.png"
                self._openai_image(prompt, self.media_dir / fname)
                scene, source = None, "openai"
            else:
                scene = S.make_scene(category, prompt, existing + i, nonce=file_id)
                fname = f"{file_id}.png"
                S.render_scene(scene, str(self.media_dir / fname))
                source = "procedural"
            row = self.store.add_image(f"{category} scene {existing + i + 1}", category, prompt, fname, ds["id"], scene, source)
            created.append(image_out(row, base_url))
        self.store.add_activity(f"{quantity} image(s) generated", f"Image generation · {category}", "image")
        return {"status": "completed", "items": created}

    # ------------------------------------------------------------ datasets
    def list_datasets(self) -> dict:
        rows = self.store.q(
            "SELECT d.*, (SELECT COUNT(*) FROM images i WHERE i.dataset_id=d.id) AS image_count,"
            " (SELECT COUNT(*) FROM tasks t WHERE t.dataset_id=d.id) AS task_count FROM datasets d ORDER BY d.created_at DESC, d.rowid DESC"
        )
        return {"items": [self._dataset_out(r) for r in rows]}

    @staticmethod
    def _dataset_out(r: dict) -> dict:
        return {
            "id": r["id"], "name": r["name"], "category": r["category"], "description": r["description"],
            "imageCount": r["image_count"], "taskCount": r["task_count"], "createdAt": r["created_at"],
        }

    def get_dataset(self, dataset_id: str, base_url: str) -> dict:
        ds = self.store.one(
            "SELECT d.*, (SELECT COUNT(*) FROM images i WHERE i.dataset_id=d.id) AS image_count,"
            " (SELECT COUNT(*) FROM tasks t WHERE t.dataset_id=d.id) AS task_count FROM datasets d WHERE d.id=?",
            (dataset_id,),
        )
        if not ds:
            raise ServiceError("Dataset not found.", 404)
        out = self._dataset_out(ds)
        out["images"] = [image_out(r, base_url) for r in self.store.q("SELECT * FROM images WHERE dataset_id=? ORDER BY created_at DESC, rowid DESC", (dataset_id,))]
        out["tasks"] = [task_out(r) for r in self.store.q("SELECT * FROM tasks WHERE dataset_id=? ORDER BY created_at DESC, rowid DESC", (dataset_id,))]
        return out

    # ------------------------------------------------------------ tasks
    def list_tasks(self, dataset_id: str | None = None, image_id: str | None = None) -> dict:
        sql, args = "SELECT * FROM tasks", []
        where = []
        if dataset_id:
            where.append("dataset_id=?"); args.append(dataset_id)
        if image_id:
            where.append("image_id=?"); args.append(image_id)
        if where:
            sql += " WHERE " + " AND ".join(where)
        rows = self.store.q(sql + " ORDER BY created_at DESC, rowid DESC", tuple(args))
        return {"items": [task_out(r) for r in rows]}

    def get_task(self, task_id: str) -> dict:
        row = self.store.one("SELECT t.*, i.name AS image_name, d.name AS dataset_name FROM tasks t JOIN images i ON i.id=t.image_id LEFT JOIN datasets d ON d.id=t.dataset_id WHERE t.id=?", (task_id,))
        if not row:
            raise ServiceError("Task not found.", 404)
        out = task_out(row)
        out.update({
            "title": row["question"], "description": row["question"], "instructions": row["question"],
            "solutionStatus": row["status"], "solutionSummary": f"Reference answer: {row['answer']} ({row['verification']} verification).",
            "category": row["type"], "repositoryName": row["dataset_name"] or row["image_name"],
        })
        return out

    def generate_tasks(self, dataset_id: str | None, image_ids: list[str] | None, task_types: list[str] | None) -> dict:
        types = task_types or ["Object Identification"]
        bad = [t for t in types if t not in S.TASK_TYPES]
        if bad:
            raise ServiceError(f"Unknown task type(s): {', '.join(bad)}. Allowed: {', '.join(S.TASK_TYPES)}.", 422)
        if image_ids:
            marks = ",".join("?" * len(image_ids))
            images = self.store.q(f"SELECT * FROM images WHERE id IN ({marks})", tuple(image_ids))
            if len(images) != len(set(image_ids)):
                raise ServiceError("One or more images were not found.", 404)
        elif dataset_id:
            if not self.store.one("SELECT id FROM datasets WHERE id=?", (dataset_id,)):
                raise ServiceError("Dataset not found.", 404)
            images = self.store.q("SELECT * FROM images WHERE dataset_id=?", (dataset_id,))
        else:
            raise ServiceError("Provide imageIds or datasetId.", 422)
        if not images:
            raise ServiceError("No images available. Generate images first.", 400)

        created = []
        for img in images:
            scene = json.loads(img["scene"]) if img["scene"] else None
            for t in types:
                if scene:
                    n_existing = self.store.one("SELECT COUNT(*) AS n FROM tasks WHERE image_id=? AND type=?", (img["id"], t))["n"]
                    qa = S.make_qa(scene, t, random.Random(S.seed_from(img["id"], t, n_existing)))
                    row = self.store.add_task(img["id"], img["dataset_id"], t, qa["question"], qa["answer"], qa["meta"]["kind"], "exact")
                else:
                    if not config.OPENAI_API_KEY:
                        raise ServiceError("OPENAI_API_KEY is required to generate tasks for non-procedural images.", 400)
                    q, a = self._openai_task(self.media_dir / img["file"], t)
                    row = self.store.add_task(img["id"], img["dataset_id"], t, q, a, None, "model-derived")
                created.append(task_out(row))
        self.store.add_activity("Visual tasks generated", f"{len(created)} reference answers created", "task")
        return {"status": "completed", "items": created}

    # ------------------------------------------------------------ evaluations
    def list_evaluations(self) -> dict:
        return {"items": [eval_out(r) for r in self.store.q("SELECT * FROM evaluations ORDER BY created_at DESC, rowid DESC")]}

    def get_evaluation(self, eval_id: str) -> dict:
        row = self.store.one("SELECT * FROM evaluations WHERE id=?", (eval_id,))
        if not row:
            raise ServiceError("Evaluation not found.", 404)
        out = eval_out(row)
        out["answers"] = self.store.q("SELECT task_id AS taskId, task_type AS taskType, question, expected, given, is_correct AS isCorrect FROM eval_answers WHERE evaluation_id=? ORDER BY id", (eval_id,))
        return out

    def create_evaluation(self, model: str, dataset_id: str) -> dict:
        model = (model or "").strip()
        if not model or len(model) > 80:
            raise ServiceError("Model is required (max 80 characters).", 422)
        ds = self.store.one("SELECT * FROM datasets WHERE id=?", (dataset_id,))
        if not ds:
            raise ServiceError("Dataset not found.", 404)
        rows = self.store.q(
            "SELECT t.*, i.file AS file FROM tasks t JOIN images i ON i.id=t.image_id WHERE t.dataset_id=? ORDER BY t.created_at, t.rowid",
            (dataset_id,),
        )
        if not rows:
            raise ServiceError("This dataset has no tasks yet. Generate tasks first.", 400)

        spec = llm.resolve(model)
        engine = spec["provider"] if spec else "offline-pixel-baseline"
        note = "" if spec else (
            f"No API key configured for '{model}'. Scored with the built-in pixel-analysis baseline "
            "(real computation on the image, not the named model)."
        )

        def answer(t: dict) -> str:
            path = self.media_dir / t["file"]
            if spec:
                try:
                    return llm.vision_answer(
                        spec, path, f"{t['question']}\nAnswer with just the answer (a number, a color, a shape, or a short list)."
                    )
                except llm.LLMError as exc:
                    raise ServiceError(f"{model} call failed: {exc}", 502) from exc
            return S.solve_from_pixels(str(path), t["question"], t["kind"])

        if spec:
            with ThreadPoolExecutor(max_workers=6) as pool:
                givens = list(pool.map(answer, rows))
        else:
            givens = [answer(t) for t in rows]
        answers = [
            {"task_id": t["id"], "task_type": t["type"], "question": t["question"], "expected": t["answer"],
             "given": g, "is_correct": S.answers_match(t["answer"], g, t["kind"])}
            for t, g in zip(rows, givens)
        ]
        correct = sum(a["is_correct"] for a in answers)
        total = len(answers)
        ev = {
            "id": new_id("eval"), "model": model, "engine": engine, "note": note, "dataset_id": dataset_id,
            "dataset_name": ds["name"], "status": "completed", "accuracy": round(correct / total * 100, 1),
            "correct": correct, "incorrect": total - correct, "total": total, "created_at": now(),
        }
        self.store.save_evaluation(ev, answers)
        self.store.add_activity(f"{model} evaluation completed", f"{ds['name']} · {ev['accuracy']}% accuracy", "evaluation")
        return eval_out(ev)

    # ------------------------------------------------------------ results / reports
    def results(self) -> dict:
        evaluations = self.store.q("SELECT * FROM evaluations ORDER BY created_at DESC, rowid DESC")
        answers_by_eval: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
        for a in self.store.q("SELECT * FROM eval_answers ORDER BY id"):
            answers_by_eval[a["evaluation_id"]][a["task_type"] or "Other"].append(a)

        items = []
        for ev in evaluations:
            for t, rows in answers_by_eval.get(ev["id"], {}).items():
                c = sum(r["is_correct"] for r in rows)
                sample = next((r for r in rows if not r["is_correct"]), rows[0])
                items.append({
                    "id": f"{ev['id']}:{t}", "evaluationId": ev["id"], "model": ev["model"], "engine": ev["engine"],
                    "datasetName": ev["dataset_name"], "status": ev["status"], "taskType": t,
                    "accuracy": round(c / len(rows) * 100, 1), "correct": c, "incorrect": len(rows) - c, "total": len(rows),
                    "sampleQuestion": sample["question"], "sampleAnswer": sample["given"], "expectedAnswer": sample["expected"],
                    "createdAt": ev["created_at"],
                })
        return {"items": items}

    @staticmethod
    def _csv_cell(value: object) -> str:
        text = "" if value is None else str(value)
        return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text

    def reports(self) -> dict:
        evs = self.store.q("SELECT * FROM evaluations ORDER BY created_at DESC, rowid DESC")
        items = []
        if evs:
            items.append({"id": "report-all", "name": "All evaluation results", "type": "Summary", "status": "ready", "createdAt": evs[0]["created_at"]})
        for ev in evs:
            items.append({"id": f"report-{ev['id']}", "name": f"{ev['model']} on {ev['dataset_name']}", "type": "Evaluation", "status": "ready", "createdAt": ev["created_at"]})
        return {"items": items}

    def report_csv(self, report_id: str) -> tuple[str, str]:
        if report_id == "report-all":
            where, args, fname = "", (), "all-evaluations.csv"
        elif report_id.startswith("report-eval-"):
            ev_id = report_id[len("report-"):]
            if not self.store.one("SELECT id FROM evaluations WHERE id=?", (ev_id,)):
                raise ServiceError("Report not found.", 404)
            where, args, fname = "WHERE e.id=?", (ev_id,), f"{ev_id}.csv"
        else:
            raise ServiceError("Report not found.", 404)
        rows = self.store.q(
            "SELECT e.id AS eid, e.model, e.engine, e.dataset_name, e.created_at, a.task_type, a.question, a.expected, a.given, a.is_correct "
            f"FROM eval_answers a JOIN evaluations e ON e.id=a.evaluation_id {where} ORDER BY e.created_at DESC, a.id", args)
        if report_id == "report-all" and not rows:
            raise ServiceError("Report not found.", 404)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Evaluation", "Model", "Engine", "Dataset", "Created at", "Task type", "Question", "Expected", "Given", "Correct"])
        for r in rows:
            w.writerow([
                self._csv_cell(r["eid"]),
                self._csv_cell(r["model"]),
                self._csv_cell(r["engine"]),
                self._csv_cell(r["dataset_name"]),
                self._csv_cell(r["created_at"]),
                self._csv_cell(r["task_type"]),
                self._csv_cell(r["question"]),
                self._csv_cell(r["expected"]),
                self._csv_cell(r["given"]),
                "yes" if r["is_correct"] else "no",
            ])
        return buf.getvalue(), fname

    # ------------------------------------------------------------ dashboard
    def dashboard(self) -> dict:
        one = lambda sql: self.store.one(sql)["n"]  # noqa: E731
        agg = self.store.one("SELECT COALESCE(SUM(correct),0) AS c, COALESCE(SUM(total),0) AS t FROM evaluations")
        today = datetime.now(timezone.utc).date()
        days = [today - timedelta(days=i) for i in range(5, -1, -1)]
        img_c = {r["d"]: r["n"] for r in self.store.q("SELECT substr(created_at,1,10) AS d, COUNT(*) AS n FROM images GROUP BY d")}
        task_c = {r["d"]: r["n"] for r in self.store.q("SELECT substr(created_at,1,10) AS d, COUNT(*) AS n FROM tasks GROUP BY d")}
        by_type = self.store.q("SELECT task_type AS label, ROUND(100.0*SUM(is_correct)/COUNT(*),1) AS accuracy FROM eval_answers GROUP BY task_type ORDER BY task_type")
        acts = self.store.q("SELECT * FROM activities ORDER BY id DESC LIMIT 6")
        return {
            "metrics": {
                "totalImages": one("SELECT COUNT(*) AS n FROM images"), "totalTasks": one("SELECT COUNT(*) AS n FROM tasks"),
                "totalDatasets": one("SELECT COUNT(*) AS n FROM datasets"),
                "modelsEvaluated": one("SELECT COUNT(DISTINCT model) AS n FROM evaluations"),
            },
            "accuracy": round(agg["c"] / agg["t"] * 100, 1) if agg["t"] else 0,
            "recentActivities": [{"id": f"activity-{a['id']}", "title": a["title"], "detail": a["detail"], "type": a["type"], "createdAt": a["created_at"]} for a in acts],
            "generationTrend": [{"label": d.strftime("%b %d"), "images": img_c.get(d.isoformat(), 0), "tasks": task_c.get(d.isoformat(), 0)} for d in days],
            "categoryPerformance": by_type,
        }

    # ------------------------------------------------------------ demo seed
    def seed_demo(self) -> None:
        if self.store.one("SELECT COUNT(*) AS n FROM images")["n"]:
            return
        for cat, prompt, n in [
            ("Landscapes", "Simple landscape scene with colored geometric objects", 4),
            ("Animals", "Animal-themed scene with colored geometric objects", 3),
            ("Nature", "Nature-themed scene with colored geometric objects", 3),
        ]:
            res = self.generate_images(cat, prompt, n, "")
            self.generate_tasks(None, [i["id"] for i in res["items"]], list(S.TASK_TYPES))

    # ------------------------------------------------------------ OpenAI (optional)
    def _post(self, path: str, body: dict) -> dict:
        import httpx

        try:
            r = httpx.post(f"https://api.openai.com/v1/{path}", json=body, timeout=120,
                           headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"})
        except httpx.HTTPError as exc:
            raise ServiceError(f"OpenAI request failed: {exc}", 502) from exc
        if r.status_code >= 400:
            raise ServiceError(f"OpenAI error {r.status_code}: {r.text[:200]}", 502)
        return r.json()

    def _openai_image(self, prompt: str, dest: Path) -> None:
        data = self._post("images/generations", {"model": config.OPENAI_IMAGE_MODEL, "prompt": prompt, "size": "1024x1024", "n": 1})["data"][0]
        if data.get("b64_json"):
            dest.write_bytes(base64.b64decode(data["b64_json"]))
        else:
            import httpx
            dest.write_bytes(httpx.get(data["url"], timeout=60).content)

    def _vision(self, path: Path, prompt: str) -> str:
        b64 = base64.b64encode(path.read_bytes()).decode()
        body = {"model": config.OPENAI_VISION_MODEL, "max_tokens": 200, "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]}
        return self._post("chat/completions", body)["choices"][0]["message"]["content"].strip()

    def _openai_answer(self, path: Path, question: str) -> str:
        return self._vision(path, f"{question}\nAnswer with just the answer (a number, a color, a shape, or a short list).")

    def _openai_task(self, path: Path, task_type: str) -> tuple[str, str]:
        raw = self._vision(path, f'Write one "{task_type}" visual question about this image whose answer is unambiguous. '
                                 'Reply with JSON only: {"question": "...", "answer": "..."}')
        m = re.search(r"\{.*\}", raw, re.S)
        try:
            obj = json.loads(m.group(0)) if m else {}
            return str(obj["question"]), str(obj["answer"])
        except (ValueError, KeyError) as exc:
            raise ServiceError("Vision model returned an unusable task.", 502) from exc
