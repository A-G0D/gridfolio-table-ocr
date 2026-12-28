# Sources and dependency notes

Gridfolio's page designs, example content, icons, code and labeled form generator are original. All example records are fictional. No outside document dataset, scanned page, model weights, fonts or third-party binaries are distributed. Dependencies are installed separately. The MIT license in this repository covers this project's contributions. Upstream licenses continue to apply to dependencies.

## Method and model

- The OpenCV [directional morphology tutorial](https://docs.opencv.org/4.x/dd/dd7/tutorial_morph_lines_detection.html) describes using shaped kernels to separate horizontal and vertical rules. Gridfolio combines that operation with connected contours and projection thresholds.
- Tesseract's [image preparation guide](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) discusses skew, segmentation modes and limitations on tables. Its [command line reference](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) describes LSTM selection and TSV word boxes. Gridfolio assigns the resulting words to independently detected regions.
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE) and the tested [tessdata_fast English model](https://github.com/tesseract-ocr/tessdata_fast/blob/main/LICENSE) are each Apache-2.0. The local Debian package copyright file identifies tessdata_fast as its source. The application uses the machine's installed English data and never fetches replacements. Different system packages may select different models.
- Sample rendering uses installed [DejaVu fonts](https://dejavu-fonts.github.io/License.html) under the upstream Bitstream Vera and applicable Arev terms with public-domain DejaVu changes. No font file is bundled.

## Software

| Dependency | Use | Upstream license |
| --- | --- | --- |
| Flask | HTTP interface | [BSD-3-Clause](https://github.com/pallets/flask/blob/main/LICENSE.txt) |
| Pillow | Input validation, EXIF and sample rendering | [MIT-CMU](https://github.com/python-pillow/Pillow/blob/main/LICENSE) |
| NumPy | Pixel operations and synthetic perturbations | [BSD-3-Clause](https://github.com/numpy/numpy/blob/main/LICENSE.txt) |
| OpenCV and opencv-python-headless | Geometry, morphology and image encoding | [OpenCV Apache-2.0](https://opencv.org/license/), [Python packaging MIT](https://github.com/opencv/opencv-python/blob/4.x/LICENSE.txt) |
| pytest | Automated tests | [MIT](https://github.com/pytest-dev/pytest/blob/main/LICENSE) |
| Playwright for Python | Browser smoke test | [Apache-2.0](https://github.com/microsoft/playwright-python/blob/main/LICENSE) |

The requirements and constraints files pin the tested Python environment. For platform-specific components in wheels, consult their bundled license files, including the [OpenCV wheel notices](https://github.com/opencv/opencv-python/blob/4.x/LICENSE-3RD-PARTY.txt). Chromium is a separate test prerequisite with its own [license and third-party notices](https://chromium.googlesource.com/chromium/src/+/main/LICENSE).
