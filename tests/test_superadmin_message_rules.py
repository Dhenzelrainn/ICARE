import unittest
from uuid import uuid4

from roles.superadmin.messages.rules import (
    DEFAULT_PAGE_SIZE,
    MAX_MESSAGE_LENGTH,
    MAX_PAGE_CURSOR,
    MAX_SEARCH_LENGTH,
    PAGE_SIZE_MAX,
    SuperAdminMessageValidationError,
    normalize_uuid,
    parse_before_message_id,
    parse_first_message_payload,
    parse_message_payload,
    parse_pagination,
    parse_search_query,
    parse_folder,
)


class SuperAdminMessageRulesTests(unittest.TestCase):
    def test_normalizes_uuid_values_and_rejects_non_string_ids(self):
        identifier = uuid4()

        self.assertEqual(
            normalize_uuid(str(identifier).upper()),
            str(identifier),
        )
        for invalid in (None, 3, True, "not-a-uuid"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(SuperAdminMessageValidationError):
                    normalize_uuid(invalid)

    def test_message_payload_requires_exact_fields_and_preserves_text(self):
        payload = {
            "client_message_id": str(uuid4()).upper(),
            "type": "text",
            "body": "  Keep leading and trailing text.  ",
        }

        self.assertEqual(
            parse_message_payload(payload),
            {
                "client_message_id": payload["client_message_id"].lower(),
                "type": "text",
                "body": payload["body"],
            },
        )

        for invalid in (
            None,
            {},
            {**payload, "unexpected": "field"},
            {key: value for key, value in payload.items() if key != "body"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(SuperAdminMessageValidationError):
                    parse_message_payload(invalid)

    def test_first_message_payload_requires_a_recipient_id(self):
        recipient_id = str(uuid4())
        payload = {
            "recipient_id": recipient_id,
            "client_message_id": str(uuid4()),
            "type": "text",
            "body": "First message",
        }

        self.assertEqual(
            parse_first_message_payload(payload),
            {
                "recipient_id": recipient_id,
                "client_message_id": payload["client_message_id"],
                "type": "text",
                "body": "First message",
            },
        )
        with self.assertRaises(SuperAdminMessageValidationError):
            parse_first_message_payload({**payload, "role": "Admin"})
        with self.assertRaises(SuperAdminMessageValidationError):
            parse_first_message_payload(
                {key: value for key, value in payload.items() if key != "recipient_id"}
            )

    def test_message_type_body_and_length_are_validated(self):
        payload = {
            "client_message_id": str(uuid4()),
            "type": "text",
            "body": "x" * MAX_MESSAGE_LENGTH,
        }
        self.assertEqual(parse_message_payload(payload)["body"], payload["body"])

        for changes in (
            {"type": "gif"},
            {"body": " \n\t "},
            {"body": "x" * (MAX_MESSAGE_LENGTH + 1)},
            {"body": None},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(SuperAdminMessageValidationError):
                    parse_message_payload({**payload, **changes})

    def test_search_query_is_trimmed_bounded_and_blank_is_empty(self):
        self.assertEqual(parse_search_query(None), "")
        self.assertEqual(parse_search_query("   "), "")
        self.assertEqual(parse_search_query("  dm.user  "), "dm.user")
        self.assertEqual(parse_search_query("x" * MAX_SEARCH_LENGTH), "x" * MAX_SEARCH_LENGTH)
        with self.assertRaises(SuperAdminMessageValidationError):
            parse_search_query("x" * (MAX_SEARCH_LENGTH + 1))
        with self.assertRaises(SuperAdminMessageValidationError):
            parse_search_query(12)

    def test_pagination_defaults_and_accepts_the_maximum_bounds(self):
        self.assertEqual(parse_pagination(None, None), (0, DEFAULT_PAGE_SIZE))
        self.assertEqual(
            parse_pagination(str(MAX_PAGE_CURSOR), str(PAGE_SIZE_MAX)),
            (MAX_PAGE_CURSOR, PAGE_SIZE_MAX),
        )
        self.assertEqual(parse_pagination("", "1"), (0, 1))

    def test_pagination_rejects_invalid_cursor_and_page_sizes(self):
        for cursor, limit in (
            ("-1", "20"),
            ("1.5", "20"),
            ("2147483648", "20"),
            ("0", ""),
            ("0", "0"),
            ("0", str(PAGE_SIZE_MAX + 1)),
            ("0", "20.0"),
        ):
            with self.subTest(cursor=cursor, limit=limit):
                with self.assertRaises(SuperAdminMessageValidationError):
                    parse_pagination(cursor, limit)

    def test_folder_is_allowlisted(self):
        self.assertEqual(parse_folder("inbox"), "inbox")
        self.assertEqual(parse_folder("archive"), "archive")
        for invalid in (None, "all", "Inbox"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(SuperAdminMessageValidationError):
                    parse_folder(invalid)

    def test_before_message_cursor_is_an_optional_uuid(self):
        identifier = str(uuid4())
        self.assertEqual(parse_before_message_id(None), None)
        self.assertEqual(parse_before_message_id(""), None)
        self.assertEqual(parse_before_message_id(identifier), identifier)
        with self.assertRaises(SuperAdminMessageValidationError):
            parse_before_message_id("not-a-uuid")


if __name__ == "__main__":
    unittest.main()
