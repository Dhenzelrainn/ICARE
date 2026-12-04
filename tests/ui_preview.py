"""Loopback-only, fixture-only UI preview. Run with ``python tests/ui_preview.py``.

This process replaces selected route handlers in memory only. It does not
change the production routes, connect to a database, or persist form writes.
It listens only on 127.0.0.1. The Super Admin preview includes the archived
Admin list at ``/superadmin/archived_admins``, Admin details at
``/superadmin/view_admin/42``, and read-only Gamified samples at
``/super_admin/gamified``.
On the local server, open ``/login?preview_role=Student``,
``/login?preview_role=Admin``, ``/login?preview_role=Teacher``, or
``/login?preview_role=SuperAdmin`` to view each fixture-backed dashboard.
"""

from pathlib import Path
import sys
from calendar import Calendar, month_name
from datetime import date
from types import SimpleNamespace

from flask import (
    abort,
    get_flashed_messages,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import login_user

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app, _react_page_response
from core.auth import (
    ROLE_HOME_ENDPOINTS,
    AuthenticationRejected,
    AuthenticatedUser,
    AuthenticationResult,
    IcareUser,
    SessionTokens,
    issue_csrf_token,
)


PREVIEW_ACCESS_TOKEN = "fixture-preview-access-token"
PREVIEW_REFRESH_TOKEN = "fixture-preview-refresh-token"
PREVIEW_HOST = "127.0.0.1"
PREVIEW_PORT = 8765
PREVIEW_IDENTITIES = {
    role: AuthenticatedUser(
        id=f"fixture-{role.lower()}",
        username=f"fixture.{role.lower()}",
        role=role,
        daycare_id=None if role == "SuperAdmin" else "fixture-daycare",
    )
    for role in ROLE_HOME_ENDPOINTS
}


class FixturePreviewAuthProvider:
    """Accept only the fixed identities and tokens used by this preview."""

    def validate_session(self, access_token, refresh_token, user_id):
        user = next(
            (
                identity
                for identity in PREVIEW_IDENTITIES.values()
                if identity.id == user_id
            ),
            None,
        )
        if (
            user is None
            or access_token != PREVIEW_ACCESS_TOKEN
            or refresh_token != PREVIEW_REFRESH_TOKEN
        ):
            raise AuthenticationRejected()
        return AuthenticationResult(
            user=user,
            tokens=SessionTokens(
                PREVIEW_ACCESS_TOKEN, PREVIEW_REFRESH_TOKEN, None
            ),
        )

    def authenticate_credentials(self, username, password):
        raise AuthenticationRejected()

    def sign_out(self, access_token, refresh_token):
        return None


admin = SimpleNamespace(first_name="Mia", surname="Santos")
details = SimpleNamespace(profile_image=None)
student = SimpleNamespace(
    profile_image=None,
    first_name="Ava",
    last_name="Reyes",
    gender="Student",
    age=5,
    street="Sample Street",
    barangay="Sample Barangay",
    mother_first_name="Lina",
    mother_last_name="Reyes",
    mother_occupation="Teacher",
    father_first_name="Marco",
    father_last_name="Reyes",
    father_occupation="Driver",
    guardian_first_name=None,
    guardian_last_name=None,
    guardian_occupation=None,
)
student_dashboard_student = SimpleNamespace(
    first_name="Ava",
    last_name="Reyes",
)
teacher_student_preview_record = {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "first_name": "Ava",
    "last_name": "Reyes",
    "created_at": "2026-10-01T08:30:00+00:00",
}
teacher = SimpleNamespace(
    id=7,
    first_name="Ana",
    middle_name="Maria",
    surname="Santos",
    position="Lead Teacher",
    status="Active",
    created_at="2026-01-15",
    age=36,
    birth_date="1990-05-12",
    gender="Female",
    mobile_number="09123456789",
    email="ana@example.test",
    username="ana.santos",
    plain_password="fixture-only-secret",
    barangay="San Antonio",
    street_address="12 Sample Street",
    profile_image=None,
)
archived_teacher = SimpleNamespace(
    id=12,
    first_name="Luis",
    middle_name=None,
    surname="Rivera",
    position="Teacher",
    status="Archived",
    created_at="2025-11-12",
    age=42,
    birth_date="1984-03-06",
    gender="Male",
    email="luis@example.test",
    username="lrivera",
    mobile_number="09987654321",
    barangay="San Isidro",
    street_address="8 Sample Lane",
    plain_password="fixture-only-archived-secret",
)
archived_admin = SimpleNamespace(
    id=42,
    first_name="Mia",
    middle_name="Claire",
    surname="Santos",
    username="mia.santos",
    created_at="2024-04-15",
    birth_date="1988-08-19",
    age=38,
    gender="Female",
    mobile="09123456789",
    email="mia.santos@example.test",
    barangay="San Antonio",
    street="12 Sample Street",
    plain_password="fixture-only-secret",
)
admin_student_records = (
    {
        "id": "00000000-0000-4000-8000-000000000001",
        "first_name": "Ava",
        "last_name": "Reyes",
        "created_at": "2026-10-01T08:30:00+00:00",
    },
)


def unavailable_write():
    return "Preview only: database writes are disabled.", 503


def login_preview():
    if request.method != "GET":
        return unavailable_write()

    role_selection = request.args.get("preview_role")
    if role_selection is not None:
        role, separator, selected_page = role_selection.partition("-")
        preview_page = request.args.get("preview_page")
        if separator and preview_page is None:
            preview_page = selected_page
        identity = PREVIEW_IDENTITIES.get(role)
        if identity is None:
            abort(404)

        if preview_page is not None and (
            role != "SuperAdmin" or preview_page != "registration"
        ):
            abort(404)

        session.clear()
        login_user(IcareUser(identity))
        session["access_token"] = PREVIEW_ACCESS_TOKEN
        session["refresh_token"] = PREVIEW_REFRESH_TOKEN
        session["username"] = identity.username
        session["role"] = identity.role
        session["daycare_id"] = identity.daycare_id
        issue_csrf_token()
        if preview_page == "registration":
            return redirect(url_for("super_admin_admin_registration"))
        return redirect(url_for(ROLE_HOME_ENDPOINTS[role]))

    return _react_page_response(
        "iCare Daycare | Login",
        login_messages=get_flashed_messages(with_categories=True),
    )


def student_dashboard_preview():
    read_state = request.args.get("preview_state", "ready")
    if read_state not in {"ready", "empty", "error"}:
        abort(400)

    student_data = (
        {
            "first_name": student_dashboard_student.first_name,
            "last_name": student_dashboard_student.last_name,
        }
        if read_state == "ready"
        else None
    )
    return _react_page_response(
        "Student Dashboard | iCare Daycare",
        preview_data={
            "page": "student-dashboard",
            "readState": read_state,
            "student": student_data,
        },
        body_class="student-portal role-shell",
    )


def admin_dashboard_preview():
    return render_template(
        "ADMIN/admin_dashboard.html",
        admin=admin,
        details=details,
        total_teachers=3,
        total_students=24,
        total_activities=8,
    )


def teacher_dashboard_preview():
    return _react_page_response(
        "Teacher Dashboard | iCare Daycare",
        body_class="teacher-portal role-shell",
    )


def teacher_students_preview():
    return _react_page_response(
        "Assigned Students | iCare Daycare",
        preview_data={
            "page": "teacher-students",
            "students": [dict(teacher_student_preview_record)],
        },
        body_class="teacher-portal role-shell",
    )


def teacher_student_detail_preview(id):
    record = (
        dict(teacher_student_preview_record)
        if id == teacher_student_preview_record["id"]
        else None
    )
    return _react_page_response(
        "Student Details | iCare Daycare",
        preview_data={
            "page": "teacher-student-detail",
            "student": record,
        },
        body_class="teacher-portal role-shell",
    )


def teacher_attendance_calendar_preview():
    if request.method != "GET":
        return unavailable_write()

    raw_month = request.args.get("month")
    raw_year = request.args.get("year")
    try:
        month = int(raw_month) if raw_month is not None else 10
        year = int(raw_year) if raw_year is not None else 2026
    except ValueError:
        return "Enter a valid month and year.", 400
    if not 1 <= month <= 12 or not 1 <= year <= 9999:
        return "Enter a valid month and year.", 400

    weeks = [
        [
            (
                {"day": day, "date": date(year, month, day).isoformat()}
                if day
                else None
            )
            for day in week
        ]
        for week in Calendar(firstweekday=6).monthdayscalendar(year, month)
    ]
    return _react_page_response(
        "Attendance Calendar | iCare Daycare",
        preview_data={
            "page": "teacher-attendance-calendar",
            "month": month,
            "monthName": month_name[month],
            "year": year,
            "weeks": weeks,
        },
        body_class="teacher-portal role-shell",
    )


def teacher_attendance_date_preview(selected_date):
    if request.method != "GET":
        return unavailable_write()

    try:
        parsed_date = date.fromisoformat(selected_date)
    except (TypeError, ValueError):
        return "Enter a valid date.", 400
    if parsed_date.isoformat() != selected_date:
        return "Enter a valid date.", 400

    students = []
    saved_attendance = []
    if selected_date == "2026-10-01":
        students = [
            {
                "id": teacher_student_preview_record["id"],
                "first_name": "Ava",
                "last_name": "Reyes",
                "attendance_status": "Present",
            }
        ]
        saved_attendance = [
            {
                "student": {"first_name": "Ava", "last_name": "Reyes"},
                "status": "Present",
                "recorded_at": "2026-10-01T08:30:00+08:00",
            }
        ]

    return _react_page_response(
        "Attendance Record | iCare Daycare",
        preview_data={
            "page": "teacher-attendance-date",
            "date": selected_date,
            "students": students,
            "savedAttendance": saved_attendance,
        },
        body_class="teacher-portal role-shell",
    )


def teacher_reports_preview():
    if request.method != "GET":
        return unavailable_write()
    return _react_page_response(
        "Page Unavailable | iCare Daycare",
        body_class="teacher-portal role-shell",
    )


def teacher_progress_preview():
    return _react_page_response(
        "Page Unavailable | iCare Daycare",
        body_class="teacher-portal role-shell",
    )


def superadmin_dashboard_preview():
    return _react_page_response(
        "Super Admin Dashboard | iCare",
        preview_data={
            "page": "superadmin-dashboard",
            "metrics": {
                "admins": 1,
                "teachers": 3,
                "students": 24,
                "activities": 8,
            },
            "enrollmentHistory": [
                {"month": "Jan", "count": 12},
                {"month": "Feb", "count": 8},
                {"month": "Mar", "count": 17},
                {"month": "Apr", "count": 20},
                {"month": "May", "count": 26},
                {"month": "Jun", "count": 24},
            ],
            "attendance": {"present": 18, "absent": 3, "late": 1},
            "recentActivities": [
                {
                    "kind": "enrollment",
                    "label": "Enrollment",
                    "details": "New student enrolled",
                    "time": "Preview sample, 9:42 AM",
                },
                {
                    "kind": "attendance",
                    "label": "Attendance",
                    "details": "Teacher attendance recorded",
                    "time": "Preview sample, 8:15 AM",
                },
                {
                    "kind": "learning",
                    "label": "Learning",
                    "details": "Activity progress updated",
                    "time": "Preview sample, yesterday",
                },
                {
                    "kind": "teacher",
                    "label": "Teacher",
                    "details": "Teacher profile added",
                    "time": "Preview sample, Monday",
                },
                {
                    "kind": "class",
                    "label": "Class",
                    "details": "Class roster updated",
                    "time": "Preview sample, Friday",
                },
            ],
            "classCounts": [
                {"class": "Class A", "count": 8},
                {"class": "Class B", "count": 6},
                {"class": "Class C", "count": 5},
                {"class": "Class D", "count": 5},
            ],
            "learningLeaderboard": [
                {"student": "Sample learner 01", "score": 96},
                {"student": "Sample learner 02", "score": 92},
                {"student": "Sample learner 03", "score": 89},
                {"student": "Sample learner 04", "score": 86},
            ],
        },
    )


TEACHER_PREVIEW_FIELDS = (
    "id",
    "first_name",
    "middle_name",
    "surname",
    "username",
    "email",
    "mobile_number",
    "status",
    "created_at",
    "birth_date",
    "age",
    "gender",
    "barangay",
    "street_address",
)


def teacher_preview_record(record):
    return {
        field: getattr(record, field, None)
        for field in TEACHER_PREVIEW_FIELDS
    }


def superadmin_teacher_preview_data():
    return {
        "page": "superadmin-teachers",
        "teachers": [teacher_preview_record(teacher)],
        "archivedTeachers": [teacher_preview_record(archived_teacher)],
    }


def superadmin_teachers_preview():
    return _react_page_response(
        "Teachers | Super Admin | iCare",
        preview_data=superadmin_teacher_preview_data(),
    )


def superadmin_archived_teachers_preview():
    return _react_page_response(
        "Archived Teachers | Super Admin | iCare",
        preview_data=superadmin_teacher_preview_data(),
    )


def superadmin_view_teacher_preview(id):
    return _react_page_response(
        "Teacher information | Super Admin | iCare",
        preview_data=superadmin_teacher_preview_data(),
    )


def superadmin_student_preview_data():
    student_record = {
        "id": 24,
        "first_name": student.first_name,
        "last_name": student.last_name,
        "gender": None,
        "age": student.age,
        "section": "Preview section",
        "status": "Active",
        "enrolled_at": "2026-01-15",
        "graduated_at": None,
        "enrollment": {
            "date_applied": "2026-01-08",
            "status": "Enrolled",
            "barangay": student.barangay,
            "mother_first_name": student.mother_first_name,
            "mother_middle_name": None,
            "mother_last_name": student.mother_last_name,
            "mother_contact": None,
            "mother_occupation": student.mother_occupation,
            "mother_street": student.street,
            "mother_barangay": student.barangay,
            "father_first_name": student.father_first_name,
            "father_middle_name": None,
            "father_last_name": student.father_last_name,
            "father_contact": None,
            "father_occupation": student.father_occupation,
            "father_street": None,
            "father_barangay": student.barangay,
            "guardian_first_name": student.guardian_first_name,
            "guardian_middle_name": None,
            "guardian_last_name": student.guardian_last_name,
            "guardian_contact": None,
            "guardian_occupation": student.guardian_occupation,
        },
    }
    return {
        "page": "superadmin-students",
        "students": [student_record],
        "archivedStudents": [],
    }


def superadmin_students_preview():
    return _react_page_response(
        "Students | Super Admin | iCare",
        preview_data=superadmin_student_preview_data(),
    )


def superadmin_students_archived_preview():
    return _react_page_response(
        "Archived Students | Super Admin | iCare",
        preview_data=superadmin_student_preview_data(),
    )


def superadmin_view_student_preview(sid):
    return _react_page_response(
        "Student information | Super Admin | iCare",
        preview_data=superadmin_student_preview_data(),
    )


ADMIN_PREVIEW_FIELDS = (
    "id",
    "first_name",
    "middle_name",
    "surname",
    "username",
    "created_at",
    "birth_date",
    "age",
    "gender",
    "mobile",
    "email",
    "barangay",
    "street",
)

ADMIN_TEACHER_LIST_FIELDS = (
    "id",
    "first_name",
    "surname",
    "position",
    "status",
)
ADMIN_ARCHIVED_TEACHER_LIST_FIELDS = (
    "id",
    "first_name",
    "surname",
    "position",
)
ADMIN_TEACHER_DETAIL_FIELDS = (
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
)


def admin_preview_record(record):
    return {
        field: getattr(record, field, None)
        for field in ADMIN_PREVIEW_FIELDS
    }


def admin_teacher_list_record(record, fields):
    return {
        field: getattr(record, field, None)
        for field in fields
    }


def admin_teacher_detail_preview_data(teacher_id):
    record = next(
        (
            candidate
            for candidate in (teacher, archived_teacher)
            if candidate.id == teacher_id
        ),
        None,
    )
    return {
        "page": "admin-teachers",
        "teacherDetail": (
            admin_teacher_list_record(record, ADMIN_TEACHER_DETAIL_FIELDS)
            if record is not None
            else None
        ),
    }


def admin_teacher_preview_data(archived=False):
    if archived:
        return {
            "page": "admin-teachers",
            "archivedTeachers": [
                admin_teacher_list_record(
                    archived_teacher,
                    ADMIN_ARCHIVED_TEACHER_LIST_FIELDS,
                )
            ],
        }

    return {
        "page": "admin-teachers",
        "teachers": [
            admin_teacher_list_record(teacher, ADMIN_TEACHER_LIST_FIELDS)
        ],
    }


def superadmin_admin_preview_data():
    return {
        "page": "superadmin-admins",
        "admins": [],
        "archivedAdmins": [admin_preview_record(archived_admin)],
    }


def superadmin_archived_admins_preview():
    return _react_page_response(
        "Archived Admins | Super Admin | iCare",
        preview_data=superadmin_admin_preview_data(),
    )


def superadmin_view_admin_preview(uid):
    return _react_page_response(
        "Admin information | Super Admin | iCare",
        preview_data=superadmin_admin_preview_data(),
    )


def superadmin_gamified_preview_data():
    return {
        "page": "superadmin-gamified",
        "activities": [
            {
                "id": 3,
                "student_id": 21,
                "activity_name": "Shape sorting",
                "progress": 75,
                "score": 8,
            }
        ],
    }


def superadmin_gamified_preview():
    return _react_page_response(
        "Activity Records | Super Admin | iCare",
        preview_data=superadmin_gamified_preview_data(),
    )


def admin_activities_preview():
    return render_template(
        "ADMIN/admin_activities.html", admin=admin, details=details
    )


def admin_students_api_preview():
    search_query = request.args.get("search", "").strip()
    normalized_query = search_query.casefold()
    records = [
        record
        for record in admin_student_records
        if not normalized_query
        or normalized_query
        in f"{record['first_name']} {record['last_name']}".casefold()
    ]
    return jsonify(data=records, search=search_query)


def admin_student_api_preview(student_id):
    requested_id = str(student_id)
    record = next(
        (
            record
            for record in admin_student_records
            if record["id"] == requested_id
        ),
        None,
    )
    if record is None:
        return jsonify(error="Student record not found."), 404
    return jsonify(data=record)


def admin_teachers_preview():
    return _react_page_response(
        "Teachers | Admin | iCare",
        preview_data=admin_teacher_preview_data(),
    )


def archived_teachers_preview():
    return _react_page_response(
        "Archived Teachers | Admin | iCare",
        preview_data=admin_teacher_preview_data(archived=True),
    )


def add_teacher_preview():
    return render_template(
        "ADMIN/add_teacher_admin.html", admin=admin, details=details
    )


def edit_teacher_preview(id):
    if request.method != "GET":
        return unavailable_write()
    return render_template(
        "ADMIN/edit_teacher.html",
        admin=admin,
        details=details,
        teacher=teacher,
    )


def view_teacher_preview(id):
    return _react_page_response(
        "Teacher Profile | Admin | iCare",
        preview_data=admin_teacher_detail_preview_data(id),
    )


def barangays_preview():
    return jsonify(["San Antonio", "San Isidro", "Santa Cruz"])


PREVIEW_ANNOUNCEMENT_ID = "10000000-0000-4000-8000-000000000001"
PREVIEW_ATTACHMENT_ID = "20000000-0000-4000-8000-000000000001"
PREVIEW_READ_ANNOUNCEMENT_ID = "10000000-0000-4000-8000-000000000002"
PREVIEW_READ_ANNOUNCEMENTS = set()
PREVIEW_PUBLISHED_ANNOUNCEMENTS = (
    {
        "id": PREVIEW_ANNOUNCEMENT_ID,
        "title": "Holiday schedule update",
        "body": (
            "The daycare will be closed on December 8. Please see the "
            "attached schedule for the full holiday calendar."
        ),
        "status": "published",
        "scheduled_at": None,
        "published_at": "2026-11-29T05:15:00+00:00",
        "expires_at": None,
        "created_at": "2026-11-29T05:15:00+00:00",
        "updated_at": "2026-11-29T05:15:00+00:00",
        "attachments": (
            {
                "id": PREVIEW_ATTACHMENT_ID,
                "filename": "holiday-schedule.pdf",
                "mime_type": "application/pdf",
                "size_bytes": 245760,
                "created_at": "2026-11-29T05:15:00+00:00",
            },
        ),
        "can_edit": False,
    },
    {
        "id": PREVIEW_READ_ANNOUNCEMENT_ID,
        "title": "Classroom reminder",
        "body": "Please label your child’s water bottle before drop-off.",
        "status": "published",
        "scheduled_at": None,
        "published_at": "2026-11-28T02:00:00+00:00",
        "expires_at": None,
        "created_at": "2026-11-28T02:00:00+00:00",
        "updated_at": "2026-11-28T02:00:00+00:00",
        "attachments": (),
        "can_edit": False,
    },
)


def announcements_api_preview():
    if request.args.get("cursor"):
        announcements = []
    else:
        announcements = [
            {
                **announcement,
                "attachments": list(announcement["attachments"]),
                "is_read": (
                    announcement["id"] in PREVIEW_READ_ANNOUNCEMENTS
                    or announcement["id"] == PREVIEW_READ_ANNOUNCEMENT_ID
                ),
            }
            for announcement in PREVIEW_PUBLISHED_ANNOUNCEMENTS
        ]
    return jsonify({
        "data": {
            "announcements": announcements,
            "next_cursor": None,
        },
    })


def announcement_unread_count_preview():
    count = sum(
        announcement["id"] not in PREVIEW_READ_ANNOUNCEMENTS
        and announcement["id"] != PREVIEW_READ_ANNOUNCEMENT_ID
        for announcement in PREVIEW_PUBLISHED_ANNOUNCEMENTS
    )
    return jsonify({"data": {"count": count}})


def announcement_mark_read_preview(announcement_id):
    announcement_id = str(announcement_id)
    if announcement_id not in {
        announcement["id"]
        for announcement in PREVIEW_PUBLISHED_ANNOUNCEMENTS
    }:
        abort(404)
    PREVIEW_READ_ANNOUNCEMENTS.add(announcement_id)
    return jsonify({"data": {"read": True}})


def announcement_attachment_preview(announcement_id, attachment_id):
    if (
        str(announcement_id) != PREVIEW_ANNOUNCEMENT_ID
        or str(attachment_id) != PREVIEW_ATTACHMENT_ID
    ):
        abort(404)
    return jsonify({
        "data": {
            "url": url_for("static", filename="icare_logo2.png"),
        },
    })


# Use the existing logo as a visual-only fallback for missing profile uploads.
_static_view = app.view_functions["static"]
MISSING_FIXTURE_AVATARS = {
    "default-profile.png",
    "uploads/default.png",
    "uploads/default_child.png",
    "uploads/default_student.png",
    "images/default-avatar.png",
    "uploads/admin_profiles/default.png",
    "uploads/teacher_profiles/default.png",
    "uploads/teacher_profiles/default_teacher.png",
}


def static_preview(filename):
    if filename in MISSING_FIXTURE_AVATARS and not (
        Path(app.static_folder) / filename
    ).is_file():
        filename = "icare_logo2.png"
    return _static_view(filename=filename)


def configure_fixture_preview():
    """Install fixture handlers and auth only in the local preview process."""
    app.config.update(TESTING=True, AUTH_LOGIN_ENABLED=True)
    app.extensions["icare_auth_provider"] = FixturePreviewAuthProvider()
    app.view_functions.update(
        {
            "login": login_preview,
            "Dashboard": student_dashboard_preview,
            "admin_dashboard": admin_dashboard_preview,
            "admin_activities": admin_activities_preview,
            "admin_students_api": admin_students_api_preview,
            "admin_student_api": admin_student_api_preview,
            "admin_teachers": admin_teachers_preview,
            "admin_archived_teachers": archived_teachers_preview,
            "add_teacher_admin": add_teacher_preview,
            "edit_teacher": edit_teacher_preview,
            "view_teacher": view_teacher_preview,
            "get_barangays": barangays_preview,
            "announcements_api": announcements_api_preview,
            "announcement_unread_count_api": announcement_unread_count_preview,
            "announcement_mark_read_api": announcement_mark_read_preview,
            "announcement_attachment_api": announcement_attachment_preview,
            "teacherdashboard": teacher_dashboard_preview,
            "teacher_Students": teacher_students_preview,
            "teacher_view_student": teacher_student_detail_preview,
            "teacher_attendance_calendar": teacher_attendance_calendar_preview,
            "teacher_attendance_date": teacher_attendance_date_preview,
            "teacher_Reports": teacher_reports_preview,
            "teacher_Progress": teacher_progress_preview,
            "super_admin_dashboard": superadmin_dashboard_preview,
            "superadmin_teachers": superadmin_teachers_preview,
            "superadmin_archived_teachers": superadmin_archived_teachers_preview,
            "superadmin_view_teacher": superadmin_view_teacher_preview,
            "superadmin_students": superadmin_students_preview,
            "superadmin_students_archived": superadmin_students_archived_preview,
            "superadmin_view_student": superadmin_view_student_preview,
            "superadmin_archived_admins": superadmin_archived_admins_preview,
            "superadmin_view_admin": superadmin_view_admin_preview,
            "superadmin_gamified": superadmin_gamified_preview,
            "static": static_preview,
        }
    )


def run_preview_server():
    app.run(
        host=PREVIEW_HOST,
        port=PREVIEW_PORT,
        debug=False,
        use_reloader=False,
    )


if __name__ == "__main__":
    configure_fixture_preview()
    run_preview_server()
