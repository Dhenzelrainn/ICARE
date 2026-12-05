from flask import Flask, request, redirect, url_for, session, flash, get_flashed_messages, jsonify, current_app, send_from_directory, make_response
from datetime import datetime, timedelta, timezone
from flask import abort
import os, tempfile
from dotenv import load_dotenv
from flask_login import LoginManager, login_user, logout_user, current_user
from werkzeug.exceptions import BadRequest
from flask import g
import time
from flask_session import Session as ServerSideSession
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from core.app_config import RuntimeSettings
from core.session_guard import discard_ended_sessions
from core.maintenance_mode import MaintenanceCache, format_manila
from core.react_host import _react_page_response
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
    ROLE_HOME_ENDPOINTS,
    AuthenticationExpired,
    AuthenticationRejected,
    AuthenticationUnavailable,
    IcareUser,
    SupabaseAuthProvider,
    authorize_request,
    database_unavailable,
    issue_csrf_token,
    validate_csrf_token,
)
from shared.announcements.routes import register_announcement_routes
from shared.announcements.store import AnnouncementStore
from shared.enrollment.routes import register_enrollment_routes
from shared.enrollment.store import EnrollmentStore
from shared.mailer import Mailer
from shared.learning_games import register_legacy_game_routes
from shared.help_feedback.routes import register_help_feedback_routes
from shared.help_feedback.store import HelpFeedbackStore
from roles.admin.routes import register_admin_routes
from roles.student.routes import register_student_routes
from roles.teacher.routes import register_teacher_routes
from shared.mobile_stubs import register_mobile_stub_routes
from roles.superadmin.routes import register_superadmin_routes
from roles.superadmin.account import (
    SuperAdminAccountStore,
    register_superadmin_account_routes,
)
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
from roles.superadmin.settings.help_feedback_retention import (
    HelpFeedbackRetentionStore,
    register_help_feedback_retention_routes,
)
from roles.superadmin.settings.integrations import (
    register_superadmin_integration_status_routes,
)
from roles.superadmin.settings.notifications import (
    SuperAdminNotificationPreferenceStore,
    register_superadmin_notification_settings_routes,
)

load_dotenv()

# -------------------------------
# FLASK CONFIG
# -------------------------------
app = Flask(__name__)
_runtime_settings = RuntimeSettings.from_environment()
app.config.update(_runtime_settings.flask_config)
# Upload routes raise this per request.
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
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
app.extensions["icare_mailer"] = Mailer.from_env()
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
    app.extensions["icare_superadmin_account_store"] = SuperAdminAccountStore(
        _runtime_settings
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
    app.extensions["icare_help_feedback_retention_store"] = (
        HelpFeedbackRetentionStore(_runtime_settings)
    )
    app.extensions["icare_enrollment_store"] = EnrollmentStore(_runtime_settings)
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
    # Not current_user: loading it here could abort inside after_request.
    if request.endpoint not in {"static", "frontend_assets"} and session.get("_user_id"):
        response.headers["Cache-Control"] = "no-store"
    if current_app.config["APP_ENV"] == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response

# 🔐 Login Manager Setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'error'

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
    if request.endpoint in {"static", "frontend_assets", "login", "logout"}:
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
    if request.endpoint in {"static", "frontend_assets", "login", "logout"}:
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
    except AuthenticationUnavailable:
        # Logout must still clear the session while sign-in cannot be checked.
        if request.endpoint == "logout":
            return None
        abort(503)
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
        return database_unavailable()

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
        return database_unavailable()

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
        return database_unavailable()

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
            return database_unavailable()

    _establish_authenticated_session(result)
    if activity_session:
        session["activity_session_id"] = activity_session
    return redirect(url_for(ROLE_HOME_ENDPOINTS[result.user.role]))


@app.post('/logout')
def logout():
    if not current_app.config.get("AUTH_LOGIN_ENABLED", False):
        return database_unavailable()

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

    flash("Signed out successfully", "success")
    return redirect(url_for("login"), code=303)


register_student_routes(app)
register_admin_routes(app)
register_teacher_routes(app)
register_superadmin_routes(app)
register_mobile_stub_routes(app)
register_legacy_game_routes(app, _react_page_response)
register_activity_routes(app, _react_page_response)
register_announcement_routes(app, _react_page_response)
register_help_feedback_routes(app, _react_page_response)
register_superadmin_message_routes(app, _react_page_response)
register_settings_audit_routes(app)
register_superadmin_general_settings_routes(app)
register_superadmin_integration_status_routes(app)
register_help_feedback_retention_routes(app)
register_superadmin_security_settings_routes(app)
register_superadmin_maintenance_settings_routes(app)
register_privacy_notice_routes(app, _react_page_response)
register_enrollment_routes(app, _react_page_response, limiter)
register_superadmin_notification_settings_routes(app)
register_superadmin_notifications_routes(app)
register_superadmin_account_routes(app)


@app.get("/frontend-assets/assets/<path:filename>")
def frontend_assets(filename):
    asset_directory = os.path.join(
        current_app.config["FRONTEND_DIST_DIR"],
        "assets",
    )
    return send_from_directory(asset_directory, filename)


    


# -------------------------------
# RUN APP
# -------------------------------
if __name__ == '__main__':
    app.run(debug=app.config["DEBUG"])
