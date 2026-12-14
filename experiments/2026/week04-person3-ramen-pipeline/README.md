# Week 4, Person 3 — Offline ramen segmentation pipeline

The [Week 4 plan](https://github.com/sapankowski/sgd3dgs-app/blob/782c4e7de5dfe590e875c4976bd6fbd3ad85b964/docs/WORK_PLAN.md#week-4--wednesday-to-tuesday)
asks for one documented command for the chosen baseline. For the team's
prepared LERF-Mask ramen scene, this command chains the existing Gaussian
Grouping CPU exporter, the merged label converter and the app validator.
The [pinned configuration](../../../scripts/gaussian_grouping/ramen_pipeline.json)
records the checkpoint revision, input hashes, exporter and adapter commits,
and class 108 with probability strictly above 0.3. Upstream's training commit
for the supplied checkpoint is unknown.

## Set up the isolated environments

Use Python 3.12 and uv, the research checkout containing this recipe, and
the application checkout at
[`782c4e7`](https://github.com/sapankowski/sgd3dgs-app/commit/782c4e7de5dfe590e875c4976bd6fbd3ad85b964).
From the research root, with the app repository checked out beside it:

```text
uv sync --frozen --python 3.12
uv sync --frozen --python 3.12 --project ../sgd3dgs-app
uv venv --python 3.12 .venv-gg
uv pip sync --python .venv-gg/Scripts/python.exe --find-links https://download.pytorch.org/whl/cpu/torch/ environments/gaussian-grouping-cpu/requirements.txt
```

On Linux, use `bin/python` in place of `Scripts/python.exe`. The app and
research CLIs stay under their repository locks. The exporter uses its own
CPU PyTorch environment. To install offline, replace the `--find-links` URL
with a local wheel directory and use a populated uv cache. The verified
Windows CPython 3.12 Torch wheel SHA-256 was
`4027d982eb2781c93825ab9527f17fbbb12dbabf422298e4b954be60016f87d8`.

Download the authors' [pinned checkpoint ZIP](https://huggingface.co/mqye/Gaussian-Grouping/resolve/34cbf65561144792d7a1861b38274bd7be18c8bc/checkpoint/lerf_mask/ramen.zip)
as `ramen.zip` outside Git. The command checks its SHA-256 and extracts only
the PLY and identity classifier. Weights remain external. See the [data card](../week01-reference-scene-ramen/data-card.md)
for checkpoint and dataset terms. The exporter implementation is project code
and does not call either of the legacy CUDA extensions.

## Run and inspect

```text
.venv/Scripts/python.exe scripts/gaussian_grouping/run_ramen_pipeline.py --archive path/to/ramen.zip --export-python .venv-gg/Scripts/python.exe --app-python ../sgd3dgs-app/.venv/Scripts/python.exe --output artifacts/ramen-week04
```

Use a new output directory. The command stages all work beside it and
publishes the directory after app validation passes. The archive and reference
manifest are read-only inputs. Use `package/scene.json` as the app manifest.
`package/object_id.npy` maps each original PLY row to ID 0 (background) or
ID 1 (yellow bowl). The output also includes the matching PLY, raw mask,
native IDs, confidence, provenance, SHA-256 checksums, and stage logs.

## Clean-run evidence

The checked-in [receipt](evidence/pipeline.json) is from a new Windows 11 CPU
export environment on 2026-12-14. The app validator at `782c4e7` reported
`Valid scene=lerf-mask-ramen gaussians=1,266,122 objects=1`.
The run selected **63,202 / 1,266,122** Gaussians and took **11.65 s**
end to end, excluding dependency setup and download. The mask and canonical
label hashes match the earlier raw export and standalone conversion. An
incorrect archive was rejected before the output directory was created.

The prepared checkpoint export is CPU-only, including on a GPU-equipped host.
This run establishes a local Windows recipe. Shared-worker reproduction and
formal environment promotion remain pending.
