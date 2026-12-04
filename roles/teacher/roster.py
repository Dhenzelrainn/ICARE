from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from flask import current_app, session
from flask_login import current_user


TEACHER_READ_PAGE_SIZE = 200
TEACHER_STUDENT_COLUMNS = "id,first_name,last_name,created_at"


def _teacher_user_scoped_client():
    provider = current_app.extensions.get("icare_auth_provider")
    access_token = session.get("access_token")
    if (
        not current_user.is_authenticated
        or current_user.role != "Teacher"
        or not isinstance(current_user.id, str)
        or not isinstance(current_user.daycare_id, str)
        or not isinstance(access_token, str)
        or not access_token
        or provider is None
    ):
        return None
    return provider.create_user_scoped_client(access_token)


def _teacher_select_rows(
    client,
    table_name,
    columns,
    *,
    filters=(),
    in_filter=None,
    order_by=("id",),
):
    rows = []
    offset = 0
    while True:
        query = client.table(table_name).select(columns)
        for operator, column, value in filters:
            query = getattr(query, operator)(column, value)
        if in_filter is not None:
            column, values = in_filter
            query = query.in_(column, values)
        for column in order_by:
            query = query.order(column)
        response = query.range(
            offset,
            offset + TEACHER_READ_PAGE_SIZE - 1,
        ).execute()
        batch = getattr(response, "data", None)
        if (
            not isinstance(batch, list)
            or len(batch) > TEACHER_READ_PAGE_SIZE
            or any(not isinstance(row, dict) for row in batch)
        ):
            return None
        rows.extend(batch)
        if len(batch) < TEACHER_READ_PAGE_SIZE:
            return rows
        offset += TEACHER_READ_PAGE_SIZE


def _teacher_daycare_today(client):
    daycare_id = current_user.daycare_id
    try:
        UUID(daycare_id)
    except (TypeError, ValueError, AttributeError):
        return None

    daycares = _teacher_select_rows(
        client,
        "daycares",
        "id,timezone_name",
        filters=(("eq", "id", daycare_id),),
    )
    if (
        daycares is None
        or len(daycares) != 1
        or daycares[0].get("id") != daycare_id
        or not isinstance(daycares[0].get("timezone_name"), str)
    ):
        return None
    try:
        return datetime.now(ZoneInfo(daycares[0]["timezone_name"])).date()
    except Exception:
        return None


def _teacher_active_roster(client, selected_date):
    selected_date_text = selected_date.isoformat()
    assignments = _teacher_select_rows(
        client,
        "teacher_batch_assignments",
        "batch_id,starts_on,ends_on",
        filters=(
            ("eq", "teacher_profile_id", current_user.id),
            ("eq", "daycare_id", current_user.daycare_id),
            ("lte", "starts_on", selected_date_text),
            ("gte", "ends_on", selected_date_text),
        ),
    )
    if assignments is None:
        return None

    batch_ids = set()
    for assignment in assignments:
        batch_id = assignment.get("batch_id")
        starts_on = assignment.get("starts_on")
        ends_on = assignment.get("ends_on")
        try:
            UUID(batch_id)
            assignment_start = date.fromisoformat(starts_on)
            assignment_end = date.fromisoformat(ends_on)
        except (TypeError, ValueError, AttributeError):
            return None
        if assignment_start > selected_date or assignment_end < selected_date:
            return None
        batch_ids.add(batch_id)
    if not batch_ids:
        return []

    placements = _teacher_select_rows(
        client,
        "student_batch_placements",
        "id,student_id,batch_id,starts_on,ends_on",
        filters=(("eq", "daycare_id", current_user.daycare_id),),
        in_filter=("batch_id", sorted(batch_ids)),
    )
    if placements is None:
        return None

    placement_ids_by_student = {}
    for placement in placements:
        placement_id = placement.get("id")
        student_id = placement.get("student_id")
        batch_id = placement.get("batch_id")
        starts_on = placement.get("starts_on")
        ends_on = placement.get("ends_on")
        try:
            UUID(placement_id)
            UUID(student_id)
            placement_start = date.fromisoformat(starts_on)
            placement_end = (
                date.fromisoformat(ends_on) if ends_on is not None else None
            )
        except (TypeError, ValueError, AttributeError):
            return None
        if (
            batch_id not in batch_ids
            or placement_start > selected_date
            or (
                placement_end is not None
                and placement_end < selected_date
            )
        ):
            continue
        placement_ids_by_student.setdefault(student_id, []).append(placement_id)
    if not placement_ids_by_student:
        return []

    students = _teacher_select_rows(
        client,
        "students",
        TEACHER_STUDENT_COLUMNS,
        filters=(("eq", "daycare_id", current_user.daycare_id),),
        in_filter=("id", sorted(placement_ids_by_student)),
        order_by=("last_name", "first_name", "id"),
    )
    if students is None:
        return None

    roster = []
    for student in students:
        student_id = student.get("id")
        first_name = student.get("first_name")
        last_name = student.get("last_name")
        created_at = student.get("created_at")
        try:
            UUID(student_id)
        except (TypeError, ValueError, AttributeError):
            return None
        if (
            student_id not in placement_ids_by_student
            or not all(
                isinstance(value, str) and value.strip()
                for value in (first_name, last_name, created_at)
            )
        ):
            return None
        roster.append({
            "id": student_id,
            "first_name": first_name,
            "last_name": last_name,
            "created_at": created_at,
            "placement_ids": placement_ids_by_student[student_id],
        })
    return roster


