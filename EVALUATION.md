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

## Independently generated schedules and merged cells

The second benchmark measures the segmentation change against the original **deskew-enabled** extractor at commit `8694553`. Run `python evaluate_spans.py > schedules-rerun.json` to compare both paths on identical pixels. The baseline uses the original 67% rule projection threshold and individual grid slots. All 36 baseline rows were also checked against the original committed extractor. The original inventory benchmark reran byte-for-byte unchanged.

[The schedule renderer](schedules.py) draws each cell as a separate rectangle, independently of the inventory form code. It plants text and logical coordinates including horizontal, vertical and 2×2 merged cells. Two families use different dimensions, fonts and span arrangements. Each has a regular and a merged variant. Development used seed 44. Evaluation used seeds 153, 295 and 643 to vary numeric values, divider positions and damage locations. Each variant has three conditions. These are held-out renderings of known design families, not unseen document types. The synthetic fixtures use installed DejaVu Serif and Sans Mono and are covered by the repository license.

The revised detector pools nearby line evidence and keeps candidate dividers with at least 18% coverage. It then tests short border segments independently using a seven-pixel-wide band that excludes the ends. At least 35% longitudinal ink coverage counts as a surviving border. Neighbors across absent borders are connected. A component becomes one logical cell only if it fills its bounding rectangle and all its internal borders are absent. Ambiguous components keep separate slots. Tesseract and its preprocessing are unchanged.

| Across 36 images | Original deskew | With local border checks |
| --- | ---: | ---: |
| Cells matched at IoU ≥ 0.80 | 589 / 873 | 872 / 873 |
| Cell F1 | 0.7075 | 0.9971 |
| Exact structure for the entire table | 18 / 36 | 35 / 36 |
| Merged cells recovered | 0 / 108 | 107 / 108 |
| Exact text across all planted cells | 530 / 873 (60.71%) | 775 / 873 (88.77%) |
| Exact text among matched cells | 530 / 589 (89.98%) | 775 / 872 (88.88%) |
| Character error including missed cells | 44.87% | 9.08% |

A structural match also requires exact row, column and both spans. A perfect page requires one table, all cells structurally matched and no extra cells. In the new path all 107 predicted merged cells matched. One noisy workshop rendering (seed 643) split a merged cell into four slots. Regular controls retained identical geometry and exact text scores (472/522). Among merged pages alone, cell F1 rose from 0.2158 to 0.9929. The gain in end-to-end text recovery comes from assigning words to the right regions. Recognition on already localized cells has no demonstrated improvement.

| Paired condition, 12 pages each | Original exact | Revised exact | Revised F1 |
| --- | ---: | ---: | ---: |
| Upright and clean | 203 / 291 | 291 / 291 | 1.0000 |
| −5.5°, noise σ 32, damaged lines and JPEG | 186 / 291 | 272 / 291 | 1.0000 |
| +4.25°, noise σ 54, damaged lines and JPEG | 141 / 291 | 212 / 291 | 0.9915 |

Both damaged conditions remove 19-pixel sections from selected borders, add Gaussian noise and apply a JPEG quality-55 round trip. Because these changes occur together, this comparison cannot isolate the effects of each degradation. Very faint borders can look absent and print crossing an absent border can resemble a divider. Sparse dividers below the projection threshold can still be lost. See [the 72 paired runs](span_results.json) for per-image counts, engine versions and the model digest.
