from flask import Flask, render_template, request, redirect, url_for, session, flash, get_flashed_messages, jsonify, current_app, send_from_directory, make_response
from markupsafe import escape
from jinja2.utils import htmlsafe_json_dumps
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date, datetime, timedelta, timezone
from flask import Blueprint
teacher_bp = Blueprint('teacher', __name__)
from flask_login import login_required, current_user
from flask import abort
import os, json, re, tempfile
from dotenv import load_dotenv
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.exceptions import BadRequest
import calendar
from flask import g
from uuid import UUID
from zoneinfo import ZoneInfo
import httpx
import time
from datetime import datetime
from flask_session import Session as ServerSideSession
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from core.app_config import RuntimeSettings
from core.session_guard import discard_ended_sessions
from core.maintenance_mode import MaintenanceCache, format_manila
from core.login_attempts import (
    LOCKED_MESSAGE,
    LoginAttempts,
    LoginAttemptsUnavailable,
)
from core.session_policy import (
    BACKGROUND_ENDPOINTS,
    SecurityPolicyCache,
    expiry_reason,
)
from core.auth import (
    is_api_rule,
    maintenance_applies,
    DATABASE_UNAVAILABLE_BODY,
    ROLE_HOME_ENDPOINTS,
    AuthenticationExpired,
    AuthenticationRejected,
    AuthenticationUnavailable,
    IcareUser,
    SupabaseAuthProvider,
    authorize_request,
    issue_csrf_token,
    validate_csrf_token,
)
from shared.announcements.routes import register_announcement_routes
from shared.announcements.store import AnnouncementStore
from shared.learning_games import register_legacy_game_routes
from shared.help_feedback.routes import register_help_feedback_routes
from shared.help_feedback.store import HelpFeedbackStore
from roles.superadmin.activity.portal_activity import (
    ActivityStore,
    ActivityUnavailable,
    register_activity_routes,
)
from roles.superadmin.messages.events import SuperAdminMessageEventBroker
from roles.superadmin.messages.routes import register_superadmin_message_routes
from roles.superadmin.messages.store import SuperAdminMessageStore
from roles.superadmin.notifications import (
    SuperAdminNotificationsStore,
    register_superadmin_notifications_routes,
)
from roles.superadmin.settings.security import (
    SecurityPolicyStore,
    register_superadmin_security_settings_routes,
)
from roles.superadmin.settings.maintenance import (
    MaintenanceStore,
    register_superadmin_maintenance_settings_routes,
)
from roles.superadmin.settings.privacy_notice import (
    register_privacy_notice_routes,
)
from roles.superadmin.settings.privacy_notice_store import PrivacyNoticeStore
from roles.superadmin.settings.audit_retention import (
    SettingsAuditStore,
    is_settings_audit_api_path,
    log_settings_audit_security_attempt,
    register_settings_audit_routes,
)
from roles.superadmin.settings.general import (
    register_superadmin_general_settings_routes,
)
from roles.superadmin.settings.notifications import (
    SuperAdminNotificationPreferenceStore,
    register_superadmin_notification_settings_routes,
)

load_dotenv()

def to_date(date_str):
    try:
        return datetime.fromisoformat(date_str.replace("Z", ""))
    except:
        return None

# -------------------------------
# FLASK CONFIG
# -------------------------------
app = Flask(__name__)
_runtime_settings = RuntimeSettings.from_environment()
app.config.update(_runtime_settings.flask_config)
app.config.setdefault(
    "FRONTEND_DIST_DIR",
    os.path.join(app.root_path, "frontend", "dist"),
)
app.config.setdefault(
    "VITE_DEV_SERVER_ORIGIN",
    "http://127.0.0.1:5173",
)
app.extensions["icare_runtime_settings"] = _runtime_settings

app.config.setdefault(
    "AUTH_LOGIN_ENABLED",
    _runtime_settings.supabase_configured,
)
app.config.setdefault("SESSION_TYPE", "redis" if _runtime_settings.redis_url else "filesystem")
app.config.setdefault("SESSION_USE_SIGNER", True)
app.config.setdefault("SESSION_PERMANENT", False)
app.config.setdefault("SESSION_KEY_PREFIX", "icare:")
app.config.setdefault(
    "SESSION_FILE_DIR",
    os.path.join(tempfile.gettempdir(), "icare-flask-session"),
)
app.permanent_session_lifetime = timedelta(hours=12)

if _runtime_settings.redis_url:
    import redis

    app.config["SESSION_REDIS"] = redis.from_url(_runtime_settings.redis_url)
    app.extensions["icare_superadmin_message_event_broker"] = (
        SuperAdminMessageEventBroker(app.config["SESSION_REDIS"])
    )
ServerSideSession(app)
discard_ended_sessions(app.session_interface)

limiter = Limiter(
    get_remote_address,
    app=app,
    storage_uri=_runtime_settings.redis_url or "memory://",
    default_limits=[],
)

app.extensions["icare_login_attempts"] = LoginAttempts(
    app.config.get("SESSION_REDIS")
)
app.extensions["icare_security_policy"] = SecurityPolicyCache(None)
app.extensions["icare_maintenance"] = MaintenanceCache(None)

_auth_provider = None
if _runtime_settings.supabase_configured:
    _auth_provider = SupabaseAuthProvider(_runtime_settings)
app.extensions["icare_auth_provider"] = _auth_provider
if _runtime_settings.supabase_configured and os.getenv("ICARE_ACTIVITY_LOG_ENABLED") == "1":
    app.extensions["icare_activity_store"] = ActivityStore(_runtime_settings)
