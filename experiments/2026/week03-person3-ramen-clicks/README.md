# Week 3, Person 3 — Ramen correction rules and difficult clicks

The [Week 3 plan](https://github.com/sapankowski/sgd3dgs-app/blob/e98e3de04f8441a5693a37bd9e1815be16389fb9/docs/WORK_PLAN.md#week-3--wednesday-to-tuesday)
asks for correction semantics and ten difficult reference clicks. The target is
the yellow bowl in [LERF-Mask ramen](../week01-reference-scene-ramen/data-card.md).
Record the intended visible surface independently of the current segmentation,
since a bad label is exactly what a correction must be able to fix.

## Correction semantics

- **Positive click (include):** The visible surface at the point belongs to the
  active object. If a method proposes a candidate Gaussian set `P`, preview
  adding those eligible rows to the working mask `M` (`M ∪ P`). An already
  included row stays included. A click on a visible part does not promise that
  hidden surfaces can be inferred from that click alone.
- **Negative click (exclude):** The visible surface at the point must stay out
  of the active object. Preview subtracting the candidate rows `N` from its
  working mask (`M − N`). A missed or already excluded candidate leaves the
  mask unchanged. Excluding rows does not alter their PLY geometry or turn an
  occluded bowl surface behind the hit into background.
- **Scope and conflicts:** Bind each proposal to the active object, exact
  source PLY hash, camera, pixel and visibility context. Do not silently
  reassign rows owned by another object. For overlapping accepted edits, apply
  them in order so the latest accepted edit determines membership for those
  rows. Undo removes the latest accepted edit and restores the previous mask.
- **Ambiguity and ordinary picks:** A miss, unknown label (`65535`), ambiguous
  boundary label (`65534`) or unresolved depth overlap should produce no
  automatic correction. In ordinary pick mode, ID `1` selects the bowl and
  ID `0` yields no movable object. Ordinary picking leaves all label arrays
  untouched. Correction rules are specified for later testing, separate from
  the Week 3 picking implementation.

Preview and review apply to a later correction workflow. This report defines
the intent and expected behavior without choosing a proposal algorithm or
changing the editor. Canonical labels follow the
[app scene contract](https://github.com/sapankowski/sgd3dgs-app/blob/e98e3de04f8441a5693a37bd9e1815be16389fb9/docs/DATA_FORMAT.md).
The expected IDs here are `1` for the bowl and `0` for everything outside the
single-object label. The Gaussian Grouping classifier's native class 108 is a
different namespace.

## Ten reference cases

Coordinates are zero-based `(x, y)` at the centers of pixels in each original
989 × 731 JPEG, with origin at the top left. The views are the archive's
`ramen/images/test_0.jpg` through `test_2.jpg`, paired by index with
`ramen/test_mask/{0,1,2}/yellow bowl.png`. Use the same camera and pixel mapping
when transferring these points to a rendered view. For a scaled view, map the
pixel center through the image display bounds, including any letterboxing.

| Case | View | Pixel (x, y) | Expected object ID | Prompt | Visible surface |
| --- | --- | --- | ---: | --- | --- |
| click-01 | `test_0` | (580, 699) | 1 | positive | Visible lower yellow lip |
| click-02 | `test_0` | (580, 707) | 0 | negative | Wood immediately below the lip |
| click-03 | `test_0` | (690, 520) | 1 | positive | Yellow interior beside the noodles |
| click-04 | `test_0` | (680, 520) | 0 | negative | Noodle edge over the interior |
| click-05 | `test_1` | (173, 440) | 1 | positive | Narrow visible yellow strip beside the seaweed |
| click-06 | `test_1` | (183, 440) | 0 | negative | Seaweed beside that strip |
| click-07 | `test_2` | (590, 184) | 1 | positive | Far yellow rim against the dark cup |
| click-08 | `test_2` | (590, 174) | 0 | negative | Dark cup above the rim |
| click-09 | `test_2` | (620, 564) | 1 | positive | Near yellow lip over the dark surface |
| click-10 | `test_2` | (620, 573) | 0 | negative | Dark non-bowl surface below the lip |

Consecutive rows are paired on opposite sides of the same boundary. For
example, `click-05` is on the narrow visible bowl surface next to seaweed and
`click-06` is on the seaweed. A simple test should expect different results
despite their proximity. For correction testing, exercise inclusion and
exclusion after producing a candidate, then verify the source PLY and other
object labels are untouched and undo restores the prior mask.

## Validation and handoff

The [machine-readable suite](cases.json) pins the LERF data ZIP and the
team's reference PLY. All ten coordinates were visually inspected in the
source images and checked against the human 2D annotations, thresholded at
128 on 8-bit grayscale. Each point has a unanimous 5 × 5 neighborhood and a
mixed 17 × 17 neighborhood, making the target side precise while keeping the
opposite label nearby. These checks are reference expectations. A browser
picker run can record its actual picked ID, no-hit or ambiguous state, and
whether the expected label agrees. People 5 and 6 can reuse the same IDs in
cleanup comparisons and interaction measurements.

Use Python 3.11+ with Pillow and the pinned
[ramen data ZIP](https://huggingface.co/mqye/Gaussian-Grouping/blob/34cbf65561144792d7a1861b38274bd7be18c8bc/data/lerf_mask/ramen.zip)
to reproduce the [annotation check](validation.json) from the research repo root:

```text
python experiments/2026/week03-person3-ramen-clicks/verify_cases.py path/to/ramen-data.zip
```

This suite contains coordinate annotations and checks, with source imagery
retained locally under the reference data project's handling guidance.
