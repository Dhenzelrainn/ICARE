import json
import os
from datetime import datetime
from uuid import UUID

from flask import current_app, jsonify, request, session

from core.auth import database_unavailable
from core.react_host import _react_page_response


ADMIN_ACCOUNTS_PAGE_SIZE = 100
ADMIN_ACCOUNTS_SEARCH_MAX_LENGTH = 100
SUPERADMIN_TEACHER_PAGE_SIZE = 100
SUPERADMIN_TEACHER_SEARCH_MAX_LENGTH = 100
MAX_SAFE_INTEGER = 9_007_199_254_740_991
SUPERADMIN_TEACHER_FIELDS = frozenset({
    "id",
    "username",
    "role",
    "status",
    "created_at",
})


def _superadmin_teacher_json_response(payload, status=200):
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _is_valid_teacher_record_shape(row):
    if not isinstance(row, dict) or set(row) != SUPERADMIN_TEACHER_FIELDS:
        return False
    if any(
        not isinstance(row.get(field), str)
        for field in SUPERADMIN_TEACHER_FIELDS
    ):
        return False
    try:
        UUID(row["id"])
        datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return False
    return True


def _is_count(value):
    return type(value) is int and value >= 0


def _is_counted_row(row, label):
    return (
        isinstance(row, dict)
        and set(row) == {label, "count"}
        and isinstance(row[label], str)
        and _is_count(row["count"])
    )


def _is_school_year(value):
    return value is None or (
        isinstance(value, dict)
        and set(value) == {"name", "classes"}
        and isinstance(value["name"], str)
        and _is_count(value["classes"])
    )


def _is_event(row):
    return (
        isinstance(row, dict)
        and set(row) == {"kind", "occurred_at"}
        and row["kind"] in ("enrollment", "attendance", "teacher", "class")
        and isinstance(row["occurred_at"], str)
    )


def _is_valid_dashboard_totals(data):
    sections = {
        "metrics", "enrollmentHistory", "attendance", "classCounts",
        "helpReports", "activeUsers", "schoolYear", "recentActivity",
    }
    if not isinstance(data, dict) or set(data) != sections:
        return False
    for section, keys in (
        ("metrics", {"admins", "teachers", "students", "activities"}),
        ("attendance", {"present", "absent"}),
        ("helpReports", {"new", "inReview"}),
    ):
        values = data[section]
        if (
            not isinstance(values, dict)
            or set(values) != keys
            or not all(_is_count(value) for value in values.values())
        ):
            return False
    events = data["recentActivity"]
    if not (
        _is_count(data["activeUsers"])
        and _is_school_year(data["schoolYear"])
        and isinstance(events, list)
        and len(events) <= 5
        and all(_is_event(row) for row in events)
    ):
        return False
    history = data["enrollmentHistory"]
    classes = data["classCounts"]
    return (
        isinstance(history, list)
        and len(history) == 6
        and all(_is_counted_row(row, "month") for row in history)
        and isinstance(classes, list)
        and all(_is_counted_row(row, "class") for row in classes)
    )


