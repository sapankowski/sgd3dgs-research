"""Verify reference coordinates and label expectations from the pinned LERF archive."""

import argparse
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Pinned LERF-Mask ramen data ZIP")
    args = parser.parse_args()
    spec = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    with args.archive.open("rb") as stream:
        archive_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if archive_hash != spec["reference_archive_sha256"]:
        raise ValueError("Reference archive SHA-256 mismatch")
    cases = spec["cases"]
    if len(cases) != 10 or len({case["id"] for case in cases}) != 10:
        raise ValueError("Expected ten unique cases")

    width, height = spec["image_size"]
    target_id = spec["target_object_id"]
    by_pair = Counter()
    views = {}
    observations = []
    with ZipFile(args.archive) as archive:
        for case in cases:
            view = case["view"]
            if view not in views:
                frame = archive.read(f"ramen/images/{view}.jpg")
                index = view.removeprefix("test_")
                annotation = archive.read(f"ramen/test_mask/{index}/yellow bowl.png")
                with Image.open(io.BytesIO(frame)) as image:
                    if image.size != (width, height):
                        raise ValueError(f"{view}: unexpected RGB dimensions")
                with Image.open(io.BytesIO(annotation)) as image:
                    if image.size != (width, height):
                        raise ValueError(f"{view}: unexpected annotation dimensions")
                    views[view] = image.convert("L")
            x, y = case["pixel"]
            if not (8 <= x < width - 8 and 8 <= y < height - 8):
                raise ValueError(f"{case['id']}: reference windows fall outside the view")
            mask = views[view]
            expected = case["expected_object_id"]
            polarity = {target_id: "positive", 0: "negative"}
            center = target_id if mask.getpixel((x, y)) >= 128 else 0
            small = mask.crop((x - 2, y - 2, x + 3, y + 3))
            wide = mask.crop((x - 8, y - 8, x + 9, y + 9))
            n5 = sum(small.histogram()[128:])
            n17 = sum(wide.histogram()[128:])
            if (
                center != expected
                or case["polarity"] != polarity[expected]
                or n5 != (25 if center == target_id else 0)
                or not 0 < n17 < 289
            ):
                raise ValueError(f"{case['id']}: annotation agreement or boundary check failed")
            by_pair[case["pair"], view, center] += 1
            observations.append(
                {
                    "id": case["id"],
                    "center_object_id": center,
                    "bowl_pixels_5x5": n5,
                    "bowl_pixels_17x17": n17,
                }
            )
    pairs = {(case["pair"], case["view"]) for case in cases}
    if (
        len(pairs) != 5
        or len(views) != 3
        or any(by_pair[pair, view, label] != 1 for pair, view in pairs for label in (0, target_id))
    ):
        raise ValueError("Expected five opposite-label pairs across three views")
    print(
        json.dumps(
            {
                "reference_archive_sha256": archive_hash,
                "verified_cases": len(cases),
                "observations": observations,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
