"""Pixel-only detection and recognition. Boxes are xywh in corrected pixels."""

import math
import os
import subprocess

import cv2
import numpy as np

cv2.setNumThreads(2)


def skew(ink):
    h, w = ink.shape
    scale = min(1, 1500 / max(h, w))
    small = cv2.resize(ink, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
    length = max(45, int(w * scale * 0.14))
    lines = cv2.HoughLinesP(
        small, 1, np.pi / 720, max(32, length // 2), minLineLength=length, maxLineGap=9
    )
    slopes = []
    if lines is not None:
        for x, y, r, b in lines[:, 0, :]:
            angle = math.degrees(math.atan2(float(b - y), float(r - x)))
            if abs(angle) <= 12:
                slopes.append((angle, r - x))
    if not slopes:
        return 0.0
    # Long rulings get more influence than short fragments or text baselines.
    middle = sum(k for _, k in slopes) / 2
    for angle, weight in sorted(slopes):
        middle -= weight
        if middle <= 0:
            return round(angle, 3) if abs(angle) > 0.12 else 0.0


def projections(mask, axis, spans):
    # A divider can be present in only a few rows or columns. Pool small
    # perpendicular offsets so residual tilt does not fragment its vote.
    if spans:
        mask = cv2.dilate(mask, np.ones((1, 5) if axis == 0 else (5, 1), np.uint8))
    hits = np.flatnonzero(np.mean(mask > 0, axis=axis) >= (0.18 if spans else 0.67))
    groups = np.split(hits, np.flatnonzero(np.diff(hits) > 3) + 1)
    return [int(round(g.mean())) for g in groups if len(g)]


def bounds(mask):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return sorted(map(cv2.boundingRect, contours), key=lambda b: (b[1], b[0]))


def divider(ink, x, start, stop):
    """Does a vertical border separate neighboring slots? Ignore crossing rules."""
    pad = min(7, (stop - start) // 4)
    band = ink[start + pad : stop - pad, max(0, x - 3) : x + 4]
    return np.mean(np.any(band, axis=1)) >= 0.35


def logical_cells(xs, ys, ink, spans):
    """Join slots across absent edges, rejecting nonrectangular or divided unions."""
    slots = [(i, j) for i in range(len(ys) - 1) for j in range(len(xs) - 1)]
    links = {slot: set() for slot in slots}
    if spans:
        for i, j in slots:
            here = (i, j)
            if j and not divider(ink, xs[j], ys[i], ys[i + 1]):
                links[here].add((i, j - 1))
                links[i, j - 1].add(here)
            if i and not divider(ink.T, ys[i], xs[j], xs[j + 1]):
                links[here].add((i - 1, j))
                links[i - 1, j].add(here)

    def cell(i, j, rs=1, cs=1):
        return dict(
            row=i,
            col=j,
            rowspan=rs,
            colspan=cs,
            box=[xs[j], ys[i], xs[j + cs] - xs[j], ys[i + rs] - ys[i]],
        )

    seen, cells = set(), []
    for start in slots:
        if start in seen:
            continue
        stack, group = [start], set()
        while stack:
            here = stack.pop()
            if here not in group:
                group.add(here)
                stack.extend(links[here] - group)
        seen.update(group)
        rows, cols = zip(*group)
        rs, cs = max(rows) - min(rows) + 1, max(cols) - min(cols) + 1
        expected_edges = (rs - 1) * cs + (cs - 1) * rs
        if (
            len(group) == rs * cs
            and sum(len(links[k]) for k in group) == 2 * expected_edges
        ):
            cells.append(cell(*start, rs, cs))
        else:
            cells.extend(cell(*k) for k in group)
    return sorted(cells, key=lambda c: (c["row"], c["col"]))


def layout(ink, *, spans=True):
    h, w = ink.shape

    def rule(a, b):
        return cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((b, a), np.uint8))

    horizontal = rule(max(40, w // 24), 1)
    vertical = rule(1, max(40, h // 23))
    lines = horizontal | vertical
    tables, regions = [], []
    budget = 500
    for x, y, width, height in bounds(cv2.dilate(lines, np.ones((5, 5), np.uint8))):
        if width < 60 or height < 40:
            continue
        xs = [
            x + k
            for k in projections(vertical[y : y + height, x : x + width], 0, spans)
        ]
        ys = [
            y + k
            for k in projections(horizontal[y : y + height, x : x + width], 1, spans)
        ]
        if len(xs) < 3 or len(ys) < 3 or min(np.diff(xs)) < 12 or min(np.diff(ys)) < 12:
            continue
        budget -= (len(xs) - 1) * (len(ys) - 1)
        if budget < 0:
            raise ValueError("More than 500 cells. Crop to a smaller table.")
        cells = logical_cells(xs, ys, ink, spans)
        tables.append(
            dict(
                rows=len(ys) - 1,
                cols=len(xs) - 1,
                cells=cells,
                box=[xs[0], ys[0], xs[-1] - xs[0], ys[-1] - ys[0]],
            )
        )

    clean = ink & ~cv2.dilate(lines, np.ones((3, 3), np.uint8))
    outside = clean.copy()
    for table in tables:
        x, y, a, b = table["box"]
        outside[y : y + b + 1, x : x + a + 1] = 0
    # Group nearby ink along the writing direction, independent of the OCR engine.
    kernel = np.ones((max(3, h // 250), max(9, w // 45)), np.uint8)
    for x, y, a, b in bounds(cv2.dilate(outside, kernel)):
        if a >= kernel.shape[1] + 5 and b >= kernel.shape[0] + 4:
            regions.append(dict(box=[x, y, a, b]))
        if len(regions) > 300:
            raise ValueError("Too many text regions. Try a cleaner scan or crop.")
    return tables, regions, clean


def recognize(pixels):
    command = [
        "tesseract",
        "stdin",
        "stdout",
        "-l",
        "eng",
        "--oem",
        "1",
        "--psm",
        "6",
        "-c",
        "tessedit_create_tsv=1",
    ]
    data = cv2.imencode(".png", pixels)[1].tobytes()
    result = subprocess.run(
        command,
        input=data,
        capture_output=True,
        check=True,
        timeout=24,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    words = []
    for line in result.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split("\t", 11)
        if len(parts) == 12 and parts[0] == "5" and parts[11].strip():
            x, y, w, h = map(int, parts[6:10])
            words.append((x + w / 2, y + h / 2, float(parts[10]), parts[11].strip()))
    return words


def analyze(gray, *, deskew=True, ocr=True, spans=True):
    def binarize(image):
        smooth = cv2.GaussianBlur(image, (3, 3), 0)
        return cv2.threshold(smooth, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]

    h, w = gray.shape
    ink = binarize(gray)
    angle = skew(ink) if deskew else 0.0
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    if angle:
        # Expand to avoid clipping the edges of a rotated input.
        new_w = math.ceil(w * abs(matrix[0, 0]) + h * abs(matrix[0, 1]))
        new_h = math.ceil(h * abs(matrix[0, 0]) + w * abs(matrix[0, 1]))
        matrix[:, 2] += [(new_w - w) / 2, (new_h - h) / 2]
        gray = cv2.warpAffine(gray, matrix, (new_w, new_h), borderValue=255)
        ink = binarize(gray)
    tables, regions, clean = layout(ink, spans=spans)
    words, status, warning = [], "off", None
    if ocr and (tables or regions):
        try:
            words = recognize(~clean)
            status = "tesseract-eng"
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            status = "unavailable"
            warning = "OCR failed or timed out. Check Tesseract and English data. Manual entry is available."
    elif ocr:
        status = "no-regions"
    for area in [c for table in tables for c in table["cells"]] + regions:
        x, y, a, b = area["box"]
        hits = [
            (score, value)
            for cx, cy, score, value in words
            if x <= cx < x + a and y <= cy < y + b
        ]
        area.update(
            text=" ".join(v for _, v in hits),
            confidence=round(min(s for s, _ in hits), 1) if hits else None,
        )
    return gray, dict(
        width=gray.shape[1],
        height=gray.shape[0],
        correction=angle,
        transform=matrix.tolist(),
        tables=tables,
        regions=regions,
        ocr=status,
        warning=warning,
    )
