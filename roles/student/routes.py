from flask import current_app, session
from flask_login import current_user

from core.react_host import _react_page_response


STUDENT_DASHBOARD_COLUMNS = "first_name,last_name"


def register_student_routes(app):
    @app.route('/Dashboard')
    def Dashboard():
        provider = current_app.extensions.get("icare_auth_provider")
        try:
            client = provider.create_user_scoped_client(
                session.get("access_token")
            )
            response = (
                client.table("students")
                .select(STUDENT_DASHBOARD_COLUMNS)
                .eq("profile_id", current_user.id)
                .eq("daycare_id", current_user.daycare_id)
                .execute()
            )
            records = getattr(response, "data", None)
            if not isinstance(records, list) or len(records) > 1:
                raise ValueError("Unexpected student profile result")
            student = records[0] if records else None
            if student is not None and not all(
                isinstance(student.get(field), str) and student[field].strip()
                for field in ("first_name", "last_name")
            ):
                raise ValueError("Incomplete student profile")
        except Exception:
            return _react_page_response(
                "Student Dashboard | iCare Daycare",
                page_data={
                    "page": "student-dashboard",
                    "readState": "error",
                    "student": None,
                },
                body_class="student-portal role-shell",
                status=503,
            )

        return _react_page_response(
            "Student Dashboard | iCare Daycare",
            page_data={
                "page": "student-dashboard",
                "readState": "ready" if student else "empty",
                "student": (
                    {
                        "first_name": student["first_name"],
                        "last_name": student["last_name"],
                    }
                    if student
                    else None
                ),
            },
            body_class="student-portal role-shell",
        )
