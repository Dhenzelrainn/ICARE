from __future__ import annotations

import hmac
import secrets
from dataclasses import dataclass
from typing import Any, Callable

from flask import abort, jsonify, redirect, request, session, url_for
from flask_login import UserMixin, current_user
from supabase import create_client
from supabase.client import ClientOptions

from .app_config import RuntimeSettings


ROLE_HOME_ENDPOINTS = {
    "SuperAdmin": "super_admin_dashboard",
    "Admin": "admin_dashboard",
    "Teacher": "teacherdashboard",
    "Student": "Dashboard",
}
VALID_ROLES = frozenset(ROLE_HOME_ENDPOINTS)
PROFILE_COLUMNS = "id, username, role, status, daycare_id"
CSRF_SESSION_KEY = "_csrf_token"
CSRF_FORM_FIELD = "csrf_token"
_DUMMY_LOGIN_EMAIL = "unknown-user@example.invalid"


class AuthenticationUnavailable(Exception):
    """Sign-in could not be checked, so it is not a failed password."""


def _has_status(exc, status):
    # A 401 or 403 means a bad server key, not a wrong password.
    return getattr(exc, "status", None) == status


class AuthenticationRejected(Exception):
    pass


class AuthenticationExpired(AuthenticationRejected):
    pass


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    username: str
    role: str
    daycare_id: str | None


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    refresh_token: str
    expires_at: int | None


@dataclass(frozen=True)
class AuthenticationResult:
    user: AuthenticatedUser
    tokens: SessionTokens


class IcareUser(UserMixin):
    def __init__(self, user: AuthenticatedUser):
        self.id = user.id
        self.username = user.username
        self.role = user.role
        self.daycare_id = user.daycare_id


ClientFactory = Callable[..., Any]


def _default_client_factory(
    url: str,
    api_key: str,
    *,
    options: ClientOptions,
) -> Any:
    return create_client(url, api_key, options=options)


