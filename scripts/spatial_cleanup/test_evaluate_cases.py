"""Check the scientific distinction between leakage removal and lost object pixels."""

import numpy as np
from analyze import find_candidates
from evaluate_cases import compare, evaluate
from PIL import Image


def test_detached_true_part_and_noise_both_satisfy_the_spatial_rule():
    points = np.array([[0, 0, 0]] * 20 + [[5, 0, 0], [-5, 0, 0]])
    candidates, _ = find_candidates(points, 1, 3, 0.1)
    # Independent semantic labels: one distant island belongs to the object, one does not.
    expected = np.array([[True] * 21 + [False]])
    before = np.ones_like(expected)
    result = compare(before, before & ~candidates[None, :], expected)
    assert result["lost_true_pixels"] == 1
    assert result["removed_false_pixels"] == 1
    assert result["preview"]["recall"] == 20 / 21


def example():
    expected = np.zeros((31, 31), dtype=np.uint8)
    expected[8:23, 8:23] = 255
    before = expected.copy()
    before[4, 4] = 255
    preview = before.copy()
    preview[4, 4] = 128
    preview[15, 15] = 0
    images = {
        "front": {
            "before": Image.fromarray(before),
            "preview": Image.fromarray(preview),
            "annotation": Image.fromarray(expected),
        }
    }
    spec = {
        "cases": [
            {"id": "object", "view": "front", "pixel": [15, 15], "expected_object_id": 1},
            {"id": "background", "view": "front", "pixel": [4, 4], "expected_object_id": 0},
        ]
    }
    return spec, images


def test_fixed_probes_and_selected_change_examples_are_counted_separately():
    spec, images = example()
    result = evaluate(spec, images, 160)
    assert result["summary"] == {
        "improvement": 1,
        "regression": 1,
        "unchanged_correct": 0,
        "unchanged_incorrect": 0,
        "before_correct": 1,
        "preview_correct": 1,
    }
    assert len(result["cases"]) == len(result["change_audits"]) == 2
    assert result["views"]["front"]["whole_view"]["lost_true_pixels"] == 1
    assert result["views"]["front"]["boundary_band"]["lost_true_pixels"] == 0


def test_threshold_sensitivity_changes_predictions_but_not_reference_labels():
    spec, images = example()
    low, high = (evaluate(spec, images, threshold) for threshold in (96, 160))
    assert low["summary"]["improvement"] == 0
    assert high["summary"]["improvement"] == 1
    assert low["summary"]["regression"] == high["summary"]["regression"] == 1
    for result in (low, high):
        scores = result["views"]["front"]["whole_view"]["preview"]
        assert scores["true_positive"] + scores["false_negative"] == 225
