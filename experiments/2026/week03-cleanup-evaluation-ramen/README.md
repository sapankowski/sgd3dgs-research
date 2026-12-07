# Week 3 Person 5: cleanup on difficult bowl selections

## Decision

**Keep the Week 2 rule default-off and report-only. Reject automatic application
to the canonical labels.** Manual preview remains useful for finding background
islands, but the same rule removes correctly selected bowl surface.

At the existing render threshold of 128, the 12 difficult probes improve from
10/12 to 11/12; both interior controls stay correct. However, cleanup loses 1,608
annotation-positive pixels across three views while removing 1,859 false-positive
pixels. Boundary-band IoU falls in every view. The single improved probe is also
threshold-sensitive. These results do not support enabling cleanup by default.

Owner: Person 5. Proposed reviewer: Person 4, outside the Person 5/6 pair.
Reviewer approval is pending. This delivers the evaluation and recommendation
required by [Week 3 of the work plan](https://github.com/sapankowski/sgd3dgs-app/blob/main/docs/WORK_PLAN.md#week-3--wednesday-to-tuesday).

## Question and setup

Hypothesis: removing small distant islands improves difficult boundary selections
without losing correctly selected visible bowl pixels. The run rejects the
no-loss part of that hypothesis.

This evaluates the accepted [Week 2 spike](../week02-spatial-cleanup-ramen/README.md),
with voxel size 0.02, minimum gap 0.1 and maximum component fraction 0.01 unchanged.
Its 4,293 candidate Gaussians reduce the proposed selection from 63,202 to 58,909.
All 1,266,122 source Gaussians remain in the occlusion-aware renders; only the
selection colors differ. No geometry, labels or editor behavior is changed here.

The inputs are the existing `mask.0000.webp`–`mask.0002.webp`,
`preview.0000.webp`–`preview.0002.webp` and scene renders from Week 1/2, plus LERF's
`test_mask/{0,1,2}/yellow bowl.png` annotations. The source and camera provenance
are inherited from those reports; this evaluation does not rerun training or
rendering. [experiment.yaml](experiment.yaml) records the source identity and
the cleanup implementation revision.

Budget: one six-hour task. Stop after the fixed probes, three-view boundary
measurements, threshold sensitivity and explanatory change crops. Do not tune
cleanup parameters on these views.

## Cases and measurement

The repositories did not contain Person 3's Week 3 click suite when this task was
prepared. [cases.json](cases.json) therefore supplies **Person 5 supplemental
diagnostic cases**, selected from the source photographs and annotations:
six outer-boundary points, six occlusion-boundary points and two interior controls.
The local draft's probe-04 was moved from (275, 478), which the annotation excludes,
to the visible annotated bowl at (285, 500) before evaluating cleanup. All seven
positive and seven negative expectations are taken from the annotation.

Coordinates are `(x, y)` in the original 989×731 image, origin at the top left.
Expected ID 1 means visible yellow bowl; 0 means non-target in this binary
evaluation, not a canonical ID for every other object. Render intensity ≥128
means selected. This is a pixel-membership diagnostic, **not an execution of the
editor's Gaussian-ID picker, a click-latency measurement, or an 18/20 MVP test**.

Each fixed point also has a 25×25-pixel patch measurement. Whole-view measurements
cover all pixels. The boundary band is three iterations of four-neighbor dilation
XOR erosion of the binary annotation, covering both sides of outer and occlusion
boundaries. Undefined ratios in empty patches are recorded as `null`.

| Probe | View | Pixel | Expected | Before → preview | Observation |
| --- | --- | --- | ---: | --- | --- |
| 01 | test_0 | (510, 88) | 1 | 1 → 1 | Top rim retained |
| 02 | test_0 | (510, 78) | 0 | 0 → 0 | Table above rim excluded |
| 03 | test_0 | (260, 467) | 0 | 1 → 1 | Seaweed-tip leakage persists |
| 04 | test_0 | (285, 500) | 1 | 1 → 1 | Bowl below seaweed retained |
| 05 | test_1 | (155, 380) | 1 | 1 → 1 | Thin visible rim retained |
| 06 | test_1 | (180, 380) | 0 | 1 → 0 | Seaweed-edge leakage removed |
| 07 | test_1 | (873, 440) | 1 | 1 → 1 | Right rim retained |
| 08 | test_1 | (891, 440) | 0 | 0 → 0 | Table outside rim excluded |
| 09 | test_2 | (525, 174) | 1 | 1 → 1 | Rear bowl surface retained |
| 10 | test_2 | (520, 158) | 0 | 0 → 0 | Rear occluder excluded |
| 11 | test_2 | (535, 555) | 1 | 1 → 1 | Front lower rim retained |
| 12 | test_2 | (535, 578) | 0 | 0 → 0 | Support below bowl excluded |
| 13 | test_0 | (756, 400) | 1 | 1 → 1 | Bowl interior control |
| 14 | test_0 | (593, 315) | 0 | 0 → 0 | Food interior control |

## Measured tradeoff

Full counts, patch scores and sensitivity results are in [metrics.json](metrics.json).
Pixel counts below are summed over views, not unique Gaussians or independent
observations of physical surface area.

| View | Whole-view IoU, before → preview | Boundary IoU, before → preview | Boundary recall, before → preview | Lost true pixels | Removed false pixels |
| --- | --- | --- | --- | ---: | ---: |
| test_0 | 94.08% → 94.09% | 60.42% → 60.30% | 87.89% → 86.35% | 329 | 367 |
| test_1 | 94.33% → 94.26% | 59.92% → 59.58% | 90.64% → 88.32% | 577 | 490 |
| test_2 | 92.13% → 92.45% | 63.57% → 61.93% | 85.05% → 81.53% | 702 | 1,002 |

The mean whole-view IoU rises only 0.09 percentage points (93.51% → 93.60%),
while mean boundary IoU falls 0.70 points (61.30% → 60.60%) and boundary recall
falls 2.46 points. No previously unselected pixels become selected.

The render threshold is not an editor picking parameter. Varying it illustrates
how fragile a point score can be under blending at boundaries:

| Render threshold | Fixed probes correct, before → preview | Lost true pixels | Removed false pixels | Mean boundary IoU, before → preview |
| ---: | --- | ---: | ---: | --- |
| 96 | 12/14 → 12/14 | 1,221 | 4,275 | 58.25% → 58.41% |
| 128 | 12/14 → 13/14 | 1,608 | 1,859 | 61.30% → 60.60% |
| 160 | 14/14 → 14/14 | 2,144 | 775 | 59.12% → 57.58% |

All three thresholds lose true bowl pixels and reduce mean boundary recall.
Neither the favorable single probe at 128 nor perfect point scores at 160
establish safe object cleanup.

## Visual evidence

The [PR attachments](https://github.com/sapankowski/sgd3dgs-research/pull/11#issuecomment-7481806104)
provide the [fixed-case sheet](https://github.com/user-attachments/assets/e5c8a734-6ee5-49d7-bdba-cbe9d1bf71bb)
and a separate [change-audit sheet](https://github.com/user-attachments/assets/b248e47a-37f9-4fba-b87b-b3243e3ce779).
Full-resolution annotated views and per-case strips are generated locally
under `artifacts/`; images and arrays are excluded from Git.

Each row shows **scene / original selection / proposed selection / removed
pixels / annotation**. Cyan indicates selection; removed annotation-positive
pixels are red and removed false positives are green. White crosses mark the
sampled points. Crops span 61×61 source pixels and use nearest-neighbor enlargement.

The six change examples are deliberately selected *after* comparing the images:
for each view, find one lost-true and one removed-false pixel with the most
same-effect pixels in its 25×25 neighborhood. They explain failure modes and are
excluded from the fixed-case score.

| Visual example | Center | Lost true / removed false pixels in 25×25 patch | Inspection |
| --- | --- | --- | --- |
| test_0-loss | (677, 271) | 262 / 9 | Correctly selected bowl beside food is lost |
| test_1-loss | (721, 257) | 350 / 1 | Loss repeats at the bowl/food boundary |
| test_2-loss | (682, 311) | 406 / 11 | A broad true bowl patch loses its selection |
| test_0-gain | (260, 318) | 0 / 87 | Narrow leakage near seaweed is reduced |
| test_1-gain | (182, 284) | 0 / 45 | Another occluder-edge reduction |
| test_2-gain | (560, 615) | 0 / 378 | A background island below the bowl disappears |

Probe-03 remains a false selection at the seaweed tip. Probe-06 improves only
slightly at that occlusion edge. The much larger red patch in `test_2-loss.png`
is why a report-only recommendation is more appropriate than automatic cleanup.

## Interpretation and acceptance rule

The candidate test uses component distance and size, not semantic membership.
Voxel-disconnected Gaussians can still contribute to visible true bowl surface.
The rendered losses demonstrate this effect, but do not identify ground-truth
membership for every individual Gaussian. A small synthetic behavioral test also
shows that equally distant true and false islands both satisfy the spatial rule;
its results are not included in the ramen measurements.

Keep the original labels authoritative. Present candidates as an optional preview
for human review. Reject automatic removal with the current parameters because
true surface is lost in every view. A future proposal needs an independently
annotated difficult-case set and evidence that it preserves true parts, in
addition to reducing leakage. No new rule or parameter search is proposed here.

Limitations: these three views were already used in Week 1/2; the cases are not
held out, the annotations describe visible bowl surface, and off-camera/hidden
components are not resolved. Person 3's eventual suite should be evaluated
separately. This report does not certify browser picking or generalize to other
objects/scenes.

## Reproduce

Use the existing spatial-cleanup Python environment and
[requirements.txt](../../../scripts/spatial_cleanup/requirements.txt).
This run used Python 3.12.3, NumPy 2.5.5, SciPy 1.18.1 and Pillow 13.0.0 on WSL2,
Intel Core Ultra 7 251HX. CPU evaluation plus visual output took **2.419 seconds**.
No package upgrade, training, GPU execution or environment change was needed.

Set `WEEK1` to the directory containing the three `scene.*.webp` and `mask.*.webp`
renders, `WEEK2` to the directory containing `preview.*.webp`, and `ANNOTATIONS`
to the LERF `test_mask` directory. The prepared Week 2 handoff bundle also contains
both sets of renders. The earlier reports document how to regenerate them.

```bash
EXPERIMENT=experiments/2026/week03-cleanup-evaluation-ramen
python scripts/spatial_cleanup/evaluate_cases.py \
  --cases "$EXPERIMENT/cases.json" \
  --before "$WEEK1" --preview "$WEEK2" --annotations "$ANNOTATIONS" \
  --output "$EXPERIMENT/artifacts"

python -m pytest -o addopts= scripts/spatial_cleanup
ruff check scripts/spatial_cleanup
ruff format --check scripts/spatial_cleanup
```

The evaluator writes `metrics.json`, `cases.png`, `change_audits.png`, three
annotated views and individual case/audit strips. Inputs are read only. The three
new behavioral tests plus five existing cleanup tests pass, as do Ruff checks.
The existing CI cleanup job now discovers both test files.

## Provenance and review handoff

New analysis code is MIT. Dependencies and source data remain those documented
in the [Week 1 record](../week01-gaussian-grouping-ramen/README.md) and
[third-party inventory](../../../THIRD_PARTY.md); no dependency is added.
LERF/Gaussian Grouping imagery in the small review crops is attributed to the
original dataset/checkpoint authors. The repository MIT license does not relicense
those images or authorize distribution of full source assets.

Review the two sheets, the fixed-case table and the boundary measurements; then
accept or reject the **default-off/report-only** recommendation. Reviewer approval
and the Tuesday team decision remain human review steps, not claimed results of
this run.
