"""Measure cleanup at fixed image probes and render before/after evidence."""

import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation, binary_erosion, uniform_filter


def compare(before, preview, expected):
    def scores(selected):
        tp = int(np.count_nonzero(selected & expected))
        fp = int(np.count_nonzero(selected & ~expected))
        fn = int(np.count_nonzero(~selected & expected))
        return {
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "iou": tp / (tp + fp + fn) if tp + fp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
        }

    return {
        "before": scores(before),
        "preview": scores(preview),
        "lost_true_pixels": int(np.count_nonzero(before & ~preview & expected)),
        "removed_false_pixels": int(np.count_nonzero(before & ~preview & ~expected)),
        "gained_pixels": int(np.count_nonzero(~before & preview)),
    }


def probe(case, before, preview, expected):
    x, y = case["pixel"]
    truth = case["expected_object_id"] == 1
    outcome = {
        (True, True): "unchanged_correct",
        (False, False): "unchanged_incorrect",
        (True, False): "regression",
        (False, True): "improvement",
    }[bool(before[y, x]) == truth, bool(preview[y, x]) == truth]
    box = [
        max(0, x - 12),
        max(0, y - 12),
        min(before.shape[1], x + 13),
        min(before.shape[0], y + 13),
    ]
    patch = np.s_[box[1] : box[3], box[0] : box[2]]
    return {
        **case,
        "before_selected": bool(before[y, x]),
        "preview_selected": bool(preview[y, x]),
        "outcome": outcome,
        "patch_box_xyxy": box,
        "patch": compare(before[patch], preview[patch], expected[patch]),
    }


def evaluate(spec, images, threshold):
    views, cases, audits = {}, [], []
    for name, view in images.items():
        before = np.asarray(view["before"]) >= threshold
        preview = np.asarray(view["preview"]) >= threshold
        expected = np.asarray(view["annotation"]) >= 128
        band = binary_dilation(expected, iterations=3) ^ binary_erosion(expected, iterations=3)
        views[name] = {
            "whole_view": compare(before, preview, expected),
            "boundary_band": compare(before[band], preview[band], expected[band]),
        }
        cases.extend(
            probe(case, before, preview, expected) for case in spec["cases"] if case["view"] == name
        )
        # Post-hoc crops explain changes; they never enter the fixed-probe score.
        for label, region in (
            ("loss", before & ~preview & expected),
            ("gain", before & ~preview & ~expected),
        ):
            if region.any():
                density = uniform_filter(region.astype(float), size=25, mode="constant")
                y, x = np.unravel_index(np.where(region, density, -1).argmax(), region.shape)
                case = {
                    "id": f"{name}-{label}",
                    "view": name,
                    "pixel": [int(x), int(y)],
                    "expected_object_id": int(expected[y, x]),
                    "category": "post_hoc_change_audit",
                    "reason": "Changed pixel with most same-effect pixels in its 25x25 patch.",
                }
                audits.append(probe(case, before, preview, expected))
    counts = Counter(case["outcome"] for case in cases)
    summary = {
        key: counts[key]
        for key in ("improvement", "regression", "unchanged_correct", "unchanged_incorrect")
    }
    summary["before_correct"] = counts["regression"] + counts["unchanged_correct"]
    summary["preview_correct"] = counts["improvement"] + counts["unchanged_correct"]
    return {
        "threshold": threshold,
        "summary": summary,
        "views": views,
        "cases": cases,
        "change_audits": audits,
    }


def tint(scene, mask, color):
    alpha = Image.fromarray(mask.astype(np.uint8) * 145)
    return Image.composite(Image.new("RGB", scene.size, color), scene, alpha)