def register_superadmin_routes(app):
    @app.route('/super_admin/dashboard')
    def super_admin_dashboard():
        return _react_page_response("Super Admin Dashboard | iCare")

    @app.get('/super_admin/account')
    def superadmin_account_page():
        return _react_page_response("Account | Super Admin | iCare")

    @app.get('/super_admin/settings')
    def superadmin_settings_page():
        return _react_page_response("Settings | Super Admin | iCare")

    @app.get('/super_admin/admins/register')
    def super_admin_admin_registration():
        return _react_page_response("Admin Accounts | Super Admin | iCare")

    @app.route('/super_admin/admins')
    def superadmins_admins():
        return _react_page_response("Admin Accounts | Super Admin | iCare")

    @app.get("/api/superadmin/dashboard")
    def superadmin_dashboard_api():
        unavailable = {"error": "Dashboard totals are unavailable."}
        provider = current_app.extensions.get("icare_auth_provider")
        access_token = session.get("access_token")
        if provider is None or not isinstance(access_token, str) or not access_token:
            return _superadmin_teacher_json_response(unavailable, 503)

        try:
            response = (
                provider.create_user_scoped_client(access_token)
                .rpc("superadmin_dashboard_totals", {})
                .execute()
            )
        except Exception:
            return _superadmin_teacher_json_response(unavailable, 503)

        data = getattr(response, "data", None)
        if not _is_valid_dashboard_totals(data):
            return _superadmin_teacher_json_response(unavailable, 503)
        return _superadmin_teacher_json_response({"data": data})

    @app.get("/api/superadmin/admins")
    def superadmin_admin_accounts_api():
        search_query = request.args.get("search", "").strip()
        if len(search_query) > ADMIN_ACCOUNTS_SEARCH_MAX_LENGTH:
            return jsonify(
                error=(
                    "Search usernames with "
                    f"{ADMIN_ACCOUNTS_SEARCH_MAX_LENGTH} characters or fewer."
                )
            ), 400

        requested_page = request.args.get("page", 1, type=int) or 1
        page = max(1, requested_page)
        max_page = (2_147_483_647 // ADMIN_ACCOUNTS_PAGE_SIZE) + 1
        page = min(page, max_page)
        offset = (page - 1) * ADMIN_ACCOUNTS_PAGE_SIZE
        provider = current_app.extensions.get("icare_auth_provider")
        access_token = session.get("access_token")
        if provider is None or not isinstance(access_token, str) or not access_token:
            return jsonify(error="Admin accounts are unavailable."), 503

        try:
            response = (
                provider.create_user_scoped_client(access_token)
                .rpc(
                    "superadmin_admin_accounts",
                    {
                        "p_search": search_query or None,
                        "p_page_size": ADMIN_ACCOUNTS_PAGE_SIZE + 1,
                        "p_offset": offset,
                    },
                )
                .execute()
            )
        except Exception:
            return jsonify(error="Admin accounts are unavailable."), 503

        rows = getattr(response, "data", None)
        if not isinstance(rows, list) or len(rows) > ADMIN_ACCOUNTS_PAGE_SIZE + 1:
            return jsonify(error="Admin accounts are unavailable."), 503

        admins = []
        for row in rows:
            if not isinstance(row, dict) or any(
                not isinstance(row.get(field), str)
                for field in ("id", "username", "role", "status", "created_at")
            ):
                return jsonify(error="Admin accounts are unavailable."), 503
            if row["role"] != "Admin" or row["status"] not in {"active", "inactive"}:
                return jsonify(error="Admin accounts are unavailable."), 503
            admins.append({
                field: row[field]
                for field in ("id", "username", "role", "status", "created_at")
            })

        return jsonify(
            data=admins[:ADMIN_ACCOUNTS_PAGE_SIZE],
            pagination={
                "page": page,
                "pageSize": ADMIN_ACCOUNTS_PAGE_SIZE,
                "hasPrevious": page > 1,
                "hasNext": len(admins) > ADMIN_ACCOUNTS_PAGE_SIZE,
            },
            search=search_query,
        )

    @app.post('/super_admin/admins/<int:uid>/reset')
    def superadmin_reset_admin_password(uid):
        return database_unavailable()

    @app.post("/super_admin/admins/<int:uid>/toggle")
    def superadmin_toggle_admin(uid):
        return database_unavailable()

    @app.route("/superadmin/view_admin/<int:uid>")
    def superadmin_view_admin(uid):
        return _react_page_response("Admin information | Super Admin | iCare")

    @app.post("/superadmin/archive_admin/<int:uid>")
    def superadmin_archive_admin(uid):
        return database_unavailable()

    @app.post("/superadmin/restore_admin/<int:uid>")
    def superadmin_restore_admin(uid):
        return database_unavailable()

    @app.route("/superadmin/archived_admins")
    def superadmin_archived_admins():
        return _react_page_response("Archived Admins | Super Admin | iCare")

    @app.post("/superadmin/delete_admin/<int:uid>")
    def superadmin_delete_admin(uid):
        return database_unavailable()

    @app.route('/super_admin/teachers')
    def superadmin_teachers():
        return _react_page_response("Teachers | Super Admin | iCare")

    @app.route('/superadmin/archived_teachers')
    def superadmin_archived_teachers():
        return _react_page_response("Archived Teachers | Super Admin | iCare")

    @app.post('/superadmin/archive_teacher/<int:id>')
    def superadmin_archive_teacher(id):
        return database_unavailable()

    @app.post('/superadmin/restore_teacher/<int:id>')
    def superadmin_restore_teacher(id):
        return database_unavailable()

    @app.post('/superadmin/delete_teacher_permanent/<int:id>')
    def superadmin_delete_teacher_permanent(id):
        return database_unavailable()

    @app.post('/superadmin_delete_teacher/<int:id>')
    def superadmin_delete_teacher(id):
        return database_unavailable()

    @app.get("/api/superadmin/teachers")
    def superadmin_teacher_records_api():
        view = request.args.get("view", "active")
        if view not in {"active", "archived"}:
            return _superadmin_teacher_json_response(
                {"error": "Choose active or archived teachers."},
                400,
            )

        search_query = request.args.get("search", "").strip()
        if len(search_query) > SUPERADMIN_TEACHER_SEARCH_MAX_LENGTH:
            return _superadmin_teacher_json_response(
                {
                    "error": (
                        "Search usernames with "
                        f"{SUPERADMIN_TEACHER_SEARCH_MAX_LENGTH} characters or fewer."
                    )
                },
                400,
            )

        requested_page = request.args.get("page", default=1, type=int)
        page = max(1, requested_page or 1)
        max_page = (MAX_SAFE_INTEGER // SUPERADMIN_TEACHER_PAGE_SIZE) + 1
        page = min(page, max_page)
        offset = (page - 1) * SUPERADMIN_TEACHER_PAGE_SIZE

        provider = current_app.extensions.get("icare_auth_provider")
        access_token = session.get("access_token")
        if provider is None or not isinstance(access_token, str) or not access_token:
            return _superadmin_teacher_json_response(
                {"error": "Teacher records are unavailable."},
                503,
            )

        try:
            response = (
                provider.create_user_scoped_client(access_token)
                .rpc(
                    "superadmin_teacher_records",
                    {
                        "p_view": view,
                        "p_search": search_query or None,
                        "p_page_size": SUPERADMIN_TEACHER_PAGE_SIZE + 1,
                        "p_offset": offset,
                    },
                )
                .execute()
            )
        except Exception:
            return _superadmin_teacher_json_response(
                {"error": "Teacher records are unavailable."},
                503,
            )

        rows = getattr(response, "data", None)
        if not isinstance(rows, list) or len(rows) > SUPERADMIN_TEACHER_PAGE_SIZE + 1:
            return _superadmin_teacher_json_response(
                {"error": "Teacher records are unavailable."},
                503,
            )

        allowed_statuses = {"active", "inactive"} if view == "active" else {"archived"}
        teachers = []
        for row in rows:
            if (
                not _is_valid_teacher_record_shape(row)
                or row["role"] != "Teacher"
                or row["status"] not in allowed_statuses
            ):
                return _superadmin_teacher_json_response(
                    {"error": "Teacher records are unavailable."},
                    503,
                )
            teachers.append({
                field: row[field]
                for field in SUPERADMIN_TEACHER_FIELDS
            })

        return _superadmin_teacher_json_response({
            "data": teachers[:SUPERADMIN_TEACHER_PAGE_SIZE],
            "pagination": {
                "page": page,
                "pageSize": SUPERADMIN_TEACHER_PAGE_SIZE,
                "hasPrevious": page > 1,
                "hasNext": len(teachers) > SUPERADMIN_TEACHER_PAGE_SIZE,
            },
            "search": search_query,
            "view": view,
        })

    @app.get("/api/superadmin/teachers/<uuid:teacher_id>")
    def superadmin_teacher_record_api(teacher_id):
        provider = current_app.extensions.get("icare_auth_provider")
        access_token = session.get("access_token")
        if provider is None or not isinstance(access_token, str) or not access_token:
            return _superadmin_teacher_json_response(
                {"error": "Teacher details are unavailable."},
                503,
            )

        try:
            response = (
                provider.create_user_scoped_client(access_token)
                .rpc(
                    "superadmin_teacher_record",
                    {"p_teacher_id": str(teacher_id)},
                )
                .execute()
            )
        except Exception:
            return _superadmin_teacher_json_response(
                {"error": "Teacher details are unavailable."},
                503,
            )

        rows = getattr(response, "data", None)
        if not isinstance(rows, list) or len(rows) > 1:
            return _superadmin_teacher_json_response(
                {"error": "Teacher details are unavailable."},
                503,
            )
        if not rows:
            return _superadmin_teacher_json_response(
                {"error": "Teacher record not found."},
                404,
            )

        row = rows[0]
        if not _is_valid_teacher_record_shape(row):
            return _superadmin_teacher_json_response(
                {"error": "Teacher details are unavailable."},
                503,
            )
        if row["role"] != "Teacher":
            return _superadmin_teacher_json_response(
                {"error": "Teacher record not found."},
                404,
            )
        if row["status"] not in {"active", "inactive", "archived"}:
            return _superadmin_teacher_json_response(
                {"error": "Teacher details are unavailable."},
                503,
            )
        if UUID(row["id"]) != teacher_id:
            return _superadmin_teacher_json_response(
                {"error": "Teacher details are unavailable."},
                503,
            )

        return _superadmin_teacher_json_response({
            "data": {
                field: row[field]
                for field in SUPERADMIN_TEACHER_FIELDS
            }
        })

    @app.route('/superadmin/view_teacher/<int:id>')
    def superadmin_view_teacher(id):
        return _react_page_response("Teacher information | Super Admin | iCare")

    @app.route("/superadmin/view_teacher/<uuid:teacher_id>")
    def superadmin_view_teacher_live(teacher_id):
        return _react_page_response("Teacher information | Super Admin | iCare")

    @app.route('/super_admin/students')
    def superadmin_students():
        return _react_page_response("Students | Super Admin | iCare")

    @app.route("/superadmin/students/<int:sid>", methods=["GET"])
    def superadmin_view_student(sid):
        return _react_page_response("Student information | Super Admin | iCare")

    @app.route("/superadmin/students/archived", methods=["GET"])
    def superadmin_students_archived():
        return _react_page_response("Archived Students | Super Admin | iCare")

    @app.post("/superadmin/students/<int:sid>/archive")
    def superadmin_archive_student(sid):
        return database_unavailable()

    @app.post('/super_admin/students/<int:sid>/toggle_graduated')
    def superadmin_toggle_graduated(sid):
        return database_unavailable()

    @app.post('/superadmin_delete_student/<int:sid>')
    def superadmin_delete_student(sid):
        return database_unavailable()

    @app.get('/super_admin/games-activities')
    def superadmin_games_activities():
        return _react_page_response("Games & Activities | Super Admin | iCare")

    @app.route('/super_admin/gamified')
    def superadmin_gamified():
        return _react_page_response("Activity Records | Super Admin | iCare")

    @app.route('/super_admin/gamified/<int:aid>/update', methods=['POST'])
    def superadmin_update_activity(aid):
        return database_unavailable()

    @app.route('/superadmin/api/barangays')
    def api_barangays():
        json_path = os.path.join(current_app.root_path, 'static', 'data', 'laguna_address.json')

        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        barangays = []
        for muni in data.values():
            barangays.extend(muni)

        return jsonify(barangays)

    @app.post('/super_admin/admins/add')
    def super_admin_register_admin():
        return database_unavailable()
