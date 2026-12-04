import unittest
from unittest.mock import patch
from uuid import uuid4

from app import app
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)
from shared.announcements.store import AnnouncementConflict, AnnouncementUnavailable


IDENTITIES = {
    role: AuthenticatedUser(
        id=str(uuid4()),
        username=role.lower(),
        role=role,
        daycare_id=None if role == "SuperAdmin" else str(uuid4()),
    )
    for role in ("SuperAdmin", "Admin", "Teacher", "Student")
}


class FakeIdentityProvider:
    def validate_session(self, access_token, refresh_token, user_id):
        user = next(user for user in IDENTITIES.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )


class FakeAnnouncementStore:
    def __init__(self):
        self.created = []
        self.lifecycle_calls = 0
        self.management_calls = []
        self.updated = []
        self.archived = []
        self.signed_requests = []
        self.failure = None

    def process_lifecycle(self):
        self.lifecycle_calls += 1

    def list_management(self, status, cursor, limit, author_id):
        self.management_calls.append((status, cursor, limit, author_id))
        if self.failure:
            raise self.failure
        return {"announcements": [], "next_cursor": None}

    def create(self, payload, attachments, author_id):
        self.created.append((payload, attachments, author_id))
        return {
            "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "status": payload["status"],
        }

    def list_audience(self, profile_id, cursor, limit):
        return {"announcements": [], "next_cursor": None}

    def update(self, announcement_id, author_id, payload):
        self.updated.append((announcement_id, author_id, payload))
        if self.failure:
            raise self.failure
        return {"id": announcement_id, "status": payload["status"]}

    def archive(self, announcement_id, author_id):
        self.archived.append((announcement_id, author_id))
        if self.failure:
            raise self.failure
        return {"id": announcement_id, "status": "archived"}

    def signed_attachment(self, announcement_id, attachment_id, role):
        self.signed_requests.append((announcement_id, attachment_id, role))
        if self.failure:
            raise self.failure
        return {"url": "http://localhost/storage/temporary-file"}

    def unread_count(self, profile_id):
        return 2


class AnnouncementApiTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeAnnouncementStore()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": FakeIdentityProvider(),
            "icare_announcement_store": self.store,
        })
        config = patch.dict(app.config, {
            "AUTH_LOGIN_ENABLED": True,
            "APP_ENV": "development",
        })
        extensions.start()
        config.start()
        self.addCleanup(extensions.stop)
        self.addCleanup(config.stop)

    def client_for(self, role=None):
        client = app.test_client()
        if role is not None:
            identity = IDENTITIES[role]
            with client.session_transaction() as state:
                state["_user_id"] = identity.id
                state["access_token"] = "announcement-test-access"
                state["refresh_token"] = "announcement-test-refresh"
                state[CSRF_SESSION_KEY] = "announcement-test-csrf"
        return client

    def test_audience_api_is_available_to_all_active_roles(self):
        for role in IDENTITIES:
            with self.subTest(role=role):
                response = self.client_for(role).get("/api/announcements")

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {
                    "data": {"announcements": [], "next_cursor": None},
                })
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_audience_page_uses_the_authenticated_role_shell(self):
        expected_classes = {
            "SuperAdmin": "superadmin-portal",
            "Admin": "admin-portal",
            "Teacher": "teacher-portal",
            "Student": "student-portal",
        }
        for role, body_class in expected_classes.items():
            with self.subTest(role=role):
                response = self.client_for(role).get("/announcements")
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    f'<body class="role-shell {body_class}">'.encode(),
                    response.data,
                )

    def test_management_api_and_page_are_superadmin_only(self):
        superadmin = self.client_for("SuperAdmin")
        self.assertEqual(
            superadmin.get("/api/superadmin/announcements").status_code,
            200,
        )
        self.assertEqual(
            superadmin.get("/super_admin/announcements").status_code,
            200,
        )

        for role in ("Admin", "Teacher", "Student"):
            with self.subTest(role=role):
                client = self.client_for(role)
                self.assertEqual(
                    client.get("/api/superadmin/announcements").status_code,
                    403,
                )
                self.assertEqual(
                    client.get("/super_admin/announcements").status_code,
                    403,
                )

    def test_anonymous_announcement_requests_are_denied(self):
        client = self.client_for()

        self.assertEqual(client.get("/api/announcements").status_code, 401)
        self.assertEqual(
            client.get("/announcements").status_code,
            302,
        )

    def test_create_requires_csrf_and_validates_attachments(self):
        client = self.client_for("SuperAdmin")
        valid_fields = {
            "title": "Holiday notice",
            "body": "The daycare will be closed.",
            "publish_option": "draft",
            "expiration_enabled": "false",
        }

        without_csrf = client.post(
            "/api/superadmin/announcements",
            data=valid_fields,
            content_type="multipart/form-data",
        )
        self.assertEqual(without_csrf.status_code, 400)
        self.assertEqual(self.store.created, [])

        invalid_file = client.post(
            "/api/superadmin/announcements",
            data={
                **valid_fields,
                "csrf_token": "announcement-test-csrf",
                "attachments": (
                    __import__("io").BytesIO(b"not a jpeg"),
                    "notice.jpg",
                    "image/jpeg",
                ),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(invalid_file.status_code, 400)
        self.assertEqual(self.store.created, [])

    def test_create_returns_the_created_announcement_and_no_store_header(self):
        from io import BytesIO

        response = self.client_for("SuperAdmin").post(
            "/api/superadmin/announcements",
            data={
                "title": "Holiday notice",
                "body": "The daycare will be closed.",
                "publish_option": "draft",
                "expiration_enabled": "false",
                "csrf_token": "announcement-test-csrf",
                "attachments": (
                    BytesIO(b"\xff\xd8\xffvalid-jpeg"),
                    "notice.jpg",
                    "image/jpeg",
                ),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.get_json()["data"]["status"],
            "draft",
        )
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(len(self.store.created), 1)
        payload, attachments, author_id = self.store.created[0]
        self.assertEqual(payload["status"], "draft")
        self.assertEqual(attachments[0]["mime_type"], "image/jpeg")
        self.assertEqual(author_id, IDENTITIES["SuperAdmin"].id)
        self.assertGreater(self.store.lifecycle_calls, 0)

    def test_management_list_passes_status_and_cursor_to_the_store(self):
        response = self.client_for("SuperAdmin").get(
            "/api/superadmin/announcements"
            "?status=scheduled&cursor=40&limit=10"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.management_calls,
            [("scheduled", 40, 10, IDENTITIES["SuperAdmin"].id)],
        )

    def test_management_list_rejects_repeated_or_invalid_filters(self):
        client = self.client_for("SuperAdmin")
        for query in (
            "status=draft&status=published",
            "status=unknown",
            "cursor=not-a-cursor",
            "limit=101",
        ):
            with self.subTest(query=query):
                response = client.get(
                    f"/api/superadmin/announcements?{query}"
                )
                self.assertEqual(response.status_code, 400)
                self.assertNotIn(
                    "management_calls",
                    response.get_json(),
                )
        self.assertEqual(self.store.management_calls, [])

    def test_update_requires_csrf_and_passes_only_validated_fields(self):
        client = self.client_for("SuperAdmin")
        announcement_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        fields = {
            "title": "Updated notice",
            "body": "The daycare opens on Monday.",
            "publish_option": "publish_now",
            "scheduled_at": "",
            "expires_at": "",
            "expiration_enabled": "false",
        }

        missing_csrf = client.patch(
            f"/api/superadmin/announcements/{announcement_id}",
            data=fields,
        )
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertEqual(self.store.updated, [])

        response = client.patch(
            f"/api/superadmin/announcements/{announcement_id}",
            data={**fields, "csrf_token": "announcement-test-csrf"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.store.updated), 1)
        saved_id, author_id, payload = self.store.updated[0]
        self.assertEqual(saved_id, announcement_id)
        self.assertEqual(author_id, IDENTITIES["SuperAdmin"].id)
        self.assertEqual(payload["status"], "published")
        self.assertEqual(payload["title"], "Updated notice")

    def test_archive_requires_csrf_and_only_calls_the_authorized_store(self):
        client = self.client_for("SuperAdmin")
        announcement_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        path = f"/api/superadmin/announcements/{announcement_id}/archive"

        missing_csrf = client.post(path)
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertEqual(self.store.archived, [])

        response = client.post(
            path,
            data={"csrf_token": "announcement-test-csrf"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.archived,
            [(announcement_id, IDENTITIES["SuperAdmin"].id)],
        )

    def test_attachment_api_passes_the_current_role_and_hides_store_errors(self):
        announcement_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        attachment_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        response = self.client_for("Teacher").get(
            f"/api/announcements/{announcement_id}/attachments/{attachment_id}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.signed_requests,
            [(announcement_id, attachment_id, "Teacher")],
        )

        self.store.failure = AnnouncementUnavailable("private storage detail")
        unavailable = self.client_for("Admin").get(
            f"/api/announcements/{announcement_id}/attachments/{attachment_id}"
        )
        self.assertEqual(unavailable.status_code, 503)
        self.assertEqual(
            unavailable.get_json(),
            {"error": "Announcements are unavailable right now."},
        )

    def test_lifecycle_conflicts_use_a_nonrevealing_error_envelope(self):
        self.store.failure = AnnouncementConflict("private conflict detail")
        response = self.client_for("SuperAdmin").post(
            "/api/superadmin/announcements/"
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/archive",
            data={"csrf_token": "announcement-test-csrf"},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(),
            {"error": "This announcement can no longer be changed."},
        )


if __name__ == "__main__":
    unittest.main()
