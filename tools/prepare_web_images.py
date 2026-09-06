"""Create reproducible display images without changing the original exam PNGs.

Run from any directory with ``python tools/prepare_web_images.py``. After adding
CSV rows and their source PNGs, rerun the same command; matching source/output
hashes and encoder settings reuse existing copies. Original PNGs remain the
source for full-resolution viewing.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageOps, __version__ as pillow_version


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def question_ids(csv_path: Path) -> list[str]:
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if "문항 번호" not in (rows.fieldnames or []):
            raise ValueError("CSV must contain a 문항 번호 column")
        ids = [row["문항 번호"].strip() for row in rows]
    if not ids or any(not re.fullmatch(r"\d{8}", item) for item in ids):
        raise ValueError("CSV must contain eight-digit question identifiers")
    if len(set(ids)) != len(ids):
        raise ValueError("CSV contains duplicate question identifiers")
    return sorted(ids)


def prepare_one(
    question_id: str,
    source_dir: Path,
    output_dir: Path,
    settings: dict,
    previous: dict,
) -> tuple[dict, bool]:
    source = source_dir / f"{question_id}.png"
    output = output_dir / f"{question_id}.webp"
    source_hash = sha256(source)
    old = previous.get(question_id, {})
    reused = (
        old.get("source_sha256") == source_hash
        and output.is_file()
        and old.get("output_sha256") == sha256(output)
    )
    with Image.open(source) as original:
        original = ImageOps.exif_transpose(original)
        source_width, source_height = original.size
        width = min(source_width, settings["max_width"])
        height = max(1, round(source_height * width / source_width))
        if not reused:
            if original.mode in ("RGBA", "LA") or "transparency" in original.info:
                rgba = original.convert("RGBA")
                flattened = Image.new("RGB", rgba.size, "white")
                flattened.paste(rgba, mask=rgba.getchannel("A"))
            else:
                flattened = original.convert("RGB")
            if flattened.size != (width, height):
                flattened = flattened.resize((width, height), Image.Resampling.LANCZOS)
            temporary = output.with_suffix(".webp.tmp")
            try:
                flattened.save(
                    temporary,
                    format="WEBP",
                    quality=settings["quality"],
                    method=settings["method"],
                )
                temporary.replace(output)
            finally:
                temporary.unlink(missing_ok=True)

    with Image.open(output) as display:
        display.load()
        if display.format != "WEBP" or display.size != (width, height):
            raise ValueError(f"Invalid display image for {question_id}")
    if output.stat().st_size == 0:
        raise ValueError(f"Empty display image for {question_id}")
    # A maximum half-pixel rounding difference in the resized height is expected.
    if abs(height - source_height * width / source_width) > 0.500001:
        raise ValueError(f"Aspect ratio changed for {question_id}")
    return {
        "id": question_id,
        "source_filename": source.name,
        "source_sha256": source_hash,
        "source_width": source_width,
        "source_height": source_height,
        "source_bytes": source.stat().st_size,
        "filename": output.name,
        "width": width,
        "height": height,
        "bytes": output.stat().st_size,
        "output_sha256": sha256(output),
    }, reused


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=ROOT / "keyword_mapping.csv")
    parser.add_argument("--source", type=Path, default=ROOT / "문제출력결과_300dpi")
    parser.add_argument("--output", type=Path, default=ROOT / "문제출력결과_web")
    parser.add_argument("--width", type=int, default=1200)
    parser.add_argument("--quality", type=int, default=90)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.width < 1 or not 1 <= args.quality <= 100 or args.workers < 1:
        parser.error("width/workers must be positive; quality must be 1–100")
    if args.source.resolve() == args.output.resolve():
        parser.error("source and output directories must differ")
    ids = question_ids(args.csv)
    missing_count = sum(not (args.source / f"{item}.png").is_file() for item in ids)
    if missing_count:
        raise ValueError(f"Missing {missing_count} required original PNG files")
    args.output.mkdir(parents=True, exist_ok=True)
    settings = {
        "max_width": args.width,
        "quality": args.quality,
        "method": 6,
        "resize": "LANCZOS",
        "alpha_background": "white",
        "pillow_version": pillow_version,
    }
    manifest_path = args.output / "manifest.json"
    previous = {}
    if manifest_path.is_file():
        try:
            old_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if old_manifest.get("settings") == settings:
                previous = {item["id"]: item for item in old_manifest["images"]}
        except (ValueError, KeyError, TypeError, AttributeError):
            pass  # A missing or invalid manifest can safely be rebuilt from PNGs.

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        prepared = list(pool.map(
            lambda item: prepare_one(item, args.source, args.output, settings, previous),
            ids,
        ))
    records = [item[0] for item in prepared]
    source_bytes = sum(item["source_bytes"] for item in records)
    display_bytes = sum(item["bytes"] for item in records)
    reused_count = sum(item[1] for item in prepared)
    manifest = {
        "schema_version": 1,
        "settings": settings,
        "count": len(records),
        "source_bytes": source_bytes,
        "display_bytes": display_bytes,
        "images": records,
    }
    temporary_manifest = manifest_path.with_suffix(".json.tmp")
    temporary_manifest.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary_manifest.replace(manifest_path)
    print(json.dumps({
        "images": len(records),
        "generated": len(records) - reused_count,
        "reused": reused_count,
        "source_bytes": source_bytes,
        "display_bytes": display_bytes,
        "reduction_percent": round(100 * (1 - display_bytes / source_bytes), 2),
    }))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"Image preparation failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