if _runtime_settings.supabase_configured:
    app.extensions["icare_announcement_store"] = AnnouncementStore(
        _runtime_settings
    )
    app.extensions["icare_settings_audit_store"] = SettingsAuditStore(
        _runtime_settings
    )
    app.extensions["icare_superadmin_notification_preference_store"] = (
        SuperAdminNotificationPreferenceStore(_runtime_settings)
    )
    app.extensions["icare_superadmin_notifications_store"] = (
        SuperAdminNotificationsStore(_runtime_settings)
    )
    app.extensions["icare_security_policy_store"] = SecurityPolicyStore(
        _runtime_settings
    )
    app.extensions["icare_security_policy"] = SecurityPolicyCache(
        app.extensions["icare_security_policy_store"].read_for_enforcement
    )
    app.extensions["icare_privacy_notice_store"] = PrivacyNoticeStore(
        _runtime_settings
    )
    app.extensions["icare_maintenance_store"] = MaintenanceStore(
        _runtime_settings
    )
    app.extensions["icare_maintenance"] = MaintenanceCache(
        app.extensions["icare_maintenance_store"].read_for_enforcement
    )
    app.extensions["icare_help_feedback_store"] = HelpFeedbackStore(
        _runtime_settings
    )
    app.extensions["icare_superadmin_message_store"] = (
        SuperAdminMessageStore(
            _runtime_settings,
            event_publisher=app.extensions.get(
                "icare_superadmin_message_event_broker"
            ),
        )
    )


def _database_unavailable():
    return DATABASE_UNAVAILABLE_BODY, 503


ADMIN_STUDENT_COLUMNS = "id,first_name,last_name,created_at"
ADMIN_STUDENT_READ_PAGE_SIZE = 500
TEACHER_READ_PAGE_SIZE = 200
TEACHER_STUDENT_COLUMNS = "id,first_name,last_name,created_at"
STUDENT_DASHBOARD_COLUMNS = "first_name,last_name"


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


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), geolocation=(), microphone=()"
    )
    font_sources = "'self' data: https://cdn.jsdelivr.net"
    style_sources = "'self' 'unsafe-inline' https://cdn.jsdelivr.net"
    script_sources = "'self' 'unsafe-inline' https://cdn.jsdelivr.net"
    connect_sources = "'self'"
    react_page_endpoints = {
        "login",
        "admin_dashboard",
        "admin_activities",
        "admin_profile",
        "admin_students",
        "view_admin_student",
        "view_student",
        "super_admin_dashboard",
        "super_admin_admin_registration",
        "superadmins_admins",
        "superadmin_archived_admins",
        "superadmin_teachers",
        "superadmin_archived_teachers",
        "superadmin_view_admin",
        "superadmin_view_teacher",
        "superadmin_students",
        "superadmin_students_archived",
        "superadmin_view_student",
        "superadmin_gamified",
    }
    is_react_page = request.endpoint in react_page_endpoints or getattr(
        g,
        "is_react_page_response",
        False,
    )
    if request.path.startswith("/super_admin/") and not is_react_page:
        font_sources += " https://fonts.gstatic.com"
        style_sources += " https://fonts.googleapis.com"
    if is_react_page:
        font_sources = "'self' data:"
        style_sources = "'self' 'unsafe-inline'"
        script_sources = "'self'"
    if is_react_page and current_app.config["APP_ENV"] != "production":
        vite_origin = current_app.config["VITE_DEV_SERVER_ORIGIN"].rstrip("/")
        vite_websocket_origin = vite_origin.replace(
            "http://", "ws://", 1
        ).replace("https://", "wss://", 1)
        script_sources += f" {vite_origin}"
        connect_sources += f" {vite_origin} {vite_websocket_origin}"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "base-uri 'self'; "
        "object-src 'none'; "
        "frame-ancestors 'none'; "
        "form-action 'self'; "
        "img-src 'self' data: blob:; "
        f"font-src {font_sources}; "
        f"style-src {style_sources}; "
        f"script-src {script_sources}; "
        f"connect-src {connect_sources}"
    )
    if current_app.config["APP_ENV"] == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response

# 🔐 Login Manager Setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'error'

@app.template_filter('datefmt')
def datefmt(value, fmt="%B %d, %Y"):
    """
    Safely format dates coming from API responses.
    Handles strings like '2024-01-10', datetime objects,
    and returns them without raising Jinja errors.
    """
    if not value:
        return ""

    # Already a datetime?
    if isinstance(value, datetime):
        return value.strftime(fmt)

    # Convert from string
    try:
        dt = datetime.strptime(value[:10], "%Y-%m-%d")
        return dt.strftime(fmt)
    except:
        return value  # fallback




# -------------------------------
# UPLOAD CONFIGURATION
# -------------------------------
basedir = os.path.abspath(os.path.dirname(__file__))

UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'reports')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

ADMIN_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'admin_profiles')
os.makedirs(ADMIN_UPLOAD_FOLDER, exist_ok=True)
app.config['ADMIN_UPLOAD_FOLDER'] = ADMIN_UPLOAD_FOLDER

STUDENT_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'student_profiles')
os.makedirs(STUDENT_UPLOAD_FOLDER, exist_ok=True)
app.config['STUDENT_UPLOAD_FOLDER'] = STUDENT_UPLOAD_FOLDER

ENROLL_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'enrollment_profiles')
os.makedirs(ENROLL_UPLOAD_FOLDER, exist_ok=True)
app.config['ENROLL_UPLOAD_FOLDER'] = ENROLL_UPLOAD_FOLDER

