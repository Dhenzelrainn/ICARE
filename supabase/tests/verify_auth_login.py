"""Live AUTH-05 verification against the local Supabase stack and local Redis.

Prerequisites (local only, never a hosted project):
    supabase start --exclude vector
    docker run -d --name icare-auth-redis -p 127.0.0.1:6379:6379 redis:7-alpine

Run from the repository root:
    .venv/Scripts/python supabase/tests/verify_auth_login.py

Creates throwaway daycares, Auth users, and profiles, exercises the real
SupabaseAuthProvider through the Flask app, then removes every fixture.
"""
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "supabase" / "config.toml"
PROJECT_ID = re.search(
    r'^\s*project_id\s*=\s*"([^"]+)"',
    CONFIG.read_text(encoding="utf-8"),
    re.MULTILINE,
).group(1)
CONTAINER = f"supabase_db_{PROJECT_ID}"
REDIS_URL = os.environ.get("AUTH_VERIFY_REDIS_URL", "redis://127.0.0.1:6379/8")
REDIS_HOST = urlsplit(REDIS_URL).hostname
if urlsplit(REDIS_URL).scheme != "redis" or REDIS_HOST not in {
    "127.0.0.1",
    "localhost",
    "::1",
}:
    raise RuntimeError("refusing to use a non-local Redis URL")
TAG = uuid.uuid4().hex[:6]
PASSWORD = f"Local-Verify-{uuid.uuid4().hex}"


def run_psql(sql, *, check=True, timeout=30):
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
        timeout=timeout,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result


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
    require(result.returncode == 0, f"supabase status failed: {result.stderr}")
    return json.loads(result.stdout)


INFO = local_status()
URL = INFO["API_URL"]
PUBLISHABLE_KEY = INFO["PUBLISHABLE_KEY"]
SECRET_KEY = INFO["SECRET_KEY"]
AUTH_ADMIN_JWT = INFO["SERVICE_ROLE_KEY"]
require(
    re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", URL) is not None,
    f"refusing to verify against a non-local Supabase URL: {URL}",
)

os.environ["APP_ENV"] = "development"
os.environ["FLASK_DEBUG"] = "false"
os.environ["FLASK_SECRET_KEY"] = "local-auth-verification-secret-0123456789abcdef"
os.environ["REDIS_URL"] = REDIS_URL
os.environ["SUPABASE_URL"] = URL
os.environ["SUPABASE_PUBLISHABLE_KEY"] = PUBLISHABLE_KEY
os.environ["SUPABASE_SECRET_KEY"] = SECRET_KEY
os.environ["SUPABASE_AUTH_ADMIN_JWT"] = AUTH_ADMIN_JWT

sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
import redis  # noqa: E402
from app import app  # noqa: E402
from core.auth import SupabaseAuthProvider  # noqa: E402


ADMIN_HEADERS = {
    "apikey": SECRET_KEY,
    "Authorization": f"Bearer {AUTH_ADMIN_JWT}",
    "Content-Type": "application/json",
}
CREATED_USERS = []
CREATED_DAYCARES = []
STORE = redis.from_url(REDIS_URL)
INITIAL_REDIS_KEYS = set(STORE.scan_iter())

# Keep this verifier's server-side sessions separate from other local sessions.
if hasattr(app.session_interface, "key_prefix"):
    app.session_interface.key_prefix = f"icare-auth-verify:{TAG}:"


def make_daycare():
    daycare_id = str(uuid.uuid4())
    run_psql(
        "insert into public.daycares (id, name, timezone_name) values "
        f"('{daycare_id}', 'Auth Verification {TAG}', 'UTC');"
    )
    CREATED_DAYCARES.append(daycare_id)
    return daycare_id


def make_user(username, daycare_id, status="active"):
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
    require(response.status_code < 300, f"admin create_user failed: {response.text}")
    user_id = response.json()["id"]
    CREATED_USERS.append(user_id)
    scope = "NULL" if daycare_id is None else f"'{daycare_id}'"
    run_psql(
        "insert into public.profiles (id, username, role, status, daycare_id) "
        f"values ('{user_id}', '{username}', 'Teacher', '{status}', {scope});"
    )
    return user_id


def csrf_token(client, address):
    response = client.get("/login", environ_overrides={"REMOTE_ADDR": address})
    require(response.status_code == 200, "login form did not render")
    match = re.search(
        r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True)
    )
    require(match is not None, "login form has no CSRF token")
    return match.group(1)


def post_login(client, address, token, username, password=PASSWORD):
    return client.post(
        "/login",
        data={"csrf_token": token, "username": username, "password": password},
        environ_overrides={"REMOTE_ADDR": address},
    )


def address(suffix):
    return f"10.88.{uuid.uuid4().int % 200 + 1}.{suffix}"


