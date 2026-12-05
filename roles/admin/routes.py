import json
import os
from uuid import UUID

from flask import current_app, jsonify, request, session
from flask_login import current_user, login_required

from core.auth import database_unavailable
from core.react_host import _react_page_response
from roles.admin.enrollment import register_admin_enrollment_routes


ADMIN_STUDENT_COLUMNS = "id,first_name,last_name,created_at"
ADMIN_STUDENT_READ_PAGE_SIZE = 500


def _admin_read_unavailable(status=503):
    return _react_page_response(
        "Page unavailable | Admin | iCare",
        body_class="admin-portal role-shell",
        status=status,
    )


def _load_admin_student_records(student_id=None):
    daycare_id = current_user.daycare_id
    provider = current_app.extensions.get("icare_auth_provider")
    access_token = session.get("access_token")
    if (
        not isinstance(daycare_id, str)
        or not daycare_id
        or provider is None
        or not isinstance(access_token, str)
        or not access_token
    ):
        return None

    try:
        client = provider.create_user_scoped_client(access_token)
        records = []
        offset = 0
        while True:
            query = (
                client.table("students")
                .select(ADMIN_STUDENT_COLUMNS)
                .eq("daycare_id", daycare_id)
            )
            if student_id is not None:
                query = query.eq("id", str(student_id))
            query = (
                query
                .order("last_name")
                .order("first_name")
                .order("id")
                .range(offset, offset + ADMIN_STUDENT_READ_PAGE_SIZE - 1)
            )
            response = query.execute()
            batch = getattr(response, "data", None)
            if (
                not isinstance(batch, list)
                or len(batch) > ADMIN_STUDENT_READ_PAGE_SIZE
            ):
                return None

            for row in batch:
                if not isinstance(row, dict):
                    return None
                record_id = row.get("id")
                first_name = row.get("first_name")
                last_name = row.get("last_name")
                created_at = row.get("created_at")
                try:
                    UUID(record_id)
                except (TypeError, ValueError, AttributeError):
                    return None
                if not all(
                    isinstance(value, str) and value.strip()
                    for value in (first_name, last_name, created_at)
                ):
                    return None
                records.append({
                    "id": record_id,
                    "first_name": first_name,
                    "last_name": last_name,
                    "created_at": created_at,
                })

            if student_id is not None or len(batch) < ADMIN_STUDENT_READ_PAGE_SIZE:
                return records
            offset += ADMIN_STUDENT_READ_PAGE_SIZE
    except Exception:
        return None


