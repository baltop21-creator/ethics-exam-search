import csv
from pathlib import Path
import re
import shutil
import unittest
import uuid

from archive_content import format_answer, format_explanation, split_explanation, split_tags
from tools.validate_archive import REQUIRED_COLUMNS, validate_archive


ARCHIVE_ROOT = Path(__file__).resolve().parent.parent


class ContentFormattingTests(unittest.TestCase):
    def test_multiword_hashtag_remains_one_label(self):
        self.assertEqual(split_tags("#유가 #불교 #도가 #이상적 인간상"), ["#유가", "#불교", "#도가", "#이상적 인간상"])

    def test_legacy_tags_and_missing_values(self):
        self.assertEqual(split_tags("칸트 롤스, 해외원조"), ["#칸트", "#롤스", "#해외원조"])
        self.assertEqual(split_tags(None), [])
        self.assertEqual(split_tags(float("nan")), [])

    def test_answer_glyphs_are_equivalent_but_unknown_text_is_retained(self):
        for original, expected in zip("⓵⓶⓷⓸⓹", "①②③④⑤"):
            self.assertEqual(format_answer(original), expected)
        self.assertEqual(format_answer("확인 필요"), "확인 필요")
        self.assertEqual(format_answer(None), "")

    def test_split_only_when_wrong_answer_field_is_empty(self):
        row = {"정답": "④", "정답 해설": "원문 해설. 정답 ④\n오답피하기\n① 다른 선택지.", "오답피하기": ""}
        self.assertEqual(split_explanation(row), ("원문 해설.", "① 다른 선택지."))
        row["오답피하기"] = "기존 오답 해설."
        self.assertEqual(split_explanation(row), (row["정답 해설"], "기존 오답 해설."))

    def test_preserve_conflicting_answer_and_ordinary_heading_mention(self):
        self.assertEqual(split_explanation({"정답": "④", "정답 해설": "원문. 정답 ③"})[0], "원문. 정답 ③")
        self.assertEqual(split_explanation({"정답": "④", "정답 해설": "오답피하기 방법을 설명한다."}), ("오답피하기 방법을 설명한다.", ""))

    def test_matching_trailing_answer_removed_without_changing_source(self):
        row = {"정답": "④", "정답 해설": "인간 존엄성을 존중한다. 정답 ⓸", "오답피하기": ""}
        self.assertEqual(split_explanation(row)[0], "인간 존엄성을 존중한다.")
        self.assertTrue(row["정답 해설"].endswith("정답 ⓸"))

    def test_choice_paragraphs_keep_grouped_choices_and_inline_references(self):
        source = "①, ③, ④ 함께 설명한다.\r\n② 선택지 ①을 언급한다. ⑤ 마지막 설명이다."
        self.assertEqual(format_explanation(source), "①, ③, ④ 함께 설명한다.\n\n② 선택지 ①을 언급한다.\n\n⑤ 마지막 설명이다.")

    def test_joins_pdf_line_wraps_without_guessing_korean_spacing(self):
        source = "이상적  인간상을\n설명한다.\nㄱ. 수양 방법이다.\nㄴ. 다른 설명이다."
        self.assertEqual(format_explanation(source), "이상적  인간상을 설명한다.\n\nㄱ. 수양 방법이다.\n\nㄴ. 다른 설명이다.")

    def test_existing_blank_line_paragraphs_are_preserved(self):
        source = "첫 번째\n문단이다.\n\n두 번째\n문단이다.\n \t\n세 번째 문단이다."
        self.assertEqual(format_explanation(source), "첫 번째 문단이다.\n\n두 번째 문단이다.\n\n세 번째 문단이다.")

    def test_actual_20140612_extraction_is_split_without_paraphrasing(self):
        with (ARCHIVE_ROOT / "keyword_mapping.csv").open(encoding="utf-8-sig", newline="") as handle:
            row = next(row for row in csv.DictReader(handle) if row["문항 번호"] == "20140612")
        original = row["정답 해설"]
        answer, wrong = split_explanation(row)
        self.assertEqual(wrong, "ㄱ. 수양 방법으로서 심재를 강조하는 사상은 도가이다.")
        self.assertEqual(answer, original.split("오답피하기", 1)[0].rstrip())
        self.assertEqual(row["정답 해설"], original)
        self.assertEqual(split_tags(row["키워드 태그"])[-1], "#이상적 인간상")
        for explanation in (answer, wrong):
            displayed = format_explanation(explanation)
            self.assertEqual(re.sub(r"\s+", " ", displayed), re.sub(r"\s+", " ", explanation))
            self.assertIsNone(re.search(r"(?<!\n)\n(?!\n)", displayed))


class ArchiveValidationTests(unittest.TestCase):
    def setUp(self):
        # A normal workspace directory also works under Windows sandbox
        # accounts that cannot reopen TemporaryDirectory's private ACL.
        self.root = ARCHIVE_ROOT / f".test-content-{uuid.uuid4().hex}"
        self.root.mkdir()
        self.addCleanup(self.cleanup_workspace_fixture)
        self.csv = self.root / "data.csv"
        self.images = self.root / "images"
        self.images.mkdir()

    def cleanup_workspace_fixture(self):
        target = self.root.resolve()
        if target.parent != ARCHIVE_ROOT.resolve() or not target.name.startswith(".test-content-"):
            raise RuntimeError("Refusing to remove a path outside the test workspace.")
        shutil.rmtree(target)

    def write_rows(self, rows):
        with self.csv.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=REQUIRED_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

    def valid_row(self, identifier="20300601"):
        return {"문항 번호": identifier, "정답": "⓸", "정답 해설": "원문 해설.", "오답피하기": "", "키워드 태그": "#이상적 인간상"}

    def test_future_year_optional_wrong_and_extra_image_are_not_errors(self):
        self.write_rows([self.valid_row()])
        (self.images / "20300601.png").touch()
        (self.images / "preview.png").touch()
        report = validate_archive(self.csv, self.images)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.years, ["2030"])
        self.assertEqual(len(report.warnings), 2)

    def test_duplicates_missing_images_and_required_values_fail(self):
        broken = self.valid_row()
        broken["정답 해설"] = ""
        self.write_rows([self.valid_row(), broken])
        report = validate_archive(self.csv, self.images)
        self.assertFalse(report.ok)
        for expected in ["중복 문항", "문제 이미지", "정답 해설"]:
            self.assertTrue(any(expected in error for error in report.errors), report.errors)

    def test_invalid_id_is_rejected_without_image_path_traversal(self):
        self.write_rows([self.valid_row("../secret")])
        report = validate_archive(self.csv, self.images)
        self.assertFalse(report.ok)
        self.assertTrue(any("숫자 8자리" in error for error in report.errors))

    def test_missing_columns_fail(self):
        self.csv.write_text("문항 번호,정답\n20300601,④\n", encoding="utf-8")
        report = validate_archive(self.csv, self.images)
        self.assertFalse(report.ok)
        self.assertTrue(any("필수 열 누락" in error for error in report.errors))

    def test_actual_archive_has_no_blocking_data_errors(self):
        report = validate_archive(ARCHIVE_ROOT / "keyword_mapping.csv", ARCHIVE_ROOT / "문제출력결과_300dpi")
        self.assertTrue(report.ok, report.errors)
        self.assertGreaterEqual(report.row_count, 780)


if __name__ == "__main__":
    unittest.main()
