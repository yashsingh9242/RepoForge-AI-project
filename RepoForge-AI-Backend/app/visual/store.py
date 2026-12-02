"""SQLite persistence for the visual-benchmark workflow (stdlib only)."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS datasets(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT, description TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS images(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT, prompt TEXT, file TEXT NOT NULL,
  dataset_id TEXT REFERENCES datasets(id), scene TEXT, source TEXT NOT NULL DEFAULT 'procedural', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks(
  id TEXT PRIMARY KEY, image_id TEXT NOT NULL REFERENCES images(id), dataset_id TEXT,
  type TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, kind TEXT,
  status TEXT NOT NULL DEFAULT 'ready', verification TEXT NOT NULL DEFAULT 'exact', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS evaluations(
  id TEXT PRIMARY KEY, model TEXT NOT NULL, engine TEXT NOT NULL, note TEXT, dataset_id TEXT NOT NULL,
  dataset_name TEXT, status TEXT NOT NULL, accuracy REAL, correct INTEGER, incorrect INTEGER, total INTEGER,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS eval_answers(
  id INTEGER PRIMARY KEY AUTOINCREMENT, evaluation_id TEXT NOT NULL REFERENCES evaluations(id),
  task_id TEXT NOT NULL, task_type TEXT, question TEXT, expected TEXT, given TEXT, is_correct INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS activities(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, detail TEXT, type TEXT, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_tasks_dataset ON tasks(dataset_id);
CREATE INDEX IF NOT EXISTS idx_images_dataset ON images(dataset_id);
CREATE INDEX IF NOT EXISTS idx_answers_eval ON eval_answers(evaluation_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class Store:
    def __init__(self, path: Path | str):
        self.path = str(path)
        self._lock = threading.RLock()
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._mem = sqlite3.connect(":memory:", check_same_thread=False) if self.path == ":memory:" else None
        with self.tx() as c:
            if not self._mem:
                c.execute("PRAGMA journal_mode=WAL")
                c.execute("PRAGMA synchronous=NORMAL")
            c.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        with self._lock:
            conn = self._mem or sqlite3.connect(self.path, timeout=30)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA busy_timeout=5000")
                conn.execute("PRAGMA foreign_keys=ON")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                if not self._mem:
                    conn.close()

    def q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.tx() as c:
            return [dict(r) for r in c.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple = ()) -> dict | None:
        rows = self.q(sql, args)
        return rows[0] if rows else None

    # ---- writes
    def ensure_dataset(self, category: str) -> dict:
        slug = re.sub(r"-+", "-", "".join(ch if ch.isalnum() else "-" for ch in category.lower())).strip("-") or "custom"
        ds_id = f"ds-{slug}"
        row = self.one("SELECT * FROM datasets WHERE id=?", (ds_id,))
        if row:
            return row
        with self.tx() as c:
            c.execute(
                "INSERT INTO datasets(id,name,category,description,created_at) VALUES(?,?,?,?,?)",
                (ds_id, f"{category} set", category, f"Synthetic {category.lower()} scenes with verifiable question answers.", now()),
            )
        return self.one("SELECT * FROM datasets WHERE id=?", (ds_id,))

    def add_image(self, name, category, prompt, file, dataset_id, scene, source="procedural") -> dict:
        iid = new_id("img")
        scene_json = json.dumps(scene) if scene is not None else None
        with self.tx() as c:
            c.execute(
                "INSERT INTO images(id,name,category,prompt,file,dataset_id,scene,source,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (iid, name, category, prompt, file, dataset_id, scene_json, source, now()),
            )
        return self.one("SELECT * FROM images WHERE id=?", (iid,))

    def add_task(self, image_id, dataset_id, type_, question, answer, kind, verification="exact") -> dict:
        tid = new_id("task")
        with self.tx() as c:
            c.execute(
                "INSERT INTO tasks(id,image_id,dataset_id,type,question,answer,kind,status,verification,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (tid, image_id, dataset_id, type_, question, answer, kind, "ready", verification, now()),
            )
        return self.one("SELECT * FROM tasks WHERE id=?", (tid,))

    def add_activity(self, title, detail, type_):
        with self.tx() as c:
            c.execute("INSERT INTO activities(title,detail,type,created_at) VALUES(?,?,?,?)", (title, detail, type_, now()))

    def save_evaluation(self, ev: dict, answers: list[dict]) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO evaluations(id,model,engine,note,dataset_id,dataset_name,status,accuracy,correct,incorrect,total,created_at)"
                " VALUES(:id,:model,:engine,:note,:dataset_id,:dataset_name,:status,:accuracy,:correct,:incorrect,:total,:created_at)",
                ev,
            )
            c.executemany(
                "INSERT INTO eval_answers(evaluation_id,task_id,task_type,question,expected,given,is_correct) VALUES(?,?,?,?,?,?,?)",
                [(ev["id"], a["task_id"], a["task_type"], a["question"], a["expected"], a["given"], int(a["is_correct"])) for a in answers],
            )