class SupabaseAuthProvider:
    def __init__(
        self,
        settings: RuntimeSettings,
        client_factory: ClientFactory | None = None,
    ):
        if not settings.supabase_configured:
            raise ValueError("Supabase authentication is not configured")
        self._url = settings.supabase_url
        self._publishable_key = settings.supabase_publishable_key
        self._secret_key = settings.supabase_secret_key
        auth_admin_jwt = settings.supabase_auth_admin_jwt
        if not auth_admin_jwt:
            raise ValueError("Supabase Auth Admin JWT is not configured")
        self._auth_admin_jwt = auth_admin_jwt
        self._client_factory = client_factory or _default_client_factory

    def _client(self, api_key: str, *, auth_admin: bool = False) -> Any:
        options = ClientOptions(
            auto_refresh_token=False,
            persist_session=False,
        )
        if auth_admin:
            options.headers["Authorization"] = f"Bearer {self._auth_admin_jwt}"
        return self._client_factory(
            self._url,
            api_key,
            options=options,
        )

    def authenticate_credentials(
        self,
        username: str,
        password: str,
    ) -> AuthenticationResult:
        profile_id, email = self._resolve_login_identity(username)
        client = self._client(self._publishable_key)

        try:
            auth_response = client.auth.sign_in_with_password(
                {"email": email, "password": password}
            )
        except Exception as exc:
            if _has_status(exc, 400):
                raise AuthenticationRejected() from exc
            raise AuthenticationUnavailable() from exc

        auth_user = auth_response.user
        auth_session = auth_response.session
        tokens = _session_tokens(auth_session)
        if (
            auth_user is None
            or tokens is None
            or auth_user.id != profile_id
        ):
            self._revoke_tokens(client, tokens)
            raise AuthenticationRejected()

        try:
            client.postgrest.auth(tokens.access_token)
            user = self._load_profile(
                client,
                auth_user.id,
                expected_username=username,
            )
        except Exception as exc:
            self._revoke_tokens(client, tokens)
            if isinstance(exc, AuthenticationRejected):
                raise
            raise AuthenticationUnavailable() from exc

        return AuthenticationResult(user=user, tokens=tokens)

    def validate_session(
        self,
        access_token: str,
        refresh_token: str,
        user_id: str,
    ) -> AuthenticationResult:
        client = self._client(self._publishable_key)
        try:
            auth_response = client.auth.set_session(
                access_token,
                refresh_token,
            )
            auth_user = auth_response.user
            auth_session = auth_response.session
            if (
                auth_user is None
                or auth_session is None
                or auth_user.id != user_id
            ):
                raise AuthenticationRejected()

            tokens = _session_tokens(auth_session)
            if tokens is None:
                raise AuthenticationRejected()
            client.postgrest.auth(tokens.access_token)
            user = self._load_profile(client, user_id)
            return AuthenticationResult(user=user, tokens=tokens)
        except AuthenticationRejected:
            raise
        except Exception as exc:
            if getattr(exc, "code", None) in {"session_expired", "token_expired"}:
                raise AuthenticationExpired() from exc
            # Only a refusal ends the session; an outage or rate limit must not.
            status = getattr(exc, "status", None)
            if isinstance(status, int) and 400 <= status < 500 and status not in {408, 429}:
                raise AuthenticationRejected() from exc
            raise AuthenticationUnavailable() from exc

    def sign_out(self, access_token: str, refresh_token: str) -> None:
        try:
            self.sign_out_local(access_token, refresh_token)
        except Exception:
            return

    def sign_out_local(self, access_token: str, refresh_token: str) -> None:
        client = self._client(self._publishable_key)
        client.auth.set_session(access_token, refresh_token)
        client.auth.sign_out({"scope": "local"})

    def set_password(self, user_id: str, password: str) -> None:
        client = self._client(self._secret_key, auth_admin=True)
        try:
            client.auth.admin.update_user_by_id(user_id, {"password": password})
        except Exception as exc:
            if _has_status(exc, 400) or _has_status(exc, 422):
                raise AuthenticationRejected() from exc
            raise AuthenticationUnavailable() from exc

    def create_user_scoped_client(self, access_token: str) -> Any:
        client = self._client(self._publishable_key)
        client.postgrest.auth(access_token)
        return client

    def _resolve_login_identity(self, username: str) -> tuple[str | None, str]:
        try:
            elevated_client = self._client(self._secret_key, auth_admin=True)
            response = (
                elevated_client.table("profiles")
                .select("id")
                .eq("username", username)
                .limit(1)
                .execute()
            )
            rows = response.data or []
            profile_id = rows[0].get("id") if rows else None
            if not profile_id:
                return None, _DUMMY_LOGIN_EMAIL

            auth_user = elevated_client.auth.admin.get_user_by_id(profile_id)
            email = getattr(getattr(auth_user, "user", None), "email", None)
            return profile_id, email or _DUMMY_LOGIN_EMAIL
        except Exception as exc:
            if _has_status(exc, 404):
                return None, _DUMMY_LOGIN_EMAIL
            raise AuthenticationUnavailable() from exc

    def _load_profile(
        self,
        client: Any,
        user_id: str,
        expected_username: str | None = None,
    ) -> AuthenticatedUser:
        response = (
            client.table("profiles")
            .select(PROFILE_COLUMNS)
            .eq("id", user_id)
            .maybe_single()
            .execute()
        )
        profile = response.data if response is not None else None
        if not isinstance(profile, dict):
            raise AuthenticationRejected()

        username = profile.get("username")
        role = profile.get("role")
        status = profile.get("status")
        daycare_id = profile.get("daycare_id")

        if (
            profile.get("id") != user_id
            or not isinstance(username, str)
            or not username
            or status != "active"
            or role not in VALID_ROLES
        ):
            raise AuthenticationRejected()
        if expected_username is not None and username != expected_username:
            raise AuthenticationRejected()
        if role == "SuperAdmin":
            if daycare_id is not None:
                raise AuthenticationRejected()
        elif not isinstance(daycare_id, str) or not daycare_id:
            raise AuthenticationRejected()

        return AuthenticatedUser(
            id=user_id,
            username=username,
            role=role,
            daycare_id=daycare_id,
        )

    def _revoke_tokens(
        self,
        client: Any,
        tokens: SessionTokens | None,
    ) -> None:
        if tokens is None:
            return
        try:
            client.auth.set_session(
                tokens.access_token,
                tokens.refresh_token,
            )
            client.auth.sign_out({"scope": "local"})
        except Exception:
            return


