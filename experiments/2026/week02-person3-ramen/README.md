# Week 2, Person 3 — Yellow-bowl raw mask

The [adjusted Week 2 plan](https://github.com/sapankowski/sgd3dgs-app/blob/01006fc0da5e6b3c8445cc3004f5443c3e6118c5/docs/WORK_PLAN.md)
uses Gaussian Grouping as the provisional integration input. This run checks
whether Person 5's CPU exporter reproduces the yellow bowl on the team's
[reference ramen PLY](../week01-reference-scene-ramen/data-card.md).
The Week 1 SAGA truck result remains a separate experiment.

## Result

On 2026-12-01, two separate runs from the pinned ZIP in a fresh Windows CPU
environment each produced **63,202 selected Gaussians out of 1,266,122
(4.99%)**, matching the Week 1 selected count. The two raw masks, native-ID
arrays and confidence arrays matched byte for byte. The mask's SHA-256 is
`0b64782164eb2274d4393ae20564e3ab868a35d38ab4ca4710b026cabb166ff4`.

| Run | Export inside the existing tool | Export subprocess including Python startup |
| --- | ---: | ---: |
| A | 0.751 s | 2.678 s |
| B | 0.750 s | 2.654 s |

These times exclude environment setup, download, ZIP extraction and wrapper
checksum checks. The experiment measures repeatability on a prepared
checkpoint, so its outcome is scoped to this checkpoint and target.

- [Run A receipt](evidence/run-a.json), [run B receipt](evidence/run-b.json)
- [Actual exporter stdout](evidence/export.stdout.txt)
- [Recorded CPU environment](environment.txt)
- [Validated experiment record](experiment.yaml)

The repo exporter is unchanged from
[`421ddec`](https://github.com/sapankowski/sgd3dgs-research/commit/421ddec6690047f22e6eb7527bfbe39eccfb7cb9).
The receipt hashes the exporter bytes as checked out on Windows. The clean
runs used a new CPython 3.12.16 environment with PyTorch 2.6.0+cpu, NumPy
2.5.5 and plyfile 1.1.5. An invalid archive was rejected before output creation.

## Reproduce from a clean environment

Use Python 3.12 to create a fresh environment outside the tracked repository:

```text
python -m venv ../.venv-gg
```

Activate it with `..\.venv-gg\Scripts\Activate.ps1` in PowerShell or
`source ../.venv-gg/bin/activate` in Bash. Commands below assume it is active.

```text
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install numpy==2.5.5 plyfile==1.1.5
```

Download the [pinned checkpoint ZIP](https://huggingface.co/mqye/Gaussian-Grouping/resolve/34cbf65561144792d7a1861b38274bd7be18c8bc/checkpoint/lerf_mask/ramen.zip)
as `ramen.zip`, then run from the research repository root. The output
directory must be unused.

```text
python experiments/2026/week02-person3-ramen/run_bowl.py --archive path/to/ramen.zip --output artifacts/ramen-week02
```

If you already have the private team's matching `point_cloud.ply` and
`classifier.pth`, pass `--checkpoint path/to/reconstruction` in place of
`--archive`. The inputs are verified against the same SHA-256 values.
The [config](config.json) selects checkpoint-native class **108** with
softmax probability strictly greater than **0.3**, before any convex-hull
expansion. The wrapper validates hashes, invokes the existing
[exporter](../../../scripts/gaussian_grouping/export_labels.py), and writes
`receipt.json` after checking the mask. No CUDA, rendered images or trained
SAGA features are required. The published checkpoint's training commit
is unknown.

## Handoff

- `mask.npy` is a boolean vector in exact source PLY vertex order.
- `native_id.npy` and `confidence.npy` are the original exporter's native
  argmax and maximum softmax arrays.
- `receipt.json` records hashes, dimensions, selected count, configuration and
  timings. `export.stdout.txt` and `export.stderr.txt` retain the
  exporter's output.

Person 4 can use the raw mask and the pinned PLY hash for the separate
canonical label conversion. Large files go through team artifact storage.