TEACHER_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'teacher_profiles')
os.makedirs(TEACHER_UPLOAD_FOLDER, exist_ok=True)
app.config["TEACHER_UPLOAD_FOLDER"] = os.path.join(app.root_path, "static/uploads/teacher_profiles")








# -------------------------------






# -------------------------------
# HELPERS & DECORATORS
# -------------------------------
# Route authorization is enforced centrally by auth.authorize_request (AUTH-06).
# The former superadmin_required/admin_required decorators trusted the session
# role and a stale 'user_id' key; the profile-backed route matrix replaces them.


# -------------------------------
# AUTH: LOGIN / LOGOUT
# -------------------------------
@app.context_processor
def inject_csrf_token():
    return {"csrf_token": issue_csrf_token}


@app.before_request
def enforce_session_limits():
    # Registered first, so an ended session never reaches the auth provider.
    if request.endpoint in {"static", "login", "logout"}:
        return
    user_id = session.get("_user_id")
    if not user_id:
        return
    now = time.time()
    policy = current_app.extensions["icare_security_policy"].current()
    reason = expiry_reason(session, policy, now)
    if reason:
        _record_rejected_activity_session(
            session.get("activity_session_id"), user_id, reason
        )
        session.clear()
        return
    session.setdefault("login_at", now)
    if request.endpoint in BACKGROUND_ENDPOINTS:
        session.setdefault("last_active_at", now)
    else:
        session["last_active_at"] = now


@app.before_request
def refresh_authenticated_identity():
    if request.endpoint in {"static", "login", "logout"}:
        return
    if session.get("_user_id"):
        current_user.is_authenticated


@app.before_request
def enforce_route_authorization():
    rule = request.url_rule.rule if request.url_rule else request.path
    response = authorize_request(request.endpoint, rule, request.method)
    if is_settings_audit_api_path(request.path) and response is not None:
        status = (
            response[1]
            if isinstance(response, tuple) and len(response) > 1
            else getattr(response, "status_code", None)
        )
        if status in {401, 403}:
            log_settings_audit_security_attempt("unauthorized")
    return response


# Registered after authorization, so its 401, 403, and redirects are unchanged.
@app.before_request
def enforce_maintenance():
    rule = request.url_rule.rule if request.url_rule else request.path
    window = current_app.extensions["icare_maintenance"].current()
    if window.state(datetime.now(timezone.utc)) != "active":
        return None
    if not maintenance_applies(request.endpoint, rule):
        return None
    ends_at = format_manila(window.ends_at)
    if is_api_rule(rule):
        response = jsonify(error=f"ICARE is under maintenance until {ends_at}.")
        response.status_code = 503
    else:
        response = make_response(_react_page_response(
            "Maintenance | iCare Daycare",
            page_data={
                "page": "maintenance",
                "endsAt": ends_at,
                "signedIn": current_user.is_authenticated,
            },
            body_class="maintenance-page",
            status=503,
        ))
    response.headers["Cache-Control"] = "no-store"
    return response


def _record_rejected_activity_session(identifier, user_id, reason):
    store = current_app.extensions.get("icare_activity_store")
    if not identifier or not user_id or store is None:
        return
    try:
        store.close_session(
            identifier,
            user_id,
            remote=False,
            reason=reason,
        )
    except ActivityUnavailable:
        current_app.logger.warning("Could not record an ended portal session")


@login_manager.user_loader
def load_user(user_id):
    if not current_app.config.get("AUTH_LOGIN_ENABLED", False):
        session.clear()
        return None

    provider = current_app.extensions.get("icare_auth_provider")
    access_token = session.get("access_token")
    refresh_token = session.get("refresh_token")
    if not provider or not access_token or not refresh_token:
        session.clear()
        return None

    try:
        result = provider.validate_session(
            access_token,
            refresh_token,
            user_id,
        )
    except AuthenticationExpired:
        _record_rejected_activity_session(
            session.get("activity_session_id"),
            user_id,
            "session_expired",
        )
        session.clear()
        return None
    except AuthenticationRejected:
        _record_rejected_activity_session(
            session.get("activity_session_id"),
            user_id,
            "unknown",
        )
        session.clear()
        return None

    activity_session = session.get("activity_session_id")
    if activity_session and request.endpoint != "logout":
        store = current_app.extensions.get("icare_activity_store")
        try:
            if store is None:
                raise ActivityUnavailable()
            active = store.is_active(activity_session, result.user.id)
        except ActivityUnavailable:
            abort(503)
        if not active:
            _record_rejected_activity_session(
                activity_session,
                result.user.id,
                "inactivity_timeout",
            )
            session.clear()
            return None

    session["access_token"] = result.tokens.access_token
    session["refresh_token"] = result.tokens.refresh_token
    if result.tokens.expires_at is not None:
        session["token_expires_at"] = result.tokens.expires_at
    session["username"] = result.user.username
    session["role"] = result.user.role
    session["daycare_id"] = result.user.daycare_id
    return IcareUser(result.user)


def _valid_login_input(username, password):
    return (
        1 <= len(username) <= 150
        and 1 <= len(password) <= 1024
        and "\r" not in username
        and "\n" not in username
    )


def _establish_authenticated_session(result):
    interface = current_app.session_interface
    if hasattr(interface, "regenerate"):
        interface.regenerate(session)
    session.clear()

    login_user(IcareUser(result.user))
    session["access_token"] = result.tokens.access_token
    session["refresh_token"] = result.tokens.refresh_token
    if result.tokens.expires_at is not None:
        session["token_expires_at"] = result.tokens.expires_at
    session["username"] = result.user.username
    session["role"] = result.user.role
    session["daycare_id"] = result.user.daycare_id
    session["login_at"] = session["last_active_at"] = time.time()
    issue_csrf_token()


