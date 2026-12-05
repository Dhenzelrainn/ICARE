import calendar
from datetime import date, datetime
from uuid import UUID

from flask import request
from flask_login import login_required

from core.auth import database_unavailable
from core.react_host import _react_page_response
from roles.teacher.roster import (
    _teacher_active_roster,
    _teacher_attendance_for_date,
    _teacher_daycare_today,
    _teacher_student_record,
    _teacher_user_scoped_client,
)


def _teacher_read_unavailable(message, status=503):
    return _react_page_response(
        "Page unavailable | Teacher | iCare Daycare",
        page_data={
            "page": "teacher-unavailable",
            "message": message,
        },
        body_class="teacher-portal role-shell",
        status=status,
    )


def register_teacher_routes(app):
    @app.get('/teacher/enrollment')
    def teacher_enrollment():
        return _react_page_response(
            "Enrollment | Teacher | iCare Daycare",
            body_class="teacher-portal role-shell",
        )

    @app.route('/teacherdashboard')
    def teacherdashboard():
        try:
            client = _teacher_user_scoped_client()
            today = _teacher_daycare_today(client) if client is not None else None
            students = (
                _teacher_active_roster(client, today)
                if client is not None and today is not None
                else None
            )
        except Exception:
            students = None
        if students is None:
            return _teacher_read_unavailable(
                "Teacher dashboard roster data is unavailable right now."
            )

        return _react_page_response(
            "Teacher Dashboard | iCare Daycare",
            page_data={
                "page": "teacher-dashboard",
                "state": "ready",
                "totalStudents": len(students),
            },
            body_class="teacher-portal role-shell",
        )

    @app.route('/teacher/attendance/calendar', methods=['GET'])
    def teacher_attendance_calendar():
        try:
            client = _teacher_user_scoped_client()
            today = _teacher_daycare_today(client) if client is not None else None
        except Exception:
            today = None
        if today is None:
            return _teacher_read_unavailable(
                "Attendance calendar is unavailable right now."
            )

        raw_month = request.args.get("month")
        raw_year = request.args.get("year")
        try:
            current_month = int(raw_month) if raw_month is not None else today.month
            current_year = int(raw_year) if raw_year is not None else today.year
        except ValueError:
            return _teacher_read_unavailable(
                "Enter a valid month and year.",
                status=400,
            )
        if not 1 <= current_month <= 12 or not 1 <= current_year <= 9999:
            return _teacher_read_unavailable(
                "Enter a valid month and year.",
                status=400,
            )

        cal = calendar.Calendar(firstweekday=6)
        days = [
            datetime(current_year, current_month, day)
            for day in cal.itermonthdays(current_year, current_month)
            if day != 0
        ]

        month_name = datetime(current_year, current_month, 1).strftime("%B")

        weeks = [
            [
                (
                    {
                        "day": day,
                        "date": date(current_year, current_month, day).isoformat(),
                    }
                    if day
                    else None
                )
                for day in week
            ]
            for week in cal.monthdayscalendar(current_year, current_month)
        ]
        return _react_page_response(
            "Attendance Calendar | iCare Daycare",
            page_data={
                "page": "teacher-attendance-calendar",
                "state": "ready",
                "month": current_month,
                "monthName": month_name,
                "year": current_year,
                "weeks": weeks,
            },
            body_class="teacher-portal role-shell",
        )

    @app.route('/teacher/attendance/<string:selected_date>', methods=['GET', 'POST'])
    def teacher_attendance_date(selected_date):
        try:
            parsed_date = date.fromisoformat(selected_date)
        except (TypeError, ValueError):
            return _teacher_read_unavailable(
                "Enter a valid date.",
                status=400,
            )
        if parsed_date.isoformat() != selected_date:
            return _teacher_read_unavailable(
                "Enter a valid date.",
                status=400,
            )

        try:
            client = _teacher_user_scoped_client()
            roster = (
                _teacher_active_roster(client, parsed_date)
                if client is not None
                else None
            )
            if roster:
                result = _teacher_attendance_for_date(
                    client,
                    parsed_date,
                    roster,
                )
            elif roster == []:
                result = ([], [])
            else:
                result = None
        except Exception:
            result = None
        if result is None:
            return _teacher_read_unavailable(
                "Attendance records are unavailable right now."
            )

        saved_attendance, students = result

        return _react_page_response(
            "Attendance Record | iCare Daycare",
            page_data={
                "page": "teacher-attendance-date",
                "state": "ready",
                "date": parsed_date.isoformat(),
                "students": [
                    {
                        "id": student["id"],
                        "first_name": student["first_name"],
                        "last_name": student["last_name"],
                        "attendance_status": student["attendance_status"],
                    }
                    for student in students
                ],
                "savedAttendance": [
                    {
                        "status": record["status"],
                        "recorded_at": record["recorded_at"],
                        "student": {
                            "first_name": record["student"]["first_name"],
                            "last_name": record["student"]["last_name"],
                        },
                    }
                    for record in saved_attendance
                ],
            },
            body_class="teacher-portal role-shell",
        )

    @app.route('/teacher/students')
    @login_required
    def teacher_Students():
        search_query = request.args.get("search", "").strip()
        if len(search_query) > 100:
            return _teacher_read_unavailable(
                "Search text must be 100 characters or fewer.",
                status=400,
            )

        try:
            client = _teacher_user_scoped_client()
            today = _teacher_daycare_today(client) if client is not None else None
            students = (
                _teacher_active_roster(client, today)
                if client is not None and today is not None
                else None
            )
        except Exception:
            students = None
        if students is None:
            return _teacher_read_unavailable(
                "Student roster is unavailable right now."
            )

        if search_query:
            needle = search_query.casefold()
            students = [
                student
                for student in students
                if needle
                in f"{student['first_name']} {student['last_name']}".casefold()
            ]

        return _react_page_response(
            "Assigned Students | iCare Daycare",
            page_data={
                "page": "teacher-students",
                "state": "ready",
                "students": [
                    {
                        "id": student["id"],
                        "first_name": student["first_name"],
                        "last_name": student["last_name"],
                        "created_at": student["created_at"],
                    }
                    for student in students
                ],
            },
            body_class="teacher-portal role-shell",
        )

    @app.route('/teacher/view_student/<string:id>')
    def teacher_view_student(id):
        try:
            student_id = str(UUID(id))
        except (TypeError, ValueError, AttributeError):
            return _teacher_read_unavailable(
                "Student record not found.",
                status=404,
            )

        try:
            client = _teacher_user_scoped_client()
            record = (
                _teacher_student_record(client, student_id)
                if client is not None
                else None
            )
        except Exception:
            record = None
        if record is None:
            return _teacher_read_unavailable(
                "Student details are unavailable right now."
            )
        if not record:
            return _teacher_read_unavailable(
                "Student record not found.",
                status=404,
            )

        return _react_page_response(
            "Student Details | iCare Daycare",
            page_data={
                "page": "teacher-student-detail",
                "state": "ready",
                "student": record,
            },
            body_class="teacher-portal role-shell",
        )

    @app.route('/teacher_Progress', methods=['GET'])
    def teacher_Progress():
        return _teacher_read_unavailable(
            "Learning progress is unavailable because no learning-score data is modeled."
        )

    @app.route('/save_score', methods=['POST'])
    def save_score():
        return database_unavailable()

    @app.route('/teacher/reports', methods=['GET', 'POST'])
    def teacher_Reports():
        return _teacher_read_unavailable(
            "Report history is unavailable in the approved data model."
        )
