"""Paired deskew evaluation on independently rendered schedules."""

import json
from evaluate import aggregate, environment, matches, score
from pipeline import analyze
from schedules import schedule

SEEDS = (153, 295, 643)
CONDITIONS = ((0, 0), (-5.5, 32), (4.25, 54))


def structure(cell):
    return cell["row"], cell["col"], cell.get("rowspan", 1), cell.get("colspan", 1)


def measure(result, truth, warp):
    labels = [(c["box"], c["text"]) for c in truth]
    predicted, paired = matches(labels, warp, result)
    structured = {
        i for i, cell in paired.items() if structure(cell) == structure(truth[i])
    }
    merged = {i for i, c in enumerate(truth) if c["rowspan"] * c["colspan"] > 1}
    perfect = len(result["tables"]) == 1 and len(predicted) == len(structured) == len(
        truth
    )
    return dict(
        **score(labels, warp, result),
        perfect=perfect,
        merged_truth=len(merged),
        merged_matched=len(merged & structured),
        merged_predicted=sum(structure(c)[2:] != (1, 1) for c in predicted),
    )


def summarize(rows):
    totals = aggregate(rows)
    for key in ("merged_truth", "merged_matched", "merged_predicted", "perfect"):
        totals[key] = sum(r[key] for r in rows)
    totals["matched_accuracy"] = (
        round(totals["exact"] / totals["matched"], 4) if totals["matched"] else None
    )
    return totals


def benchmark():
    runs = []
    for family in ("freight", "workshop"):
        for seed in SEEDS:
            for merged in (False, True):
                for angle, sigma in CONDITIONS:
                    image, truth, warp = schedule(seed, family, merged, angle, sigma)
                    for mode in ("deskew", "spans"):
                        _, result = analyze(image, spans=mode == "spans")
                        if result["ocr"] == "unavailable":
                            raise RuntimeError("English Tesseract required")
                        runs.append(
                            dict(
                                family=family,
                                seed=seed,
                                merged=merged,
                                angle=angle,
                                sigma=sigma,
                                mode=mode,
                                angle_error=round(abs(angle + result["correction"]), 3),
                                **measure(result, truth, warp),
                            )
                        )
    summary = {}
    for mode in ("deskew", "spans"):
        selected = [r for r in runs if r["mode"] == mode]
        summary[mode] = dict(
            all=summarize(selected),
            regular=summarize([r for r in selected if not r["merged"]]),
            merged=summarize([r for r in selected if r["merged"]]),
        )
    return dict(environment=environment(), summary=summary, runs=runs)


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