def register_admin_routes(app):
    register_admin_enrollment_routes(app)

    @app.route('/admin_dashboard')
    def admin_dashboard():
        return _react_page_response(
            "Admin Dashboard | iCare",
            body_class="admin-portal role-shell",
            status=503,
        )

    @app.route('/admin/profile')
    def admin_profile():
        return _react_page_response(
            "My profile | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.get("/api/admin/profile")
    def admin_profile_api():
        username = current_user.username
        role = current_user.role
        if not isinstance(username, str) or not username or role != "Admin":
            return jsonify(error="Admin profile is unavailable."), 503

        return jsonify(
            data={
                "username": username,
                "role": role,
                "status": "Active",
            }
        )

    @app.route('/admin/edit_profile', methods=['GET', 'POST'])
    @login_required
    def admin_edit_profile():
        return database_unavailable()

    @app.route('/admin_base')
    def admin_base():
        return _admin_read_unavailable()

    @app.route('/admin_students_accounts')
    def admin_students_accounts():
        return _react_page_response(
            "Page unavailable | Admin | iCare",
            body_class="admin-portal role-shell",
            status=503,
        )

    @app.route('/admin/archive_student/<int:id>', methods=['POST'])
    def archive_student(id):
        return database_unavailable()

    @app.route('/admin/archived_students')
    def admin_archived_students():
        return _admin_read_unavailable()

    @app.route('/admin/restore_student/<int:id>', methods=['POST'])
    def restore_student(id):
        return database_unavailable()

    @app.route('/delete_student_permanent/<int:id>', methods=['POST'])
    def delete_student_permanent(id):
        return database_unavailable()

    @app.route('/admin_enrollment')
    def admin_enrollment():
        return _react_page_response(
            "Enrollment | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.post('/approve_enrollment/<int:id>')
    def approve_enrollment(id):
        return database_unavailable()

    @app.post('/reject_enrollment/<int:id>')
    def reject_enrollment(id):
        return database_unavailable()

    @app.route('/delete_enrollment/<int:id>', methods=['POST'])
    def delete_enrollment(id):
        return database_unavailable()

    @app.route('/admin/add-enrollment', methods=['GET', 'POST'])
    def admin_add_enrollment():
        return database_unavailable()

    @app.route('/admin_students')
    def admin_students():
        return _react_page_response(
            "Students | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.get("/api/admin/students")
    def admin_students_api():
        search_query = request.args.get("search", "").strip()
        records = _load_admin_student_records()
        if records is None:
            return jsonify(error="Student records are unavailable right now."), 503

        if search_query:
            normalized_query = search_query.casefold()
            records = [
                record
                for record in records
                if normalized_query
                in f"{record['first_name']} {record['last_name']}".casefold()
            ]

        return jsonify(data=records, search=search_query)

    @app.route('/admin_graduated_students')
    def admin_graduated_students():
        return _admin_read_unavailable()

    @app.route('/mark_student_graduated/<int:id>', methods=['POST'])
    def mark_student_graduated(id):
        return database_unavailable()

    @app.route('/admin/delete_graduated_student/<int:id>', methods=['POST'])
    def delete_graduated_student(id):
        return database_unavailable()

    @app.route('/admin/view_enrollment/<int:id>')
    def view_enrollment(id):
        return _react_page_response(
            "Page unavailable | Admin | iCare",
            body_class="admin-portal role-shell",
            status=503,
        )

    @app.route('/admin_activities')
    def admin_activities():
        return _react_page_response(
            "Activity History | iCare",
            body_class="admin-portal role-shell",
        )

    @app.route('/admin_teachers')
    def admin_teachers():
        return _react_page_response(
            "Teachers | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.route('/admin/reports')
    def admin_reports():
        return _react_page_response(
            "Page unavailable | Admin | iCare",
            body_class="admin-portal role-shell",
            status=503,
        )

    @app.route('/add_teacher_admin')
    def add_teacher_admin():
        return _admin_read_unavailable()

    @app.route('/api/barangays')
    def get_barangays():
        try:
            json_path = os.path.join(app.static_folder, 'data', 'barangays.json')
            with open(json_path) as f:
                data = json.load(f)
                barangays = data.get('Pila', [])  # Extract the list under "Pila"
            return jsonify(barangays)
        except Exception:
            current_app.logger.exception("Could not load barangays.json")
            return jsonify({"error": "Barangay list is unavailable."}), 500

    @app.route('/save_teacher', methods=['POST'])
    def save_teacher():
        return database_unavailable()

    @app.route("/view_teacher/<int:id>")
    def view_teacher(id):
        return _react_page_response(
            "Teacher Profile | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.route('/edit_teacher/<int:id>', methods=['GET', 'POST'])
    def edit_teacher(id):
        return database_unavailable()

    @app.route('/delete_teacher/<int:id>')
    def delete_teacher(id):
        return database_unavailable()

    @app.route('/archive_teacher/<int:id>')
    def archive_teacher(id):
        return database_unavailable()

    @app.route('/admin/archived_teachers')
    def admin_archived_teachers():
        return _react_page_response(
            "Archived Teachers | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.route('/restore_teacher/<int:id>')
    def restore_teacher(id):
        return database_unavailable()

    @app.route('/delete_teacher_permanent/<int:id>')
    def delete_teacher_permanent(id):
        return database_unavailable()

    @app.route('/submit_report', methods=['GET', 'POST'])
    @login_required
    def submit_report():
        return database_unavailable()

    @app.route('/delete_report/<int:report_id>', methods=['POST'])
    def delete_report(report_id):
        return database_unavailable()

    @app.route('/edit_student_account/<int:id>', methods=['GET', 'POST'])
    def edit_student_account(id):
        return database_unavailable()

    @app.route('/update_student_account/<int:id>', methods=['POST'])
    def update_student_account(id):
        return database_unavailable()

    @app.route('/deactivate_student_account/<int:id>')
    def deactivate_student_account(id):
        return database_unavailable()

    @app.route('/activate_student_account/<int:id>')
    def activate_student_account(id):
        return database_unavailable()

    @app.route('/delete_student_account/<int:id>', methods=['POST'])
    def delete_student_account(id):
        return database_unavailable()

    @app.route('/view_admin_student/<uuid:id>')
    def view_admin_student(id):
        return _react_page_response(
            "Student details | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.route('/view_student/<uuid:id>')
    def view_student(id):
        return _react_page_response(
            "Student details | Admin | iCare",
            body_class="admin-portal role-shell",
        )

    @app.get("/api/admin/students/<uuid:student_id>")
    def admin_student_api(student_id):
        records = _load_admin_student_records(student_id)
        if records is None:
            return jsonify(error="Student records are unavailable right now."), 503
        if not records:
            return jsonify(error="Student record not found."), 404

        return jsonify(data=records[0])

    @app.route('/admin/students/assign-section/<int:id>', methods=['POST'])
    def assign_section(id):
        return database_unavailable()
