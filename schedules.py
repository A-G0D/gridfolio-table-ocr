"""Independent schedules renderer. Returns pixels and logical cells with planted spans."""

import os
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def schedule(seed, family, merged, angle, sigma):
    rng = random.Random(seed)
    serif = family == "freight"
    rows, cols = (6, 5) if serif else (7, 4)
    width, height = (1240, 730) if serif else (940, 800)
    paper = Image.new("L", (width, height), 249)
    draw = ImageDraw.Draw(paper)
    root = Path(os.getenv("GRIDFOLIO_FONTS", "/usr/share/fonts/truetype/dejavu"))
    face = "DejaVuSerif.ttf" if serif else "DejaVuSansMono.ttf"
    try:
        font = ImageFont.truetype(str(root / face), 26)
    except OSError:
        font = ImageFont.truetype(face, 26)
    # Rectangles are drawn independently, so no internal rules are drawn through a span.
    xs = (
        [60]
        + [
            round(60 + i * (width - 120) / cols) + rng.randint(-16, 16)
            for i in range(1, cols)
        ]
        + [width - 60]
    )
    ys = (
        [68]
        + [
            round(68 + i * (height - 136) / rows) + rng.randint(-9, 9)
            for i in range(1, rows)
        ]
        + [height - 68]
    )
    spans = {}
    if merged:
        if serif:
            spans = {
                (0, 0): (2, 1, "Route"),
                (0, 1): (1, 2, "Morning"),
                (0, 3): (1, 2, "Evening"),
                (2, 0): (2, 1, "North"),
                (4, 0): (2, 1, "South"),
                (5, 1): (1, 4, "Closed for service"),
            }
        else:
            spans = {
                (0, 0): (1, 4, "Workshop rotation"),
                (1, 0): (1, 2, "First shift"),
                (1, 2): (1, 2, "Second shift"),
                (3, 0): (2, 1, "Metal"),
                (4, 2): (2, 2, "Maintenance"),
                (6, 0): (1, 3, "Overtime"),
            }
    covered, cells = set(), []
    for row in range(rows):
        for col in range(cols):
            if (row, col) in covered:
                continue
            value = str(rng.randint(101, 989))
            rs, cs, text = spans.get((row, col), (1, 1, value))
            covered.update(
                (i, j) for i in range(row, row + rs) for j in range(col, col + cs)
            )
            x, y, r, b = xs[col], ys[row], xs[col + cs], ys[row + rs]
            draw.rectangle(
                (x, y, r, b), fill=228 if row == 0 else 249, outline=61, width=2
            )
            draw.text(
                ((x + r) // 2, (y + b) // 2), text, font=font, fill=20, anchor="mm"
            )
            cells.append(
                dict(
                    row=row,
                    col=col,
                    rowspan=rs,
                    colspan=cs,
                    box=[x, y, r - x, b - y],
                    text=text,
                )
            )
    if sigma:
        # Small dropouts in real edges, including some near their ends.
        for c in rng.sample(cells, len(cells) // 2):
            x, y, w, h = c["box"]
            if rng.random() < 0.5:
                x += rng.randint(16, w - 16)
                draw.rectangle((x - 9, y - 3, x + 9, y + 3), fill=249)
            else:
                y += rng.randint(16, h - 16)
                draw.rectangle((x - 3, y - 9, x + 3, y + 9), fill=249)
    warp = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1)
    pixels = cv2.warpAffine(np.asarray(paper), warp, (width, height), borderValue=249)
    if sigma:
        noise = np.random.default_rng(seed).normal(0, sigma, pixels.shape)
        pixels = np.clip(pixels + noise, 0, 255).astype(np.uint8)
        encoded = cv2.imencode(".jpg", pixels, [cv2.IMWRITE_JPEG_QUALITY, 55])[1]
        pixels = cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)
    return pixels, cells, warp