def _session_tokens(auth_session: Any) -> SessionTokens | None:
    if auth_session is None:
        return None
    access_token = getattr(auth_session, "access_token", None)
    refresh_token = getattr(auth_session, "refresh_token", None)
    if not isinstance(access_token, str) or not access_token:
        return None
    if not isinstance(refresh_token, str) or not refresh_token:
        return None
    expires_at = getattr(auth_session, "expires_at", None)
    if not isinstance(expires_at, int):
        expires_at = None
    return SessionTokens(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_at=expires_at,
    )


def issue_csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not isinstance(token, str) or len(token) < 32:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token(submitted_token=None) -> None:
    expected = session.get(CSRF_SESSION_KEY)
    submitted = (
        request.form.get(CSRF_FORM_FIELD, "")
        if submitted_token is None
        else submitted_token
    )
    if not isinstance(expected, str) or not isinstance(submitted, str):
        abort(400, description="Invalid or missing CSRF token.")
        return
    try:
        matches = hmac.compare_digest(
            expected.encode("utf-8"),
            submitted.encode("utf-8"),
        )
    except UnicodeError:
        matches = False
    if not matches:
        abort(400, description="Invalid or missing CSRF token.")


# -------------------------------
# AUTH-06: ROUTE AUTHORIZATION MATRIX
# -------------------------------
# Roles come from the revalidated profile behind current_user, never from a
# session value or request parameter. Cross-role access must be approved per view.
_ADMIN_READERS = frozenset({"Admin"})
_TEACHER_READERS = frozenset({"Teacher"})
_STUDENT_READERS = frozenset({"Student"})
_SUPERADMIN_READERS = frozenset({"SuperAdmin"})
_ANNOUNCEMENT_READERS = frozenset({"SuperAdmin", "Admin", "Teacher", "Student"})
_HELP_FEEDBACK_READERS = frozenset({
    "SuperAdmin",
    "Admin",
    "Teacher",
    "Student",
})
_HELP_FEEDBACK_SUBMITTERS = frozenset({"Admin", "Teacher", "Student"})

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
DATABASE_UNAVAILABLE_BODY = "Database is not configured yet."

