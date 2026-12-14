"""Export and validate the canonical bowl package from the pinned ramen ZIP."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

from sgd3dgs_research import labels

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path: Path, expected: str, *, normalize_text: bool = False) -> None:
    actual = (
        hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if normalize_text
        else digest(path)
    )
    if actual != expected:
        raise ValueError(f"{path.name}: expected SHA-256 {expected}, saw {actual}")


def run_step(command: list[str], env: dict[str, str], log: Path) -> float:
    started = time.perf_counter()
    result = subprocess.run(
        command, env=env, capture_output=True, encoding="utf-8", errors="replace", check=False
    )
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise ValueError(
            f"{log.stem} failed ({result.returncode}):\n{result.stdout}{result.stderr}"
        )
    return time.perf_counter() - started


def pipeline(archive_path: Path, export_python: Path, app_python: Path, output: Path) -> dict:
    started = time.perf_counter()
    config = json.loads((HERE / "ramen_pipeline.json").read_text(encoding="utf-8"))
    exporter = HERE / "export_labels.py"
    manifest = REPO / "experiments/2026/week01-reference-scene-ramen/scene.json"
    if output.exists():
        raise ValueError("Choose a new output directory")
    verify(exporter, config["exporter_text_sha256"], normalize_text=True)
    verify(Path(labels.__file__), config["adapter_text_sha256"], normalize_text=True)
    verify(archive_path, config["checkpoint_archive_sha256"])
    threads = str(config["cpu_threads"])
    env = {**os.environ, "OMP_NUM_THREADS": threads, "MKL_NUM_THREADS": threads}
    object_id = str(config["object_id"])
    class_id, threshold = str(config["native_class"]), str(config["threshold"])
    output.parent.mkdir(parents=True, exist_ok=True)

    # Stage beside the destination; all validation precedes publication.
    with tempfile.TemporaryDirectory(prefix=".ramen-", dir=output.parent) as temp:
        staging = Path(temp)
        checkpoint = staging / "checkpoint"
        checkpoint.mkdir()
        with ZipFile(archive_path) as archive:
            for name, expected in config["checkpoint_members"].items():
                member = f"ramen/point_cloud/iteration_30000/{name}"
                with archive.open(member) as source, (checkpoint / name).open("wb") as target:
                    shutil.copyfileobj(source, target)
                verify(checkpoint / name, expected)

        result = staging / "result"
        result.mkdir()
        raw, package = result / "raw", result / "package"
        ply = checkpoint / "point_cloud.ply"
        durations = {}
        durations["export_process"] = run_step(
            [
                str(export_python),
                "-I",
                "-X",
                "utf8",
                str(exporter),
                "--ply",
                str(ply),
                "--classifier",
                str(checkpoint / "classifier.pth"),
                "--select-id",
                class_id,
                "--threshold",
                threshold,
                "--chunk-size",
                str(config["chunk_size"]),
                "--output",
                str(raw),
            ],
            env,
            result / "export.log",
        )
        report = json.loads((raw / "report.json").read_text(encoding="utf-8"))
        if (
            report["source"]["gaussian_count"] != config["gaussian_count"]
            or report["selection"]["selected_count"] != config["selected_count"]
        ):
            raise ValueError("Raw export disagrees with pinned count")
        durations["conversion"] = run_step(
            [
                sys.executable,
                "-I",
                "-X",
                "utf8",
                "-m",
                "sgd3dgs_research",
                "convert-mask",
                "--mask",
                str(raw / "mask.npy"),
                "--run-report",
                str(raw / "report.json"),
                "--source",
                str(ply),
                "--manifest",
                str(manifest),
                "--output",
                str(package),
                "--object-id",
                object_id,
                "--object-name",
                config["object_name"],
                "--method",
                "gaussian-grouping",
                "--method-version",
                f"class-{class_id}-threshold-{threshold}",
            ],
            env,
            result / "conversion.log",
        )
        durations["app_validation"] = run_step(
            [
                str(app_python),
                "-I",
                "-X",
                "utf8",
                "-m",
                "sgd3dgs_core",
                "validate",
                "--check-files",
                str(package / "scene.json"),
            ],
            env,
            result / "validation.log",
        )
        scene = json.loads((package / "scene.json").read_text(encoding="utf-8"))
        verify(archive_path, config["checkpoint_archive_sha256"])
        receipt = {
            "status": "validated",
            "configuration": config,
            "manifest_template_sha256": digest(manifest),
            "source_ply_sha256": digest(package / scene["source"]["path"]),
            "mask_sha256": digest(raw / "mask.npy"),
            "object_id_sha256": digest(package / "object_id.npy"),
            "selected_count": report["selection"]["selected_count"],
            "export_environment": report["environment"],
            "pipeline_python": platform.python_version(),
            "seconds": {**durations, "end_to_end": time.perf_counter() - started},
        }
        (result / "pipeline.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
        )
        if output.exists():
            raise ValueError("Output directory appeared during the run")
        result.rename(output)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--export-python", required=True, type=Path)
    parser.add_argument("--app-python", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    try:
        result = pipeline(
            options.archive.resolve(),
            options.export_python.absolute(),
            options.app_python.absolute(),
            options.output.resolve(),
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"Pipeline failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
