"""Verify role reads against the local Supabase stack.

Run from the repository root:
    .venv/Scripts/python supabase/tests/verify_role_read_matrix.py
    .venv/Scripts/python supabase/tests/verify_role_read_matrix.py --browser

The optional browser mode starts a loopback-only Flask server with a temporary
login handoff. It never prints or embeds the generated test passwords.
"""
import argparse
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import uuid
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from flask import abort, redirect, request


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
CONFIG = ROOT / "supabase" / "config.toml"
PROJECT_ID = re.search(
    r'^\s*project_id\s*=\s*"([^"]+)"',
    CONFIG.read_text(encoding="utf-8"),
    re.MULTILINE,
).group(1)
CONTAINER = f"supabase_db_{PROJECT_ID}"
TAG = uuid.uuid4().hex[:8]
PASSWORD = f"Local-{uuid.uuid4().hex}-Aa9!"
PORT = int(os.environ.get("AUTH_MATRIX_PORT", "8768"))
VITE_PORT = int(os.environ.get("AUTH_MATRIX_VITE_PORT", "5174"))
BROKER_TOKEN = (
    os.environ.get("AUTH_MATRIX_BROKER_TOKEN")
    or secrets.token_urlsafe(32)
)
if re.fullmatch(r"[A-Za-z0-9_-]{43,}", BROKER_TOKEN) is None:
    raise RuntimeError("AUTH_MATRIX_BROKER_TOKEN must be a strong URL-safe token")