READ_ROLES: dict[str, frozenset[str]] = {
    # Admin read pages
    "add_teacher_admin": _ADMIN_READERS,
    "admin_activities": _ADMIN_READERS,
    "admin_archived_students": _ADMIN_READERS,
    "admin_archived_teachers": _ADMIN_READERS,
    "admin_base": _ADMIN_READERS,
    "admin_dashboard": _ADMIN_READERS,
    "admin_enrollment": _ADMIN_READERS,
    "admin_enrollment_settings_api": _ADMIN_READERS,
    "admin_enrollment_applications_api": _ADMIN_READERS,
    "admin_enrollment_application_api": _ADMIN_READERS,
    "admin_enrollment_document_api": _ADMIN_READERS,
    "admin_graduated_students": _ADMIN_READERS,
    "admin_profile": _ADMIN_READERS,
    "admin_profile_api": _ADMIN_READERS,
    "admin_reports": _ADMIN_READERS,
    "admin_student_api": _ADMIN_READERS,
    "admin_students": _ADMIN_READERS,
    "admin_students_api": _ADMIN_READERS,
    "admin_students_accounts": _ADMIN_READERS,
    "admin_teachers": _ADMIN_READERS,
    "get_barangays": _ADMIN_READERS,
    "view_admin_student": _ADMIN_READERS,
    "view_enrollment": _ADMIN_READERS,
    "view_student": _ADMIN_READERS,
    "view_teacher": _ADMIN_READERS,
    # Admin pages whose GET is a form and whose write stays deferred
    "admin_add_enrollment": _ADMIN_READERS,
    "admin_edit_profile": _ADMIN_READERS,
    "edit_student_account": _ADMIN_READERS,
    "edit_teacher": _ADMIN_READERS,
    # Teacher read pages
    "teacher_Progress": _TEACHER_READERS,
    "teacher_Students": _TEACHER_READERS,
    "teacher_assisted_enrollment_page": _TEACHER_READERS,
    "teacher_enrollment_follow_up_page": _TEACHER_READERS,
    "teacher_attendance_calendar": _TEACHER_READERS,
    "teacher_enrollment": _TEACHER_READERS,
    "teacher_view_student": _TEACHER_READERS,
    "teacherdashboard": _TEACHER_READERS,
    # Teacher pages whose GET is a form and whose write stays deferred
    "submit_report": _TEACHER_READERS,
    "teacher_Reports": _TEACHER_READERS,
    "teacher_attendance_date": _TEACHER_READERS,
    # Student read pages
    "Dashboard": _STUDENT_READERS,
    # Published announcements are shared by every active role.
    "announcements_api": _ANNOUNCEMENT_READERS,
    "announcements_page": _ANNOUNCEMENT_READERS,
    "announcement_attachment_api": _ANNOUNCEMENT_READERS,
    "announcement_unread_count_api": _ANNOUNCEMENT_READERS,
    "help_feedback_page": _HELP_FEEDBACK_READERS,
    "help_feedback_reports_api": _HELP_FEEDBACK_READERS,
    # SuperAdmin read pages
    "api_barangays": _SUPERADMIN_READERS,
    "api_students": _SUPERADMIN_READERS,
    "super_admin_dashboard": _SUPERADMIN_READERS,
    "super_admin_admin_registration": _SUPERADMIN_READERS,
    "superadmin_announcements_list_api": _SUPERADMIN_READERS,
    "superadmin_announcements_page": _SUPERADMIN_READERS,
    "superadmin_activity_log": _SUPERADMIN_READERS,
    "superadmin_activity_api": _SUPERADMIN_READERS,
    "superadmin_activity_details_api": _SUPERADMIN_READERS,
    "superadmin_account_api": _SUPERADMIN_READERS,
    "superadmin_account_cover_api": _SUPERADMIN_READERS,
    "superadmin_account_page": _SUPERADMIN_READERS,
    "superadmin_account_photo_api": _SUPERADMIN_READERS,
    "superadmin_admin_accounts_api": _SUPERADMIN_READERS,
    "superadmin_dashboard_api": _SUPERADMIN_READERS,
    "superadmin_audit_retention_api": _SUPERADMIN_READERS,
    "superadmin_security_settings_api": _SUPERADMIN_READERS,
    "superadmin_maintenance_settings_api": _SUPERADMIN_READERS,
    "superadmin_privacy_notice_api": _SUPERADMIN_READERS,
    "superadmin_privacy_notice_versions_api": _SUPERADMIN_READERS,
    "superadmin_privacy_notice_version_api": _SUPERADMIN_READERS,
    "superadmin_settings_audit_event_details_api": _SUPERADMIN_READERS,
    "superadmin_archived_admins": _SUPERADMIN_READERS,
    "superadmin_archived_teachers": _SUPERADMIN_READERS,
    "superadmin_settings_page": _SUPERADMIN_READERS,
    "superadmin_messages_conversation_search_api": _SUPERADMIN_READERS,
    "superadmin_messages_conversations_api": _SUPERADMIN_READERS,
    "superadmin_messages_events_api": _SUPERADMIN_READERS,
    "superadmin_messages_history_api": _SUPERADMIN_READERS,
    "superadmin_messages_page": _SUPERADMIN_READERS,
    "superadmin_messages_recipients_api": _SUPERADMIN_READERS,
    "superadmin_general_settings_api": _SUPERADMIN_READERS,
    "superadmin_help_feedback_retention_api": _SUPERADMIN_READERS,
    "superadmin_integration_status_api": _SUPERADMIN_READERS,
    "superadmin_notification_preference_api": _SUPERADMIN_READERS,
    "superadmin_notifications_api": _SUPERADMIN_READERS,
    "superadmin_games_activities": _SUPERADMIN_READERS,
    "superadmin_gamified": _SUPERADMIN_READERS,
    "superadmin_students": _SUPERADMIN_READERS,
    "superadmin_students_archived": _SUPERADMIN_READERS,
    "superadmin_teachers": _SUPERADMIN_READERS,
    "superadmin_teacher_records_api": _SUPERADMIN_READERS,
    "superadmin_teacher_record_api": _SUPERADMIN_READERS,
    "superadmin_view_admin": _SUPERADMIN_READERS,
    "superadmin_view_student": _SUPERADMIN_READERS,
    "superadmin_view_teacher": _SUPERADMIN_READERS,
    "superadmin_view_teacher_live": _SUPERADMIN_READERS,
    "superadmins_admins": _SUPERADMIN_READERS,
}

