"""Verify the ramen checkpoint and run Person 5's unchanged CPU exporter."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np

EXPERIMENT = Path(__file__).resolve().parent
EXPORTER = EXPERIMENT.parents[2] / "scripts" / "gaussian_grouping" / "export_labels.py"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path: Path, expected: str) -> str:
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"{path.name} SHA-256 mismatch: expected {expected}, got {actual}")
    return actual


def run(checkpoint: Path, output: Path, config: dict, archive_sha256: str | None) -> dict:
    inputs = {
        name: verify(checkpoint / name, item["sha256"]) for name, item in config["files"].items()
    }
    if output.is_relative_to(checkpoint):
        raise ValueError("Choose an output directory outside the checkpoint directory")
    args = [
        "--ply",
        str(checkpoint / "point_cloud.ply"),
        "--classifier",
        str(checkpoint / "classifier.pth"),
        "--select-id",
        str(config["selected_class"]),
        "--threshold",
        str(config["probability_threshold"]),
        "--chunk-size",
        str(config["chunk_size"]),
        "--output",
        str(output),
    ]
    threads = str(config["cpu_threads"])
    env = {**os.environ, "OMP_NUM_THREADS": threads, "MKL_NUM_THREADS": threads}
    started = time.perf_counter()
    process = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", str(EXPORTER), *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    elapsed = time.perf_counter() - started
    print(process.stdout, end="")
    print(process.stderr, end="", file=sys.stderr)
    process.check_returncode()
    (output / "export.stdout.txt").write_text(process.stdout, encoding="utf-8")
    (output / "export.stderr.txt").write_text(process.stderr, encoding="utf-8")
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    mask = np.load(output / "mask.npy", allow_pickle=False, mmap_mode="r")
    count = int(mask.sum())
    if mask.dtype != np.bool_ or mask.shape != (config["gaussian_count"],):
        raise ValueError("Raw mask must contain one bool per pinned PLY vertex")
    if (
        report["source"]["gaussian_count"] != len(mask)
        or report["selection"]["selected_count"] != count
        or report["selection"]["ids"] != [config["selected_class"]]
        or report["selection"]["threshold"] != config["probability_threshold"]
    ):
        raise ValueError("Exporter report does not match the pinned configuration or raw mask")
    if count != config["week01_selected_count"]:
        raise ValueError(f"Expected {config['week01_selected_count']} selected points, got {count}")
    receipt = {
        "scene": config["scene"],
        "target": config["target"],
        "archive_sha256": archive_sha256,
        "input_sha256": inputs,
        "exporter_sha256": sha256(EXPORTER),
        "gaussian_count": len(mask),
        "selected_count": count,
        "selected_fraction": count / len(mask),
        "mask_dtype": str(mask.dtype),
        "native_class": config["selected_class"],
        "probability_threshold": config["probability_threshold"],
        "chunk_size": config["chunk_size"],
        "cpu_threads": config["cpu_threads"],
        "export_seconds": report["runtime_seconds"],
        "process_seconds": elapsed,
        "environment": report["environment"],
        "outputs": {
            name: {"bytes": (output / name).stat().st_size, "sha256": sha256(output / name)}
            for name in ("mask.npy", "native_id.npy", "confidence.npy", "report.json")
        },
    }
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path, help="Pinned upstream checkpoint ZIP")
    source.add_argument(
        "--checkpoint", type=Path, help="Folder containing the matching PLY and classifier"
    )
    parser.add_argument("--output", type=Path, required=True, help="New run directory")
    options = parser.parse_args()
    config = json.loads((EXPERIMENT / "config.json").read_text(encoding="utf-8"))
    output = options.output.resolve()
    if output.exists():
        parser.error("--output must be a new directory")
    if options.checkpoint:
        receipt = run(options.checkpoint.resolve(), output, config, None)
    else:
        if options.archive.stat().st_size != config["archive"]["bytes"]:
            raise ValueError("Checkpoint ZIP size does not match the pinned archive")
        digest = verify(options.archive, config["archive"]["sha256"])
        with tempfile.TemporaryDirectory(prefix="week02-ramen-") as directory:
            checkpoint = Path(directory).resolve()
            with zipfile.ZipFile(options.archive) as archive:
                for name, item in config["files"].items():
                    # Extract the two allowlisted members to fixed basenames.
                    with archive.open(item["member"]) as src, (checkpoint / name).open("wb") as dst:
                        shutil.copyfileobj(src, dst)
            receipt = run(checkpoint, output, config, digest)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