def write_visuals(spec, images, result, output):
    labels = ("Scene", "Before", "Proposed", "Removed: red=true / green=false", "Annotation")
    for name, view in images.items():
        annotated = view["scene"].copy()
        draw = ImageDraw.Draw(annotated)
        for case in spec["cases"]:
            if case["view"] == name:
                x, y = case["pixel"]
                color = "#00ffff" if case["expected_object_id"] else "#ff66ee"
                draw.ellipse((x - 5, y - 5, x + 5, y + 5), outline=color, width=2)
                draw.text(
                    (x + 7, y - 12), case["id"], fill=color, stroke_width=1, stroke_fill="black"
                )
        annotated.save(output / f"{name}.png")

    # Separate sheets keep fixed observations distinct from selected change examples.
    for group in ("cases", "change_audits"):
        tile, row_height = 240, 280
        sheet = Image.new("RGB", (5 * tile, len(result[group]) * row_height + 32), "#18202a")
        draw = ImageDraw.Draw(sheet)
        for column, label in enumerate(labels):
            draw.text((column * tile + 5, 10), label, fill="white")
        for row, case in enumerate(result[group]):
            view = images[case["view"]]
            scene = view["scene"]
            before = np.asarray(view["before"]) >= result["threshold"]
            preview = np.asarray(view["preview"]) >= result["threshold"]
            expected = np.asarray(view["annotation"]) >= 128
            removed = before & ~preview
            changes = tint(
                tint(scene, removed & ~expected, (30, 255, 80)), removed & expected, (255, 40, 40)
            )
            pictures = (
                scene,
                tint(scene, before, (0, 220, 255)),
                tint(scene, preview, (0, 220, 255)),
                changes,
                tint(scene, expected, (0, 220, 255)),
            )
            x, y = case["pixel"]
            box = (
                max(0, x - 30),
                max(0, y - 30),
                min(scene.width, x + 31),
                min(scene.height, y + 31),
            )
            strip = Image.new("RGB", (5 * tile, tile + 30), "#18202a")
            strip_draw = ImageDraw.Draw(strip)
            top = 32 + row * row_height
            draw.text((5, top), f"{case['id']} / {case['view']} / {case['outcome']}", fill="white")
            for column, picture in enumerate(pictures):
                crop = picture.crop(box).resize((tile - 4, tile - 4), Image.Resampling.NEAREST)
                cross = ImageDraw.Draw(crop)
                cx = (x - box[0] + 0.5) * crop.width / (box[2] - box[0])
                cy = (y - box[1] + 0.5) * crop.height / (box[3] - box[1])
                cross.line((cx - 6, cy, cx + 6, cy), fill="white")
                cross.line((cx, cy - 6, cx, cy + 6), fill="white")
                sheet.paste(crop, (column * tile + 2, top + 28))
                strip.paste(crop, (column * tile + 2, 30))
                strip_draw.text((column * tile + 5, 10), labels[column], fill="white")
            strip.save(output / f"{case['id']}.png")
        sheet.save(output / f"{group}.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = perf_counter()
    spec = json.loads(args.cases.read_text())
    images = {}
    for name, view in spec["views"].items():
        images[name] = {}
        for key, root in (
            ("scene", args.before),
            ("before", args.before),
            ("preview", args.preview),
            ("annotation", args.annotations),
        ):
            with Image.open(root / view[key]) as image:
                images[name][key] = image.convert("RGB" if key == "scene" else "L")
    result = evaluate(spec, images, 128)
    sensitivity = []
    for threshold in (96, 160):
        measured = evaluate(spec, images, threshold)
        sensitivity.append({key: measured[key] for key in ("threshold", "summary", "views")})
    report = {
        "scene_id": spec["scene_id"],
        "case_source": spec["case_source"],
        "measurement": "Rendered selection membership; no browser Gaussian-ID picking.",
        "annotation_threshold": 128,
        "patch_radius_pixels": 12,
        "boundary_band_iterations": 3,
        **result,
        "threshold_sensitivity": sensitivity,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    write_visuals(spec, images, result, args.output)
    report["evaluation_and_visualization_seconds"] = round(perf_counter() - started, 3)
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
