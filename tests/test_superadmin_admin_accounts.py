import unittest
from pathlib import Path
import tempfile
from types import SimpleNamespace

from app import app as flask_app
from core.auth import AuthenticatedUser, AuthenticationResult, SessionTokens


SUPERADMIN_ID = "11111111-1111-4111-8111-111111111111"
ADMIN_ID = "22222222-2222-4222-8222-222222222222"
ACCESS_TOKEN = "superadmin-list-access-token"
REFRESH_TOKEN = "superadmin-list-refresh-token"

PROFILES = [
    {
        "id": ADMIN_ID,
        "username": "admin.one",
        "role": "Admin",
        "status": "active",
        "created_at": "2026-11-20T10:00:00+00:00",
    },
    {
        "id": "33333333-3333-4333-8333-333333333333",
        "username": "admin.inactive",
        "role": "Admin",
        "status": "inactive",
        "created_at": "2026-11-19T10:00:00+00:00",
    },
    {
        "id": "44444444-4444-4444-8444-444444444444",
        "username": "admin.archived",
        "role": "Admin",
        "status": "archived",
        "created_at": "2026-11-18T10:00:00+00:00",
    },
    {
        "id": "55555555-5555-4555-8555-555555555555",
        "username": "teacher.one",
        "role": "Teacher",
        "status": "active",
        "created_at": "2026-11-17T10:00:00+00:00",
    },
]


class FakeScopedClient:
    def __init__(self, rows):
        self.rows = rows
        self.rpc_calls = []

    def rpc(self, name, parameters):
        if name != "superadmin_admin_accounts":
            raise AssertionError(f"Unexpected RPC: {name}")
        self.rpc_calls.append((name, parameters))
        rows = [
            row for row in self.rows
            if row.get("role") == "Admin"
            and row.get("status") in {"active", "inactive"}
        ]
        search = parameters.get("p_search")
        if search:
            rows = [
                row for row in rows
                if search.casefold() in row.get("username", "").casefold()
            ]
        rows.sort(key=lambda row: row["id"])
        rows.sort(key=lambda row: row["created_at"], reverse=True)
        offset = parameters["p_offset"]
        end = offset + parameters["p_page_size"]
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(data=rows[offset:end])
        )


class FakeAuthProvider:
    def __init__(self, role="SuperAdmin", rows=PROFILES):
        self.role = role
        self.rows = rows
        self.scoped_client_tokens = []
        self.client = FakeScopedClient(rows)

    def validate_session(self, access_token, refresh_token, user_id):
        if user_id != SUPERADMIN_ID:
            role = self.role
        else:
            role = self.role
        user = AuthenticatedUser(
            id=user_id,
            username="root.owner" if role == "SuperAdmin" else "admin.one",
            role=role,
            daycare_id=None if role == "SuperAdmin" else "daycare-a",
        )
        return AuthenticationResult(
            user=user,
            tokens=SessionTokens(access_token, refresh_token, None),
        )

    def create_user_scoped_client(self, access_token):
        self.scoped_client_tokens.append(access_token)
        return self.client

    def sign_out(self, access_token, refresh_token):
        return None


class SuperAdminAdminAccountsTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED")
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        self.provider = FakeAuthProvider()
        flask_app.extensions["icare_auth_provider"] = self.provider
        self.client = flask_app.test_client()
        with self.client.session_transaction() as state:
            state["_user_id"] = SUPERADMIN_ID
            state["_fresh"] = True
            state["access_token"] = ACCESS_TOKEN
            state["refresh_token"] = REFRESH_TOKEN

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider

    def test_superadmin_reads_only_nonarchived_admin_profile_fields(self):
        response = self.client.get("/api/superadmin/admins")
        body = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["username"] for row in body["data"]],
            ["admin.one", "admin.inactive"],
        )
        self.assertEqual(
            {key for row in body["data"] for key in row},
            {"id", "username", "role", "status", "created_at"},
        )
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        self.assertEqual(
            self.provider.client.rpc_calls,
            [
                (
                    "superadmin_admin_accounts",
                    {"p_search": None, "p_page_size": 101, "p_offset": 0},
                )
            ],
        )

    def test_admin_accounts_empty_state_uses_read_only_list_design(self):
        self.provider.client = FakeScopedClient([])

        page_response = self.client.get("/super_admin/admins")
        response = self.client.get("/api/superadmin/admins")

        self.assertEqual(page_response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', page_response.data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"], [])
        self.assertEqual(
            self.client.get("/super_admin/admins/register").status_code,
            200,
        )

    def test_superadmin_dashboard_renders_separately_from_admin_accounts(self):
        response = self.client.get("/super_admin/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertIn(b"<title>Super Admin Dashboard | iCare</title>", response.data)
        self.assertNotIn(b"Student enrollment", response.data)

    def test_search_matches_admin_usernames_without_case_sensitivity(self):
        response = self.client.get(
            "/api/superadmin/admins?search=INACTIVE"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["username"] for row in response.get_json()["data"]],
            ["admin.inactive"],
        )
        self.assertEqual(
            self.provider.client.rpc_calls[0][1],
            {"p_search": "INACTIVE", "p_page_size": 101, "p_offset": 0},
        )

    def test_overlong_search_is_rejected_without_truncating_or_querying(self):
        response = self.client.get(
            f"/api/superadmin/admins?search={'x' * 101}"
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(),
            {"error": "Search usernames with 100 characters or fewer."},
        )
        self.assertEqual(self.provider.scoped_client_tokens, [])
        self.assertEqual(self.provider.client.rpc_calls, [])

    def test_admin_accounts_route_serves_the_react_document(self):
        response = self.client.get("/super_admin/admins")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertIn(
            b"<title>Admin Accounts | Super Admin | iCare</title>",
            response.data,
        )

    def test_admin_accounts_are_paginated_without_silent_truncation(self):
        rows = [
            {
                "id": f"00000000-0000-4000-8000-{index:012d}",
                "username": f"admin.{index:03d}",
                "role": "Admin",
                "status": "active",
                "created_at": "2026-11-20T10:00:00+00:00",
            }
            for index in range(105)
        ]
        self.provider.client = FakeScopedClient(rows)

        first_page = self.client.get("/api/superadmin/admins")
        second_page = self.client.get("/api/superadmin/admins?page=2")

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(len(first_page.get_json()["data"]), 100)
        self.assertEqual(
            first_page.get_json()["data"][0]["username"], "admin.000"
        )
        self.assertEqual(
            first_page.get_json()["data"][-1]["username"], "admin.099"
        )
        self.assertTrue(first_page.get_json()["pagination"]["hasNext"])
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(
            [row["username"] for row in second_page.get_json()["data"]],
            [f"admin.{index:03d}" for index in range(100, 105)],
        )
        self.assertTrue(second_page.get_json()["pagination"]["hasPrevious"])
        self.assertEqual(
            self.provider.client.rpc_calls,
            [
                (
                    "superadmin_admin_accounts",
                    {"p_search": None, "p_page_size": 101, "p_offset": 0},
                ),
                (
                    "superadmin_admin_accounts",
                    {"p_search": None, "p_page_size": 101, "p_offset": 100},
                ),
            ],
        )

    def test_admin_accounts_api_returns_only_approved_fields(self):
        response = self.client.get("/api/superadmin/admins")

        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(set(body), {"data", "pagination", "search"})
        self.assertEqual(
            set(body["data"][0]),
            {"id", "username", "role", "status", "created_at"},
        )
        self.assertEqual(body["data"][0]["username"], "admin.one")
        self.assertEqual(
            body["pagination"],
            {
                "page": 1,
                "pageSize": 100,
                "hasPrevious": False,
                "hasNext": False,
            },
        )
        self.assertEqual(body["search"], "")
        self.assertEqual(
            self.provider.client.rpc_calls,
            [
                (
                    "superadmin_admin_accounts",
                    {"p_search": None, "p_page_size": 101, "p_offset": 0},
                )
            ],
        )

    def test_admin_accounts_api_rejects_search_longer_than_100_characters(self):
        response = self.client.get(
            f"/api/superadmin/admins?search={'x' * 101}"
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(),
            {"error": "Search usernames with 100 characters or fewer."},
        )
        self.assertEqual(self.provider.client.rpc_calls, [])

    def test_admin_accounts_api_accepts_100_character_search(self):
        search = "x" * 100

        response = self.client.get(
            f"/api/superadmin/admins?search={search}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["search"], search)
        self.assertEqual(
            self.provider.client.rpc_calls[0][1],
            {"p_search": search, "p_page_size": 101, "p_offset": 0},
        )

    def test_admin_accounts_api_returns_at_most_100_rows_with_pagination(self):
        rows = [
            {
                "id": f"00000000-0000-4000-8000-{index:012d}",
                "username": f"admin.{index:03d}",
                "role": "Admin",
                "status": "active",
                "created_at": "2026-11-20T10:00:00+00:00",
            }
            for index in range(105)
        ]
        self.provider.client = FakeScopedClient(rows)

        first_page = self.client.get("/api/superadmin/admins")
        second_page = self.client.get("/api/superadmin/admins?page=2")

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(len(first_page.get_json()["data"]), 100)
        self.assertTrue(first_page.get_json()["pagination"]["hasNext"])
        self.assertFalse(first_page.get_json()["pagination"]["hasPrevious"])
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.get_json()["data"]), 5)
        self.assertFalse(second_page.get_json()["pagination"]["hasNext"])
        self.assertTrue(second_page.get_json()["pagination"]["hasPrevious"])

    def test_admin_accounts_api_denies_other_roles_before_querying(self):
        self.provider.role = "Admin"

        response = self.client.get("/api/superadmin/admins")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json(), {"error": "Unauthorized."})
        self.assertEqual(self.provider.scoped_client_tokens, [])
        self.assertEqual(self.provider.client.rpc_calls, [])

    def test_react_page_shell_is_used_only_for_approved_exact_routes(self):
        for path, expected_title in (
            ("/super_admin/dashboard", "Super Admin Dashboard | iCare"),
            ("/super_admin/admins", "Admin Accounts | Super Admin | iCare"),
            ("/super_admin/admins/register", "Admin Accounts | Super Admin | iCare"),
            ("/super_admin/gamified", "Activity Records | Super Admin | iCare"),
            (
                "/superadmin/archived_admins",
                "Archived Admins | Super Admin | iCare",
            ),
            (
                "/superadmin/view_admin/7",
                "Admin information | Super Admin | iCare",
            ),
            ("/super_admin/teachers", "Teachers | Super Admin | iCare"),
            (
                "/superadmin/archived_teachers",
                "Archived Teachers | Super Admin | iCare",
            ),
            (
                "/superadmin/view_teacher/7",
                "Teacher information | Super Admin | iCare",
            ),
            ("/super_admin/students", "Students | Super Admin | iCare"),
            (
                "/superadmin/students/archived",
                "Archived Students | Super Admin | iCare",
            ),
            (
                "/superadmin/students/24",
                "Student information | Super Admin | iCare",
            ),
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'<div id="root"></div>', response.data)
                self.assertIn(expected_title.encode(), response.data)
                self.assertIn(
                    "ws://127.0.0.1:5173",
                    response.headers["Content-Security-Policy"],
                )
                script_policy = next(
                    directive
                    for directive in response.headers[
                        "Content-Security-Policy"
                    ].split("; ")
                    if directive.startswith("script-src ")
                )
                self.assertIn("http://127.0.0.1:5173", script_policy)

    def test_production_react_document_uses_built_html_without_fixture_data(self):
        original_environment = flask_app.config["APP_ENV"]
        original_dist = flask_app.config.get("FRONTEND_DIST_DIR")
        with tempfile.TemporaryDirectory() as temporary:
            dist_dir = Path(temporary)
            (dist_dir / "index.html").write_text(
                '<!doctype html><html lang="en"><head>'
                "<title>Build title</title></head>"
                '<body><div id="root"></div><script src="/frontend-assets/'
                'assets/app.js"></script></body></html>',
                encoding="utf-8",
            )
            flask_app.config["APP_ENV"] = "production"
            flask_app.config["FRONTEND_DIST_DIR"] = str(dist_dir)
            try:
                responses = [
                    self.client.get(path)
                    for path in (
                        "/super_admin/dashboard",
                        "/super_admin/gamified",
                        "/superadmin/archived_admins",
                        "/superadmin/view_admin/24",
                        "/super_admin/teachers",
                        "/superadmin/archived_teachers",
                        "/superadmin/view_teacher/7",
                        "/super_admin/students",
                        "/superadmin/students/archived",
                        "/superadmin/students/24",
                    )
                ]
            finally:
                flask_app.config["APP_ENV"] = original_environment
                if original_dist is None:
                    flask_app.config.pop("FRONTEND_DIST_DIR", None)
                else:
                    flask_app.config["FRONTEND_DIST_DIR"] = original_dist

        for response in responses:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b'<div id="root"></div>', response.data)
            self.assertIn(b'<meta name="csrf-token" content="', response.data)
            self.assertNotIn(b"Sample learner 01", response.data)
            self.assertNotIn(b"Ana Santos", response.data)
            self.assertNotIn(b"ana@example.test", response.data)
            self.assertNotIn(b"Ava Reyes", response.data)
            self.assertNotIn(b"Preview section", response.data)
            self.assertNotIn(b"Sample Barangay", response.data)
            self.assertNotIn(
                "127.0.0.1:5173",
                response.headers["Content-Security-Policy"],
            )

    def test_unmigrated_routes_and_deferred_writes_keep_their_behavior(self):
        lookup = self.client.get("/superadmin/api/barangays")
        legacy_api = self.client.get("/api/barangays")
        unapproved_page = self.client.get("/super_admin/gamified/extra")
        deferred_write = self.client.post("/super_admin/admins/add")

        self.assertEqual(lookup.status_code, 200)
        self.assertIsInstance(lookup.get_json(), list)
        self.assertEqual(legacy_api.status_code, 403)
        self.assertEqual(unapproved_page.status_code, 404)
        self.assertEqual(deferred_write.status_code, 503)

    def test_non_superadmin_cannot_query_admin_accounts(self):
        self.provider.role = "Admin"

        response = self.client.get("/api/superadmin/admins")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.provider.scoped_client_tokens, [])

    def test_database_error_does_not_reveal_details(self):
        def failing_rpc(name, parameters):
            raise RuntimeError("sensitive database detail")

        self.provider.client.rpc = failing_rpc

        response = self.client.get("/api/superadmin/admins")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Admin accounts are unavailable."},
        )

    def test_other_superadmin_writes_remain_unavailable(self):
        response = self.client.post("/super_admin/admins/1/reset")

        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