@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if not current_app.config.get("AUTH_LOGIN_ENABLED", False):
        return _database_unavailable()

    if request.method == "GET":
        messages = get_flashed_messages(with_categories=True)
        if request.args.get("expired") == "1":
            messages.append(("error", "This page expired. Please sign in again."))
        response = make_response(
            _react_page_response("iCare Daycare | Login", login_messages=messages)
        )
        # A cached copy would submit a CSRF token the session no longer holds.
        response.headers["Cache-Control"] = "no-store"
        return response

    try:
        validate_csrf_token()
    except BadRequest:
        # Nothing is written to the session, so a forged post cannot replace it.
        return redirect(url_for("login", expired=1), code=303)
    provider = current_app.extensions.get("icare_auth_provider")
    if provider is None:
        return _database_unavailable()

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    if not _valid_login_input(username, password):
        flash("Invalid username or password.", "error")
        return redirect(url_for("login"), code=303)

    attempts = current_app.extensions["icare_login_attempts"]
    policy = current_app.extensions["icare_security_policy"].current()
    try:
        if attempts.is_locked(username):
            flash(LOCKED_MESSAGE, "error")
            return redirect(url_for("login"), code=303)
        try:
            result = provider.authenticate_credentials(username, password)
        except AuthenticationRejected:
            locked = attempts.record_failure(
                username,
                policy.max_failed_attempts,
                policy.lockout_minutes * 60,
            )
            flash(
                LOCKED_MESSAGE if locked else "Invalid username or password.",
                "error",
            )
            return redirect(url_for("login"), code=303)
        try:
            attempts.clear(username)
        except LoginAttemptsUnavailable:
            provider.sign_out(result.tokens.access_token, result.tokens.refresh_token)
            raise
    except (AuthenticationUnavailable, LoginAttemptsUnavailable):
        current_app.logger.warning("Sign-in could not be checked")
        return _database_unavailable()

    store = current_app.extensions.get("icare_activity_store")
    activity_session = None
    if store is not None:
        try:
            activity_session = store.record_login(
                result.user, request.remote_addr, request.user_agent.string,
            )
        except ActivityUnavailable:
            provider.sign_out(result.tokens.access_token, result.tokens.refresh_token)
            current_app.logger.warning("Could not register an authenticated portal session")
            return _database_unavailable()

    _establish_authenticated_session(result)
    if activity_session:
        session["activity_session_id"] = activity_session
    return redirect(url_for(ROLE_HOME_ENDPOINTS[result.user.role]))


@app.post('/api/mobile-login')
def mobile_login():
    return _database_unavailable()

@app.post('/api/mobile/superadmin/admins/<int:uid>/archive')
def mobile_superadmin_archive_admin(uid):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/admins/<int:uid>/reset-password')
def mobile_superadmin_reset_admin_password(uid):
    return _database_unavailable()


@app.post('/logout')
def logout():
    if not current_app.config.get("AUTH_LOGIN_ENABLED", False):
        return _database_unavailable()

    validate_csrf_token()
    access_token = session.get("access_token")
    refresh_token = session.get("refresh_token")
    provider = current_app.extensions.get("icare_auth_provider")
    activity_session = session.get("activity_session_id")
    activity_user = session.get("_user_id")
    store = current_app.extensions.get("icare_activity_store")
    if activity_session and activity_user and store is not None:
        try:
            store.close_session(
                activity_session,
                activity_user,
                remote=False,
                reason="manual_logout",
            )
        except ActivityUnavailable:
            current_app.logger.warning("Could not record a portal logout")

    # A new id retires the old one, so requests still running cannot revive it.
    current_app.session_interface.regenerate(session)
    logout_user()
    session.clear()
    if provider and access_token and refresh_token:
        try:
            provider.sign_out(access_token, refresh_token)
        except Exception:
            pass

    flash("Logged out.", "info")
    return redirect(url_for("login"), code=303)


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


@app.route('/colors')
def colors_main():
    return _react_page_response("Colors | Choose Difficulty", body_class="color-game-page")

@app.route('/colors/easycolors')
def easycolors():
    return _react_page_response("Easy Colors | Choose Round", body_class="color-game-page")

@app.route('/colors/easy/1')
def colors_easy_round1():
    return _react_page_response("Easy Colors | Round 1", body_class="color-game-page")

@app.route('/colors/easy/2')
def colors_easy_round2():
    return _react_page_response("Easy Colors | Round 2", body_class="color-game-page")

@app.route('/colors/easy/3')
def colors_easy_round3():
    return _react_page_response("Easy Colors | Round 3", body_class="color-game-page")

@app.route('/colors/mediumcolors')
def mediumcolors():
    return _react_page_response("Medium Colors | Choose Round", body_class="color-game-page")

@app.route('/colors/medium_round1')
def medium_round1():
    return _react_page_response("Medium Colors | Round 1", body_class="color-game-page")

@app.route('/colors/medium_round2')
def medium_round2():
    return _react_page_response("Medium Colors | Round 2", body_class="color-game-page")

@app.route('/colors/medium_round3')
def medium_round3():
    return _react_page_response("Medium Colors | Round 3", body_class="color-game-page")

@app.route('/colors/hardcolors')
def hardcolors():
    return _react_page_response("Hard Colors | Choose Round", body_class="color-game-page")

@app.route('/colors/hard_round1')
def hard_round1():
    return _react_page_response("Hard Colors | Round 1", body_class="color-game-page")

