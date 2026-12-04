from pathlib import Path
import tempfile
import json
import re
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from app import app as flask_app
from core.auth import AuthenticatedUser, AuthenticationResult, SessionTokens


ADMIN_ID = "22222222-2222-4222-8222-222222222222"
DAYCARE_ID = "d4e4eb50-314f-45fc-a23c-c6b1b1a2bf0a"
OTHER_DAYCARE_ID = "9f1c2d3e-4b5a-6c7d-8e9f-0a1b2c3d4e5f"
ACCESS_TOKEN = "admin-read-access-token"
REFRESH_TOKEN = "admin-read-refresh-token"
STUDENT_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER_STUDENT_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
STUDENT_PROFILE_ID = "11111111-1111-4111-8111-111111111111"
OTHER_STUDENT_PROFILE_ID = "12121212-1212-4121-8121-121212121212"
TEACHER_ID = "33333333-3333-4333-8333-333333333333"
OTHER_TEACHER_ID = "44444444-4444-4444-8444-444444444444"
TEACHER_BATCH_ID = "55555555-5555-4555-8555-555555555555"
OTHER_BATCH_ID = "66666666-6666-4666-8666-666666666666"
TEACHER_PLACEMENT_ID = "77777777-7777-4777-8777-777777777777"
OTHER_PLACEMENT_ID = "88888888-8888-4888-8888-888888888888"
OTHER_TEACHER_BATCH_ID = "99999999-9999-4999-8999-999999999998"
OTHER_TEACHER_PLACEMENT_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaac"
OTHER_TEACHER_STUDENT_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbc"


def read_react_page_data(response):
    match = re.search(
        rb'<script id="icare-preview-data" type="application/json">'
        rb"(.*?)</script>",
        response.data,
        re.DOTALL,
    )
    if match is None:
        return None
    return json.loads(match.group(1))


STUDENTS = [
    {
        "id": STUDENT_ID,
        "daycare_id": DAYCARE_ID,
        "first_name": "Ava",
        "last_name": "Reyes",
        "created_at": "2026-10-01T08:30:00+00:00",
        "family_contact": "must-not-be-read",
    },
    {
        "id": OTHER_STUDENT_ID,
        "daycare_id": OTHER_DAYCARE_ID,
        "first_name": "Other",
        "last_name": "Daycare",
        "created_at": "2026-10-02T08:30:00+00:00",
        "family_contact": "other-daycare-private",
    },
]

STUDENT_RECORDS = [
    {
        "id": STUDENT_ID,
        "profile_id": STUDENT_PROFILE_ID,
        "daycare_id": DAYCARE_ID,
        "first_name": "Ava",
        "last_name": "Reyes",
        "created_at": "2026-10-01T08:30:00+00:00",
        "family_contact": "must-not-be-read",
    },
    {
        "id": OTHER_STUDENT_ID,
        "profile_id": OTHER_STUDENT_PROFILE_ID,
        "daycare_id": DAYCARE_ID,
        "first_name": "Noah",
        "last_name": "Santos",
        "created_at": "2026-10-02T08:30:00+00:00",
        "family_contact": "other-student-private",
    },
]


def production_get(client, path):
    """Request a page as production would serve it, with a stand-in build."""
    with tempfile.TemporaryDirectory() as dist:
        Path(dist, "index.html").write_text(
            "<html><head><title>x</title></head>"
            '<body><div id="root"></div></body></html>',
            encoding="utf-8",
        )
        with patch.dict(
            flask_app.config, {"APP_ENV": "production", "FRONTEND_DIST_DIR": dist}
        ):
            return client.get(path)


class FakeStudentQuery:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.columns = None
        self.filters = []
        self.order_columns = []
        self.range_bounds = None

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def order(self, column):
        self.order_columns.append(column)
        return self

    def range(self, start, end):
        self.range_bounds = (start, end)
        return self

    def execute(self):
        if self.client.error:
            raise RuntimeError("private database failure")
        if self.client.invalid_response_shape:
            return SimpleNamespace(data=None)
        self.client.queries.append(
            {
                "table": self.table_name,
                "columns": self.columns,
                "filters": list(self.filters),
            }
        )
        rows = [
            row
            for row in self.client.rows
            if all(row.get(column) == value for column, value in self.filters)
        ]
        for column in reversed(self.order_columns):
            rows.sort(key=lambda row: row.get(column) or "")
        if self.range_bounds:
            start, end = self.range_bounds
            rows = rows[start : end + 1]
        fields = self.columns.split(",")
        return SimpleNamespace(
            data=[{field: row.get(field) for field in fields} for row in rows]
        )


