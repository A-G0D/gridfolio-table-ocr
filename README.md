# Gridfolio

A local document-image workbench for synthetic forms and permitted, non-sensitive public samples. Align a scan, inspect ruled tables and loose text, correct recognized values against their source crops, then download the results. Runs on CPU. The browser uses plain JavaScript, HTML and CSS served by Flask. No build step, API keys, external requests at runtime or persistent database.

## Start

Tested with Linux and Python 3.12. From the repository root, with a recent Python 3.12 on your path, install the system packages below on Debian or Ubuntu. The two Tesseract packages are optional for manual entry.

```sh
sudo apt-get install fonts-dejavu-core tesseract-ocr tesseract-ocr-eng
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5050**. Stop with Ctrl+C. On systems with fonts outside the usual search path, set `GRIDFOLIO_FONTS` to the directory containing `DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`, `DejaVuSansMono.ttf` and `DejaVuSerif.ttf`. Confirm English OCR availability with `tesseract --list-langs` and look for `eng`. The samples need the fonts. Uploads also work without sample fonts.

This is a single-user loopback development server. Keep it local. Use only permitted synthetic or public samples. Do not process personal documents or secrets. Uploaded images are handled in memory, with Tesseract reading from stdin. Downloaded files remain on your computer. The application has no account system, document store or telemetry.

## Review a page

1. The stock sample runs on startup. Choose **Samples** for a tilted dispatch sheet, a shift schedule with merged cells or a text-only report. **Open image** accepts a single PNG or JPEG, 100–5000 pixels per side, at most 8 megapixels and 8 MiB. EXIF orientation is applied before analysis. Change **Deskew** or **English OCR** and click **Reprocess** to rerun the current image.
2. Compare **Original** with **Aligned**. Click a page box or spreadsheet cell to see its crop and original OCR confidence. The sheet picker switches between tables and text regions. Merged cells appear once in the grid and show their full range in the editor, such as `C5:D6`. Dashed outlines identify loose text. Zoom is relative to fit.
3. Amber flags mark blanks and scores below 90. Use **to review** to jump between flags on this sheet. The score is the lowest Tesseract word confidence in that region. It is a review heuristic, not a probability of correctness. Check high scores too.
4. Type in **Value** to edit immediately. Enter confirms and moves to another flagged cell when reviewing a flag, otherwise to the next value. Arrow keys move within the grid. Enter on a grid button focuses the editor. Undo reverses one edit event or confirmation at a time, up to 500. Export before leaving or replacing a scan. All edits live in the current tab.
5. **Export** offers CSV for the active sheet, JSON for all tables and loose text, and an aligned PNG with review overlays. CSV uses UTF-8, quoted fields and CRLF lines. Formula-like prefixes are escaped with a leading apostrophe, including negative numbers. CSV writes merged values once in the top-left slot and leaves the covered fields empty. JSON preserves exact typed strings and cell spans. The PNG draws outlines on the aligned scan and does not rewrite the printed glyphs.

## How it works

The sample endpoint renders planted content into an image and sends the browser only PNG bytes. Every sample follows the upload path. The extractor has no access to labels or fixture identifiers.

- **Alignment** uses Gaussian smoothing, Otsu binarization and the length-weighted median of near-horizontal probabilistic Hough segments. The rotation canvas expands to keep the edges. Short or absent horizontal evidence can leave a page unchanged.
- **Layout** uses directional morphological opening, connected line contours and projections to find long dividers. Neighboring divider pairs form slots. Each shared edge is checked locally for ink. The detector merges groups only when they form a rectangle without surviving internal borders. Horizontal dilation groups remaining ink outside tables into editable regions.
- **Recognition** removes lines from a working copy and runs one Tesseract LSTM pass in English with PSM 6 and TSV output. Word centers determine region membership. The source crop comes from the aligned grayscale page. If Tesseract is absent, fails or exceeds 24 seconds, geometry remains available for manual entry. Empty regions have null scores. Missing text is never filled from the fixture.
- **API** accepts raw bytes at `POST /analyze?ocr=1&deskew=1` with `Content-Type: image/png` or `image/jpeg`. Set either switch to 0 to disable it. The JSON response contains `image` as a PNG data URI, dimensions, correction in degrees (positive counterclockwise), the 2×3 source-to-aligned affine matrix, OCR status, warning, tables and text regions. Boxes use aligned pixel coordinates `[x, y, width, height]` from top left. Cell indices are zero-based. Each logical cell has an anchor (`row`, `col`) and positive `rowspan` and `colspan` counts. Table `rows` and `cols` describe the underlying grid. Exported JSON drops the image and adds `raw` and `reviewed` to each value alongside current `text` and original `confidence`.
- **Limits** include one active analysis, at most 500 grid slots before merging and 300 text regions. The endpoint returns 413 for excess bytes, 415 for unsupported types, 422 for unreadable or out-of-range inputs and 429 when busy.

Expect dark print on light paper, roughly upright (within 12°) and visible grid lines with at least two rows and two columns. Broken borders, irregular spans, dense small type, large glyphs mistaken for rules, shadows, perspective, handwriting and complex reading order can cause misses or incorrect splits. This release supports value correction only. Crop and retry for geometry problems. There is no PDF import, multipage handling or calibrated confidence.

## Reproduce the checks

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python evaluate.py > rerun.json
python evaluate_spans.py > schedules-rerun.json
```

For the functional test, keep `python app.py` running in another terminal. Use a local Chromium on PATH or set `CHROMIUM` to its executable. If necessary, install only the Playwright browser with `python -m playwright install chromium`. Run `python tests/browser.py` in the activated environment. It checks real OCR, linked overlays, zoom, editing, undo, replacement confirmation, all three downloads, text regions, malformed input, and manual then OCR extraction on an independently drawn JPEG at a phone viewport.

[Evaluation](EVALUATION.md) explains the held-out perturbations, metrics and observed failures. [Third-party notes](SOURCES.md) identify the algorithm references, engine, model and licensing. Original source and deterministic sample definitions are under the [MIT license](LICENSE).