@app.route('/colors/hard_round2')
def hard_round2():
    return _react_page_response("Hard Colors | Round 2", body_class="color-game-page")

@app.route('/colors/hard_round3')
def hard_round3():
    return _react_page_response("Hard Colors | Round 3", body_class="color-game-page")

@app.route('/colors/extremecolors')
def extremecolors():
    return _react_page_response("Extreme Colors | Choose Round", body_class="color-game-page")

@app.route('/colors/extreme_round1')
def extreme_round1():
    return _react_page_response("Extreme Colors | Round 1", body_class="color-game-page")

@app.route('/colors/extreme_round2')
def extreme_round2():
    return _react_page_response("Extreme Colors | Round 2", body_class="color-game-page")

@app.route('/colors/extreme_round3')
def extreme_round3():
    return _react_page_response("Extreme Colors | Round 3", body_class="color-game-page")

@app.route('/shapes')
def shapes_main():
    return _react_page_response("Shapes | Choose Difficulty", body_class="game-menu-page")

@app.route('/shapes/easyshapes')
def easyshapes():
    return _react_page_response("Easy Shapes | Choose Round", body_class="game-menu-page")

@app.route('/shapes/easyshapes_r1')
def easyshapes_r1():
    return _react_page_response("Easy Shapes | Round 1", body_class="game-menu-page")

@app.route('/shapes/easyshapes_r2')
def easyshapes_r2():
    return _react_page_response("Easy Shapes | Round 2", body_class="game-menu-page")

@app.route('/shapes/easyshapes_r3')
def easyshapes_r3():
    return _react_page_response("Easy Shapes | Round 3", body_class="game-menu-page")

@app.route('/shapes/mediumshapes')
def mediumshapes():
    return _react_page_response("Medium Shapes | Choose Round", body_class="game-menu-page")

@app.route('/shapes/mediumshapes_r1')
def mediumshapes_r1():
    return _react_page_response("Medium Shapes | Round 1", body_class="game-menu-page")

@app.route('/shapes/mediumshapes_r2')
def mediumshapes_r2():
    return _react_page_response("Medium Shapes | Round 2", body_class="game-menu-page")

@app.route('/shapes/mediumshapes_r3')
def mediumshapes_r3():
    return _react_page_response("Medium Shapes | Round 3", body_class="game-menu-page")

@app.route('/shapes/hardshapes')
def hardshapes():
    return _react_page_response("Hard Shapes | Choose Round", body_class="game-menu-page")

@app.route('/shapes/hardshapes_r1')
def hardshapes_r1():
    return _react_page_response("Hard Shapes | Round 1", body_class="game-menu-page")

@app.route('/shapes/hardshapes_r2')
def hardshapes_r2():
    return _react_page_response("Hard Shapes | Round 2", body_class="game-menu-page")

@app.route('/shapes/hardshapes_r3')
def hardshapes_r3():
    return _react_page_response("Hard Shapes | Round 3", body_class="game-menu-page")

@app.route('/shapes/extremeshapes')
def extremeshapes():
    return _react_page_response("Extreme Shapes | Choose Round", body_class="game-menu-page")

@app.route('/shapes/extremeshapes_r1')
def extremeshapes_r1():
    return _react_page_response("Extreme Shapes | Round 1", body_class="game-menu-page")

@app.route('/shapes/extremeshapes_r2')
def extremeshapes_r2():
    return _react_page_response("Extreme Shapes | Round 2", body_class="game-menu-page")

@app.route('/shapes/extremeshapes_r3')
def extremeshapes_r3():
    return _react_page_response("Extreme Shapes | Round 3", body_class="game-menu-page")

@app.route('/letters')
def letters_main():
    return _react_page_response("Letters | Choose Difficulty", body_class="game-menu-page")

@app.route('/letters/easyletters')
def easyletters():
    return _react_page_response("Easy Letters | Choose Round", body_class="game-menu-page")

@app.route('/letters/easyletters_r1')
def easyletters_r1():
    return _react_page_response("Easy Letters | Round 1", body_class="game-menu-page")

@app.route('/letters/easyletters_r2')
def easyletters_r2():
    return _react_page_response("Easy Letters | Round 2", body_class="game-menu-page")

@app.route('/letters/easyletters_r3')
def easyletters_r3():
    return _react_page_response("Easy Letters | Round 3", body_class="game-menu-page")

@app.route('/letters/mediumletters')
def mediumletters():
    return _react_page_response("Medium Letters | Choose Round", body_class="game-menu-page")

@app.route('/letters/mediumletters_r1')
def mediumletters_r1():
    return _react_page_response("Medium Letters | Round 1", body_class="game-menu-page")

@app.route('/letters/mediumletters_r2')
def mediumletters_r2():
    return _react_page_response("Medium Letters | Round 2", body_class="game-menu-page")

@app.route('/letters/mediumletters_r3')
def mediumletters_r3():
    return _react_page_response("Medium Letters | Round 3", body_class="game-menu-page")

@app.route('/letters/hardletters')
def hardletters():
    return _react_page_response("Hard Letters | Choose Round", body_class="game-menu-page")

@app.route('/letters/hardletters_r1')
def hardletters_r1():
    return _react_page_response("Hard Letters | Round 1", body_class="game-menu-page")

@app.route('/letters/hardletters_r2')
def hardletters_r2():
    return _react_page_response("Hard Letters | Round 2", body_class="game-menu-page")

@app.route('/letters/hardletters_r3')
def hardletters_r3():
    return _react_page_response("Hard Letters | Round 3", body_class="game-menu-page")

@app.route('/letters/extremeletters')
def extremeletters():
    return _react_page_response("Extreme Letters | Choose Round", body_class="game-menu-page")

