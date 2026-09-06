"""Exercise the student archive UI with a test-only access secret."""

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "app.py"
TEST_ACCESS = "unit-test-access-only"


class ArchiveAppTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=30)
        self.app.secrets["my_password"] = TEST_ACCESS
        self.app.run()
        self.assert_app_ok()

    def assert_app_ok(self):
        self.assertEqual(len(self.app.exception), 0, "The app raised an exception.")

    def login(self):
        self.app.text_input[0].set_value(TEST_ACCESS)
        self.app.button(key="FormSubmitter:access_form-아카이브 들어가기").click().run()
        self.assert_app_ok()
        self.assertTrue(self.app.session_state["logged_in"])

    def displayed_ids(self):
        return [button.key.removeprefix("open_") for button in self.app.button
                if button.key and button.key.startswith("open_")]

    def search(self, query, years=None, months=None):
        self.app.text_input(key="query").set_value(query)
        if years is not None:
            self.app.multiselect(key="years").set_value(years)
        if months is not None:
            self.app.multiselect(key="months").set_value(months)
        self.app.button(key="FormSubmitter:search_form-기출 검색").click().run()
        self.assert_app_ok()

    def test_access_gate_hides_questions_and_search(self):
        self.assertEqual(self.displayed_ids(), [])
        self.assertEqual(len(self.app.expander), 0)
        self.assertEqual(len(self.app.multiselect), 0)
        self.assertEqual([field.label for field in self.app.text_input], ["접속번호"])
        # Question images and answers are emitted as HTML; verify the gate
        # prevents those elements from being produced at all.
        html_bodies = [element.proto.body for element in self.app.get("html")]
        self.assertFalse(any('class="question-image"' in body for body in html_bodies))
        self.assertFalse(any('class="answer"' in body for body in html_bodies))

    def test_wrong_access_stays_locked_and_correct_access_enters(self):
        self.app.text_input[0].set_value("incorrect-test-access")
        self.app.button(key="FormSubmitter:access_form-아카이브 들어가기").click().run()
        self.assert_app_ok()
        self.assertEqual(len(self.app.error), 1)
        self.assertEqual(self.app.error[0].value, "접속번호를 다시 확인해 주세요.")
        self.assertEqual(self.displayed_ids(), [])
        self.assertEqual(len(self.app.expander), 0)
        self.login()
        self.assertEqual(len(self.displayed_ids()), 10)

    def test_default_page_and_next_page_show_distinct_ten_questions(self):
        self.login()
        first_page = [f"202611{number:02d}" for number in range(1, 11)]
        self.assertEqual(self.displayed_ids(), first_page)
        self.assertEqual(len(self.app.expander), 10)
        self.assertEqual(self.app.session_state["page"], 1)
        self.assertTrue(self.app.button(key="prev_top").disabled)
        self.assertFalse(self.app.button(key="next_top").disabled)

        self.app.button(key="next_top").click().run()
        self.assert_app_ok()
        self.assertEqual(self.app.session_state["page"], 2)
        self.assertEqual(self.displayed_ids(), [f"202611{number:02d}" for number in range(11, 21)])
        self.assertEqual(len(self.app.expander), 10)
        self.assertFalse(set(first_page).intersection(self.displayed_ids()))
        self.assertFalse(self.app.button(key="prev_top").disabled)

    def test_whitespace_comma_search_and_changed_search_reset_page(self):
        self.login()
        self.app.button(key="next_bottom").click().run()
        self.assertEqual(self.app.session_state["page"], 2)

        self.search("해외 원조", years=["2026"], months=["11"])
        self.assertEqual(self.displayed_ids(), ["20261119"])
        self.assertEqual(self.app.session_state["page"], 1)
        self.assertTrue(self.app.button(key="next_top").disabled)
        self.search("해외원조")
        self.assertEqual(self.displayed_ids(), ["20261119"])
        self.search("싱어, 해외 원조")
        self.assertEqual(self.displayed_ids(), ["20261119"])
        self.search("칸트, 해외 원조")
        self.assertEqual(self.displayed_ids(), [])
        self.assertTrue(any("조건에 맞는 문항이 없습니다" in item.value for item in self.app.info))

    def test_reset_restores_filters_sort_page_size_and_first_page(self):
        self.login()
        self.app.selectbox(key="sort").set_value("오래된순").run()
        self.app.selectbox(key="page_size").set_value(20).run()
        self.app.checkbox(key="include_explanations").check()
        self.search("해외 원조", years=["2026"], months=["11"])
        self.app.button(key="FormSubmitter:search_form-초기화").click().run()
        self.assert_app_ok()

        expected = {"query": "", "years": [], "months": [], "include_explanations": False,
                    "page": 1, "sort": "최신순", "page_size": 10}
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertEqual(self.app.session_state[key], value)
        self.assertEqual(self.displayed_ids(), [f"202611{number:02d}" for number in range(1, 11)])
        self.assertTrue(self.app.session_state["logged_in"])

    def test_literal_search_does_not_crash_and_empty_result_can_reset(self):
        self.login()
        self.search("[.*")
        self.assertEqual(self.displayed_ids(), [])
        reset = next(button for button in self.app.button if button.label == "검색 조건 초기화")
        reset.click().run()
        self.assert_app_ok()
        self.assertEqual(self.app.text_input(key="query").value, "")
        self.assertEqual(len(self.displayed_ids()), 10)

    def test_search_after_empty_results_returns_to_first_page(self):
        self.login()
        self.app.button(key="next_top").click().run()
        self.assertEqual(self.app.session_state["page"], 2)
        self.search("never-match-archive-xyz")
        self.assertEqual(self.displayed_ids(), [])
        self.search("")
        self.assertEqual(self.app.session_state["page"], 1)
        self.assertEqual(self.displayed_ids(), [f"202611{number:02d}" for number in range(1, 11)])

    def test_logout_removes_questions_and_requires_access_again(self):
        self.login()
        self.search("칸트")
        next(button for button in self.app.button if button.label == "나가기").click().run()
        self.assert_app_ok()
        self.assertEqual(self.displayed_ids(), [])
        self.assertEqual(len(self.app.expander), 0)
        self.assertEqual(len(self.app.multiselect), 0)
        self.assertEqual([field.label for field in self.app.text_input], ["접속번호"])
        self.assertNotIn("logged_in", self.app.session_state)
        self.login()
        self.assertEqual(self.app.text_input(key="query").value, "")
        self.assertEqual(len(self.displayed_ids()), 10)


if __name__ == "__main__":
    unittest.main()
