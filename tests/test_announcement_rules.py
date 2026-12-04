import unittest
from datetime import datetime, timezone

from shared.announcements.rules import (
    AnnouncementValidationError,
    build_announcement_payload,
    parse_manila_datetime,
    validate_attachments,
)


class AnnouncementTimeTests(unittest.TestCase):
    def test_manila_local_time_is_converted_to_utc(self):
        parsed = parse_manila_datetime("2026-12-01T09:30")

        self.assertEqual(
            parsed,
            datetime(2026, 12, 1, 1, 30, tzinfo=timezone.utc),
        )

    def test_manila_time_requires_the_exact_local_datetime_format(self):
        for value in (
            "2026-12-01",
            "2026-12-01T09:30:00",
            "2026-1-1T9:30",
            "not-a-date",
        ):
            with self.subTest(value=value):
                with self.assertRaises(AnnouncementValidationError):
                    parse_manila_datetime(value)

    def test_draft_does_not_publish_or_schedule(self):
        payload = build_announcement_payload(
            title="Holiday notice",
            body="The daycare will be closed.",
            publish_option="draft",
            scheduled_at="",
            expires_at="",
            expiration_enabled="false",
            now=datetime(2026, 11, 30, 4, tzinfo=timezone.utc),
        )

        self.assertEqual(payload["status"], "draft")
        self.assertIsNone(payload["scheduled_at"])
        self.assertIsNone(payload["published_at"])

    def test_scheduled_announcement_requires_a_future_time(self):
        with self.assertRaises(AnnouncementValidationError):
            build_announcement_payload(
                title="Holiday notice",
                body="The daycare will be closed.",
                publish_option="scheduled",
                scheduled_at="2026-11-30T12:00",
                expires_at="",
                expiration_enabled="false",
                now=datetime(2026, 11, 30, 4, tzinfo=timezone.utc),
            )

    def test_expiration_must_follow_scheduled_publication(self):
        with self.assertRaises(AnnouncementValidationError):
            build_announcement_payload(
                title="Holiday notice",
                body="The daycare will be closed.",
                publish_option="scheduled",
                scheduled_at="2026-12-02T09:00",
                expires_at="2026-12-02T08:00",
                expiration_enabled="true",
                now=datetime(2026, 11, 30, 4, tzinfo=timezone.utc),
            )

    def test_publish_now_records_a_utc_publication_time(self):
        payload = build_announcement_payload(
            title="Holiday notice",
            body="The daycare will be closed.",
            publish_option="publish_now",
            scheduled_at="",
            expires_at="",
            expiration_enabled="false",
            now=datetime(2026, 11, 30, 4, tzinfo=timezone.utc),
        )

        self.assertEqual(payload["status"], "published")
        self.assertEqual(payload["published_at"], "2026-11-30T04:00:00+00:00")
        self.assertIsNone(payload["scheduled_at"])

    def test_title_and_body_are_required_and_bounded(self):
        base = {
            "title": "Holiday notice",
            "body": "The daycare will be closed.",
            "publish_option": "draft",
            "scheduled_at": "",
            "expires_at": "",
            "expiration_enabled": "false",
        }
        for changes in (
            {"title": " "},
            {"title": "t" * 161},
            {"body": " "},
            {"body": "b" * 10_001},
        ):
            with self.subTest(changes=tuple(changes)):
                with self.assertRaises(AnnouncementValidationError):
                    build_announcement_payload(
                        **(base | changes),
                        now=datetime(2026, 11, 30, 4, tzinfo=timezone.utc),
                    )


class AnnouncementAttachmentTests(unittest.TestCase):
    def test_accepts_supported_file_signatures(self):
        attachments = validate_attachments([
            ("notice.jpg", "image/jpeg", b"\xff\xd8\xffimage"),
            ("notice.png", "image/png", b"\x89PNG\r\n\x1a\nimage"),
            ("notice.webp", "image/webp", b"RIFF0000WEBPimage"),
            ("notice.pdf", "application/pdf", b"%PDF-1.7"),
        ])

        self.assertEqual(
            [item["mime_type"] for item in attachments],
            ["image/jpeg", "image/png", "image/webp", "application/pdf"],
        )

    def test_rejects_extension_mime_or_signature_mismatches(self):
        with self.assertRaises(AnnouncementValidationError):
            validate_attachments([
                ("notice.png", "image/jpeg", b"\xff\xd8\xffimage"),
            ])

        with self.assertRaises(AnnouncementValidationError):
            validate_attachments([
                ("notice.jpg", "image/jpeg", b"not a jpeg"),
            ])

    def test_enforces_attachment_count_and_per_file_limits(self):
        ten_mib = b"\xff\xd8\xff" + (b"x" * (10 * 1024 * 1024 - 3))
        with self.assertRaises(AnnouncementValidationError):
            validate_attachments([
                (f"{index}.jpg", "image/jpeg", b"\xff\xd8\xff")
                for index in range(6)
            ])

        with self.assertRaises(AnnouncementValidationError):
            validate_attachments([
                ("large.jpg", "image/jpeg", ten_mib + b"x"),
            ])

    def test_accepts_five_maximum_size_files_at_the_combined_limit(self):
        ten_mib = b"\xff\xd8\xff" + (b"x" * (10 * 1024 * 1024 - 3))

        attachments = validate_attachments([
            (f"{index}.jpg", "image/jpeg", ten_mib)
            for index in range(5)
        ])

        self.assertEqual(sum(item["size_bytes"] for item in attachments), 50 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
