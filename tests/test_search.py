"""Regression tests for student-facing search behavior and the deployed corpus."""

import unittest
import unicodedata
from pathlib import Path

import pandas as pd

from archive_search import filter_questions, prepare_search_data


class SearchBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.raw = pd.DataFrame([
            {"문항 번호": 20261101, "키워드 태그": "#칸트 #영구평화론 #ABC",
             "정답 해설": "보편적 법칙을 따른다.", "오답피하기": "의무를 지킨다."},
            {"문항 번호": 20260902, "키워드 태그": "#롤스 #분배적 정의 #해외 원조",
             "정답 해설": "국제 정의", "오답피하기": None},
            {"문항 번호": 20260603, "키워드 태그": "#싱어 #해외원조",
             "정답 해설": None, "오답피하기": "칸트의 영구 평화와 다르다."},
            {"문항 번호": 20251104, "키워드 태그": "#칸트 #분배정의 #영구평화",
             "정답 해설": "가", "오답피하기": "나"},
            {"문항 번호": 20250905, "키워드 태그": "#도가 #노자",
             "정답 해설": "", "오답피하기": ""},
            {"문항 번호": 20250606, "키워드 태그": "#도교 #장자 #표기(예) #문자[예] #.*",
             "정답 해설": "", "오답피하기": ""},
        ])
        self.data = prepare_search_data(self.raw)

    def ids(self, query="", **kwargs):
        return filter_questions(self.data, query, **kwargs)["id"].tolist()

    def test_whitespace_inside_phrase_is_ignored(self):
        expected = ["20260902", "20260603"]
        for query in ["해외원조", "해외 원조", " 해외\t원조\n "]:
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), expected)
        self.assertEqual(self.ids("칸트 해외원조"), [])

    def test_commas_mean_and_including_fullwidth_comma(self):
        self.assertEqual(self.ids("롤스, 해외 원조"), ["20260902"])
        self.assertEqual(self.ids("칸트，영구 평화"), ["20261101", "20251104"])
        self.assertEqual(self.ids("칸트, 싱어"), [])
        self.assertEqual(self.ids(", 칸트, 칸트,,"), ["20261101", "20251104"])

    def test_literal_special_characters_do_not_crash_or_act_as_regex(self):
        for query in ["(", "[", ".*"]:
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), ["20250606"])
        for query in ["^", "$", "\\", "(a+)+$"]:
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), [])

    def test_unicode_and_case_are_normalized(self):
        self.assertEqual(self.ids("ａｂｃ"), ["20261101"])
        self.assertEqual(self.ids(unicodedata.normalize("NFD", "칸트")),
                         ["20261101", "20251104"])

    def test_synonyms_are_symmetric_and_conservative(self):
        for query in ["분배정의", "분배적 정의"]:
            self.assertEqual(self.ids(query), ["20260902", "20251104"])
        for query in ["영구평화", "영구 평화론"]:
            self.assertEqual(self.ids(query), ["20261101", "20251104"])
        self.assertEqual(self.ids("도가"), ["20250905"])
        self.assertEqual(self.ids("도교"), ["20250606"])
        self.assertEqual(self.ids("노자"), ["20250905"])
        self.assertEqual(self.ids("장자"), ["20250606"])

    def test_explanations_are_opt_in_and_both_fields_are_searched(self):
        self.assertEqual(self.ids("보편적 법칙"), [])
        self.assertEqual(self.ids("보편적 법칙", include_explanations=True), ["20261101"])
        self.assertEqual(self.ids("의무", include_explanations=True), ["20261101"])
        self.assertEqual(self.ids("싱어,칸트", include_explanations=True), ["20260603"])
        self.assertEqual(self.ids("가나", include_explanations=True), [])

    def test_exact_and_partial_question_identifiers(self):
        self.assertEqual(self.ids("20261101"), ["20261101"])
        self.assertEqual(self.ids("２０２６１１０１"), ["20261101"])
        self.assertEqual(self.ids("2026"), ["20261101", "20260902", "20260603"])
        self.assertEqual(self.ids("2026,해외 원조"), ["20260902", "20260603"])

    def test_filters_combine_with_search_and_empty_filters_mean_all(self):
        self.assertEqual(self.ids(years=[2026], months=[6, 9]), ["20260902", "20260603"])
        self.assertEqual(self.ids("칸트", years=["2025"], months=["11"]), ["20251104"])
        self.assertEqual(self.ids(years=["1900"]), [])
        self.assertEqual(len(self.ids(years=[], months=[])), len(self.raw))

    def test_empty_query_returns_latest_first_and_does_not_mutate(self):
        before = self.raw.copy(deep=True)
        for query in ["", "  ", ",,", None]:
            actual = filter_questions(self.raw, query)
            self.assertEqual(actual["id"].tolist(), sorted(self.data["id"], reverse=True))
        pd.testing.assert_frame_equal(self.raw, before)
        self.assertNotIn("id", self.raw)

    def test_missing_optional_text_and_float_identifiers(self):
        data = prepare_search_data(pd.DataFrame({"문항 번호": [20261101.0]}))
        self.assertEqual(data.loc[0, "id"], "20261101")
        self.assertEqual(data.loc[0, "year"], "2026")
        self.assertEqual(data.loc[0, "month"], "11")
        self.assertEqual(data.loc[0, "qnum"], 1)
        self.assertTrue(filter_questions(data, "nan", include_explanations=True).empty)

    def test_invalid_identifiers_fail_explicitly(self):
        for value in [None, "20261301", "20261100", "2026111", "bad"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                prepare_search_data(pd.DataFrame({"문항 번호": [value]}))
        with self.assertRaises(ValueError):
            prepare_search_data(pd.DataFrame({"other": []}))

    def test_empty_corpus_is_supported(self):
        result = filter_questions(pd.DataFrame({"문항 번호": pd.Series(dtype=str)}))
        self.assertTrue(result.empty)
        self.assertTrue({"id", "year", "month", "qnum"}.issubset(result.columns))


class ArchiveCorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "keyword_mapping.csv"
        cls.raw = pd.read_csv(path, encoding="utf-8-sig")
        cls.data = prepare_search_data(cls.raw)

    def test_corpus_integrity_and_exam_coverage(self):
        self.assertEqual(len(self.data), 780)
        self.assertEqual(self.data["id"].nunique(), 780)
        self.assertEqual(set(self.data["year"]), {str(year) for year in range(2014, 2027)})
        counts = self.data.groupby(["year", "month"]).size()
        self.assertEqual(len(counts), 39)
        self.assertTrue(counts.eq(20).all())
        self.assertEqual(set(self.data["qnum"]), set(range(1, 21)))
        self.assertTrue(set(self.raw.columns).issubset(self.data.columns))

    def test_regression_overseas_aid_2026_suneung(self):
        for query in ["해외원조", "해외 원조"]:
            result = filter_questions(self.data, query, years=["2026"], months=["11"])
            self.assertEqual(result["id"].tolist(), ["20261119"])

    def test_real_filters_and_latest_first_order(self):
        result = filter_questions(self.data, years=["2026"], months=["11"])
        self.assertEqual(len(result), 20)
        self.assertEqual(result["id"].iloc[0], "20261120")
        self.assertEqual(result["id"].iloc[-1], "20261101")
        self.assertEqual(filter_questions(self.data, "20261119")["id"].tolist(), ["20261119"])
        self.assertEqual(len(filter_questions(self.data, "202611")), 20)


if __name__ == "__main__":
    unittest.main()