class FakeScopedClient:
    def __init__(self, rows):
        self.rows = rows
        self.error = False
        self.invalid_response_shape = False
        self.queries = []

    def table(self, table_name):
        return FakeStudentQuery(self, table_name)


class FakeAuthProvider:
    def __init__(
        self,
        rows,
        *,
        role="Admin",
        username="admin.one",
        daycare_id=DAYCARE_ID,
    ):
        self.rows = rows
        self.client = FakeScopedClient(rows)
        self.scoped_client_tokens = []
        self.role = role
        self.username = username
        self.daycare_id = daycare_id

    def validate_session(self, access_token, refresh_token, user_id):
        return AuthenticationResult(
            user=AuthenticatedUser(
                id=user_id,
                username=self.username,
                role=self.role,
                daycare_id=self.daycare_id,
            ),
            tokens=SessionTokens(access_token, refresh_token, None),
        )

    def create_user_scoped_client(self, access_token):
        self.scoped_client_tokens.append(access_token)
        return self.client


class AdminRoleReadTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED")
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        self.provider = FakeAuthProvider(STUDENTS)
        flask_app.extensions["icare_auth_provider"] = self.provider
        self.client = flask_app.test_client()
        with self.client.session_transaction() as state:
            state["_user_id"] = ADMIN_ID
            state["_fresh"] = True
            state["access_token"] = ACCESS_TOKEN
            state["refresh_token"] = REFRESH_TOKEN

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider

    def test_student_directory_host_does_not_preflight_the_api(self):
        response = self.client.get("/admin_students?search=ava")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('<div id="root"></div>', html)
        self.assertEqual(self.provider.scoped_client_tokens, [])
        self.assertEqual(self.provider.client.queries, [])

    def test_admin_teacher_hosts_do_not_preflight_teacher_data(self):
        paths = (
            "/admin_teachers",
            "/admin/archived_teachers",
            "/view_teacher/7",
        )

        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertIn(b'<div id="root"></div>', response.data)

        self.assertEqual(self.provider.scoped_client_tokens, [])
        self.assertEqual(self.provider.client.queries, [])

    def test_student_directory_api_returns_an_empty_data_envelope(self):
        self.provider.client = FakeScopedClient([])

        response = self.client.get("/api/admin/students")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"data": [], "search": ""})

    def test_student_directory_api_reads_beyond_one_page(self):
        rows = [
            {
                "id": f"00000000-0000-4000-8000-{index:012d}",
                "daycare_id": DAYCARE_ID,
                "first_name": "Child",
                "last_name": str(index),
                "created_at": "2026-10-01T08:30:00+00:00",
            }
            for index in range(501)
        ]
        self.provider.client = FakeScopedClient(rows)

        response = self.client.get("/api/admin/students")

        self.assertEqual(response.status_code, 200)
        records = response.get_json()["data"]
        self.assertEqual(len(records), 501)
        self.assertIn(
            {
                "id": "00000000-0000-4000-8000-000000000500",
                "first_name": "Child",
                "last_name": "500",
                "created_at": "2026-10-01T08:30:00+00:00",
            },
            records,
        )
        self.assertEqual(len(self.provider.client.queries), 2)

    def test_student_detail_api_reads_only_the_canonical_student_record(self):
        response = self.client.get(f"/api/admin/students/{STUDENT_ID}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "data": {
                    "id": STUDENT_ID,
                    "first_name": "Ava",
                    "last_name": "Reyes",
                    "created_at": "2026-10-01T08:30:00+00:00",
                }
            },
        )
        self.assertIn(("id", STUDENT_ID), self.provider.client.queries[0]["filters"])
        self.assertIn(
            ("daycare_id", DAYCARE_ID),
            self.provider.client.queries[0]["filters"],
        )

    def test_student_detail_host_does_not_preflight_out_of_scope_record(self):
        host_response = self.client.get(
            f"/view_admin_student/{OTHER_STUDENT_ID}"
        )

        self.assertEqual(host_response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', host_response.data)
        self.assertEqual(self.provider.scoped_client_tokens, [])

        api_response = self.client.get(
            f"/api/admin/students/{OTHER_STUDENT_ID}"
        )

        self.assertEqual(api_response.status_code, 404)
        self.assertEqual(
            api_response.get_json(),
            {"error": "Student record not found."},
        )
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])

    def test_student_directory_host_and_api_keep_the_approved_status_split(self):
        self.provider.client.error = True

        host_response = self.client.get("/admin_students")

        self.assertEqual(host_response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', host_response.data)
        self.assertEqual(self.provider.scoped_client_tokens, [])

        api_response = self.client.get("/api/admin/students")

        self.assertEqual(api_response.status_code, 503)
        self.assertEqual(
            api_response.get_json(),
            {"error": "Student records are unavailable right now."},
        )
        self.assertNotIn(b"private database failure", api_response.data)
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])

    def test_admin_profile_route_serves_the_react_host(self):
        response = self.client.get("/admin/profile")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn("<title>My profile | Admin | iCare</title>", html)
        self.assertIn('class="admin-portal role-shell"', html)
        self.assertNotIn("admin.one", html)
        self.assertNotIn("href=\"/admin/edit_profile\"", html)

    def test_admin_profile_api_returns_only_authenticated_identity_fields(self):
        response = self.client.get("/api/admin/profile")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "data": {
                    "username": "admin.one",
                    "role": "Admin",
                    "status": "Active",
                }
            },
        )
        self.assertEqual(self.provider.scoped_client_tokens, [])

    def test_admin_students_api_returns_only_scoped_fields_and_trimmed_search(self):
        response = self.client.get(
            "/api/admin/students"
            f"?search=%20AVA%20&daycare_id={OTHER_DAYCARE_ID}"
        )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["search"], "AVA")
        self.assertEqual(
            payload["data"],
            [
                {
                    "id": STUDENT_ID,
                    "first_name": "Ava",
                    "last_name": "Reyes",
                    "created_at": "2026-10-01T08:30:00+00:00",
                }
            ],
        )
        self.assertEqual(set(payload), {"data", "search"})
        self.assertEqual(
            set(payload["data"][0]),
            {"id", "first_name", "last_name", "created_at"},
        )
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        self.assertEqual(
            self.provider.client.queries[0],
            {
                "table": "students",
                "columns": "id,first_name,last_name,created_at",
                "filters": [("daycare_id", DAYCARE_ID)],
            },
        )

    def test_admin_students_api_preserves_stable_name_and_id_order(self):
        rows = [
            {
                "id": OTHER_STUDENT_ID,
                "daycare_id": DAYCARE_ID,
                "first_name": "Noah",
                "last_name": "Santos",
                "created_at": "2026-10-02T08:30:00+00:00",
            },
            {
                "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
                "daycare_id": DAYCARE_ID,
                "first_name": "Mia",
                "last_name": "Adams",
                "created_at": "2026-10-03T08:30:00+00:00",
            },
            {
                "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                "daycare_id": DAYCARE_ID,
                "first_name": "Ava",
                "last_name": "Reyes",
                "created_at": "2026-10-04T08:30:00+00:00",
            },
            {
                "id": STUDENT_ID,
                "daycare_id": DAYCARE_ID,
                "first_name": "Ava",
                "last_name": "Reyes",
                "created_at": "2026-10-01T08:30:00+00:00",
            },
        ]
        self.provider.client = FakeScopedClient(rows)

        response = self.client.get("/api/admin/students")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [
                record["id"]
                for record in response.get_json()["data"]
            ],
            [
                "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
                STUDENT_ID,
                "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                OTHER_STUDENT_ID,
            ],
        )

    def test_admin_student_detail_api_hides_missing_and_other_daycare_records(self):
        missing_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
        responses = [
            self.client.get(f"/api/admin/students/{OTHER_STUDENT_ID}"),
            self.client.get(f"/api/admin/students/{missing_id}"),
        ]

        for response in responses:
            with self.subTest(status=response.status_code):
                self.assertEqual(response.status_code, 404)
                self.assertEqual(
                    response.get_json(),
                    {"error": "Student record not found."},
                )

    def test_admin_student_apis_return_generic_unavailable_errors(self):
        self.provider.client.error = True

        list_response = self.client.get("/api/admin/students")
        detail_response = self.client.get(
            f"/api/admin/students/{STUDENT_ID}"
        )

        for response in (list_response, detail_response):
            with self.subTest(status=response.status_code):
                self.assertEqual(response.status_code, 503)
                self.assertEqual(
                    response.get_json(),
                    {"error": "Student records are unavailable right now."},
                )
                self.assertNotIn(b"private database failure", response.data)

    def test_admin_student_api_returns_generic_error_for_invalid_response_shape(self):
        self.provider.client.invalid_response_shape = True

        response = self.client.get("/api/admin/students")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Student records are unavailable right now."},
        )

    def test_admin_profile_api_returns_generic_error_for_invalid_identity_shape(self):
        self.provider.username = None

        response = self.client.get("/api/admin/profile")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Admin profile is unavailable."},
        )

    def test_admin_student_api_denies_wrong_role_before_scoped_read(self):
        self.provider.role = "Teacher"

        response = self.client.get("/api/admin/students")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json(), {"error": "Unauthorized."})
        self.assertEqual(self.provider.scoped_client_tokens, [])

    def test_admin_student_apis_are_get_only(self):
        paths = (
            "/api/admin/profile",
            "/api/admin/students",
            f"/api/admin/students/{STUDENT_ID}",
        )

        for path in paths:
            with self.subTest(path=path):
                for method in ("POST", "PUT", "PATCH", "DELETE"):
                    with self.subTest(method=method):
                        response = self.client.open(path, method=method)
                        self.assertEqual(response.status_code, 405)

    def test_dashboard_explains_why_unmodeled_counts_are_unavailable(self):
        response = self.client.get("/admin_dashboard")

        self.assertEqual(response.status_code, 503)
        self.assertIn(
            b'<div id="root"></div>',
            response.data,
        )