WRITE_ROLES: dict[str, frozenset[str]] = {
    "admin_enrollment_settings_save_api": _ADMIN_READERS,
    "admin_enrollment_decision_api": _ADMIN_READERS,
    "announcement_mark_read_api": _ANNOUNCEMENT_READERS,
    "help_feedback_create_api": _HELP_FEEDBACK_SUBMITTERS,
    "superadmin_account_deactivate_api": _SUPERADMIN_READERS,
    "teacher_enrollment_submit_api": _TEACHER_READERS,
    "teacher_enrollment_follow_up_api": _TEACHER_READERS,
    "teacher_enrollment_follow_up_list_api": _TEACHER_READERS,
    "teacher_enrollment_document_api": _TEACHER_READERS,
    "admin_enrollment_document_review_api": _ADMIN_READERS,
    "superadmin_account_password_api": _SUPERADMIN_READERS,
    "superadmin_account_update_api": _SUPERADMIN_READERS,
    "superadmin_activity_revoke_api": _SUPERADMIN_READERS,
    "superadmin_audit_retention_preview_api": _SUPERADMIN_READERS,
    "superadmin_audit_retention_update_api": _SUPERADMIN_READERS,
    "superadmin_security_settings_update_api": _SUPERADMIN_READERS,
    "superadmin_maintenance_settings_update_api": _SUPERADMIN_READERS,
    "superadmin_maintenance_cancel_api": _SUPERADMIN_READERS,
    "superadmin_privacy_notice_draft_api": _SUPERADMIN_READERS,
    "superadmin_privacy_notice_publish_api": _SUPERADMIN_READERS,
    "superadmin_notification_preference_update_api": _SUPERADMIN_READERS,
    "superadmin_notification_read_api": _SUPERADMIN_READERS,
    "superadmin_announcement_archive_api": _SUPERADMIN_READERS,
    "superadmin_announcement_update_api": _SUPERADMIN_READERS,
    "superadmin_announcements_create_api": _SUPERADMIN_READERS,
    "superadmin_messages_archive_api": _SUPERADMIN_READERS,
    "superadmin_messages_create_api": _SUPERADMIN_READERS,
    "superadmin_messages_send_api": _SUPERADMIN_READERS,
    "superadmin_messages_unarchive_api": _SUPERADMIN_READERS,
    "superadmin_help_feedback_status_api": _SUPERADMIN_READERS,
    "superadmin_help_feedback_retention_preview_api": _SUPERADMIN_READERS,
    "superadmin_help_feedback_retention_update_api": _SUPERADMIN_READERS,
}

# GET is an authorized read page; write methods stay unavailable.
MIXED_WRITE_ENDPOINTS = frozenset({
    "admin_add_enrollment",
    "admin_edit_profile",
    "edit_student_account",
    "edit_teacher",
    "submit_report",
    "teacher_Reports",
    "teacher_attendance_date",
})

# Deferred mutations stay unavailable to every identity, including legacy
# GET-based mutations, until their follow-up tasks are approved.
DEFERRED_WRITE_ENDPOINTS = frozenset({
    "activate_student_account",
    "approve_enrollment",
    "archive_student",
    "archive_teacher",
    "assign_section",
    "deactivate_student_account",
    "delete_enrollment",
    "delete_graduated_student",
    "delete_report",
    "delete_student_account",
    "delete_student_permanent",
    "delete_teacher",
    "delete_teacher_permanent",
    "mark_student_graduated",
    "reject_enrollment",
    "restore_student",
    "restore_teacher",
    "save_score",
    "save_teacher",
    "update_student_account",
    "super_admin_register_admin",
    "superadmin_archive_admin",
    "superadmin_archive_student",
    "superadmin_archive_teacher",
    "superadmin_delete_admin",
    "superadmin_delete_student",
    "superadmin_delete_teacher",
    "superadmin_delete_teacher_permanent",
    "superadmin_reset_admin_password",
    "superadmin_restore_admin",
    "superadmin_restore_teacher",
    "superadmin_toggle_admin",
    "superadmin_toggle_graduated",
    "superadmin_update_activity",
    "mobile_login",
    "mobile_admin_activate_student_account",
    "mobile_admin_add_enrollment",
    "mobile_admin_add_teacher",
    "mobile_admin_approve_enrollment",
    "mobile_admin_archive_student",
    "mobile_admin_archive_teacher",
    "mobile_admin_deactivate_student_account",
    "mobile_admin_delete_archived_student_permanent",
    "mobile_admin_delete_enrollment",
    "mobile_admin_delete_graduated_student",
    "mobile_admin_delete_report",
    "mobile_admin_delete_student_account",
    "mobile_admin_delete_teacher",
    "mobile_admin_delete_teacher_permanent",
    "mobile_admin_graduate_student",
    "mobile_admin_reject_enrollment",
    "mobile_admin_restore_archived_student",
    "mobile_admin_restore_teacher",
    "mobile_admin_update_profile",
    "mobile_admin_update_student_account",
    "mobile_admin_update_teacher",
    "mobile_superadmin_archive_admin",
    "mobile_superadmin_archive_student",
    "mobile_superadmin_archive_teacher",
    "mobile_superadmin_delete_admin_permanent",
    "mobile_superadmin_delete_student_permanent",
    "mobile_superadmin_delete_teacher_permanent",
    "mobile_superadmin_register_admin",
    "mobile_superadmin_reset_admin_password",
    "mobile_superadmin_restore_admin",
    "mobile_superadmin_restore_teacher",
    "mobile_superadmin_update_activity",
    "mobile_teacher_save_attendance",
    "mobile_teacher_submit_report",
})