@app.route('/letters/extremeletters_r1')
def extremeletters_r1():
    return _react_page_response("Extreme Letters | Round 1", body_class="game-menu-page")

@app.route('/letters/extremeletters_r2')
def extremeletters_r2():
    return _react_page_response("Extreme Letters | Round 2", body_class="game-menu-page")

@app.route('/letters/extremeletters_r3')
def extremeletters_r3():
    return _react_page_response("Extreme Letters | Round 3", body_class="game-menu-page")

@app.route('/animals')
def animals_main():
    return _react_page_response("Animals | Choose Difficulty", body_class="game-menu-page")

@app.route('/fruitsveg')
def fruitsveg_main():
    return _react_page_response("Fruits & Vegetables | Choose Difficulty", body_class="game-menu-page")

@app.route('/daysmonths')
def daysmonths_main():
    return _react_page_response("Days & Months | Choose Difficulty", body_class="game-menu-page")

@app.route('/weather')
def weather_main():
    return _react_page_response("Weather | Choose Difficulty", body_class="game-menu-page")

@app.route('/opposites')
def opposites_main():
    return _react_page_response("Opposites | Choose Difficulty", body_class="game-menu-page")

@app.route('/numbers')
def numbers_main():
    return _react_page_response("Numbers | Choose Difficulty", body_class="game-menu-page")

@app.route('/bodyparts')
def bodyparts_main():
    return _react_page_response("Body Parts | Choose Difficulty", body_class="game-menu-page")



# -------------------------------
# ADMIN PAGE
# -------------------------------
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



# ================================================
# ADMIN EDIT PROFILE (FIXED VERSION)
# ================================================
@app.route('/admin/edit_profile', methods=['GET', 'POST'])
@login_required
def admin_edit_profile():
    return _database_unavailable()


@app.context_processor
def inject_admin_sidebar_data():
    return {}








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
    return _database_unavailable()


@app.route('/admin/archived_students')
def admin_archived_students():
    return _admin_read_unavailable()

@app.route('/admin/restore_student/<int:id>', methods=['POST'])
def restore_student(id):
    return _database_unavailable()

@app.route('/delete_student_permanent/<int:id>', methods=['POST'])
def delete_student_permanent(id):
    return _database_unavailable()

@app.route('/admin_enrollment')
def admin_enrollment():
    return _react_page_response(
        "Page unavailable | Admin | iCare",
        body_class="admin-portal role-shell",
        status=503,
    )





from random import randint
from werkzeug.security import generate_password_hash

@app.post('/approve_enrollment/<int:id>')
def approve_enrollment(id):
    return _database_unavailable()









@app.post('/reject_enrollment/<int:id>')
def reject_enrollment(id):
    return _database_unavailable()



@app.route('/delete_enrollment/<int:id>', methods=['POST'])
def delete_enrollment(id):
    return _database_unavailable()

@app.route('/admin/add-enrollment', methods=['GET', 'POST'])
def admin_add_enrollment():
    return _database_unavailable()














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
    return _database_unavailable()


@app.route('/admin/delete_graduated_student/<int:id>', methods=['POST'])
def delete_graduated_student(id):
    return _database_unavailable()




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
    except Exception as e:
        print("Error loading barangays.json:", e)
        return jsonify({"error": str(e)}), 500

# -------------------------
# SAVE TEACHER (FULL FIXED)
# -------------------------
@app.route('/save_teacher', methods=['POST'])
def save_teacher():
    return _database_unavailable()







@app.route("/view_teacher/<int:id>")
def view_teacher(id):
    return _react_page_response(
        "Teacher Profile | Admin | iCare",
        body_class="admin-portal role-shell",
    )


@app.route('/edit_teacher/<int:id>', methods=['GET', 'POST'])
def edit_teacher(id):
    return _database_unavailable()





@app.route('/delete_teacher/<int:id>')
def delete_teacher(id):
    return _database_unavailable()


@app.route('/archive_teacher/<int:id>')
def archive_teacher(id):
    return _database_unavailable()


@app.route('/admin/archived_teachers')
def admin_archived_teachers():
    return _react_page_response(
        "Archived Teachers | Admin | iCare",
        body_class="admin-portal role-shell",
    )


@app.route('/restore_teacher/<int:id>')
def restore_teacher(id):
    return _database_unavailable()


@app.route('/delete_teacher_permanent/<int:id>')
def delete_teacher_permanent(id):
    return _database_unavailable()





@app.route('/submit_report', methods=['GET', 'POST'])
@login_required
def submit_report():
    return _database_unavailable()




@app.route('/delete_report/<int:report_id>', methods=['POST'])
def delete_report(report_id):
    return _database_unavailable()



# ================================
# EDIT STUDENT ACCOUNT - SHOW FORM
# ================================

@app.route('/edit_student_account/<int:id>', methods=['GET', 'POST'])
def edit_student_account(id):
    return _database_unavailable()




@app.route('/update_student_account/<int:id>', methods=['POST'])
def update_student_account(id):
    return _database_unavailable()






#  Deactivate Student Account
@app.route('/deactivate_student_account/<int:id>')
def deactivate_student_account(id):
    return _database_unavailable()






#  Activate Student Account
@app.route('/activate_student_account/<int:id>')
def activate_student_account(id):
    return _database_unavailable()






@app.route('/delete_student_account/<int:id>', methods=['POST'])
def delete_student_account(id):
    return _database_unavailable()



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
    return _database_unavailable()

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
    return _database_unavailable()



