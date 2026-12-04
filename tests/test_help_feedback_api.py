import unittest
from unittest.mock import patch
from uuid import uuid4

from werkzeug.datastructures import MultiDict

from app import app
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationRejected,
    AuthenticationResult,
    SessionTokens,
)
from shared.help_feedback.store import HelpFeedbackUnavailable


IDENTITIES = {
    role: AuthenticatedUser(
        id=str(uuid4()),
        username=role.lower(),
        role=role,
        daycare_id=None if role == "SuperAdmin" else str(uuid4()),
    )
    for role in ("SuperAdmin", "Admin", "Teacher", "Student")
}
INACTIVE_IDENTITY = AuthenticatedUser(
    id=str(uuid4()),
    username="inactive",
    role="Student",
    daycare_id=str(uuid4()),
)
CSRF_TOKEN = "help-feedback-test-csrf"


class FakeIdentityProvider:
    def validate_session(self, access_token, refresh_token, user_id):
        if user_id == INACTIVE_IDENTITY.id:
            raise AuthenticationRejected()
        user = next(user for user in IDENTITIES.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )


class FakeHelpFeedbackStore:
    def __init__(self):
        self.list_calls = []
        self.created = []
        self.status_updates = []
        self.failure = False

    def list_reports(self, *, status, cursor, limit, reporter_id=None):
        if self.failure:
            raise HelpFeedbackUnavailable("private database detail")
        self.list_calls.append((status, cursor, limit, reporter_id))
        return {"reports": [], "next_cursor": None}

    def create_report(self, payload, reporter_id):
        if self.failure:
            raise HelpFeedbackUnavailable("private database detail")
        self.created.append((payload, reporter_id))
        return {
            "id": str(uuid4()),
            **payload,
            "status": "new",
            "created_at": "2026-11-30T04:00:00+00:00",
            "updated_at": "2026-11-30T04:00:00+00:00",
            "resolved_at": None,
        }

    def set_status(self, report_id, status):
        if self.failure:
            raise HelpFeedbackUnavailable("private database detail")
        self.status_updates.append((report_id, status))
        return {
            "id": report_id,
            "category": "bug",
            "title": "A report",
            "description": "A description",
            "status": status,
            "created_at": "2026-11-30T04:00:00+00:00",
            "updated_at": "2026-11-30T04:01:00+00:00",
            "resolved_at": (
                "2026-11-30T04:01:00+00:00" if status == "resolved" else None
            ),
        }


class HelpFeedbackApiTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeHelpFeedbackStore()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": FakeIdentityProvider(),
            "icare_help_feedback_store": self.store,
        })
        config = patch.dict(app.config, {
            "AUTH_LOGIN_ENABLED": True,
            "APP_ENV": "development",
        })
        extensions.start()
        config.start()
        self.addCleanup(extensions.stop)
        self.addCleanup(config.stop)

    def client_for(self, role=None, *, inactive=False):
        client = app.test_client()
        if role is not None or inactive:
            identity = INACTIVE_IDENTITY if inactive else IDENTITIES[role]
            with client.session_transaction() as state:
                state["_user_id"] = identity.id
                state["access_token"] = "help-feedback-test-access"
                state["refresh_token"] = "help-feedback-test-refresh"
                state[CSRF_SESSION_KEY] = CSRF_TOKEN
        return client

    def test_page_is_available_in_each_approved_role_shell(self):
        expected_classes = {
            "SuperAdmin": "superadmin-portal",
            "Admin": "admin-portal",
            "Teacher": "teacher-portal",
            "Student": "student-portal",
        }
        for role, body_class in expected_classes.items():
            with self.subTest(role=role):
                response = self.client_for(role).get("/help-feedback")
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    f'<body class="role-shell {body_class}">'.encode(),
                    response.data,
                )

    def test_page_does_not_capture_lookalike_paths(self):
        response = self.client_for("Student").get("/help-feedback/extra")

        self.assertEqual(response.status_code, 404)

    def test_anonymous_and_inactive_accounts_cannot_read_or_submit(self):
        anonymous = self.client_for()
        self.assertEqual(
            anonymous.get("/api/help-feedback/reports").status_code,
            401,
        )
        self.assertEqual(
            anonymous.post("/api/help-feedback/reports").status_code,
            401,
        )
        inactive = self.client_for(inactive=True)
        self.assertEqual(
            inactive.get("/api/help-feedback/reports").status_code,
            401,
        )
        self.assertEqual(inactive.get("/help-feedback").status_code, 302)

    def test_list_uses_server_identity_and_allows_superadmin_status_filter(self):
        for role in ("Student", "Teacher", "Admin", "SuperAdmin"):
            with self.subTest(role=role):
                response = self.client_for(role).get(
                    "/api/help-feedback/reports"
                    "?status=in_review&cursor=2&limit=3"
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {
                    "data": {"reports": [], "next_cursor": None},
                })
                self.assertIn("no-store", response.headers["Cache-Control"])

        self.assertEqual(
            self.store.list_calls,
            [
                ("in_review", 2, 3, IDENTITIES["Student"].id),
                ("in_review", 2, 3, IDENTITIES["Teacher"].id),
                ("in_review", 2, 3, IDENTITIES["Admin"].id),
                ("in_review", 2, 3, None),
            ],
        )

    def test_list_rejects_duplicate_unknown_and_invalid_query_values(self):
        client = self.client_for("SuperAdmin")
        for query in (
            "status=new&status=resolved",
            "status=unknown",
            "cursor=1&cursor=2",
            "cursor=-1",
            "cursor=2147483648",
            "limit=0",
            "limit=101",
            "reporter_id=another-account",
        ):
            with self.subTest(query=query):
                response = client.get(
                    f"/api/help-feedback/reports?{query}"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.store.list_calls, [])

    def test_submitter_roles_create_reports_using_the_authenticated_identity(self):
        fields = {
            "category": "bug",
            "title": "  Attendance page  ",
            "description": "  The calendar is blank.  ",
            "csrf_token": CSRF_TOKEN,
        }
        for role in ("Student", "Teacher", "Admin"):
            with self.subTest(role=role):
                response = self.client_for(role).post(
                    "/api/help-feedback/reports",
                    data=fields,
                )
                self.assertEqual(response.status_code, 201)
                self.assertEqual(
                    response.get_json()["data"]["report"]["title"],
                    "Attendance page",
                )
                self.assertIn("no-store", response.headers["Cache-Control"])

        self.assertEqual(
            [identity for _payload, identity in self.store.created],
            [IDENTITIES[role].id for role in ("Student", "Teacher", "Admin")],
        )
        self.assertEqual(
            self.store.created[0][0]["description"],
            "The calendar is blank.",
        )

    def test_create_requires_csrf_and_rejects_duplicate_or_unsupported_fields(self):
        client = self.client_for("Student")
        fields = {
            "category": "bug",
            "title": "A report",
            "description": "A description",
        }

        missing_csrf = client.post(
            "/api/help-feedback/reports",
            data=fields,
        )
        duplicate = client.post(
            "/api/help-feedback/reports",
            data=MultiDict([
                ("category", "bug"),
                ("title", "First title"),
                ("title", "Second title"),
                ("description", "A description"),
                ("csrf_token", CSRF_TOKEN),
            ]),
        )
        unsupported = client.post(
            "/api/help-feedback/reports",
            data=fields | {
                "csrf_token": CSRF_TOKEN,
                "reporter_id": IDENTITIES["Admin"].id,
                "role": "Admin",
            },
        )

        self.assertEqual(missing_csrf.status_code, 400)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(self.store.created, [])

    def test_create_rejects_invalid_categories_and_text_limits(self):
        client = self.client_for("Teacher")
        valid_fields = {
            "category": "bug",
            "title": "A report",
            "description": "A description",
            "csrf_token": CSRF_TOKEN,
        }
        invalid_fields = (
            {"category": "other"},
            {"title": " "},
            {"title": "t" * 161},
            {"description": " \t "},
            {"description": "d" * 4001},
        )
        for invalid in invalid_fields:
            with self.subTest(field=next(iter(invalid))):
                response = client.post(
                    "/api/help-feedback/reports",
                    data=valid_fields | invalid,
                )
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.store.created, [])

    def test_superadmin_cannot_submit_reports(self):
        response = self.client_for("SuperAdmin").post(
            "/api/help-feedback/reports",
            data={
                "category": "bug",
                "title": "A report",
                "description": "A description",
                "csrf_token": CSRF_TOKEN,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.store.created, [])

    def test_only_superadmin_can_update_status_and_status_is_validated(self):
        report_id = str(uuid4())
        path = (
            f"/api/superadmin/help-feedback/reports/{report_id}/status"
        )
        response = self.client_for("SuperAdmin").post(
            path,
            data={"status": "resolved", "csrf_token": CSRF_TOKEN},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.status_updates,
            [(report_id, "resolved")],
        )
        self.assertEqual(
            response.get_json()["data"]["report"]["status"],
            "resolved",
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

        for role in ("Student", "Teacher", "Admin"):
            with self.subTest(role=role):
                forbidden = self.client_for(role).post(
                    path,
                    data={"status": "resolved", "csrf_token": CSRF_TOKEN},
                )
                self.assertEqual(forbidden.status_code, 403)

        invalid = self.client_for("SuperAdmin").post(
            path,
            data={"status": "closed", "csrf_token": CSRF_TOKEN},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(len(self.store.status_updates), 1)

    def test_status_update_rejects_bad_ids_and_unsupported_fields(self):
        client = self.client_for("SuperAdmin")
        invalid_id = client.post(
            "/api/superadmin/help-feedback/reports/not-a-uuid/status",
            data={"status": "resolved", "csrf_token": CSRF_TOKEN},
        )
        unsupported = client.post(
            f"/api/superadmin/help-feedback/reports/{uuid4()}/status",
            data={
                "status": "resolved",
                "csrf_token": CSRF_TOKEN,
                "reporter_id": IDENTITIES["Student"].id,
            },
        )

        self.assertEqual(invalid_id.status_code, 400)
        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(self.store.status_updates, [])

    def test_storage_failures_are_generic_and_responses_are_not_cached(self):
        self.store.failure = True
        response = self.client_for("Admin").get(
            "/api/help-feedback/reports"
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Help & Feedback is unavailable right now."},
        )
        self.assertNotIn("private database detail", response.get_data(as_text=True))
        self.assertIn("no-store", response.headers["Cache-Control"])


if __name__ == "__main__":
    unittest.main()
