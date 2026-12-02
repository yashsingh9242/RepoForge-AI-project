"""Procedural synthetic scenes with verifiable ground truth.

A scene is a small JSON-serialisable spec (background + shapes). The same spec
is used to (1) render the PNG and (2) derive question/answer pairs, so every
reference answer is exactly correct by construction.
"""
from __future__ import annotations

import hashlib
import random
from collections import Counter
from typing import Any

from PIL import Image, ImageDraw

W, H = 640, 400

COLORS = {
    "red": (220, 40, 40),
    "blue": (40, 90, 220),
    "green": (40, 170, 70),
    "yellow": (240, 210, 40),
    "purple": (140, 60, 190),
    "orange": (240, 130, 30),
}
SHAPES = ["circle", "square", "triangle"]

CATEGORY_BACKGROUNDS = {
    "Animals": (235, 225, 200),
    "Everyday objects": (225, 230, 235),
    "Landscapes": (190, 220, 245),
    "Nature": (210, 235, 210),
    "Food": (250, 235, 220),
    "Architecture": (220, 220, 225),
}

TASK_TYPES = [
    "Object Counting",
    "Object Detection",
    "Color Recognition",
    "Spatial Understanding",
    "Object Identification",
]


def seed_from(*parts: Any) -> int:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(digest[:12], 16)


def make_scene(category: str, prompt: str, index: int = 0, nonce: str = "") -> dict:
    rng = random.Random(seed_from(category, prompt, index, nonce))
    bg = CATEGORY_BACKGROUNDS.get(category, (230, 230, 235))
    n = rng.randint(3, 7)
    shapes: list[dict] = []
    attempts = 0
    while len(shapes) < n and attempts < 200:
        attempts += 1
        size = rng.choice([40, 56, 72, 90])
        cx = rng.randint(size, W - size)
        cy = rng.randint(size, H - size)
        # keep shapes apart so that detection by pixels is unambiguous
        if any(abs(cx - s["cx"]) < (size + s["size"]) * 0.9 and abs(cy - s["cy"]) < (size + s["size"]) * 0.9 for s in shapes):
            continue
        shapes.append(
            {
                "shape": rng.choice(SHAPES),
                "color": rng.choice(list(COLORS)),
                "cx": cx,
                "cy": cy,
                "size": size,
            }
        )
    return {"category": category, "prompt": prompt, "background": list(bg), "shapes": shapes}


def render_scene(scene: dict, path: str) -> None:
    img = Image.new("RGB", (W, H), tuple(scene["background"]))
    d = ImageDraw.Draw(img)
    for s in scene["shapes"]:
        c = COLORS[s["color"]]
        x, y, r = s["cx"], s["cy"], s["size"] // 2
        if s["shape"] == "circle":
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        elif s["shape"] == "square":
            d.rectangle([x - r, y - r, x + r, y + r], fill=c)
        else:
            d.polygon([(x, y - r), (x - r, y + r), (x + r, y + r)], fill=c)
    img.save(path, "PNG")


def _plural(shape: str, n: int) -> str:
    return shape if n == 1 else shape + "s"


def make_qa(scene: dict, task_type: str, rng: random.Random) -> dict:
    """Return {question, answer, meta} for one task type, answer is exact."""
    shapes = scene["shapes"]
    counts = Counter((s["color"], s["shape"]) for s in shapes)

    if task_type == "Object Counting":
        if rng.random() < 0.5:
            color, shape = rng.choice(list(counts))
            n = sum(1 for s in shapes if s["shape"] == shape and s["color"] == color)
            return {"question": f"How many {color} {shape}s are in the image?", "answer": str(n), "meta": {"kind": "count"}}
        shape = rng.choice([s["shape"] for s in shapes])
        n = sum(1 for s in shapes if s["shape"] == shape)
        return {"question": f"How many {shape}s are in the image?", "answer": str(n), "meta": {"kind": "count"}}

    if task_type == "Color Recognition":
        biggest = max(shapes, key=lambda s: s["size"])
        ties = [s for s in shapes if s["size"] == biggest["size"]]
        if len(ties) == 1:
            return {"question": "What color is the largest object?", "answer": biggest["color"], "meta": {"kind": "color"}}
        s = rng.choice(shapes)
        same = [t for t in shapes if t["shape"] == s["shape"]]
        if len(same) == 1:
            return {"question": f"What color is the {s['shape']}?", "answer": s["color"], "meta": {"kind": "color"}}
        return {"question": "What color is the object closest to the top of the image?", "answer": min(shapes, key=lambda t: t["cy"])["color"], "meta": {"kind": "color"}}

    if task_type == "Object Identification":
        biggest = max(shapes, key=lambda s: s["size"])
        if sum(1 for s in shapes if s["size"] == biggest["size"]) == 1:
            return {"question": "What shape is the largest object?", "answer": biggest["shape"], "meta": {"kind": "shape"}}
        top = min(shapes, key=lambda s: s["cy"])
        return {"question": "What shape is the object closest to the top of the image?", "answer": top["shape"], "meta": {"kind": "shape"}}

    if task_type == "Spatial Understanding":
        left = min(shapes, key=lambda s: s["cx"])
        right = max(shapes, key=lambda s: s["cx"])
        if left is right or abs(left["cx"] - right["cx"]) < 20:
            top = min(shapes, key=lambda s: s["cy"])
            return {"question": "Is the topmost object a circle, square or triangle?", "answer": top["shape"], "meta": {"kind": "shape"}}
        if rng.random() < 0.5:
            return {"question": "What color is the leftmost object?", "answer": left["color"], "meta": {"kind": "color"}}
        return {"question": "What color is the rightmost object?", "answer": right["color"], "meta": {"kind": "color"}}

    # Object Detection: list the shape types present (order-insensitive)
    kinds = sorted({s["shape"] for s in shapes})
    return {
        "question": "Which kinds of shapes (circle, square, triangle) appear in the image?",
        "answer": ", ".join(kinds),
        "meta": {"kind": "set"},
    }