@app.route('/teacher/reports', methods=['GET', 'POST'])
def teacher_Reports():
    return _teacher_read_unavailable(
        "Report history is unavailable in the approved data model."
    )


# -------------------------------
# SUPERADMIN ROUTES
# -------------------------------
def _append_json_script(document, element_id, value):
    """Add escaped JSON data before </body>, or return None without one."""
    payload = htmlsafe_json_dumps(value, dumps=current_app.json.dumps)
    script = f'<script id="{element_id}" type="application/json">{payload}</script>'
    document, count = re.subn(
        r"</body>",
        lambda _: f"{script}</body>",
        document,
        count=1,
        flags=re.IGNORECASE,
    )
    return document if count == 1 else None


def _react_page_response(
    title,
    preview_data=None,
    login_messages=None,
    *,
    page_data=None,
    body_class="superadmin-portal role-shell",
    status=200,
):
    g.is_react_page_response = True
    is_login_page = login_messages is not None
    if current_app.config["APP_ENV"] == "production":
        index_path = os.path.join(
            current_app.config["FRONTEND_DIST_DIR"],
            "index.html",
        )
        try:
            with open(index_path, encoding="utf-8") as index_file:
                document = index_file.read()
        except OSError:
            return "Frontend application is unavailable.", 503

        title_match = re.search(
            r"<title>.*?</title>",
            document,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if title_match is None or re.search(
            r"</head>",
            document,
            flags=re.IGNORECASE,
        ) is None:
            return "Frontend application is unavailable.", 503
        document = re.sub(
            r"<title>.*?</title>",
            f"<title>{escape(title)}</title>",
            document,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
        csrf_meta = (
            '<meta name="csrf-token" content="'
            f'{escape(issue_csrf_token())}">'
        )
        document = re.sub(
            r"</head>",
            f"{csrf_meta}</head>",
            document,
            count=1,
            flags=re.IGNORECASE,
        )
        rendered_body_class = "login-page" if is_login_page else body_class
        document, body_count = re.subn(
            r"<body\b[^>]*>",
            f'<body class="{escape(rendered_body_class)}">',
            document,
            count=1,
            flags=re.IGNORECASE,
        )
        if body_count != 1:
            return "Frontend application is unavailable.", 503

        if is_login_page:
            login_assets = (
                '<meta name="theme-color" content="#0b2c80">'
                '<link rel="preload" href="/static/fonts/fredoka-latin.woff2" '
                'as="font" type="font/woff2" crossorigin>'
                '<link rel="preload" href="/static/fonts/inter-latin-wght-normal.woff2" '
                'as="font" type="font/woff2" crossorigin>'
                '<link rel="stylesheet" href="/static/css/login.css">'
            )
            document = re.sub(
                r"</head>",
                f"{login_assets}</head>",
                document,
                count=1,
                flags=re.IGNORECASE,
            )
            document = _append_json_script(
                document, "icare-login-messages", login_messages
            )
            if document is None:
                return "Frontend application is unavailable.", 503
        # preview_data holds fixtures and never reaches a production document.
        if page_data is not None:
            document = _append_json_script(
                document, "icare-preview-data", page_data
            )
            if document is None:
                return "Frontend application is unavailable.", 503
        return document, status, {"Content-Type": "text/html; charset=utf-8"}

    host_context = {
        "title": title,
        "vite_dev_origin": current_app.config["VITE_DEV_SERVER_ORIGIN"].rstrip("/"),
        "body_class": "login-page" if is_login_page else body_class,
    }
    host_document = render_template(
        "react_host.html",
        **host_context,
        preview_data=preview_data if page_data is None else page_data,
        login_messages=login_messages,
    )
    if status == 200:
        return host_document
    return host_document, status


register_legacy_game_routes(app, _react_page_response)
register_activity_routes(app, _react_page_response)
register_announcement_routes(app, _react_page_response)
register_help_feedback_routes(app, _react_page_response)
register_superadmin_message_routes(app, _react_page_response)
register_settings_audit_routes(app)
register_superadmin_general_settings_routes(app)
register_superadmin_security_settings_routes(app)
register_superadmin_maintenance_settings_routes(app)
register_privacy_notice_routes(app, _react_page_response)
register_superadmin_notification_settings_routes(app)
register_superadmin_notifications_routes(app)


@app.get("/frontend-assets/assets/<path:filename>")
def frontend_assets(filename):
    asset_directory = os.path.join(
        current_app.config["FRONTEND_DIST_DIR"],
        "assets",
    )
    return send_from_directory(asset_directory, filename)


@app.route('/super_admin/dashboard')
def super_admin_dashboard():
    return _react_page_response("Super Admin Dashboard | iCare")


@app.get('/super_admin/settings')
def superadmin_settings_page():
    return _react_page_response("Settings | Super Admin | iCare")


@app.get('/super_admin/admins/register')
def super_admin_admin_registration():
    return _react_page_response("Admin Accounts | Super Admin | iCare")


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



@app.route('/super_admin/admins')
def superadmins_admins():
    return _react_page_response("Admin Accounts | Super Admin | iCare")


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
    return _database_unavailable()


@app.post("/super_admin/admins/<int:uid>/toggle")
def superadmin_toggle_admin(uid):
    return _database_unavailable()


@app.route("/superadmin/view_admin/<int:uid>")
def superadmin_view_admin(uid):
    return _react_page_response("Admin information | Super Admin | iCare")




@app.post("/superadmin/archive_admin/<int:uid>")
def superadmin_archive_admin(uid):
    return _database_unavailable()



@app.post("/superadmin/restore_admin/<int:uid>")
def superadmin_restore_admin(uid):
    return _database_unavailable()


@app.route("/superadmin/archived_admins")
def superadmin_archived_admins():
    return _react_page_response("Archived Admins | Super Admin | iCare")




@app.post("/superadmin/delete_admin/<int:uid>")
def superadmin_delete_admin(uid):
    return _database_unavailable()



@app.route('/super_admin/teachers')
def superadmin_teachers():
    return _react_page_response("Teachers | Super Admin | iCare")



@app.route('/superadmin/archived_teachers')
def superadmin_archived_teachers():
    return _react_page_response("Archived Teachers | Super Admin | iCare")


@app.post('/superadmin/archive_teacher/<int:id>')
def superadmin_archive_teacher(id):
    return _database_unavailable()


@app.post('/superadmin/restore_teacher/<int:id>')
def superadmin_restore_teacher(id):
    return _database_unavailable()


@app.post('/superadmin/delete_teacher_permanent/<int:id>')
def superadmin_delete_teacher_permanent(id):
    return _database_unavailable()



@app.post('/superadmin_delete_teacher/<int:id>')
def superadmin_delete_teacher(id):
    return _database_unavailable()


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
    return _database_unavailable()



@app.post('/super_admin/students/<int:sid>/toggle_graduated')
def superadmin_toggle_graduated(sid):
    return _database_unavailable()


@app.post('/superadmin_delete_student/<int:sid>')
def superadmin_delete_student(sid):
    return _database_unavailable()


@app.get('/super_admin/games-activities')
def superadmin_games_activities():
    return _react_page_response("Games & Activities | Super Admin | iCare")


@app.route('/super_admin/gamified')
def superadmin_gamified():
    return _react_page_response("Activity Records | Super Admin | iCare")


@app.route('/super_admin/gamified/<int:aid>/update', methods=['POST'])
def superadmin_update_activity(aid):
    return _database_unavailable()


@app.route('/superadmin/api/barangays')
def api_barangays():
    json_path = os.path.join(current_app.root_path, 'static', 'data', 'laguna_address.json')

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    barangays = []
    for muni in data.values():
        barangays.extend(muni)

    return jsonify(barangays)


# -------------------------------
# FIXED: REGISTER ADMIN
@app.post('/super_admin/admins/add')
def super_admin_register_admin():
    return _database_unavailable()


@app.post('/api/mobile/superadmin/register-admin')
def mobile_superadmin_register_admin():
    return _database_unavailable()

@app.post('/api/mobile/superadmin/admins/<int:uid>/restore')
def mobile_superadmin_restore_admin(uid):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/admins/<int:uid>/delete-permanent')
def mobile_superadmin_delete_admin_permanent(uid):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/archive')
def mobile_superadmin_archive_teacher(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/restore')
def mobile_superadmin_restore_teacher(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/delete-permanent')
def mobile_superadmin_delete_teacher_permanent(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/students/<int:student_id>/archive')
def mobile_superadmin_archive_student(student_id):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/students/<int:student_id>/delete-permanent')
def mobile_superadmin_delete_student_permanent(student_id):
    return _database_unavailable()


@app.post('/api/mobile/superadmin/activities/<int:activity_id>/update')
def mobile_superadmin_update_activity(activity_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/archive')
def mobile_admin_archive_teacher(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/delete')
def mobile_admin_delete_teacher(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/teachers/add')
def mobile_admin_add_teacher():
    return _database_unavailable()
    

@app.post('/api/mobile/admin/teachers/<int:teacher_id>/update')
def mobile_admin_update_teacher(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/restore')
def mobile_admin_restore_teacher(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/delete-permanent')
def mobile_admin_delete_teacher_permanent(teacher_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/approve')
def mobile_admin_approve_enrollment(enrollment_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/reject')
def mobile_admin_reject_enrollment(enrollment_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/delete')
def mobile_admin_delete_enrollment(enrollment_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/enrollments/add')
def mobile_admin_add_enrollment():
    return _database_unavailable()


@app.post('/api/mobile/admin/students/<int:student_id>/archive')
def mobile_admin_archive_student(student_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/students/<int:student_id>/graduate')
def mobile_admin_graduate_student(student_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/students/<int:student_id>/delete')
def mobile_admin_delete_graduated_student(student_id):
    return _database_unavailable()

@app.post('/api/mobile/admin/student-accounts/<int:user_id>/activate')
def mobile_admin_activate_student_account(user_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/student-accounts/<int:user_id>/deactivate')
def mobile_admin_deactivate_student_account(user_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/student-accounts/<int:user_id>/delete')
def mobile_admin_delete_student_account(user_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/student-accounts/<int:user_id>/update')
def mobile_admin_update_student_account(user_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/students/<int:student_id>/restore')
def mobile_admin_restore_archived_student(student_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/students/<int:student_id>/delete-permanent')
def mobile_admin_delete_archived_student_permanent(student_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/reports/<int:report_id>/delete')
def mobile_admin_delete_report(report_id):
    return _database_unavailable()


@app.post('/api/mobile/admin/profile/update')
def mobile_admin_update_profile():
    return _database_unavailable()

@app.post('/api/mobile/teacher/attendance/save')
def mobile_teacher_save_attendance():
    return _database_unavailable()


@app.post('/api/mobile/teacher/reports/submit')
def mobile_teacher_submit_report():
    return _database_unavailable()


# -------------------------------
# API Endpoint example
# -------------------------------
@app.route('/api/students')
def api_students():
    return _database_unavailable()


# -------------------------------
# RUN APP
# -------------------------------
if __name__ == '__main__':
    app.run(debug=app.config["DEBUG"])