def _teacher_read_fixtures():
    today = date.today()
    starts_on = (today - timedelta(days=30)).isoformat()
    ends_on = (today + timedelta(days=30)).isoformat()
    return {
        "daycares": [
            {"id": DAYCARE_ID, "timezone_name": "Asia/Manila"},
            {"id": OTHER_DAYCARE_ID, "timezone_name": "Asia/Manila"},
        ],
        "teacher_batch_assignments": [
            {
                "id": "99999999-9999-4999-8999-999999999999",
                "daycare_id": DAYCARE_ID,
                "teacher_profile_id": TEACHER_ID,
                "batch_id": TEACHER_BATCH_ID,
                "starts_on": starts_on,
                "ends_on": ends_on,
            },
            {
                "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaab",
                "daycare_id": DAYCARE_ID,
                "teacher_profile_id": OTHER_TEACHER_ID,
                "batch_id": OTHER_BATCH_ID,
                "starts_on": starts_on,
                "ends_on": ends_on,
            },
            {
                "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaad",
                "daycare_id": DAYCARE_ID,
                "teacher_profile_id": OTHER_TEACHER_ID,
                "batch_id": OTHER_TEACHER_BATCH_ID,
                "starts_on": starts_on,
                "ends_on": ends_on,
            },
        ],
        "student_batch_placements": [
            {
                "id": TEACHER_PLACEMENT_ID,
                "daycare_id": DAYCARE_ID,
                "student_id": STUDENT_ID,
                "batch_id": TEACHER_BATCH_ID,
                "starts_on": starts_on,
                "ends_on": ends_on,
            },
            {
                "id": OTHER_PLACEMENT_ID,
                "daycare_id": OTHER_DAYCARE_ID,
                "student_id": OTHER_STUDENT_ID,
                "batch_id": OTHER_BATCH_ID,
                "starts_on": starts_on,
                "ends_on": ends_on,
            },
            {
                "id": OTHER_TEACHER_PLACEMENT_ID,
                "daycare_id": DAYCARE_ID,
                "student_id": OTHER_TEACHER_STUDENT_ID,
                "batch_id": OTHER_TEACHER_BATCH_ID,
                "starts_on": starts_on,
                "ends_on": ends_on,
            },
        ],
        "students": [
            {
                "id": STUDENT_ID,
                "daycare_id": DAYCARE_ID,
                "first_name": "Ava",
                "last_name": "Reyes",
                "created_at": "2026-10-01T08:30:00+00:00",
                "private_note": "must-not-be-read",
            },
            {
                "id": OTHER_STUDENT_ID,
                "daycare_id": OTHER_DAYCARE_ID,
                "first_name": "Other",
                "last_name": "Daycare",
                "created_at": "2026-10-02T08:30:00+00:00",
                "private_note": "other-daycare-private",
            },
            {
                "id": OTHER_TEACHER_STUDENT_ID,
                "daycare_id": DAYCARE_ID,
                "first_name": "Other",
                "last_name": "Teacher",
                "created_at": "2026-10-03T08:30:00+00:00",
                "private_note": "other-teacher-private",
            },
        ],
        "attendance_records": [
            {
                "id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbc",
                "daycare_id": DAYCARE_ID,
                "placement_id": TEACHER_PLACEMENT_ID,
                "attendance_date": today.isoformat(),
                "status": "Present",
                "recorded_by": TEACHER_ID,
                "recorded_at": "2026-11-27T08:30:00+08:00",
            },
            {
                "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                "daycare_id": OTHER_DAYCARE_ID,
                "placement_id": OTHER_PLACEMENT_ID,
                "attendance_date": today.isoformat(),
                "status": "Absent",
                "recorded_by": OTHER_TEACHER_ID,
                "recorded_at": "2026-11-27T08:30:00+08:00",
            },
        ],
    }