REDIS_URL = os.environ.get(
    "AUTH_MATRIX_REDIS_URL",
    "redis://127.0.0.1:6379/8",
)
REDIS_PARTS = urlsplit(REDIS_URL)
if REDIS_PARTS.scheme != "redis" or REDIS_PARTS.hostname not in {
    "127.0.0.1",
    "localhost",
    "::1",
}:
    raise RuntimeError("refusing to use a non-local Redis URL")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def local_status():
    result = subprocess.run(
        ["supabase", "status", "-o", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    require(result.returncode == 0, "local Supabase status is unavailable")
    info = json.loads(result.stdout)
    api_url = info["API_URL"]
    require(
        re.fullmatch(r"http://(127\.0\.0\.1|localhost)(:\d+)?", api_url)
        is not None,
        "refusing to use a non-local Supabase URL",
    )
    return info


INFO = local_status()
URL = INFO["API_URL"]
PUBLISHABLE_KEY = INFO["PUBLISHABLE_KEY"]
SECRET_KEY = INFO["SECRET_KEY"]
AUTH_ADMIN_JWT = INFO["SERVICE_ROLE_KEY"]
os.environ.update(
    APP_ENV="development",
    FLASK_DEBUG="false",
    FLASK_SECRET_KEY=secrets.token_urlsafe(32),
    REDIS_URL=REDIS_URL,
    SUPABASE_URL=URL,
    SUPABASE_PUBLISHABLE_KEY=PUBLISHABLE_KEY,
    SUPABASE_SECRET_KEY=SECRET_KEY,
    SUPABASE_AUTH_ADMIN_JWT=AUTH_ADMIN_JWT,
)

import httpx  # noqa: E402
import redis  # noqa: E402
import core.auth as auth_module  # noqa: E402
from app import app  # noqa: E402


app.config["AUTH_LOGIN_ENABLED"] = True
app.config["VITE_DEV_SERVER_ORIGIN"] = f"http://127.0.0.1:{VITE_PORT}"
if hasattr(app.session_interface, "key_prefix"):
    app.session_interface.key_prefix = f"icare-role-matrix:{TAG}:"

ADMIN_HEADERS = {
    "apikey": SECRET_KEY,
    "Authorization": f"Bearer {AUTH_ADMIN_JWT}",
    "Content-Type": "application/json",
}
STORE = redis.from_url(REDIS_URL)
INITIAL_REDIS_KEYS = set(STORE.scan_iter())
BASELINE_COUNTS = None
CREATED_USERS = []
CREATED_DAYCARES = []
CREATED_ROWS = {
    "student_batch_placements": [],
    "students": [],
    "teacher_batch_assignments": [],
    "batches": [],
    "sections": [],
    "school_years": [],
}
ROLE_USERS = {}
STUDENT_IDS = {}
DAYCARE_ID = str(uuid.uuid4())
CLEANED = False

ROLE_HOME_PATHS = {
    "SuperAdmin": "/super_admin/dashboard",
    "Admin": "/admin_dashboard",
    "Teacher": "/teacherdashboard",
    "Student": "/Dashboard",
}


def run_psql(sql, *, check=True):
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            CONTAINER,
            "psql",
            "-X",
            "-A",
            "-t",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "postgres",
        ],
        input=sql,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if check and result.returncode:
        raise RuntimeError("local fixture SQL failed")
    return result


def database_counts():
    result = run_psql(
        "select (select count(*) from public.profiles) || ',' || "
        "(select count(*) from public.daycares) || ',' || "
        "(select count(*) from auth.users) || ',' || "
        "(select count(*) from public.school_years) || ',' || "
        "(select count(*) from public.sections) || ',' || "
        "(select count(*) from public.batches) || ',' || "
        "(select count(*) from public.teacher_batch_assignments) || ',' || "
        "(select count(*) from public.students) || ',' || "
        "(select count(*) from public.student_batch_placements);"
    )
    return result.stdout.strip()


def create_auth_user(role, *, suffix=""):
    username = f"matrix{role.lower()}{suffix}{TAG}"
    response = httpx.post(
        f"{URL}/auth/v1/admin/users",
        headers=ADMIN_HEADERS,
        json={
            "email": f"{username}@local.test",
            "password": PASSWORD,
            "email_confirm": True,
        },
        timeout=30,
    )
    require(response.status_code < 300, "local Auth test-user creation failed")
    user_id = response.json()["id"]
    CREATED_USERS.append(user_id)

    daycare = "NULL" if role == "SuperAdmin" else f"'{DAYCARE_ID}'"
    run_psql(
        "insert into public.profiles (id, username, role, status, daycare_id) "
        f"values ('{user_id}', '{username}', '{role}', 'active', {daycare});"
    )
    return {"id": user_id, "username": username, "password": PASSWORD}


def create_fixtures():
    global BASELINE_COUNTS

    BASELINE_COUNTS = database_counts()
    CREATED_DAYCARES.append(DAYCARE_ID)
    daycare_result = run_psql(
        "insert into public.daycares (id, name, timezone_name) "
        f"values ('{DAYCARE_ID}', 'Auth Matrix {TAG}', 'Asia/Manila');",
    )

    ROLE_USERS["SuperAdmin"] = create_auth_user("SuperAdmin")
    ROLE_USERS["Admin"] = create_auth_user("Admin")
    ROLE_USERS["Teacher"] = create_auth_user("Teacher")
    ROLE_USERS["Student"] = create_auth_user("Student")
    ROLE_USERS["OtherStudent"] = create_auth_user("Student", suffix="other")

    school_year_id = str(uuid.uuid4())
    section_id = str(uuid.uuid4())
    assigned_batch_id = str(uuid.uuid4())
    other_batch_id = str(uuid.uuid4())
    teacher_assignment_id = str(uuid.uuid4())
    STUDENT_IDS["assigned"] = str(uuid.uuid4())
    STUDENT_IDS["other"] = str(uuid.uuid4())
    assigned_placement_id = str(uuid.uuid4())
    other_placement_id = str(uuid.uuid4())

    CREATED_ROWS["school_years"].append(school_year_id)
    CREATED_ROWS["sections"].append(section_id)
    CREATED_ROWS["batches"].extend((assigned_batch_id, other_batch_id))
    CREATED_ROWS["teacher_batch_assignments"].append(teacher_assignment_id)
    CREATED_ROWS["students"].extend(STUDENT_IDS.values())
    CREATED_ROWS["student_batch_placements"].extend(
        (assigned_placement_id, other_placement_id)
    )

    run_psql(
        "begin;\n"
        "insert into public.school_years "
        "(id, daycare_id, name, starts_on, ends_on) values "
        f"('{school_year_id}', '{DAYCARE_ID}', 'Matrix {TAG}', "
        "'2026-01-01', '2027-12-31');\n"
        "insert into public.sections (id, daycare_id, school_year_id, name) "
        f"values ('{section_id}', '{DAYCARE_ID}', '{school_year_id}', "
        f"'Matrix {TAG}');\n"
        "insert into public.batches (id, daycare_id, section_id, name) values "
        f"('{assigned_batch_id}', '{DAYCARE_ID}', '{section_id}', 'Assigned'), "
        f"('{other_batch_id}', '{DAYCARE_ID}', '{section_id}', 'Other');\n"
        "insert into public.teacher_batch_assignments "
        "(id, daycare_id, teacher_profile_id, batch_id, starts_on, ends_on) "
        "values "
        f"('{teacher_assignment_id}', '{DAYCARE_ID}', "
        f"'{ROLE_USERS['Teacher']['id']}', '{assigned_batch_id}', "
        "'2026-01-01', '2027-12-31');\n"
        "insert into public.students "
        "(id, daycare_id, profile_id, first_name, last_name) values "
        f"('{STUDENT_IDS['assigned']}', '{DAYCARE_ID}', "
        f"'{ROLE_USERS['Student']['id']}', 'Ava', 'Matrix'), "
        f"('{STUDENT_IDS['other']}', '{DAYCARE_ID}', "
        f"'{ROLE_USERS['OtherStudent']['id']}', 'Noah', 'Matrix');\n"
        "insert into public.student_batch_placements "
        "(id, daycare_id, student_id, batch_id, starts_on) values "
        f"('{assigned_placement_id}', '{DAYCARE_ID}', "
        f"'{STUDENT_IDS['assigned']}', '{assigned_batch_id}', '2026-09-01'), "
        f"('{other_placement_id}', '{DAYCARE_ID}', "
        f"'{STUDENT_IDS['other']}', '{other_batch_id}', '2026-09-01');\n"
        "commit;"
    )


_login_attempt = 0


def login_as(role):
    global _login_attempt

    _login_attempt += 1
    address = f"10.91.{(_login_attempt // 250) % 250 + 1}.{_login_attempt % 250 + 1}"
    client = app.test_client()
    form = client.get(
        "/login",
        environ_overrides={"REMOTE_ADDR": address},
    )
    require(form.status_code == 200, f"{role} login form failed")
    match = re.search(
        r'<meta name="csrf-token" content="([^"]+)"',
        form.get_data(as_text=True),
    )
    require(match is not None, f"{role} login page has no CSRF meta token")
    response = client.post(
        "/login",
        data={
            "csrf_token": match.group(1),
            "username": ROLE_USERS[role]["username"],
            "password": ROLE_USERS[role]["password"],
        },
        environ_overrides={"REMOTE_ADDR": address},
    )
    require(
        response.status_code == 302
        and response.headers.get("Location") == ROLE_HOME_PATHS[role],
        f"{role} local login did not reach its role home",
    )
    return client


def require_response(client, path, status, *, contains=(), excludes=()):
    response = client.get(path)
    require(
        response.status_code == status,
        f"unexpected response for {path}: {response.status_code}",
    )
    body = response.get_data(as_text=True)
    require(
        all(text in body for text in contains),
        f"expected content is missing from {path}",
    )
    require(
        all(text not in body for text in excludes),
        f"unexpected scoped content appeared in {path}",
    )
    return response


def require_page_data(client, path, page, *, status=200):
    response = require_response(client, path, status, contains=('id="root"',))
    match = re.search(
        r'<script id="icare-preview-data" type="application/json">(.*?)</script>',
        response.get_data(as_text=True),
        re.DOTALL,
    )
    require(match is not None, f"React data is missing from {path}")
    payload = json.loads(match.group(1))
    require(payload.get("page") == page, f"unexpected React data for {path}")
    return payload


def verify_role_reads():
    clients = {
        role: login_as(role)
        for role in ("SuperAdmin", "Admin", "Teacher", "Student")
    }

    api = clients["SuperAdmin"].get("/api/superadmin/admins")
    require(api.status_code == 200, "SuperAdmin Admin Accounts read failed")
    payload = api.get_json()
    admin_rows = payload.get("data", [])
    matrix_admin = next(
        (
            row
            for row in admin_rows
            if row.get("username") == ROLE_USERS["Admin"]["username"]
        ),
        None,
    )
    require(matrix_admin is not None, "SuperAdmin cannot read the test Admin")
    require(
        set(matrix_admin)
        == {"id", "username", "role", "status", "created_at"},
        "SuperAdmin Admin Accounts returned fields outside its allowlist",
    )
    require_response(
        clients["SuperAdmin"],
        "/super_admin/admins",
        200,
        contains=('id="root"',),
    )

    admin = clients["Admin"]
    for path in (
        "/admin_students",
        f"/view_admin_student/{STUDENT_IDS['assigned']}",
        "/admin/profile",
    ):
        require_response(admin, path, 200, contains=('id="root"',))
    rows = require_response(admin, "/api/admin/students", 200).get_json()["data"]
    by_id = {row["id"]: (row["first_name"], row["last_name"]) for row in rows}
    require(
        by_id.get(STUDENT_IDS["assigned"]) == ("Ava", "Matrix")
        and by_id.get(STUDENT_IDS["other"]) == ("Noah", "Matrix"),
        "Admin roster did not include both daycare students",
    )
    detail_path = f"/api/admin/students/{STUDENT_IDS['assigned']}"
    student = require_response(admin, detail_path, 200).get_json()["data"]
    require(
        (student["id"], student["first_name"], student["last_name"])
        == (STUDENT_IDS["assigned"], "Ava", "Matrix"),
        "Admin detail did not return the requested student",
    )
    profile = require_response(admin, "/api/admin/profile", 200).get_json()["data"]
    require(
        profile["username"] == ROLE_USERS["Admin"]["username"],
        "Admin profile did not return the signed-in account",
    )
    require_response(admin, "/admin_dashboard", 503, contains=('id="root"',))

    teacher = clients["Teacher"]
    dashboard = require_page_data(teacher, "/teacherdashboard", "teacher-dashboard")
    require(dashboard["totalStudents"] == 1, "Teacher dashboard count was not scoped")
    roster = require_page_data(teacher, "/teacher/students", "teacher-students")
    require(
        [student["id"] for student in roster["students"]] == [STUDENT_IDS["assigned"]],
        "Teacher roster did not contain exactly the assigned student",
    )
    detail = require_page_data(
        teacher,
        f"/teacher/view_student/{STUDENT_IDS['assigned']}",
        "teacher-student-detail",
    )
    require(
        detail["student"]["id"] == STUDENT_IDS["assigned"],
        "Teacher detail did not return the assigned student",
    )
    require_response(
        clients["Teacher"],
        f"/teacher/view_student/{STUDENT_IDS['other']}",
        404,
    )
    require_page_data(teacher, "/teacher/attendance/calendar", "teacher-attendance-calendar")
    attendance = require_page_data(
        teacher,
        f"/teacher/attendance/{date.today().isoformat()}",
        "teacher-attendance-date",
    )
    require(
        [(row["id"], row["attendance_status"]) for row in attendance["students"]]
        == [(STUDENT_IDS["assigned"], "Not recorded")],
        "Attendance did not return only the assigned student and expected status",
    )
    require_response(
        clients["Teacher"],
        "/teacher_Progress",
        503,
        contains=("Learning progress is unavailable",),
    )
    require_response(
        clients["Teacher"],
        "/teacher/reports",
        503,
        contains=("Report history is unavailable",),
    )

    student_dashboard = require_page_data(
        clients["Student"],
        f"/Dashboard?student_id={STUDENT_IDS['other']}",
        "student-dashboard",
    )
    require(
        student_dashboard["readState"] == "ready"
        and student_dashboard["student"] == {"first_name": "Ava", "last_name": "Matrix"},
        "Student dashboard did not stay scoped to the signed-in student",
    )

    role_pages = {
        "SuperAdmin": ("/super_admin/admins", "/api/superadmin/admins"),
        "Admin": ("/admin_students", "/admin/profile"),
        "Teacher": ("/teacher/students", "/teacher/attendance/calendar"),
        "Student": ("/Dashboard",),
    }
    for role, client in clients.items():
        for other_role, paths in role_pages.items():
            if other_role == role:
                continue
            for path in paths:
                response = client.get(path)
                require(
                    response.status_code == 403,
                    f"{role} was not denied {other_role} route {path}",
                )
        response = client.post("/save_score", data={"score": "100"})
        require(
            response.status_code == 503,
            f"{role} received a successful deferred score write",
        )

    anonymous = app.test_client()
    page = anonymous.get("/admin_students")
    api = anonymous.get("/api/superadmin/admins")
    require(
        page.status_code == 302
        and "/login" in page.headers.get("Location", ""),
        "anonymous Admin-page request was not redirected to login",
    )
    require(api.status_code == 401, "anonymous Admin Accounts API was not denied")
    print(
        "PASS live role reads: SuperAdmin, Admin, Teacher, and Student "
        "scopes, empty/unavailable states, and cross-student isolation"
    )
    print(
        "PASS live denials: anonymous and cross-role reads rejected; "
        "score writes remain unavailable"
    )


def _uuid_sql_list(values):
    return ", ".join(f"'{uuid.UUID(value)}'::uuid" for value in values)


def verify_activity_log():
    owner = login_as("SuperAdmin")
    first = login_as("Teacher")
    path = "/api/superadmin/activity"

    def activity_events():
        data = require_response(owner, path, 200).get_json()["data"]
        events = data.get("events") if isinstance(data, dict) else None
        require(isinstance(events, list), "activity list did not return an events array")
        return events

    events = activity_events()
    teacher = ROLE_USERS["Teacher"]["username"]
    login_event = next(row for row in events if row["actor_name"] == teacher and row["kind"] == "session.login")
    require(all("ip_address" not in row for row in events), "activity list exposed IPs")
    detail = f"{path}/{login_event['id']}"
    require_response(first, detail, 403)
    view = require_response(owner, detail, 200)
    require(bool(view.get_json()["data"]["ip_address"]), "activity details had no IP")
    require("no-store" in view.headers["Cache-Control"], "activity details were cacheable")
    second = login_as("Teacher")
    page = require_response(owner, "/super_admin/activity-log", 200)
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', page.text)
    require(csrf is not None, "activity page has no CSRF token")
    require(owner.post(f"{detail}/revoke").status_code == 400, "missing CSRF was accepted")
    require(first.post(f"{detail}/revoke").status_code == 403, "Teacher could revoke a session")
    data = {"csrf_token": csrf[1]}
    require(owner.post(f"{detail}/revoke", data=data).status_code == 200, "could not end session")
    require_response(first, "/teacher/students", 302)
    teacher_page = require_response(second, "/teacher/students", 200)
    require(owner.post(f"{detail}/revoke", data=data).status_code == 409, "session ended twice")
    teacher_csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', teacher_page.text)
    require(teacher_csrf is not None, "Teacher page has no CSRF token")
    require(second.post("/logout", data={"csrf_token": teacher_csrf[1]}).status_code == 303,
            "normal logout did not succeed")
    require_response(second, "/teacher/students", 302)
    events = activity_events()
    require(any(row["kind"] == "session.revoked" and row["target_name"] == teacher for row in events),
            "session revocation was not audited")
    require(any(row["kind"] == "session.logout" and row["actor_name"] == teacher for row in events),
            "normal logout was not audited")
    print("PASS live activity log: privacy, CSRF, revocation audit, and isolated session logout")


def cleanup():
    global CLEANED
    if CLEANED:
        return
    failures = []

    for table, ids in CREATED_ROWS.items():
        if ids:
            try:
                result = run_psql(
                    f"delete from public.{table} where id in "
                    f"({_uuid_sql_list(ids)});",
                    check=False,
                )
                if result.returncode:
                    failures.append(f"could not remove fixture rows from {table}")
            except Exception:
                failures.append(f"could not remove fixture rows from {table}")
    if CREATED_USERS:
        user_ids = _uuid_sql_list(CREATED_USERS)
        try:
            if app.extensions.get("icare_activity_store") is not None:
                audit_result = run_psql(
                    f"delete from public.portal_activity where actor_id in ({user_ids}) "
                    f"or target_id in ({user_ids});",
                    check=False,
                )
                if audit_result.returncode:
                    failures.append("could not remove fixture activity rows")
            profile_result = run_psql(
                f"delete from public.profiles where id in ({user_ids});",
                check=False,
            )
            if profile_result.returncode:
                failures.append("could not remove fixture profiles")
        except Exception:
            failures.append("could not remove fixture profiles")
        for user_id in CREATED_USERS:
            try:
                response = httpx.delete(
                    f"{URL}/auth/v1/admin/users/{uuid.UUID(user_id)}",
                    headers=ADMIN_HEADERS,
                    timeout=30,
                )
                if response.status_code >= 300:
                    if response.status_code != 404:
                        failures.append("could not remove a local Auth fixture")
            except Exception:
                failures.append("could not remove a local Auth fixture")
    for daycare_id in CREATED_DAYCARES:
        try:
            result = run_psql(
                f"delete from public.daycares where id = "
                f"'{uuid.UUID(daycare_id)}';",
                check=False,
            )
            if result.returncode:
                failures.append("could not remove a fixture daycare")
        except Exception:
            failures.append("could not remove a fixture daycare")

    try:
        new_keys = [
            key for key in STORE.scan_iter() if key not in INITIAL_REDIS_KEYS
        ]
        for start in range(0, len(new_keys), 500):
            STORE.delete(*new_keys[start : start + 500])
    except Exception:
        failures.append("could not remove newly created local Redis keys")

    if BASELINE_COUNTS is not None:
        try:
            current_counts = database_counts()
            if current_counts != BASELINE_COUNTS:
                failures.append(
                    "local database fixture counts did not return to baseline"
                )
        except Exception:
            failures.append("local database fixture counts did not return to baseline")
    require(not failures, "; ".join(failures))
    CLEANED = True
    print("PASS cleanup: temporary local rows and new Redis keys removed")


def _browser_destination(role):
    if role == "SuperAdmin":
        return "/super_admin/admins"
    if role == "Admin":
        return "/admin_students"
    if role == "Teacher":
        return "/teacher/students"
    if role == "Student":
        return f"/Dashboard?student_id={STUDENT_IDS['other']}"
    abort(404)


def install_browser_broker():
    def browser_login(token, role):
        if request.remote_addr not in {"127.0.0.1", "::1"}:
            abort(404)
        if not secrets.compare_digest(token, BROKER_TOKEN):
            abort(404)
        if role not in {"SuperAdmin", "Admin", "Teacher", "Student"}:
            abort(404)
        client = login_as(role)
        cookie = client.get_cookie(app.config["SESSION_COOKIE_NAME"])
        require(cookie is not None, "browser login session cookie was not created")
        response = redirect(_browser_destination(role))
        response.set_cookie(
            app.config["SESSION_COOKIE_NAME"],
            cookie.value,
            httponly=True,
            samesite="Lax",
            path="/",
        )
        return response

    def browser_cleanup(token):
        if request.remote_addr not in {"127.0.0.1", "::1"}:
            abort(404)
        if not secrets.compare_digest(token, BROKER_TOKEN):
            abort(404)
        cleanup()
        return "Temporary role-matrix fixtures removed.", 200

    auth_module.PUBLIC_ENDPOINTS = auth_module.PUBLIC_ENDPOINTS | frozenset(
        {"role_matrix_browser_login", "role_matrix_browser_cleanup"}
    )
    app.add_url_rule(
        "/__role_matrix__/<token>/login/<role>",
        endpoint="role_matrix_browser_login",
        view_func=browser_login,
        methods=["GET"],
    )
    app.add_url_rule(
        "/__role_matrix__/<token>/cleanup",
        endpoint="role_matrix_browser_cleanup",
        view_func=browser_cleanup,
        methods=["POST"],
    )


def require_port_available():
    require(
        1 <= PORT <= 65535 and 1 <= VITE_PORT <= 65535,
        "browser verification ports must be valid TCP ports",
    )
    for port in (PORT, VITE_PORT):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as exc:
                raise RuntimeError(
                    f"local browser verification port {port} is already in use"
                ) from exc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--activity", action="store_true", help="verify the live activity log")
    parser.add_argument(
        "--browser",
        action="store_true",
        help="keep fixtures alive for real-browser checks on loopback",
    )
    args = parser.parse_args()

    try:
        if args.browser:
            require_port_available()
            install_browser_broker()
        require(STORE.ping() is True, "local Redis is unreachable")
        if args.activity:
            from roles.superadmin.activity.portal_activity import ActivityStore

            app.extensions["icare_activity_store"] = ActivityStore(app.extensions["icare_runtime_settings"])
        create_fixtures()
        verify_role_reads()
        if args.activity:
            verify_activity_log()
        if not args.browser:
            return

        for role in ("SuperAdmin", "Admin", "Teacher", "Student"):
            print(
                f"{role} browser: http://127.0.0.1:{PORT}/__role_matrix__/"
                f"{BROKER_TOKEN}/login/{role}"
            )
        print(
            f"After browser checks, POST http://127.0.0.1:{PORT}"
            f"/__role_matrix__/{BROKER_TOKEN}/cleanup to remove the "
            "temporary rows."
        )
        app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
    finally:
        cleanup()


if __name__ == "__main__":
    main()
