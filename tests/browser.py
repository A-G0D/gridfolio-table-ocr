"""Run after starting python app.py. Requires English Tesseract and Chromium."""

import csv
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageChops
from playwright.sync_api import expect, sync_playwright


def run(page, directory):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:5050")
    find = page.locator
    expect(find("#busy")).to_be_hidden(timeout=40000)
    expect(find("#engine")).to_have_text("Tesseract · EN")
    expect(find("td")).to_have_count(28)
    expect(find("td").first).to_have_text("Material")
    expect(find("#correction")).to_have_text("-3.00° correction")
    find("#original").click()
    expect(find("#marks")).to_be_hidden()
    find("#aligned").click()
    find("#overlay").click()
    expect(find("#marks")).to_be_hidden()
    find("#overlay").click()
    find("#marks rect").first.click()
    expect(find("#address")).to_have_text("Cell A1")
    find("#in").click()
    expect(find("#fit")).to_have_text("150%")
    find("#fit").click()
    find("#edit").fill('=value, "quoted"')
    find("#edit").press("Enter")
    expect(find("#address")).to_have_text("Cell B1")
    expect(find("td .done")).to_have_count(1)

    def download(kind):
        find("#export").click()
        with page.expect_download() as dl:
            find("#" + kind).click()
        dest = directory / dl.value.suggested_filename
        dl.value.save_as(dest)
        return dest

    with download("csv").open() as f:
        rows = list(csv.reader(f))
    assert len(rows) == 7 and rows[0][0] == '\'=value, "quoted"'
    data = json.loads(download("json").read_text())
    cell = data["tables"][0]["cells"][0]
    assert (
        cell["raw"] == "Material"
        and cell["reviewed"]
        and cell["text"] == '=value, "quoted"'
    )
    assert "image" not in data and data["regions"]
    with Image.open(download("png")) as art:
        assert art.size == (data["width"], data["height"])
        assert ImageChops.difference(art.getchannel("R"), art.getchannel("G")).getbbox()
    find("#undo").click()
    expect(find("td .done")).to_have_count(0)
    find("#rerun").click()
    find("#discard button[value=cancel]").click()
    expect(find("#edit")).to_have_value('=value, "quoted"')
    find("#undo").click()
    expect(find("#edit")).to_have_value("Material")
    find("#samples").click()
    find('[data-key="rotation"]').click()
    expect(find("#filename")).to_have_text("shift-schedule.png", timeout=30000)
    expect(find("td")).to_have_count(17)
    expect(find("tbody tr")).to_have_count(7)
    header = find('td[colspan="4"] button')
    expect(header).to_have_text("Workshop rotation")
    header.click()
    expect(find("#address")).to_have_text("Cell A1:D1")
    header.press("ArrowDown")
    expect(find("#address")).to_have_text("Cell A2:B2")
    find("td .selected").press("ArrowRight")
    expect(find("#address")).to_have_text("Cell C2:D2")
    combined = find('td[rowspan="2"][colspan="2"] button')
    combined.click()
    expect(find("#address")).to_have_text("Cell C5:D6")
    find("#edit").fill("Repair")
    with download("csv").open() as f:
        schedule = list(csv.reader(f))
    assert len(schedule) == 7 and all(len(row) == 4 for row in schedule)
    assert schedule[0] == ["Workshop rotation", "", "", ""]
    assert schedule[4][2:] == ["Repair", ""] and schedule[5][2:] == ["", ""]
    table = json.loads(download("json").read_text())["tables"][0]
    (edited,) = [c for c in table["cells"] if c["text"] == "Repair"]
    assert (
        edited["rowspan"] == edited["colspan"] == 2 and edited["raw"] == "Maintenance"
    )
    find("#undo").click()
    find("#samples").click()
    find('[data-key="report"]').click()
    expect(find("#filename")).to_have_text("workshop-notes.png", timeout=30000)
    expect(find("#sheet")).to_have_value("0")
    expect(find("table")).to_contain_text("All packing stations")
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    find("#open").click()
    find("#file").set_input_files(
        {"name": "broken.png", "mimeType": "image/png", "buffer": b"bad"}
    )
    expect(find("#notice")).to_contain_text("Cannot read")
    expect(find("#filename")).to_have_text("workshop-notes.png")

    # A fresh raster drawn separately from the demo generator, sent through the file picker.
    img = Image.new("L", (640, 400), 255)
    pen = ImageDraw.Draw(img)
    for x in (40, 300, 600):
        pen.line((x, 70, x, 330), fill=15, width=3)
    for y in (70, 200, 330):
        pen.line((40, y, 600, y), fill=15, width=3)
    pen.text((80, 110), "Lemon", fill=10, font_size=36)
    img.save(directory / "other.jpg")
    find("#ocr").uncheck()
    find("#open").click()
    find("#file").set_input_files(directory / "other.jpg")
    expect(find("#filename")).to_have_text("other.jpg")
    expect(find("td")).to_have_count(4)
    expect(find("#engine")).to_have_text("OCR off")
    expect(find("#edit")).to_have_value("")
    find("#edit").fill("Lemon")
    assert download("csv").read_text().startswith('"Lemon"')
    find("#ocr").check()
    find("#rerun").click()
    find("#discard button[value=yes]").click()
    expect(find("#engine")).to_have_text("Tesseract · EN", timeout=30000)
    expect(find("td").first).to_have_text("Lemon")
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw, TemporaryDirectory() as temp:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM") or shutil.which("chromium")
        )
        run(browser.new_page(viewport=dict(width=1440, height=900)), Path(temp))
        print(
            "Passed Chromium",
            browser.version,
            "· real OCR, overlays, edits, exports, error recovery, mobile upload",
        )
        browser.close()
