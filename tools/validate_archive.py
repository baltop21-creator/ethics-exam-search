"""Read-only checks for archive CSV rows and their question images.

Run from any directory: python tools/validate_archive.py
Optional empty wrong-answer explanations and extra images are warnings;
the command fails only for invalid or missing required archive data.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, field
from pathlib import Path
import re
import sys


REQUIRED_COLUMNS = ("문항 번호", "정답", "정답 해설", "오답피하기", "키워드 태그")
REQUIRED_VALUES = ("정답", "정답 해설", "키워드 태그")
VALID_ANSWERS = set("①②③④⑤⓵⓶⓷⓸⓹")


@dataclass
class ValidationReport:
    row_count: int = 0
    image_count: int = 0
    years: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_archive(csv_path: Path, image_dir: Path) -> ValidationReport:
    """Inspect local data without modifying files or assuming a last year."""
    report = ValidationReport()
    csv_path, image_dir = Path(csv_path), Path(image_dir)
    if not csv_path.is_file():
        report.errors.append(f"CSV 파일이 없습니다: {csv_path}")
        return report
    try:
        with csv_path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            missing_columns = [name for name in REQUIRED_COLUMNS if name not in (reader.fieldnames or [])]
            if missing_columns:
                report.errors.append("필수 열 누락: " + ", ".join(missing_columns))
                return report
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as error:
        report.errors.append(f"CSV를 읽을 수 없습니다: {error}")
        return report

    report.row_count = len(rows)
    if not rows:
        report.errors.append("CSV에 문항이 없습니다.")
    image_dir_exists = image_dir.is_dir()
    if not image_dir_exists:
        report.errors.append(f"문제 이미지 폴더가 없습니다: {image_dir}")
    actual_images = {path.name for path in image_dir.glob("*.png") if path.is_file()} if image_dir_exists else set()
    report.image_count = len(actual_images)
    identifiers: set[str] = set()
    years: set[str] = set()
    missing_wrong: list[str] = []
    for row_number, row in enumerate(rows, start=2):
        raw_identifier = row.get("문항 번호") or ""
        identifier = raw_identifier.strip()
        location = identifier or f"CSV 행 {row_number}"
        if None in row or any(value is None for key, value in row.items() if key is not None):
            report.errors.append(f"{location}: CSV 열 수가 헤더와 일치하지 않습니다.")
        if not re.fullmatch(r"[0-9]{8}", raw_identifier):
            report.errors.append(f"{location}: 문항 번호는 공백 없는 숫자 8자리여야 합니다.")
        else:
            if identifier in identifiers:
                report.errors.append(f"{identifier}: 중복 문항 번호입니다.")
            identifiers.add(identifier)
            years.add(identifier[:4])
            if image_dir_exists and f"{identifier}.png" not in actual_images:
                report.errors.append(f"{identifier}: 연결된 문제 이미지가 없습니다.")
        for column in REQUIRED_VALUES:
            if not (row.get(column) or "").strip():
                report.errors.append(f"{location}: '{column}' 값이 비어 있습니다.")
        answer = (row.get("정답") or "").strip()
        if answer and answer not in VALID_ANSWERS:
            report.errors.append(f"{location}: 정답이 허용된 원문자 ①~⑤ 형식이 아닙니다.")
        if not (row.get("오답피하기") or "").strip():
            missing_wrong.append(location)

    report.years = sorted(years)
    if missing_wrong:
        report.warnings.append(f"선택 항목 '오답피하기'가 비어 있는 문항 {len(missing_wrong)}개: " + ", ".join(missing_wrong))
    extras = sorted(actual_images - {f"{identifier}.png" for identifier in identifiers})
    if extras:
        preview = ", ".join(extras[:10])
        suffix = f" 외 {len(extras) - 10}개" if len(extras) > 10 else ""
        report.warnings.append(f"CSV에 연결되지 않은 추가 이미지 {len(extras)}개: {preview}{suffix}")
    return report


def main(argv: list[str] | None = None) -> int:
    archive_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=archive_root / "keyword_mapping.csv")
    parser.add_argument("--image-dir", type=Path, default=archive_root / "문제출력결과_300dpi")
    args = parser.parse_args(argv)
    report = validate_archive(args.csv, args.image_dir)
    print(f"문항 {report.row_count}개 / 이미지 {report.image_count}개")
    if report.years:
        print(f"학년도: {report.years[0]}~{report.years[-1]}")
    for warning in report.warnings:
        print(f"참고: {warning}")
    for error in report.errors:
        print(f"오류: {error}")
    print("검증 통과" if report.ok else "검증 실패")
    return 0 if report.ok else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
