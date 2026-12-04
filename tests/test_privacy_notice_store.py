import unittest
from types import SimpleNamespace

from roles.superadmin.settings.privacy_notice_store import (
    MAX_BODY_LENGTH,
    PrivacyNoticeStore,
    normalize_body,
    request_digest,
)
from roles.superadmin.settings.store import (
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
)


ACTOR = "f3000000-0000-4000-8000-000000000001"
AT = "2026-12-10T12:00:00+00:00"
PUBLISHED = {"version": 2, "published_at": AT, "body": "Notice"}
NOTICE = {"revision": 3, "draft_body": None, "published": PUBLISHED}
SECRET = "secret body text"


class Client:
    def __init__(self, data=None, error=None):
        self.data, self.error, self.calls = data, error, []

    def rpc(self, name, arguments):
        self.calls.append((name, arguments))
        return self

    def execute(self):
        if self.error:
            raise self.error
        return SimpleNamespace(data=self.data)


def store(client):
    return PrivacyNoticeStore(None, client_factory=lambda settings: client)


class BodyTests(unittest.TestCase):
    def test_line_endings_are_normalized_and_text_is_otherwise_untouched(self):
        self.assertEqual(
            normalize_body("  <b>a</b>\r\nb\rc  "), "  <b>a</b>\nb\nc  "
        )

    def test_the_limit_counts_characters(self):
        self.assertEqual(MAX_BODY_LENGTH, 20_000)
        self.assertEqual(len(normalize_body("é" * 20_000)), 20_000)
        self.assertEqual(len(normalize_body("a\r\n" * 10_000)), 20_000)
        with self.assertRaises(ValueError):
            normalize_body("a" * 20_001)

    def test_blank_unstorable_and_non_text_bodies_are_rejected(self):
        for value in (None, True, "", " \n\t", "a\x00b", "a\ud800b"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_body(value)

    def test_digest_depends_on_every_part(self):
        digest = request_digest(ACTOR, "draft", SECRET, 1)
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        for other in (
            request_digest(ACTOR, "publish", SECRET, 1),
            request_digest(ACTOR, "draft", "other", 1),
            request_digest(ACTOR, "draft", SECRET, 2),
        ):
            self.assertNotEqual(digest, other)


class PrivacyNoticeStoreTests(unittest.TestCase):
    def test_reads_use_their_own_rpcs(self):
        public = Client(PUBLISHED)
        self.assertEqual(store(public).read_public(), PUBLISHED)
        self.assertEqual(public.calls, [("read_public_privacy_notice", {})])
        self.assertIsNone(store(Client(None)).read_public())
        self.assertEqual(store(Client(NOTICE)).get(ACTOR), NOTICE)
        history = Client([{"version": 2, "published_at": AT}])
        self.assertEqual(
            store(history).list_versions(ACTOR, 3, 21),
            [{"version": 2, "published_at": AT}],
        )
        self.assertEqual(history.calls[0][1]["p_before_version"], 3)
        self.assertEqual(store(Client(PUBLISHED)).get_version(ACTOR, 2), PUBLISHED)
        self.assertIsNone(store(Client(None)).get_version(ACTOR, 9))

    def test_the_public_read_drops_unexpected_fields(self):
        leaky = {**PUBLISHED, "published_by": ACTOR, "draft_body": SECRET}
        self.assertEqual(store(Client(leaky)).read_public(), PUBLISHED)

    def test_writes_send_only_the_approved_arguments(self):
        saved = {"status": "ok", "changed": True, "revision": 4, "event_id": None}
        client = Client(saved)
        context = dict(expected_revision=3, mutation_id="m", request_digest="d")
        self.assertEqual(
            store(client).save_draft(ACTOR, SECRET, **context),
            {"status": "ok", "changed": True, "revision": 4},
        )
        self.assertEqual(client.calls, [("save_privacy_notice_draft", {
            "p_actor_id": ACTOR,
            "p_body": SECRET,
            "p_expected_revision": 3,
            "p_mutation_id": "m",
            "p_request_digest": "d",
        })])
        published = Client({**saved, "version": 3})
        self.assertEqual(store(published).publish(ACTOR, **context)["version"], 3)
        self.assertEqual(published.calls[0][0], "publish_privacy_notice")

    def test_a_conflict_passes_through(self):
        conflict = {"status": "conflict", "code": "no_draft"}
        self.assertEqual(
            store(Client(conflict)).publish(
                ACTOR, expected_revision=0, mutation_id="m", request_digest="d"
            ),
            conflict,
        )

    def test_failures_are_typed_and_never_carry_the_body(self):
        for code, expected in (
            ("42501", SettingsStoreForbidden),
            ("22023", SettingsStoreValidationError),
            ("XX000", SettingsStoreUnavailable),
        ):
            error = RuntimeError(SECRET)
            error.code = code
            with self.subTest(code=code):
                with self.assertRaises(expected) as raised:
                    store(Client(error=error)).save_draft(
                        ACTOR, SECRET, expected_revision=0,
                        mutation_id="m", request_digest="d",
                    )
                self.assertNotIn("secret", str(raised.exception))
                self.assertIsNone(raised.exception.__cause__)

    def test_malformed_responses_are_unavailable(self):
        for operation, data in (
            ("public", []),
            ("public", {**PUBLISHED, "version": True}),
            ("public", {**PUBLISHED, "body": None}),
            ("get", None),
            ("get", {**NOTICE, "revision": "3"}),
            ("get", {**NOTICE, "draft_body": 4}),
            ("list", {}),
            ("list", [{"version": 1}]),
            ("save", {"status": "ok", "changed": "yes", "revision": 1}),
        ):
            target = store(Client(data))
            with self.subTest(operation=operation, data=data):
                with self.assertRaises(SettingsStoreUnavailable):
                    {
                        "public": target.read_public,
                        "get": lambda: target.get(ACTOR),
                        "list": lambda: target.list_versions(ACTOR, None, 5),
                        "save": lambda: target.save_draft(
                            ACTOR, "x", expected_revision=0,
                            mutation_id="m", request_digest="d",
                        ),
                    }[operation]()


if __name__ == "__main__":
    unittest.main()