def child(address_value, username):
    """Three rejected attempts from another process, sharing the Redis bucket."""
    app.config["AUTH_LOGIN_ENABLED"] = True
    client = app.test_client()
    token = csrf_token(client, address_value)
    codes = [
        post_login(client, address_value, token, username, "wrong").status_code
        for _ in range(3)
    ]
    require(codes == [303, 303, 303], f"child attempts were not rejected: {codes}")
    print(f"PASS child process attempts: {codes}")


def main():
    provider = app.extensions["icare_auth_provider"]
    require(isinstance(provider, SupabaseAuthProvider), "live provider was not wired")
    require(app.config["AUTH_LOGIN_ENABLED"] is True, "sign-in stayed disabled")
    require(
        type(app.session_interface).__name__ == "RedisSessionInterface",
        "sessions are not Redis-backed",
    )
    require(STORE.ping() is True, "local Redis is unreachable")
    print("PASS configuration: live provider, Redis sessions, sign-in enabled")

    daycare_a = make_daycare()
    daycare_b = make_daycare()
    username_one = f"live.teacher.{TAG}"
    username_two = f"live.other.{TAG}"
    user_one = make_user(username_one, daycare_a)
    user_two = make_user(username_two, daycare_b)

    real_validate = provider.validate_session
    revalidations = []

    def counting_validate(access_token, refresh_token, user_id):
        revalidations.append(user_id)
        return real_validate(access_token, refresh_token, user_id)

    provider.validate_session = counting_validate

    client = app.test_client()
    login_address = address(1)
    token = csrf_token(client, login_address)

    missing = client.post(
        "/login",
        data={"username": username_one, "password": PASSWORD},
        environ_overrides={"REMOTE_ADDR": login_address},
    )
    require(missing.status_code == 400, "login accepted a missing CSRF token")
    print("PASS login without CSRF token: 400")

    response = post_login(client, login_address, token, username_one)
    require(response.status_code == 302, f"valid login failed: {response.status_code}")
    require(
        response.headers["Location"] == "/teacherdashboard",
        f"unexpected role home: {response.headers['Location']}",
    )
    cookie = client.get_cookie("icare_session").value
    with client.session_transaction() as sess:
        access_token = sess.get("access_token")
        refresh_token = sess.get("refresh_token")
        role = sess.get("role")
        scope = sess.get("daycare_id")
    require(access_token and refresh_token, "tokens were not stored server-side")
    require(
        access_token not in cookie and refresh_token not in cookie,
        "the session cookie leaked Supabase tokens",
    )
    require(role == "Teacher" and scope == daycare_a, "wrong role or daycare scope")
    print("PASS valid login: 302 to role home, opaque cookie, server-side tokens")

    probe = client.get(
        "/teacher/students", environ_overrides={"REMOTE_ADDR": login_address}
    )
    require(probe.status_code == 200, "authenticated Teacher roster read failed")
    require(
        b"No students are assigned to you for this date." in probe.data,
        "an unassigned Teacher did not receive the explicit empty state",
    )
    require(revalidations and revalidations[-1] == user_one, "identity was not revalidated")
    print("PASS authenticated Teacher read: live identity, RLS, and empty state")

    denied = client.get(
        "/admin_dashboard", environ_overrides={"REMOTE_ADDR": login_address}
    )
    require(denied.status_code == 403, f"Teacher was not denied an Admin page: {denied.status_code}")
    anonymous = app.test_client().get("/admin_dashboard")
    require(
        anonymous.status_code == 302 and "/login" in anonymous.headers["Location"],
        "anonymous was not redirected from an Admin page",
    )
    print("PASS route matrix: Teacher denied Admin page (403), anonymous redirected")

    scoped = provider.create_user_scoped_client(access_token)
    columns = "id, username, role, status, daycare_id"
    own = scoped.table("profiles").select(columns).eq("id", user_one).execute()
    other = scoped.table("profiles").select(columns).eq("id", user_two).execute()
    require(len(own.data or []) == 1, "user token could not read its own profile")
    require(len(other.data or []) == 0, "RLS allowed a cross-user profile read")
    print("PASS RLS: own profile readable, other user's profile denied")

    wrong_client = app.test_client()
    wrong_address = address(2)
    wrong = post_login(
        wrong_client, wrong_address, csrf_token(wrong_client, wrong_address),
        username_one, "not-the-password",
    )
    unknown_client = app.test_client()
    unknown_address = address(3)
    unknown_username = f"no.such.user.{TAG}"
    unknown = post_login(
        unknown_client, unknown_address, csrf_token(unknown_client, unknown_address),
        unknown_username,
    )
    require(
        wrong.status_code == unknown.status_code == 303,
        "wrong password and unknown username differed",
    )
    wrong_body = wrong_client.get(
        wrong.headers["Location"], environ_overrides={"REMOTE_ADDR": wrong_address}
    ).get_data(as_text=True)
    unknown_body = unknown_client.get(
        unknown.headers["Location"], environ_overrides={"REMOTE_ADDR": unknown_address}
    ).get_data(as_text=True)
    require(
        "Invalid username or password." in wrong_body
        and "Invalid username or password." in unknown_body,
        "generic failure message was not shown",
    )
    require(unknown_username not in unknown_body, "unknown username was echoed back")
    print("PASS enumeration resistance: identical generic 303 for both failures")

    run_psql(f"update public.profiles set status='inactive' where id='{user_one}';")
    inactive_client = app.test_client()
    inactive_address = address(4)
    inactive = post_login(
        inactive_client, inactive_address, csrf_token(inactive_client, inactive_address),
        username_one,
    )
    require(inactive.status_code == 303, "inactive profile was allowed to sign in")
    revalidations.clear()
    revoked = client.get(
        "/teacher/students", environ_overrides={"REMOTE_ADDR": login_address}
    )
    require(
        revoked.status_code == 302 and "/login" in revoked.headers["Location"],
        "an inactive profile kept its authenticated session",
    )
    run_psql(f"update public.profiles set status='active' where id='{user_one}';")
    print("PASS inactive profile: login rejected and existing session cleared")

    limit_address = address(5)
    limit_client = app.test_client()
    limit_token = csrf_token(limit_client, limit_address)
    codes = [
        post_login(limit_client, limit_address, limit_token, username_one, "bad").status_code
        for _ in range(6)
    ]
    require(codes[-1] == 429, f"login attempts were not rate limited: {codes}")
    print(f"PASS rate limit: {codes}")

    shared_address = address(6)
    child_result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--child", shared_address, username_one],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )
    require(child_result.returncode == 0, f"child process failed: {child_result.stderr}")
    shared_client = app.test_client()
    shared_token = csrf_token(shared_client, shared_address)
    shared_codes = [
        post_login(shared_client, shared_address, shared_token, username_one, "bad").status_code
        for _ in range(3)
    ]
    require(
        shared_codes[-1] == 429,
        f"rate limit was not shared across processes: {shared_codes}",
    )
    print(f"PASS shared rate-limit storage across processes: {shared_codes}")

    fresh = app.test_client()
    fresh_address = address(7)
    fresh_token = csrf_token(fresh, fresh_address)
    require(
        post_login(fresh, fresh_address, fresh_token, username_one).status_code == 302,
        "logout fixture login failed",
    )
    with fresh.session_transaction() as sess:
        live_refresh = sess.get("refresh_token")
    out = fresh.post(
        "/logout",
        data={"csrf_token": csrf_token(fresh, fresh_address)},
        environ_overrides={"REMOTE_ADDR": fresh_address},
    )
    require(out.status_code == 303, f"logout failed: {out.status_code}")
    with fresh.session_transaction() as sess:
        require(
            not sess.get("access_token") and not sess.get("_user_id"),
            "logout left identity or tokens in the session",
        )
    reuse = httpx.post(
        f"{URL}/auth/v1/token?grant_type=refresh_token",
        headers={"apikey": PUBLISHABLE_KEY, "Content-Type": "application/json"},
        json={"refresh_token": live_refresh},
        timeout=30,
    )
    require(reuse.status_code >= 400, "the refresh token still worked after logout")
    print(f"PASS logout: session cleared, refresh token revoked ({reuse.status_code})")

    bad_csrf = fresh.post(
        "/logout",
        data={"csrf_token": "wrong"},
        environ_overrides={"REMOTE_ADDR": fresh_address},
    )
    require(bad_csrf.status_code == 400, "logout accepted a bad CSRF token")
    print("PASS logout CSRF rejection: 400")

    print("AUTH-05 LIVE VERIFICATION OK")


