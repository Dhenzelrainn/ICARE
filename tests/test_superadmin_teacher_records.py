import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from app import app as flask_app
from core.auth import AuthenticatedUser, AuthenticationResult, SessionTokens


ACCESS_TOKEN = "teacher-records-access-token"
REFRESH_TOKEN = "teacher-records-refresh-token"
TEACHER_ID = "11111111-1111-4111-8111-111111111111"
OTHER_TEACHER_ID = "22222222-2222-4222-8222-222222222222"
SUPERADMIN_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
ADMIN_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
TEACHER_VIEWER_ID = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
STUDENT_ID = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
TEACHER_FIELDS = {"id", "username", "role", "status", "created_at"}

TEACHER_ROW = {
    "id": TEACHER_ID,
    "username": "teacher.one",
    "role": "Teacher",
    "status": "active",
    "created_at": "2026-11-20T10:00:00+00:00",
}
ARCHIVED_TEACHER_ROW = {
    **TEACHER_ROW,
    "id": OTHER_TEACHER_ID,
    "username": "teacher.archived",
    "status": "archived",
}

IDENTITIES = {
    role: AuthenticatedUser(
        id=user_id,
        username=role.lower(),
        role=role,
        daycare_id=None if role == "SuperAdmin" else "daycare-a",
    )
    for role, user_id in (
        ("SuperAdmin", SUPERADMIN_ID),
        ("Admin", ADMIN_ID),
        ("Teacher", TEACHER_VIEWER_ID),
        ("Student", STUDENT_ID),
    )
}
IDENTITIES_BY_ID = {
    identity.id: identity for identity in IDENTITIES.values()
}


class FakeScopedClient:
    def __init__(self):
        self.rpc_calls = []
        self.response_data = []
        self.rpc_error = None

    def rpc(self, name, parameters):
        self.rpc_calls.append((name, parameters))
        if self.rpc_error is not None:
            raise self.rpc_error
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(data=self.response_data)
        )


class FakeAuthProvider:
    def __init__(self):
        self.scoped_client_tokens = []
        self.client = FakeScopedClient()

    def validate_session(self, access_token, refresh_token, user_id):
        return AuthenticationResult(
            user=IDENTITIES_BY_ID[user_id],
            tokens=SessionTokens(access_token, refresh_token, None),
        )

    def create_user_scoped_client(self, access_token):
        self.scoped_client_tokens.append(access_token)
        return self.client

    def sign_out(self, _access_token, _refresh_token):
        return None


class SuperAdminTeacherRecordsApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeAuthProvider()
        self._config_patch = patch.dict(flask_app.config, {
            "AUTH_LOGIN_ENABLED": True,
            "APP_ENV": "development",
        })
        self._extension_patch = patch.dict(flask_app.extensions, {
            "icare_auth_provider": self.provider,
        })
        self._config_patch.start()
        self._extension_patch.start()
        self.addCleanup(self._extension_patch.stop)
        self.addCleanup(self._config_patch.stop)

    def client_for(self, role="SuperAdmin"):
        client = flask_app.test_client()
        if role is not None:
            identity = IDENTITIES[role]
            with client.session_transaction() as state:
                state["_user_id"] = identity.id
                state["_fresh"] = True
                state["access_token"] = ACCESS_TOKEN
                state["refresh_token"] = REFRESH_TOKEN
        return client

    def test_list_uses_user_scoped_rpc_and_returns_the_approved_envelope(self):
        self.provider.client.response_data = [
            TEACHER_ROW,
            {**TEACHER_ROW, "status": "inactive"},
        ]

        response = self.client_for().get(
            "/api/superadmin/teachers?view=active&search=%20teacher%20&page=2"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "data": [
                    TEACHER_ROW,
                    {**TEACHER_ROW, "status": "inactive"},
                ],
                "pagination": {
                    "page": 2,
                    "pageSize": 100,
                    "hasPrevious": True,
                    "hasNext": False,
                },
                "search": "teacher",
                "view": "active",
            },
        )
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        self.assertEqual(
            self.provider.client.rpc_calls,
            [
                (
                    "superadmin_teacher_records",
                    {
                        "p_view": "active",
                        "p_search": "teacher",
                        "p_page_size": 101,
                        "p_offset": 100,
                    },
                )
            ],
        )
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_archived_list_passes_archived_view_and_returns_only_teacher_fields(self):
        self.provider.client.response_data = [ARCHIVED_TEACHER_ROW]

        response = self.client_for().get(
            "/api/superadmin/teachers?view=archived"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"], [ARCHIVED_TEACHER_ROW])
        self.assertEqual(response.get_json()["view"], "archived")
        self.assertEqual(
            set(response.get_json()["data"][0]),
            TEACHER_FIELDS,
        )
        self.assertEqual(
            self.provider.client.rpc_calls[0][1],
            {
                "p_view": "archived",
                "p_search": None,
                "p_page_size": 101,
                "p_offset": 0,
            },
        )

    def test_list_defaults_page_and_clamps_low_or_unsafe_page_numbers(self):
        client = self.client_for()

        for path, expected_page in (
            ("/api/superadmin/teachers", 1),
            ("/api/superadmin/teachers?page=0", 1),
            ("/api/superadmin/teachers?page=not-a-number", 1),
            (
                "/api/superadmin/teachers?page=999999999999999999999999",
                90_071_992_547_410,
            ),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.get_json()["pagination"]["page"],
                    expected_page,
                )

        self.assertEqual(
            [
                call[1]["p_offset"]
                for call in self.provider.client.rpc_calls
            ],
            [
                0,
                0,
                0,
                9_007_199_254_740_900,
            ],
        )

    def test_list_rejects_invalid_view_and_overlong_trimmed_search_before_rpc(self):
        client = self.client_for()

        for path, message in (
            (
                "/api/superadmin/teachers?view=all",
                "Choose active or archived teachers.",
            ),
            (
                f"/api/superadmin/teachers?search=%20{'x' * 101}%20",
                "Search usernames with 100 characters or fewer.",
            ),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.get_json(), {"error": message})

        self.assertEqual(self.provider.scoped_client_tokens, [])
        self.assertEqual(self.provider.client.rpc_calls, [])

    def test_list_uses_a_sentinel_row_for_the_next_page(self):
        self.provider.client.response_data = [
            {
                **TEACHER_ROW,
                "id": f"eeeeeeee-eeee-4eee-8eee-{index:012d}",
                "username": f"teacher.{index:03d}",
            }
            for index in range(101)
        ]

        response = self.client_for().get("/api/superadmin/teachers")

        body = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(body["data"]), 100)
        self.assertTrue(body["pagination"]["hasNext"])
        self.assertFalse(body["pagination"]["hasPrevious"])
        self.assertNotIn("total", body)

    def test_list_rejects_overbroad_or_malformed_provider_rows(self):
        invalid_rows = (
            {**TEACHER_ROW, "email": "private@example.test"},
            {**TEACHER_ROW, "id": "not-a-uuid"},
            {**TEACHER_ROW, "role": "Admin"},
            {**TEACHER_ROW, "status": "archived"},
            {**TEACHER_ROW, "created_at": "not-a-timestamp"},
        )

        for row in invalid_rows:
            with self.subTest(row=row):
                self.provider.client.response_data = [row]
                response = self.client_for().get(
                    "/api/superadmin/teachers?view=active"
                )
                self.assertEqual(response.status_code, 503)
                self.assertEqual(
                    response.get_json(),
                    {"error": "Teacher records are unavailable."},
                )

        self.provider.client.response_data = [TEACHER_ROW] * 102
        response = self.client_for().get("/api/superadmin/teachers")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Teacher records are unavailable."},
        )

    def test_list_provider_failure_is_generic(self):
        self.provider.client.rpc_error = RuntimeError(
            "sensitive database details"
        )

        response = self.client_for().get("/api/superadmin/teachers")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Teacher records are unavailable."},
        )
        self.assertNotIn(
            "sensitive database details",
            response.get_data(as_text=True),
        )

    def test_detail_returns_only_a_matching_teacher_profile(self):
        self.provider.client.response_data = [TEACHER_ROW]

        response = self.client_for().get(
            f"/api/superadmin/teachers/{TEACHER_ID}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"data": TEACHER_ROW})
        self.assertEqual(set(response.get_json()["data"]), TEACHER_FIELDS)
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        self.assertEqual(
            self.provider.client.rpc_calls,
            [
                (
                    "superadmin_teacher_record",
                    {"p_teacher_id": str(UUID(TEACHER_ID))},
                )
            ],
        )
        self.assertEqual(response.headers["Cache-Control"], "no-store")

        self.provider.client.response_data = [ARCHIVED_TEACHER_ROW]
        archived = self.client_for().get(
            f"/api/superadmin/teachers/{OTHER_TEACHER_ID}"
        )
        self.assertEqual(archived.status_code, 200)
        self.assertEqual(archived.get_json(), {"data": ARCHIVED_TEACHER_ROW})

    def test_detail_returns_not_found_for_missing_or_non_teacher_profiles(self):
        client = self.client_for()

        self.provider.client.response_data = []
        missing = client.get(f"/api/superadmin/teachers/{TEACHER_ID}")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(
            missing.get_json(),
            {"error": "Teacher record not found."},
        )

        self.provider.client.response_data = [{**TEACHER_ROW, "role": "Admin"}]
        non_teacher = client.get(
            f"/api/superadmin/teachers/{OTHER_TEACHER_ID}"
        )
        self.assertEqual(non_teacher.status_code, 404)
        self.assertEqual(
            non_teacher.get_json(),
            {"error": "Teacher record not found."},
        )

    def test_detail_rejects_multiple_or_overbroad_provider_rows(self):
        client = self.client_for()
        self.provider.client.response_data = [TEACHER_ROW, TEACHER_ROW]

        multiple = client.get(f"/api/superadmin/teachers/{TEACHER_ID}")

        self.assertEqual(multiple.status_code, 503)
        self.assertEqual(
            multiple.get_json(),
            {"error": "Teacher details are unavailable."},
        )

        self.provider.client.response_data = [
            {**TEACHER_ROW, "email": "private@example.test"}
        ]
        overbroad = client.get(f"/api/superadmin/teachers/{TEACHER_ID}")
        self.assertEqual(overbroad.status_code, 503)
        self.assertEqual(
            overbroad.get_json(),
            {"error": "Teacher details are unavailable."},
        )

        self.provider.client.response_data = [
            {**TEACHER_ROW, "id": OTHER_TEACHER_ID}
        ]
        wrong_id = client.get(f"/api/superadmin/teachers/{TEACHER_ID}")
        self.assertEqual(wrong_id.status_code, 503)
        self.assertEqual(
            wrong_id.get_json(),
            {"error": "Teacher details are unavailable."},
        )

    def test_detail_provider_failure_is_generic(self):
        self.provider.client.rpc_error = RuntimeError(
            "sensitive provider details"
        )

        response = self.client_for().get(
            f"/api/superadmin/teachers/{TEACHER_ID}"
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Teacher details are unavailable."},
        )
        self.assertNotIn(
            "sensitive provider details",
            response.get_data(as_text=True),
        )

    def test_uuid_page_route_is_protected_and_numeric_fixture_route_remains(self):
        uuid_path = f"/superadmin/view_teacher/{TEACHER_ID}"
        numeric_path = "/superadmin/view_teacher/7"

        superadmin = self.client_for()
        for path in (uuid_path, numeric_path):
            with self.subTest(path=path):
                response = superadmin.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'<div id="root"></div>', response.data)

        denied = self.client_for("Admin").get(uuid_path)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.get_data(as_text=True), "Unauthorized")

    def test_unauthenticated_and_wrong_roles_are_denied_before_provider_call(self):
        for role in (None, "Admin", "Teacher", "Student"):
            with self.subTest(role=role):
                client = self.client_for(role)
                for path in (
                    "/api/superadmin/teachers",
                    f"/api/superadmin/teachers/{TEACHER_ID}",
                ):
                    with self.subTest(path=path):
                        response = client.get(path)
                        expected_status = 401 if role is None else 403
                        self.assertEqual(response.status_code, expected_status)
                        self.assertEqual(
                            response.get_json(),
                            {
                                "error": (
                                    "Authentication required."
                                    if role is None
                                    else "Unauthorized."
                                )
                            },
                        )

        self.assertEqual(self.provider.scoped_client_tokens, [])
        self.assertEqual(self.provider.client.rpc_calls, [])


if __name__ == "__main__":
    unittest.main()
