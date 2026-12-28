"""Held-out, paired ablation. Run with python evaluate.py > results.json."""

import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import PIL

from pipeline import analyze
from samples import form

SEEDS = (212, 438, 561, 877)
ANGLES = (-7.25, 0, 4.5)
NOISE = (0, 30, 65)


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, c in enumerate(a, 1):
        prev, row = row, [i]
        for j, d in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (c != d)))
    return row[-1]


def corners(box):
    x, y, w, h = box
    return np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])


def iou(a, b):
    overlap = cv2.intersectConvexConvex(a, b)[0]
    return overlap / (cv2.contourArea(a) + cv2.contourArea(b) - overlap)


def matches(labels, warp, result):
    cells = [cell for table in result["tables"] for cell in table["cells"]]
    transform = np.array(result["transform"]) @ np.vstack([warp, [0, 0, 1]])
    truth = [cv2.transform(corners(box)[None], transform)[0] for box, _ in labels]
    pairs = [
        (iou(poly, corners(cell["box"])), i, j)
        for i, poly in enumerate(truth)
        for j, cell in enumerate(cells)
    ]
    matched, used = {}, set()
    for overlap, i, j in sorted(pairs, reverse=True):
        if overlap >= 0.8 and i not in matched and j not in used:
            matched[i] = cells[j]
            used.add(j)
    return cells, matched


def score(labels, warp, result):
    cells, paired = matches(labels, warp, result)
    matched = {i: cell["text"] for i, cell in paired.items()}
    return dict(
        truth=len(labels),
        predicted=len(cells),
        matched=len(matched),
        exact=sum(matched.get(i) == v for i, (_, v) in enumerate(labels)),
        edits=sum(distance(v, matched.get(i, "")) for i, (_, v) in enumerate(labels)),
        chars=sum(len(v) for _, v in labels),
    )


def aggregate(rows):
    def total(key):
        return sum(r[key] for r in rows)

    return dict(
        pages=len(rows),
        truth=total("truth"),
        predicted=total("predicted"),
        matched=total("matched"),
        exact=total("exact"),
        f1=round(2 * total("matched") / (total("truth") + total("predicted")), 4),
        accuracy=round(total("exact") / total("truth"), 4),
        cer=round(total("edits") / total("chars"), 4),
        angle_mae=round(total("angle_error") / len(rows), 4),
    )


def environment():
    engine = subprocess.check_output(
        ["tesseract", "--version"], text=True
    ).splitlines()[0]
    listing = subprocess.check_output(["tesseract", "--list-langs"], text=True)
    model = Path(listing.split('"')[1]) / "eng.traineddata" if '"' in listing else None
    return dict(
        tesseract=engine,
        opencv=cv2.__version__,
        pillow=PIL.__version__,
        numpy=np.__version__,
        model_sha256=hashlib.sha256(model.read_bytes()).hexdigest()
        if model and model.is_file()
        else None,
    )


def benchmark():
    metadata = environment()
    runs = []
    for seed in SEEDS:
        for angle in ANGLES:
            for sigma in NOISE:
                pixels, labels, warp = form(seed, angle, sigma)
                for mode in ["unaligned", "deskew"]:
                    _, result = analyze(pixels, deskew=mode == "deskew")
                    if result["ocr"] == "unavailable":
                        raise RuntimeError("Benchmark requires functioning English OCR")
                    counts = score(labels, warp, result)
                    runs.append(
                        dict(
                            seed=seed,
                            angle=angle,
                            sigma=sigma,
                            mode=mode,
                            angle_error=round(abs(result["correction"] + angle), 3),
                            **counts,
                        )
                    )
    return dict(
        environment=metadata,
        summary={
            mode: aggregate([r for r in runs if r["mode"] == mode])
            for mode in ("unaligned", "deskew")
        },
        runs=runs,
    )


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