def _teacher_attendance_for_date(client, selected_date, roster):
    placement_to_student = {}
    for student in roster:
        for placement_id in student["placement_ids"]:
            placement_to_student[placement_id] = student
    placement_ids = sorted(placement_to_student)
    if not placement_ids:
        return [], roster

    records = _teacher_select_rows(
        client,
        "attendance_records",
        "id,placement_id,attendance_date,status,recorded_at",
        filters=(
            ("eq", "daycare_id", current_user.daycare_id),
            ("eq", "attendance_date", selected_date.isoformat()),
        ),
        in_filter=("placement_id", placement_ids),
        order_by=("recorded_at", "id"),
    )
    if records is None:
        return None

    saved_attendance = []
    statuses_by_student = {}
    for record in records:
        record_id = record.get("id")
        placement_id = record.get("placement_id")
        attendance_date = record.get("attendance_date")
        status = record.get("status")
        recorded_at = record.get("recorded_at")
        try:
            UUID(record_id)
            UUID(placement_id)
        except (TypeError, ValueError, AttributeError):
            return None
        if (
            placement_id not in placement_to_student
            or attendance_date != selected_date.isoformat()
            or status not in {"Present", "Absent"}
            or not isinstance(recorded_at, str)
            or not recorded_at.strip()
        ):
            return None

        student = placement_to_student[placement_id]
        saved_attendance.append({
            "id": record_id,
            "placement_id": placement_id,
            "attendance_date": attendance_date,
            "status": status,
            "recorded_at": recorded_at,
            "student": {
                "first_name": student["first_name"],
                "last_name": student["last_name"],
            },
        })
        statuses_by_student.setdefault(student["id"], set()).add(status)

    for student in roster:
        statuses = sorted(statuses_by_student.get(student["id"], set()))
        student["attendance_status"] = (
            ", ".join(statuses) if statuses else "Not recorded"
        )
    return saved_attendance, roster


def _teacher_student_record(client, student_id):
    records = _teacher_select_rows(
        client,
        "students",
        TEACHER_STUDENT_COLUMNS,
        filters=(
            ("eq", "id", student_id),
            ("eq", "daycare_id", current_user.daycare_id),
        ),
    )
    if records is None:
        return None
    if not records:
        return []
    if len(records) != 1:
        return None

    record = records[0]
    if (
        record.get("id") != student_id
        or not all(
            isinstance(record.get(column), str)
            and record[column].strip()
            for column in ("first_name", "last_name", "created_at")
        )
    ):
        return None
    return record