def cleanup():
    for user_id in CREATED_USERS:
        run_psql(f"delete from public.profiles where id='{user_id}';", check=False)
        try:
            httpx.delete(
                f"{URL}/auth/v1/admin/users/{user_id}",
                headers=ADMIN_HEADERS,
                timeout=30,
            )
        except Exception as exc:
            print(f"Cleanup warning: auth user {user_id}: {exc}")
    for daycare_id in CREATED_DAYCARES:
        result = run_psql(
            f"delete from public.daycares where id='{daycare_id}';", check=False
        )
        if result.returncode:
            print(f"Cleanup warning: daycare {daycare_id}: {result.stderr}")
    new_keys = [
        key for key in STORE.scan_iter() if key not in INITIAL_REDIS_KEYS
    ]
    for start in range(0, len(new_keys), 500):
        STORE.delete(*new_keys[start : start + 500])
    remaining = run_psql(
        "select (select count(*) from public.profiles) || ',' || "
        "(select count(*) from public.daycares) || ',' || "
        "(select count(*) from auth.users);",
        check=False,
    ).stdout.strip()
    print(f"Cleanup done; remaining profiles,daycares,auth_users = {remaining}")


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--child":
        child(sys.argv[2], sys.argv[3])
    else:
        try:
            main()
        finally:
            cleanup()
