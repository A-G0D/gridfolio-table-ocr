# Cell extraction evaluation

The goal is to recover both the grid position and printed string. No model is trained here. Development used sample seeds 7, 19 and 31 plus independent test drawings. Four held-out seeds (212, 438, 561, 877) vary line spacing, divider positions, content and row count. They use the same generator, font family and four-column template. These are four base forms, not 36 independent layouts.

Each form is rotated about its center by −7.25°, 0° or +4.5°. Gaussian pixel noise with standard deviation 0, 30 or 65 is then added on the 0–255 scale and clipped. All nine combinations run for each seed. The same seeded noise field is scaled within a seed. Each page goes through two paths, with identical detection and English OCR settings. The baseline skips alignment. The workbench estimates its rotation using pixels alone. No manual edits enter the metrics.

## Results

| Configuration | Matched / predicted / planted | Cell F1 | Exact cell text | Character error | Mean absolute angle error |
| --- | --- | ---: | ---: | ---: | ---: |
| No deskew | 420 / 420 / 1260 | 0.5000 | 383 / 1260 (30.40%) | 67.92% | 3.9167° |
| Deskew | 1260 / 1260 / 1260 | 1.0000 | 1111 / 1260 (88.17%) | 5.40% | 0.0068° |

Exact matches after deskew, each out of 140 planted cells per combination, including table headers

| Planted angle | No noise | σ 30 | σ 65 |
| --- | ---: | ---: | ---: |
| −7.25° | 139 | 140 | 83 |
| 0° | 138 | 140 | 105 |
| +4.5° | 140 | 140 | 86 |

The unaligned detector recovered the upright grids but missed tilted ones. The strong noise condition reduced exact text recovery to 274/420 (65.24%) even though all grid cells were localized. The perfect geometry score depends on clean, complete rulings and a narrow template family. Slight differences between low-noise conditions give no evidence of a general benefit from adding noise. There is no real-document accuracy estimate here. Loose text, reading order and confidence calibration are outside this benchmark.

## Scoring and environment

For each planted rectangle, compose the generator rotation and the extractor's affine correction. Compare the resulting quadrilateral to predicted rectangles using intersection over union. Greedily match pairs in descending overlap order at IoU ≥ 0.80 with each side used at most once. Cell F1 is twice matches divided by total planted plus predicted cells. Exact match requires a matched box and a case-sensitive identical string. An unmatched reference is an error, with its entire string counted as deleted for character error rate. Sum per-cell Levenshtein distances and divide by total planted characters. Extra boxes affect F1 only. Angle error is the absolute sum of planted rotation and applied correction, averaged over pages.

[results.json](results.json) records all 72 passes and the model SHA-256. The run used Linux, Python 3.12, OpenCV 4.12.0, NumPy 2.2.6, Pillow 12.2.0, DejaVu Sans and Tesseract 5.5.0 with Debian tesseract-ocr-eng 1:4.1.0-2 (tessdata_fast). System fonts, rasterization, OCR builds and trained data can change results. The browser test used Chromium 156.0.8078.79. A separate small-image regression drawing exposed a lost letter stroke. Raising the minimum rule length to 40 pixels fixed that case. The benchmark images already used longer kernels and the rerun was byte-identical.