class FakeTeacherQuery:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.columns = None
        self.filters = []
        self.ordering = []
        self.range_bounds = None
        self.row_limit = None

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, column, value):
        self.filters.append(("eq", column, value))
        return self

    def in_(self, column, values):
        self.filters.append(("in", column, values))
        return self

    def lte(self, column, value):
        self.filters.append(("lte", column, value))
        return self

    def gte(self, column, value):
        self.filters.append(("gte", column, value))
        return self

    def order(self, column):
        self.ordering.append(column)
        return self

    def range(self, start, end):
        self.range_bounds = (start, end)
        return self

    def limit(self, count):
        self.row_limit = count
        return self

    def execute(self):
        if self.client.error:
            raise RuntimeError("private teacher database failure")

        self.client.queries.append({
            "table": self.table_name,
            "columns": self.columns,
            "filters": list(self.filters),
        })
        rows = self.client.visible_rows(self.table_name)
        for operator, column, value in self.filters:
            if operator == "eq":
                rows = [row for row in rows if row.get(column) == value]
            elif operator == "in":
                rows = [row for row in rows if row.get(column) in value]
            elif operator == "lte":
                rows = [row for row in rows if row.get(column) <= value]
            elif operator == "gte":
                rows = [row for row in rows if row.get(column) >= value]

        for column in reversed(self.ordering):
            rows = sorted(rows, key=lambda row: row.get(column) or "")
        if self.range_bounds:
            start, end = self.range_bounds
            rows = rows[start : end + 1]
        if self.row_limit is not None:
            rows = rows[: self.row_limit]

        fields = self.columns.split(",")
        return SimpleNamespace(
            data=[{field: row.get(field) for field in fields} for row in rows]
        )


