import json
import re
import unittest

from app import app as flask_app
from ui_preview import configure_fixture_preview
import ui_preview


ROLE_PREVIEWS = {
    "Student": ("/Dashboard", "Ava"),
    "Admin": ("/admin_dashboard", "Admin Dashboard"),
    "Teacher": ("/teacherdashboard", "Teacher Dashboard"),
    "SuperAdmin": ("/super_admin/dashboard", "Super Admin Dashboard"),
}


class FixturePreviewTests(unittest.TestCase):
    def setUp(self):
        self.original_view_functions = flask_app.view_functions.copy()
        self.original_auth_enabled = flask_app.config.get(
            "AUTH_LOGIN_ENABLED", False
        )
        self.original_testing = flask_app.config.get("TESTING", False)
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        self.original_before_request = {
            key: list(callbacks)
            for key, callbacks in flask_app.before_request_funcs.items()
        }
        configure_fixture_preview()

    def tearDown(self):
        flask_app.view_functions.clear()
        flask_app.view_functions.update(self.original_view_functions)
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        flask_app.config["TESTING"] = self.original_testing
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider
        flask_app.before_request_funcs.clear()
        flask_app.before_request_funcs.update(self.original_before_request)

    def test_login_preview_serves_the_react_host_before_role_selection(self):
        response = flask_app.test_client().get("/login")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("<title>iCare Daycare | Login</title>", html)
        self.assertIn('<body class="login-page">', html)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn('name="csrf-token"', html)
        self.assertIn('href="/static/css/login.css"', html)
        self.assertIn("/src/main.jsx", html)

    def test_role_previews_render_their_fixture_dashboard(self):
        for role, (path, expected_text) in ROLE_PREVIEWS.items():
            with self.subTest(role=role):
                client = flask_app.test_client()
                selected = client.get(
                    f"/login?preview_role={role}", follow_redirects=True
                )

                self.assertEqual(selected.status_code, 200)
                self.assertIn(expected_text, selected.get_data(as_text=True))
                self.assertEqual(selected.request.path, path)

    def test_teacher_dashboard_preview_serves_the_react_page_shell(self):
        client = flask_app.test_client()
        response = client.get(
            "/login?preview_role=Teacher", follow_redirects=True
        )
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.request.path, "/teacherdashboard")
        self.assertIn(
            "<title>Teacher Dashboard | iCare Daycare</title>",
            html,
        )
        self.assertIn(
            '<body class="teacher-portal role-shell">',
            html,
        )
        self.assertIn('<div id="root"></div>', html)

    def test_student_dashboard_preview_serves_only_the_safe_fixture_record(self):
        client = flask_app.test_client()
        response = client.get(
            "/login?preview_role=Student", follow_redirects=True
        )
        html = response.get_data(as_text=True)
        preview_match = re.search(
            r'<script id="icare-preview-data" type="application/json">'
            r'(.*?)</script>',
            html,
            re.DOTALL,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.request.path, "/Dashboard")
        self.assertIn(
            "<title>Student Dashboard | iCare Daycare</title>",
            html,
        )
        self.assertIn(
            '<body class="student-portal role-shell">',
            html,
        )
        self.assertIn('<div id="root"></div>', html)
        self.assertIsNotNone(preview_match)
        self.assertEqual(
            json.loads(preview_match.group(1)),
            {
                "page": "student-dashboard",
                "readState": "ready",
                "student": {
                    "first_name": "Ava",
                    "last_name": "Reyes",
                },
            },
        )
        self.assertNotIn("family_contact", html)
        self.assertNotIn("guardian", html.casefold())

    def test_student_dashboard_preview_retains_empty_and_error_states(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Student")

        for state in ("empty", "error"):
            with self.subTest(state=state):
                response = client.get(
                    f"/Dashboard?preview_state={state}"
                )
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    response.get_data(as_text=True),
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIsNotNone(preview_match)
                self.assertEqual(
                    json.loads(preview_match.group(1)),
                    {
                        "page": "student-dashboard",
                        "readState": state,
                        "student": None,
                    },
                )

    def test_student_dashboard_preview_keeps_role_authorization(self):
        self.assertEqual(flask_app.test_client().get("/Dashboard").status_code, 302)

        student = flask_app.test_client()
        student.get("/login?preview_role=Student")
        self.assertEqual(student.get("/Dashboard").status_code, 200)

        for role in ("Admin", "Teacher", "SuperAdmin"):
            with self.subTest(role=role):
                client = flask_app.test_client()
                client.get(f"/login?preview_role={role}")
                self.assertEqual(client.get("/Dashboard").status_code, 403)

    def test_teacher_roster_and_detail_preview_use_allowlisted_local_fixtures(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Teacher")

        student_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        for path, expected_title, expected_page, record_key in (
            (
                "/teacher/students",
                "Assigned Students | iCare Daycare",
                "teacher-students",
                "students",
            ),
            (
                f"/teacher/view_student/{student_id}",
                "Student Details | iCare Daycare",
                "teacher-student-detail",
                "student",
            ),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                html = response.get_data(as_text=True)
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    html,
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"<title>{expected_title}</title>", html)
                self.assertIn('<div id="root"></div>', html)
                self.assertIsNotNone(preview_match)
                preview_data = json.loads(preview_match.group(1))
                self.assertEqual(preview_data["page"], expected_page)

                records = preview_data[record_key]
                if record_key == "students":
                    self.assertEqual(len(records), 1)
                    record = records[0]
                else:
                    record = records
                self.assertEqual(
                    set(record),
                    {"id", "first_name", "last_name", "created_at"},
                )
                self.assertEqual(record["id"], student_id)
                self.assertNotIn("family_contact", str(preview_data))
                self.assertNotIn("fixture-only-secret", html)

    def test_teacher_calendar_fixture_overrides_its_production_read_handler(self):
        self.assertEqual(
            flask_app.view_functions["teacher_attendance_calendar"],
            ui_preview.teacher_attendance_calendar_preview,
        )

    def test_teacher_attendance_date_fixture_overrides_its_production_read_handler(self):
        self.assertEqual(
            flask_app.view_functions["teacher_attendance_date"],
            ui_preview.teacher_attendance_date_preview,
        )

    def test_teacher_unavailable_fixtures_override_reports_and_progress_routes(self):
        self.assertEqual(
            flask_app.view_functions["teacher_Reports"],
            ui_preview.teacher_reports_preview,
        )
        self.assertEqual(
            flask_app.view_functions["teacher_Progress"],
            ui_preview.teacher_progress_preview,
        )

    def test_teacher_attendance_calendar_preview_uses_local_month_fixtures(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Teacher")

        for path, expected_month, expected_year, expected_count in (
            ("/teacher/attendance/calendar", 10, 2026, 31),
            ("/teacher/attendance/calendar?month=1&year=2026", 1, 2026, 31),
            ("/teacher/attendance/calendar?month=12&year=2026", 12, 2026, 31),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                html = response.get_data(as_text=True)
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    html,
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIsNotNone(preview_match)
                preview_data = json.loads(preview_match.group(1))
                self.assertEqual(
                    preview_data["page"],
                    "teacher-attendance-calendar",
                )
                self.assertEqual(
                    set(preview_data),
                    {"page", "month", "monthName", "year", "weeks"},
                )
                self.assertEqual(preview_data["month"], expected_month)
                self.assertEqual(preview_data["year"], expected_year)
                dates = [
                    cell["date"]
                    for week in preview_data["weeks"]
                    for cell in week
                    if cell
                ]
                self.assertEqual(len(dates), expected_count)
                self.assertEqual(
                    dates[0],
                    f"{expected_year}-{expected_month:02d}-01",
                )

        self.assertEqual(
            client.get(
                "/teacher/attendance/calendar?month=13&year=2026"
            ).status_code,
            400,
        )
        self.assertEqual(
            client.post("/teacher/attendance/calendar").status_code,
            503,
        )

    def test_teacher_attendance_date_preview_uses_allowlisted_local_records(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Teacher")

        response = client.get("/teacher/attendance/2026-10-01")
        html = response.get_data(as_text=True)
        preview_match = re.search(
            r'<script id="icare-preview-data" type="application/json">'
            r'(.*?)</script>',
            html,
            re.DOTALL,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(preview_match)
        preview_data = json.loads(preview_match.group(1))
        self.assertEqual(
            preview_data,
            {
                "page": "teacher-attendance-date",
                "date": "2026-10-01",
                "students": [
                    {
                        "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                        "first_name": "Ava",
                        "last_name": "Reyes",
                        "attendance_status": "Present",
                    }
                ],
                "savedAttendance": [
                    {
                        "student": {
                            "first_name": "Ava",
                            "last_name": "Reyes",
                        },
                        "status": "Present",
                        "recorded_at": "2026-10-01T08:30:00+08:00",
                    }
                ],
            },
        )
        self.assertNotIn("family_contact", str(preview_data))
        self.assertNotIn("fixture-only-secret", html)

        empty_day = client.get("/teacher/attendance/2026-10-02")
        empty_data_match = re.search(
            r'<script id="icare-preview-data" type="application/json">'
            r'(.*?)</script>',
            empty_day.get_data(as_text=True),
            re.DOTALL,
        )
        self.assertEqual(empty_day.status_code, 200)
        self.assertEqual(
            json.loads(empty_data_match.group(1))["students"],
            [],
        )
        self.assertEqual(
            client.get("/teacher/attendance/2026-02-30").status_code,
            400,
        )
        self.assertEqual(
            client.post("/teacher/attendance/2026-10-01").status_code,
            503,
        )

    def test_teacher_reports_and_progress_preview_keep_unavailable_reads(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Teacher")

        for path in ("/teacher/reports", "/teacher_Progress"):
            with self.subTest(path=path):
                response = client.get(path)
                html = response.get_data(as_text=True)

                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    "<title>Page Unavailable | iCare Daycare</title>",
                    html,
                )
                self.assertIn(
                    '<body class="teacher-portal role-shell">',
                    html,
                )
                self.assertIn('<div id="root"></div>', html)
                self.assertNotIn(
                    'id="icare-preview-data"',
                    html,
                )

        self.assertEqual(
            client.post("/teacher/reports", data={}).status_code,
            503,
        )

    def test_teacher_student_detail_fixture_uses_an_empty_state_for_unknown_ids(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Teacher")

        response = client.get(
            "/teacher/view_student/bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        )
        preview_match = re.search(
            r'<script id="icare-preview-data" type="application/json">'
            r'(.*?)</script>',
            response.get_data(as_text=True),
            re.DOTALL,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(preview_match)
        preview_data = json.loads(preview_match.group(1))
        self.assertEqual(preview_data["page"], "teacher-student-detail")
        self.assertIsNone(preview_data["student"])

    def test_teacher_fixture_routes_keep_login_and_role_authorization(self):
        anonymous = flask_app.test_client()
        for path in (
            "/teacher/students",
            "/teacher/attendance/calendar",
            "/teacher/attendance/2026-10-01",
            "/teacher/reports",
            "/teacher_Progress",
        ):
            with self.subTest(role="anonymous", path=path):
                self.assertEqual(anonymous.get(path).status_code, 302)

        student = flask_app.test_client()
        student.get("/login?preview_role=Student")
        for path in (
            "/teacher/students",
            "/teacher/attendance/calendar",
            "/teacher/attendance/2026-10-01",
            "/teacher/reports",
            "/teacher_Progress",
        ):
            with self.subTest(role="student", path=path):
                self.assertEqual(student.get(path).status_code, 403)

        teacher = flask_app.test_client()
        teacher.get("/login?preview_role=Teacher")
        for path in (
            "/teacher/students",
            "/teacher/attendance/calendar",
            "/teacher/attendance/2026-10-01",
            "/teacher/reports",
            "/teacher_Progress",
        ):
            with self.subTest(role="teacher", path=path):
                self.assertEqual(teacher.get(path).status_code, 200)

    def test_superadmin_preview_passes_fixtures_only_in_the_preview_data_block(self):
        response = flask_app.test_client().get(
            "/login?preview_role=SuperAdmin", follow_redirects=True
        )
        html = response.get_data(as_text=True)
        preview_match = re.search(
            r'<script id="icare-preview-data" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(preview_match)
        preview_data = json.loads(preview_match.group(1))
        self.assertEqual(preview_data["page"], "superadmin-dashboard")
        self.assertEqual(preview_data["metrics"]["admins"], 1)
        self.assertEqual(
            preview_data["recentActivities"][0]["details"],
            "New student enrolled",
        )
        self.assertNotIn("Demo preview: sample values, not live records", html)
        self.assertIn('<div id="root"></div>', html)

    def test_superadmin_teacher_pages_receive_only_safe_local_fixtures(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=SuperAdmin")

        for path, expected_title in (
            ("/super_admin/teachers", "Teachers | Super Admin | iCare"),
            (
                "/superadmin/archived_teachers",
                "Archived Teachers | Super Admin | iCare",
            ),
            (
                "/superadmin/view_teacher/7",
                "Teacher information | Super Admin | iCare",
            ),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                html = response.get_data(as_text=True)
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    html,
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"<title>{expected_title}</title>", html)
                self.assertIsNotNone(preview_match)
                preview_data = json.loads(preview_match.group(1))
                self.assertEqual(preview_data["page"], "superadmin-teachers")
                self.assertEqual(
                    [record["id"] for record in preview_data["teachers"]],
                    [7],
                )
                self.assertEqual(
                    [record["id"] for record in preview_data["archivedTeachers"]],
                    [12],
                )
                self.assertNotIn("plain_password", str(preview_data))
                self.assertNotIn("fixture-only-secret", html)

    def test_admin_teacher_lists_receive_only_allowlisted_local_fixtures(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Admin")

        for (
            path,
            expected_title,
            list_key,
            expected_fields,
            expected_record,
            expected_data_fields,
        ) in (
            (
                "/admin_teachers",
                "Teachers | Admin | iCare",
                "teachers",
                {"id", "first_name", "surname", "position", "status"},
                {
                    "id": 7,
                    "first_name": "Ana",
                    "surname": "Santos",
                    "position": "Lead Teacher",
                    "status": "Active",
                },
                {"page", "teachers"},
            ),
            (
                "/admin/archived_teachers",
                "Archived Teachers | Admin | iCare",
                "archivedTeachers",
                {"id", "first_name", "surname", "position"},
                {
                    "id": 12,
                    "first_name": "Luis",
                    "surname": "Rivera",
                    "position": "Teacher",
                },
                {"page", "archivedTeachers"},
            ),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                html = response.get_data(as_text=True)
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    html,
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"<title>{expected_title}</title>", html)
                self.assertIsNotNone(preview_match)
                preview_data = json.loads(preview_match.group(1))
                self.assertEqual(preview_data["page"], "admin-teachers")
                self.assertEqual(set(preview_data), expected_data_fields)
                self.assertEqual(
                    set(preview_data[list_key][0]),
                    expected_fields,
                )
                self.assertEqual(
                    preview_data[list_key][0],
                    expected_record,
                )
                self.assertNotIn("plain_password", str(preview_data))
                self.assertNotIn("fixture-only-secret", html)
                self.assertNotIn("fixture-only-archived-secret", html)

    def test_admin_teacher_detail_receives_one_allowlisted_fixture_or_not_found(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=Admin")

        expected_teacher_fields = {
            "id",
            "first_name",
            "middle_name",
            "surname",
            "username",
            "position",
            "status",
            "age",
            "birth_date",
            "gender",
            "mobile_number",
            "email",
            "barangay",
            "street_address",
        }
        for path, expected_title, expected_id in (
            ("/view_teacher/7", "Teacher Profile | Admin | iCare", 7),
            ("/view_teacher/12", "Teacher Profile | Admin | iCare", 12),
            ("/view_teacher/999", "Teacher Profile | Admin | iCare", None),
        ):
            with self.subTest(path=path):
                response = client.get(path)
                html = response.get_data(as_text=True)
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    html,
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"<title>{expected_title}</title>", html)
                self.assertIn('<div id="root"></div>', html)
                self.assertIsNotNone(preview_match)
                preview_data = json.loads(preview_match.group(1))
                self.assertEqual(preview_data["page"], "admin-teachers")
                self.assertEqual(set(preview_data), {"page", "teacherDetail"})

                teacher_detail = preview_data["teacherDetail"]
                if expected_id is None:
                    self.assertIsNone(teacher_detail)
                    self.assertNotIn("Ana", html)
                    self.assertNotIn("Luis", html)
                else:
                    self.assertEqual(set(teacher_detail), expected_teacher_fields)
                    self.assertEqual(teacher_detail["id"], expected_id)
                    self.assertNotIn("plain_password", str(teacher_detail))

                self.assertNotIn("fixture-only-secret", html)
                self.assertNotIn("fixture-only-archived-secret", html)

    def test_superadmin_student_pages_receive_only_safe_local_fixtures(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=SuperAdmin")

        for path, expected_title in (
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
                response = client.get(path)
                html = response.get_data(as_text=True)
                preview_match = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r'(.*?)</script>',
                    html,
                    re.DOTALL,
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"<title>{expected_title}</title>", html)
                self.assertIsNotNone(preview_match)
                preview_data = json.loads(preview_match.group(1))
                self.assertEqual(preview_data["page"], "superadmin-students")
                self.assertEqual(
                    [record["id"] for record in preview_data["students"]],
                    [24],
                )
                self.assertEqual(preview_data["archivedStudents"], [])
                self.assertEqual(
                    preview_data["students"][0]["enrollment"]["mother_first_name"],
                    "Lina",
                )
                self.assertNotIn("plain_password", str(preview_data))
                self.assertNotIn("fixture-only-secret", html)

    def test_preview_keeps_the_production_authorization_hooks(self):
        self.assertEqual(
            flask_app.before_request_funcs, self.original_before_request
        )
        self.assertTrue(
            any(
                callback.__name__ == "enforce_route_authorization"
                for callback in flask_app.before_request_funcs[None]
            )
        )

        anonymous = flask_app.test_client().get("/admin_dashboard")
        self.assertEqual(anonymous.status_code, 302)

        student = flask_app.test_client()
        student.get("/login?preview_role=Student")
        denied = student.get("/admin_dashboard")
        self.assertEqual(denied.status_code, 403)

    def test_fixture_preview_rejects_unknown_roles_and_unavailable_writes(self):
        client = flask_app.test_client()

        self.assertEqual(
            client.get("/login?preview_role=Owner").status_code, 404
        )
        self.assertEqual(client.get("/Dashboard").status_code, 302)
        avatar = client.get("/static/uploads/default.png")
        try:
            self.assertEqual(avatar.status_code, 200)
        finally:
            avatar.close()

        client.get("/login?preview_role=Admin")
        self.assertEqual(client.post("/login", data={}).status_code, 503)
        self.assertEqual(client.post("/save_teacher", data={}).status_code, 503)
        self.assertEqual(client.post("/edit_teacher/7", data={}).status_code, 503)

    def test_student_preview_pages_do_not_enable_student_writes(self):
        client = flask_app.test_client()
        client.get("/login?preview_role=SuperAdmin")

        for path in (
            "/superadmin/students/24/archive",
            "/super_admin/students/24/toggle_graduated",
            "/superadmin_delete_student/24",
        ):
            with self.subTest(path=path):
                response = client.post(path, data={})
                self.assertEqual(response.status_code, 503)

    def test_superadmin_registration_preview_is_protected_and_does_not_write(self):
        anonymous = flask_app.test_client().get("/super_admin/admins/register")
        self.assertEqual(anonymous.status_code, 302)

        admin = flask_app.test_client()
        admin.get("/login?preview_role=Admin")
        self.assertEqual(admin.get("/super_admin/admins/register").status_code, 403)

        superadmin = flask_app.test_client()
        page = superadmin.get(
            "/login?preview_role=SuperAdmin", follow_redirects=True
        )
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.request.path, "/super_admin/dashboard")

        registration = superadmin.get(
            "/login?preview_role=SuperAdmin-registration",
            follow_redirects=True,
        )
        self.assertEqual(registration.status_code, 200)
        self.assertEqual(registration.request.path, "/super_admin/admins/register")
        registration_html = registration.get_data(as_text=True)
        self.assertIn('<div id="root"></div>', registration_html)
        self.assertIn("/src/main.jsx", registration_html)
        self.assertNotIn('id="registration-preview-form"', registration_html)
        self.assertNotIn('name="password"', registration_html)
        self.assertEqual(superadmin.post("/super_admin/admins/add", data={}).status_code, 503)


if __name__ == "__main__":
    unittest.main()
