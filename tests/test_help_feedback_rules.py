import unittest

from shared.help_feedback.rules import (
    HelpFeedbackValidationError,
    build_report_payload,
    validate_report_status,
)


class HelpFeedbackRulesTests(unittest.TestCase):
    def test_submission_trims_text_and_keeps_only_supported_values(self):
        payload = build_report_payload(
            category="ui_ux",
            title="  Attendance page  ",
            description="  The calendar is difficult to read.  ",
        )

        self.assertEqual(payload, {
            "category": "ui_ux",
            "title": "Attendance page",
            "description": "The calendar is difficult to read.",
        })

    def test_accepts_each_supported_category(self):
        for category in ("bug", "ui_ux", "feature_request"):
            with self.subTest(category=category):
                self.assertEqual(
                    build_report_payload(
                        category=category,
                        title="A report",
                        description="A description",
                    )["category"],
                    category,
                )

    def test_rejects_unsupported_categories(self):
        for category in ("", "other", "Bug", None, 4):
            with self.subTest(category=category):
                with self.assertRaises(HelpFeedbackValidationError):
                    build_report_payload(
                        category=category,
                        title="A report",
                        description="A description",
                    )

    def test_rejects_blank_non_text_and_overlong_titles(self):
        for title in ("", " \t\n ", None, 10, "t" * 161):
            with self.subTest(title=repr(title)):
                with self.assertRaises(HelpFeedbackValidationError):
                    build_report_payload(
                        category="bug",
                        title=title,
                        description="A description",
                    )

    def test_accepts_title_at_the_character_limit(self):
        payload = build_report_payload(
            category="bug",
            title="t" * 160,
            description="A description",
        )

        self.assertEqual(len(payload["title"]), 160)

    def test_rejects_blank_non_text_and_overlong_descriptions(self):
        for description in ("", " \t\n ", None, 10, "d" * 4001):
            with self.subTest(description=repr(description)):
                with self.assertRaises(HelpFeedbackValidationError):
                    build_report_payload(
                        category="bug",
                        title="A report",
                        description=description,
                    )

    def test_accepts_description_at_the_character_limit(self):
        payload = build_report_payload(
            category="bug",
            title="A report",
            description="d" * 4000,
        )

        self.assertEqual(len(payload["description"]), 4000)

    def test_accepts_only_the_three_report_statuses(self):
        for status in ("new", "in_review", "resolved"):
            with self.subTest(status=status):
                self.assertEqual(validate_report_status(status), status)

    def test_rejects_unsupported_report_statuses(self):
        for status in ("", "closed", "Resolved", None, 4):
            with self.subTest(status=status):
                with self.assertRaises(HelpFeedbackValidationError):
                    validate_report_status(status)


if __name__ == "__main__":
    unittest.main()