PUBLIC_ENDPOINTS = frozenset({
    "frontend_assets", "login", "logout", "static",
    # Readable by everyone, including during maintenance.
    "privacy_notice_page", "public_privacy_notice_api",
    # Anonymous intake. The database keeps it closed until it is opened.
    "enrollment_page", "enrollment_portal_api", "enrollment_eligibility_api",
    "enrollment_email_code_api", "enrollment_email_verify_api",
    "enrollment_submit_api", "enrollment_barangays_api",
    "enrollment_follow_up_page", "enrollment_follow_up_api", "enrollment_document_api",
    "enrollment_follow_up_list_api",
})

# Public, but closed to everyone during maintenance.
ENROLLMENT_ENDPOINTS = frozenset({
    "enrollment_page", "enrollment_portal_api", "enrollment_eligibility_api",
    "enrollment_email_code_api", "enrollment_email_verify_api",
    "enrollment_submit_api", "enrollment_barangays_api",
    "enrollment_follow_up_page", "enrollment_follow_up_api", "enrollment_document_api",
    "enrollment_follow_up_list_api",
})

# Static learning-game pages carry no role data and stay public. Matching is
# exact or a child path, so a lookalike route such as /colors_admin is not public.
PUBLIC_GAME_RULES = (
    "/animals",
    "/bodyparts",
    "/colors",
    "/daysmonths",
    "/fruitsveg",
    "/letters",
    "/numbers",
    "/opposites",
    "/shapes",
    "/weather",
)


def database_unavailable():
    return DATABASE_UNAVAILABLE_BODY, 503


def _is_api_rule(rule: str) -> bool:
    return rule.startswith("/api/") or rule.startswith("/superadmin/api/")


def _is_public_game_rule(rule: str) -> bool:
    return any(rule == game or rule.startswith(game + "/") for game in PUBLIC_GAME_RULES)


def maintenance_applies(endpoint: str | None, rule: str) -> bool:
    """Whether maintenance blocks a request that authorization already allowed."""
    if endpoint in ENROLLMENT_ENDPOINTS:
        return True
    if endpoint is None or endpoint in PUBLIC_ENDPOINTS:
        return False
    if current_user.is_authenticated:
        return current_user.role != "SuperAdmin"
    return _is_public_game_rule(rule)


def is_api_rule(rule: str) -> bool:
    return _is_api_rule(rule)


def authorize_request(endpoint: str | None, rule: str, method: str):
    """Return a denying response, or None when the request may proceed."""
    if endpoint is None:
        return None
    if endpoint in PUBLIC_ENDPOINTS or _is_public_game_rule(rule):
        return None
    if endpoint in DEFERRED_WRITE_ENDPOINTS:
        return database_unavailable()
    if endpoint in MIXED_WRITE_ENDPOINTS and method in WRITE_METHODS:
        return database_unavailable()

    allowed = (
        WRITE_ROLES.get(endpoint, READ_ROLES.get(endpoint))
        if method in WRITE_METHODS else READ_ROLES.get(endpoint)
    )
    if allowed is None:
        return database_unavailable()

    api = _is_api_rule(rule)
    if not current_user.is_authenticated:
        if api:
            return jsonify(error="Authentication required."), 401
        return redirect(url_for("login"))
    if current_user.role not in allowed:
        if api:
            return jsonify(error="Unauthorized."), 403
        return "Unauthorized", 403
    return None
