"""Deterministic forms. Only the benchmark consumes the labels."""

import os
import random
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SAMPLES = {
    "stock": (7, 3, 4),
    "dispatch": (19, -6, 23),
    "report": (31, 0, 0),
}
ITEMS = [
    "Canvas roll",
    "Steel clips",
    "Binder tabs",
    "Kraft paper",
    "Cotton tape",
    "Paint tray",
    "Graph pads",
    "Brass pins",
    "Glass jars",
    "Map tubes",
    "Label sheets",
    "Pencil sets",
    "Ink bottles",
    "Mixing cups",
    "Print blocks",
    "Copper wire",
    "Paper bags",
    "Wood strips",
    "Oil pastels",
    "Foam board",
]


@lru_cache
def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    root = os.getenv("GRIDFOLIO_FONTS", "/usr/share/fonts/truetype/dejavu")
    try:
        return ImageFont.truetype(str(Path(root) / name), size)
    except OSError:
        return ImageFont.truetype(name, size)


def form(seed, angle=0, noise=0, *, report=False):
    rng = random.Random(seed)
    w, h = 1400, 1140
    page = Image.new("L", (w, h), 255)
    pen = ImageDraw.Draw(page)

    def label(x, y, value, size=28, bold=False, fill=35):
        pen.text((x, y), value, font=font(size, bold), anchor="lm", fill=fill)

    title = "Stock count" if seed == 7 else "Dispatch record"
    label(118, 122, "NORTHLINE   /   MATERIALS", 24, True, 77)
    label(118, 199, "Workshop notes" if report else title, 54, True)
    label(1010, 125, f"Sheet   {seed:04d}", 26, True)
    label(1010, 195, f"Station   {rng.randint(10, 99)}", 26)
    pen.line((118, 258, 1282, 258), fill=87, width=3)
    boxes = []
    if report:
        for i, line in enumerate(
            [
                "Materials review",
                "All packing stations are ready for inspection.",
                "Return surplus canvas to the storage rack.",
                "Keep the receiving aisle clear during loading.",
                "Next shipment",
                "Set aside six cartons for the morning dispatch.",
                "Check the labels before sealing each carton.",
            ]
        ):
            label(118, 345 + i * 92, line, 34, i in (0, 4))
    else:
        n = 6 if seed == 7 else rng.randint(4, 8)
        rows = [["Material", "Bin", "Count", "Unit"]]
        for item in rng.sample(ITEMS, n):
            rows.append(
                [
                    item,
                    f"{rng.choice('AKMRT')}-{rng.randint(10, 98)}",
                    str(rng.randint(12, 460)),
                    rng.choice(["Box", "Pack", "Set", "Case"]),
                ]
            )
        xs = [
            118,
            rng.randint(520, 605),
            rng.randint(750, 808),
            rng.randint(1015, 1060),
            1282,
        ]
        ys = np.linspace(315, 961, len(rows) + 1).astype(int).tolist()
        pen.rectangle((xs[0], ys[0], xs[-1], ys[1]), fill=234)
        for x in xs:
            pen.line((x, ys[0], x, ys[-1]), fill=87, width=3)
        for y in ys:
            pen.line((xs[0], y, xs[-1], y), fill=87, width=3)
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                x, y, r, b = xs[j], ys[i], xs[j + 1], ys[i + 1]
                label(x + 26, (y + b) // 2, value, 31, i == 0)
                boxes.append(([x, y, r - x, b - y], value))
    label(118, 1033, "Inventory control     /     Internal sample", 23, False, 83)
    label(1150, 1033, "1 of 1", 23, False, 83)
    transform = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    pixels = cv2.warpAffine(np.asarray(page), transform, (w, h), borderValue=255)
    if noise:
        jitter = np.random.default_rng(seed).normal(0, noise, pixels.shape)
        pixels = np.clip(pixels + jitter, 0, 255).astype("uint8")
    return pixels, boxes, transform