# ---------------------------------------------------------------- answer matching
_NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def normalise(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in str(text).lower()).strip()


def answers_match(expected: str, given: str, kind: str | None = None) -> bool:
    exp, got = normalise(expected), normalise(given)
    if not got:
        return False
    if kind == "set" or "," in expected:
        want = {w.rstrip("s") for w in exp.split()}
        have = {w.rstrip("s") for w in got.split()}
        return want == (have & {"circle", "square", "triangle"}) and not (have & {"circle", "square", "triangle"}) - want
    if kind == "count" or exp.isdigit():
        words = got.split()
        nums = {int(w) for w in words if w.isdigit()} | {_NUMBER_WORDS[w] for w in words if w in _NUMBER_WORDS}
        return nums == {int(exp)}
    return exp in got.split() or exp == got or f" {exp} " in f" {got} "


# ---------------------------------------------------------------- pixel solver
def solve_from_pixels(image_path: str, question: str, kind: str | None) -> str:
    """Classical CV baseline: answers by analysing pixels (no ground-truth access)."""
    img = Image.open(image_path).convert("RGB")
    w, h = img.size
    px = img.load()
    bg = px[0, 0]

    def near(a, b, t=40):
        return sum(abs(x - y) for x, y in zip(a, b)) < t

    palette = {name: rgb for name, rgb in COLORS.items()}
    mask = [[False] * w for _ in range(h)]
    label = [[None] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            if near(p, bg, 30):
                continue
            for name, rgb in palette.items():
                if near(p, rgb, 40):
                    mask[y][x] = True
                    label[y][x] = name
                    break

    seen = [[False] * w for _ in range(h)]
    blobs = []
    for y in range(h):
        for x in range(w):
            if not mask[y][x] or seen[y][x]:
                continue
            stack, pts = [(x, y)], []
            seen[y][x] = True
            while stack:
                cx, cy = stack.pop()
                pts.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and mask[ny][nx] and not seen[ny][nx] and label[ny][nx] == label[cy][cx]:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if len(pts) < 80:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
            fill = len(pts) / (bw * bh)
            shape = "square" if fill > 0.9 else "circle" if fill > 0.68 else "triangle"
            blobs.append({"color": label[y][x], "shape": shape, "cx": (min(xs) + max(xs)) / 2, "cy": (min(ys) + max(ys)) / 2, "size": max(bw, bh)})

    q = question.lower()
    if not blobs:
        return "unknown"
    if kind == "set":
        return ", ".join(sorted({b["shape"] for b in blobs}))
    if kind == "count":
        shape = next((s for s in SHAPES if s in q), None)
        color = next((c for c in COLORS if c in q), None)
        return str(sum(1 for b in blobs if (shape is None or b["shape"] == shape) and (color is None or b["color"] == color)))
    pick = None
    if "largest" in q:
        pick = max(blobs, key=lambda b: b["size"])
    elif "top" in q:
        pick = min(blobs, key=lambda b: b["cy"])
    elif "leftmost" in q:
        pick = min(blobs, key=lambda b: b["cx"])
    elif "rightmost" in q:
        pick = max(blobs, key=lambda b: b["cx"])
    else:
        shape = next((s for s in SHAPES if s in q), None)
        pick = next((b for b in blobs if b["shape"] == shape), blobs[0])
    return pick["color"] if kind == "color" else pick["shape"]