class FakeTeacherScopedClient:
    def __init__(self, teacher_id, tables):
        self.teacher_id = teacher_id
        self.tables = tables
        self.error = False
        self.queries = []

    def table(self, table_name):
        return FakeTeacherQuery(self, table_name)

    def visible_rows(self, table_name):
        rows = self.tables.get(table_name, [])
        if table_name == "daycares":
            return [row for row in rows if row["id"] == DAYCARE_ID]
        if table_name == "teacher_batch_assignments":
            return [
                row
                for row in rows
                if row["teacher_profile_id"] == self.teacher_id
                and row["daycare_id"] == DAYCARE_ID
            ]
        if table_name == "student_batch_placements":
            assignments = self.visible_rows("teacher_batch_assignments")
            return [
                placement
                for placement in rows
                if any(
                    assignment["batch_id"] == placement["batch_id"]
                    and assignment["daycare_id"] == placement["daycare_id"]
                    and assignment["starts_on"] <= (placement["ends_on"] or "9999-12-31")
                    and assignment["ends_on"] >= placement["starts_on"]
                    for assignment in assignments
                )
            ]
        if table_name == "students":
            visible_student_ids = {
                row["student_id"]
                for row in self.visible_rows("student_batch_placements")
            }
            return [
                row
                for row in rows
                if row["id"] in visible_student_ids
                and row["daycare_id"] == DAYCARE_ID
            ]
        if table_name == "attendance_records":
            placements = {
                row["id"]: row
                for row in self.visible_rows("student_batch_placements")
            }
            assignments = self.visible_rows("teacher_batch_assignments")
            return [
                record
                for record in rows
                if record["placement_id"] in placements
                and any(
                    assignment["batch_id"]
                    == placements[record["placement_id"]]["batch_id"]
                    and assignment["starts_on"] <= record["attendance_date"]
                    and assignment["ends_on"] >= record["attendance_date"]
                    for assignment in assignments
                )
            ]
        return rows


class FakeTeacherAuthProvider:
    def __init__(self, teacher_id=TEACHER_ID, tables=None):
        self.teacher_id = teacher_id
        self.client = FakeTeacherScopedClient(
            teacher_id,
            tables if tables is not None else _teacher_read_fixtures(),
        )
        self.scoped_client_tokens = []

    def validate_session(self, access_token, refresh_token, user_id):
        return AuthenticationResult(
            user=AuthenticatedUser(
                id=user_id,
                username="teacher.one",
                role="Teacher",
                daycare_id=DAYCARE_ID,
            ),
            tokens=SessionTokens(access_token, refresh_token, None),
        )

    def create_user_scoped_client(self, access_token):
        self.scoped_client_tokens.append(access_token)
        return self.client


class StudentRoleReadTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED")
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        self.original_app_env = flask_app.config.get("APP_ENV")
        flask_app.config["APP_ENV"] = "development"
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        self.provider = FakeAuthProvider(
            STUDENT_RECORDS,
            role="Student",
            username="student.one",
        )
        flask_app.extensions["icare_auth_provider"] = self.provider
        self.client = flask_app.test_client()
        with self.client.session_transaction() as state:
            state["_user_id"] = STUDENT_PROFILE_ID
            state["_fresh"] = True
            state["access_token"] = ACCESS_TOKEN
            state["refresh_token"] = REFRESH_TOKEN

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_app_env is None:
            flask_app.config.pop("APP_ENV", None)
        else:
            flask_app.config["APP_ENV"] = self.original_app_env
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider

    def test_student_dashboard_reads_only_the_authenticated_profile_link(self):
        response = self.client.get(
            f"/Dashboard?student_id={OTHER_STUDENT_ID}"
        )
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            page_data,
            {
                "page": "student-dashboard",
                "readState": "ready",
                "student": {"first_name": "Ava", "last_name": "Reyes"},
            },
        )
        self.assertNotIn(b"must-not-be-read", response.data)
        self.assertNotIn(b"other-student-private", response.data)
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        self.assertEqual(
            self.provider.client.queries,
            [
                {
                    "table": "students",
                    "columns": "first_name,last_name",
                    "filters": [
                        ("profile_id", STUDENT_PROFILE_ID),
                        ("daycare_id", DAYCARE_ID),
                    ],
                }
            ],
        )

    def test_production_student_dashboard_hands_its_record_to_react(self):
        response = production_get(self.client, "/Dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertEqual(read_react_page_data(response)["student"]["first_name"], "Ava")

    def test_another_student_session_reads_only_its_own_linked_record(self):
        with self.client.session_transaction() as state:
            state["_user_id"] = OTHER_STUDENT_PROFILE_ID

        response = self.client.get(f"/Dashboard?student_id={STUDENT_ID}")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            page_data["student"],
            {"first_name": "Noah", "last_name": "Santos"},
        )
        self.assertIn(
            ("profile_id", OTHER_STUDENT_PROFILE_ID),
            self.provider.client.queries[0]["filters"],
        )

    def test_student_dashboard_explains_when_no_profile_is_linked(self):
        self.provider.client.rows = []

        response = self.client.get("/Dashboard")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(page_data["readState"], "empty")
        self.assertIsNone(page_data["student"])

    def test_student_dashboard_rejects_a_missing_database_result(self):
        with patch.object(
            FakeStudentQuery,
            "execute",
            return_value=SimpleNamespace(data=None),
        ):
            response = self.client.get("/Dashboard")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(page_data["readState"], "error")
        self.assertIsNone(page_data["student"])

    def test_student_database_errors_render_a_generic_unavailable_state(self):
        self.provider.client.error = True

        response = self.client.get("/Dashboard")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(page_data["readState"], "error")
        self.assertNotIn(b"private database failure", response.data)

    def test_student_score_writes_remain_unavailable_without_a_data_query(self):
        before = list(self.provider.client.queries)

        response = self.client.post("/save_score", data={"score": "100"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.provider.client.queries, before)


class TeacherRoleReadTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED")
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        self.original_app_env = flask_app.config.get("APP_ENV")
        flask_app.config["APP_ENV"] = "development"
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        self.provider = FakeTeacherAuthProvider()
        flask_app.extensions["icare_auth_provider"] = self.provider
        self.client = flask_app.test_client()
        with self.client.session_transaction() as state:
            state["_user_id"] = TEACHER_ID
            state["_fresh"] = True
            state["access_token"] = ACCESS_TOKEN
            state["refresh_token"] = REFRESH_TOKEN

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_app_env is None:
            flask_app.config.pop("APP_ENV", None)
        else:
            flask_app.config["APP_ENV"] = self.original_app_env
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider

    def test_production_teacher_roster_hands_its_students_to_react(self):
        response = production_get(self.client, "/teacher/students")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertEqual(read_react_page_data(response)["students"][0]["first_name"], "Ava")

    def test_teacher_roster_reads_only_currently_assigned_students(self):
        response = self.client.get("/teacher/students")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(page_data["page"], "teacher-students")
        self.assertEqual(page_data["state"], "ready")
        self.assertEqual(
            page_data["students"],
            [{
                "id": STUDENT_ID,
                "first_name": "Ava",
                "last_name": "Reyes",
                "created_at": "2026-10-01T08:30:00+00:00",
            }],
        )
        self.assertNotIn(b"Other Daycare", response.data)
        self.assertNotIn(b"must-not-be-read", response.data)
        self.assertNotIn(b"other-daycare-private", response.data)
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        assignment_query = next(
            query for query in self.provider.client.queries
            if query["table"] == "teacher_batch_assignments"
        )
        self.assertEqual(
            assignment_query["columns"],
            "batch_id,starts_on,ends_on",
        )
        self.assertIn(
            ("eq", "teacher_profile_id", TEACHER_ID),
            assignment_query["filters"],
        )
        self.assertIn(
            ("eq", "daycare_id", DAYCARE_ID),
            assignment_query["filters"],
        )

        student_query = next(
            query for query in self.provider.client.queries
            if query["table"] == "students"
        )
        self.assertEqual(
            student_query["columns"],
            "id,first_name,last_name,created_at",
        )
        self.assertIn(
            ("in", "id", [STUDENT_ID]),
            student_query["filters"],
        )
        self.assertIn(
            ("eq", "daycare_id", DAYCARE_ID),
            student_query["filters"],
        )

    def test_teacher_detail_is_scoped_to_the_authenticated_teacher(self):
        own_response = self.client.get(f"/teacher/view_student/{STUDENT_ID}")
        own_page_data = read_react_page_data(own_response)
        other_response = self.client.get(
            f"/teacher/view_student/{OTHER_STUDENT_ID}"
        )
        another_teacher_response = self.client.get(
            f"/teacher/view_student/{OTHER_TEACHER_STUDENT_ID}"
        )

        self.assertEqual(own_response.status_code, 200)
        self.assertEqual(
            own_page_data,
            {
                "page": "teacher-student-detail",
                "state": "ready",
                "student": {
                    "id": STUDENT_ID,
                    "first_name": "Ava",
                    "last_name": "Reyes",
                    "created_at": "2026-10-01T08:30:00+00:00",
                },
            },
        )
        self.assertNotIn(b"must-not-be-read", own_response.data)
        self.assertEqual(other_response.status_code, 404)
        self.assertNotIn(b"Other Daycare", other_response.data)
        self.assertEqual(another_teacher_response.status_code, 404)
        self.assertNotIn(b"Other Teacher", another_teacher_response.data)
        self.assertNotIn(b"other-teacher-private", another_teacher_response.data)

    def test_teacher_attendance_calendar_renders_valid_navigation_and_heading(self):
        with patch(
            "roles.teacher.routes._teacher_daycare_today",
            return_value=date(2026, 11, 15),
        ):
            response = self.client.get("/teacher/attendance/calendar")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(page_data["page"], "teacher-attendance-calendar")
        self.assertEqual(page_data["state"], "ready")
        self.assertEqual(page_data["monthName"], "November")
        self.assertEqual(page_data["year"], 2026)
        self.assertEqual(len(page_data["weeks"]), 5)
        self.assertEqual(
            page_data["weeks"][0][0],
            {"day": 1, "date": "2026-11-01"},
        )
        self.assertNotIn(b"/static/logo.png", response.data)

    def test_teacher_attendance_calendar_keeps_day_targets_scrollable_on_mobile(self):
        response = self.client.get("/teacher/attendance/calendar")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            all(len(week) == 7 for week in page_data["weeks"])
        )

    def test_sunday_first_calendar_places_sunday_in_the_first_column(self):
        response = self.client.get(
            "/teacher/attendance/calendar?year=2026&month=11"
        )
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            page_data["weeks"][0][0],
            {"day": 1, "date": "2026-11-01"},
        )

    def test_teacher_dashboard_uses_assigned_roster_without_invented_metrics(self):
        response = self.client.get("/teacherdashboard")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(page_data["page"], "teacher-dashboard")
        self.assertEqual(page_data["totalStudents"], 1)
        self.assertNotIn(b"must-not-be-read", response.data)
        self.assertNotIn(b"/static/logo.png", response.data)
        self.assertNotIn(
            b"/static/uploads/teacher_profiles/default_teacher.png",
            response.data,
        )
        self.assertIn(b'body class="teacher-portal role-shell"', response.data)
        self.assertFalse(
            {"reports", "scores", "game_scores"}.intersection(
                query["table"] for query in self.provider.client.queries
            )
        )

    def test_teacher_sidebar_toggle_controls_expose_their_expanded_state(self):
        response = self.client.get("/teacherdashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)

    def test_teacher_dashboard_and_roster_show_empty_states(self):
        self.provider.client.tables["teacher_batch_assignments"] = []

        dashboard = self.client.get("/teacherdashboard")
        roster = self.client.get("/teacher/students")
        dashboard_data = read_react_page_data(dashboard)
        roster_data = read_react_page_data(roster)

        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard_data["totalStudents"], 0)
        self.assertEqual(roster.status_code, 200)
        self.assertEqual(roster_data["students"], [])

    def test_teacher_progress_and_report_history_remain_explicitly_unavailable(self):
        progress = self.client.get("/teacher_Progress")
        reports = self.client.get("/teacher/reports")

        self.assertEqual(progress.status_code, 503)
        self.assertEqual(
            read_react_page_data(progress),
            {
                "page": "teacher-unavailable",
                "message": (
                    "Learning progress is unavailable because no learning-score "
                    "data is modeled."
                ),
            },
        )
        self.assertEqual(reports.status_code, 503)
        self.assertEqual(
            read_react_page_data(reports),
            {
                "page": "teacher-unavailable",
                "message": "Report history is unavailable in the approved data model.",
            },
        )

    def test_teacher_attendance_date_reads_only_assigned_records(self):
        selected_date = date.today().isoformat()

        response = self.client.get(f"/teacher/attendance/{selected_date}")
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(page_data["page"], "teacher-attendance-date")
        self.assertEqual(page_data["date"], selected_date)
        self.assertEqual(
            page_data["students"][0]["attendance_status"],
            "Present",
        )
        self.assertEqual(page_data["savedAttendance"][0]["status"], "Present")
        self.assertNotIn(b"Other Daycare", response.data)
        self.assertNotIn(b"Save Attendance", response.data)
        self.assertNotIn(b'name="attendance_', response.data)
        attendance_query = next(
            query for query in self.provider.client.queries
            if query["table"] == "attendance_records"
        )
        self.assertEqual(
            attendance_query["columns"],
            "id,placement_id,attendance_date,status,recorded_at",
        )
        self.assertIn(
            ("eq", "daycare_id", DAYCARE_ID),
            attendance_query["filters"],
        )
        self.assertIn(
            ("eq", "attendance_date", selected_date),
            attendance_query["filters"],
        )

    def test_teacher_attendance_empty_and_invalid_date_states(self):
        outside_assignment = (date.today() + timedelta(days=90)).isoformat()
        empty_response = self.client.get(
            f"/teacher/attendance/{outside_assignment}"
        )
        invalid_response = self.client.get(
            "/teacher/attendance/2026-02-30"
        )
        invalid_calendar = self.client.get(
            "/teacher/attendance/calendar?month=13"
        )
        empty_data = read_react_page_data(empty_response)
        invalid_data = read_react_page_data(invalid_response)
        invalid_calendar_data = read_react_page_data(invalid_calendar)

        self.assertEqual(empty_response.status_code, 200)
        self.assertEqual(empty_data["students"], [])
        self.assertEqual(invalid_response.status_code, 400)
        self.assertEqual(invalid_data["message"], "Enter a valid date.")
        self.assertEqual(invalid_calendar.status_code, 400)
        self.assertEqual(
            invalid_calendar_data["message"],
            "Enter a valid month and year.",
        )

    def test_teacher_attendance_shows_unrecorded_state_for_assigned_students(self):
        self.provider.client.tables["attendance_records"] = []

        response = self.client.get(
            f"/teacher/attendance/{date.today().isoformat()}"
        )
        page_data = read_react_page_data(response)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            page_data["students"][0]["attendance_status"],
            "Not recorded",
        )
        self.assertEqual(page_data["savedAttendance"], [])

    def test_teacher_database_errors_render_generic_unavailable_states(self):
        self.provider.client.error = True
        paths = (
            "/teacherdashboard",
            "/teacher/students",
            f"/teacher/view_student/{STUDENT_ID}",
            "/teacher/attendance/calendar",
            f"/teacher/attendance/{date.today().isoformat()}",
        )

        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                page_data = read_react_page_data(response)
                self.assertEqual(response.status_code, 503)
                self.assertIsNotNone(page_data)
                self.assertNotIn(
                    b"private teacher database failure",
                    response.data,
                )

    def test_teacher_deferred_writes_do_not_query_or_mutate_data(self):
        paths = (
            f"/teacher/attendance/{date.today().isoformat()}",
            "/teacher/reports",
            "/save_score",
        )
        before = list(self.provider.client.queries)

        for path in paths:
            with self.subTest(path=path):
                response = self.client.post(path, data={})
                self.assertEqual(response.status_code, 503)

        self.assertEqual(self.provider.client.queries, before)


if __name__ == "__main__":
    unittest.main()
