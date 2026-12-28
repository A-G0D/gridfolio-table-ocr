import io
import subprocess

import cv2
import numpy as np
import pytest
from PIL import Image

import app
import pipeline
from evaluate import aggregate, distance, score
from samples import form


@pytest.fixture
def client():
    return app.app.test_client()


def raster(image):
    return cv2.imencode(".png", image)[1].tobytes()


def two_grids():
    image = np.full((670, 720), 255, np.uint8)
    for y in (80, 390):
        for x in [40, 310, 600]:
            cv2.line(image, (x, y), (x, y + 180), 10, 3)
        for dy in [0, 60, 120, 180]:
            cv2.line(image, (40, y + dy), (600, y + dy), 10, 3)
    return image


def test_independent_geometry():
    _, data = pipeline.analyze(two_grids(), ocr=False)
    assert len(data["tables"]) == 2
    for table in data["tables"]:
        assert table["cols"] == 2 and table["rows"] == 3
        assert table["cells"][3]["box"][2:] == [290, 60]
        assert all(c["confidence"] is None and not c["text"] for c in table["cells"])


@pytest.mark.parametrize("angle", [-5.4, 0, 6.25])
def test_deskew_and_mapping(angle):
    pixels, labels, transform = form(19, angle, 18)
    _, data = pipeline.analyze(pixels, ocr=False)
    assert abs(data["correction"] + angle) < 0.25
    counts = score(labels, transform, data)
    assert counts["matched"] == counts["truth"] == counts["predicted"]
    assert counts["edits"] == counts["chars"]


def test_metrics_do_not_double_count():
    labels = [([0, 0, 100, 50], "kit"), ([100, 0, 100, 50], "cat")]
    result = dict(
        transform=np.eye(2, 3),
        tables=[{"cells": [{"box": labels[0][0], "text": "kit"}] * 2}],
    )
    counts = score(labels, np.eye(2, 3), result)
    assert counts["matched"] == counts["exact"] == 1
    assert aggregate([dict(counts, angle_error=0)])["f1"] == 0.5
    assert distance("kitten", "sitting") == 3


@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError(),
        subprocess.TimeoutExpired("ocr", 24),
        subprocess.CalledProcessError(1, "ocr"),
    ],
)
def test_ocr_failure_preserves_layout(error, monkeypatch, client):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(subprocess, "run", fail)
    res = client.post("/analyze", data=raster(two_grids()), content_type="image/png")
    assert res.status_code == 200
    assert res.json["ocr"] == "unavailable" and res.json["warning"]
    assert len(res.json["tables"]) == 2


def test_reject_bad_input_and_recover(client):
    def post(data, mime="image/png"):
        return client.post("/analyze", data=data, content_type=mime)

    assert post(b"", "text/plain").status_code == 415
    assert post(b"not an image").status_code == 422
    assert post(b"0" * (8 * 1024**2 + 1)).status_code == 413
    assert post(raster(np.zeros((10, 200), np.uint8))).status_code == 422
    assert post(raster(np.zeros((3000, 3000), np.uint8))).status_code == 422
    assert client.get("/samples/other.png").status_code == 404
    with app.slot:
        assert post(b"").status_code == 429
    res = post(raster(np.full((500, 500), 255, np.uint8)))
    assert res.status_code == 200 and res.json["ocr"] == "no-regions"
    assert not res.json["tables"] and not res.json["regions"]
    assert res.headers["Cache-Control"] == "no-store"


def test_jpeg_orientation_and_alpha():
    im = Image.new("RGB", (150, 300), "white")
    data = io.BytesIO()
    exif = im.getexif()
    exif[274] = 6
    im.save(data, format="JPEG", exif=exif)
    assert app.decode(data.getvalue()).shape == (150, 300)
    rgba = np.zeros((300, 150, 4), np.uint8)
    assert np.all(app.decode(raster(rgba)) == 255)


def test_text_only(client):
    page = client.get("/samples/report.png")
    res = client.post("/analyze?ocr=0", data=page.data, content_type="image/png")
    assert res.json["ocr"] == "off"
    assert not res.json["tables"] and len(res.json["regions"]) >= 7


def test_short_strokes_are_not_table_rules():
    ink = np.zeros((400, 640), np.uint8)
    cv2.line(ink, (80, 110), (80, 137), 255, 3)
    cv2.line(ink, (80, 137), (100, 137), 255, 3)
    _, _, cleaned = pipeline.layout(ink)
    assert np.array_equal(cleaned, ink)


def test_merged_grid_stores_each_value_once(client):
    image = client.get("/samples/rotation.png")
    result = client.post(
        "/analyze?ocr=0", data=image.data, content_type="image/png"
    ).json
    (table,) = result["tables"]
    assert (table["rows"], table["cols"]) == (7, 4)
    assert len(table["cells"]) == 17
    assert [
        (c["row"], c["col"], c["rowspan"], c["colspan"])
        for c in table["cells"]
        if c["rowspan"] * c["colspan"] > 1
    ] == [
        (0, 0, 1, 4),
        (1, 0, 1, 2),
        (1, 2, 1, 2),
        (3, 0, 2, 1),
        (4, 2, 2, 2),
        (6, 0, 1, 3),
    ]
    slots = [
        (i, j)
        for c in table["cells"]
        for i in range(c["row"], c["row"] + c["rowspan"])
        for j in range(c["col"], c["col"] + c["colspan"])
    ]
    assert sorted(slots) == [(i, j) for i in range(7) for j in range(4)]


@pytest.mark.parametrize("remaining", [1, 2])
def test_reject_ambiguous_merges(remaining):
    # One or two intact internal segments leave a divided rectangle or an L.
    ink = np.zeros((240, 240), np.uint8)
    ink[120, 120:] = 255
    if remaining == 2:
        ink[120:, 120] = 255
    cells = pipeline.logical_cells([10, 120, 230], [10, 120, 230], ink, True)
    assert len(cells) == 4
    assert all(c["rowspan"] == c["colspan"] == 1 for c in cells)


def test_partial_break_in_divider_preserves_empty_cells():
    image = two_grids()
    image[98:118, 300:320] = 255
    table = pipeline.analyze(image, ocr=False)[1]["tables"][0]
    assert len(table["cells"]) == 6


def test_structural_metric_requires_correct_span():
    from evaluate_spans import measure

    cell = dict(row=0, col=0, rowspan=1, colspan=2, box=[10, 10, 200, 50], text="Title")
    wrong = dict(cell, colspan=1)
    result = dict(tables=[dict(cells=[wrong])], transform=np.eye(2, 3))
    metrics = measure(result, [cell], np.eye(2, 3))
    assert metrics["matched"] == metrics["exact"] == 1
    assert metrics["merged_matched"] == 0 and not metrics["perfect"]
