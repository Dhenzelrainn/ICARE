from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
import re
from uuid import UUID, uuid4

from flask import current_app, jsonify, request
from flask_login import current_user
from itsdangerous import BadSignature, URLSafeSerializer
from supabase import ClientOptions, create_client

from core.auth import validate_csrf_token
from roles.superadmin.settings.audit_retention import (
    SettingsAuditForbidden,
    SettingsAuditUnavailable,
)

ACTIVITY_PAGE_DEFAULT = 25
ACTIVITY_PAGE_MAX = 100
_ACTIVITY_INTEGER_PATTERN = re.compile(r"^[0-9]+$")
_ACTIVITY_CURSOR_SALT = "superadmin-activity-cursor-v1"

LOGOUT_REASONS = frozenset({
    "manual_logout",
    "inactivity_timeout",
    "session_expired",
    "forced_logout",
    "unknown",
})


class ActivityUnavailable(RuntimeError):
    pass


def _client(settings):
    options = ClientOptions(
        auto_refresh_token=False, persist_session=False, postgrest_client_timeout=5,
    )
    options.headers["Authorization"] = f"Bearer {settings.supabase_auth_admin_jwt}"
    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
        options=options,
    )


def _describe_agent(user_agent):
    agent = (user_agent or "")[:512].lower()
    browser = next(
        (label for marker, label in (
            ("edg", "Edge"), ("firefox", "Firefox"), ("fxios", "Firefox"),
            ("chrome", "Chrome"), ("crios", "Chrome"), ("safari", "Safari"),
        ) if marker in agent),
        None,
    )
    device = next(
        (label for marker, label in (
            ("iphone", "iPhone"), ("ipad", "iPad"), ("android", "Android"),
            ("windows", "Windows"), ("cros", "ChromeOS"),
            ("macintosh", "Mac"), ("linux", "Linux"),
        ) if marker in agent),
        None,
    )
    return browser, device


def _execute(build_request):
    try:
        return build_request().execute().data
    except Exception:
        raise ActivityUnavailable("Activity storage is unavailable.") from None


class ActivityStore:
    def __init__(self, settings):
        self._settings = settings

    def _table(self):
        return _client(self._settings).table("portal_activity")

    def record_login(self, user, address, user_agent):
        identifier = str(uuid4())
        try:
            address = str(ip_address(address)) if address else None
        except ValueError:
            address = None
        browser, device = _describe_agent(user_agent)
        _execute(lambda: self._table().insert({
            "id": identifier, "kind": "session.login", "actor_id": user.id,
            "actor_name": user.username, "actor_role": user.role,
            "ip_address": address, "browser": browser, "device": device,
            "last_seen_at": datetime.now(timezone.utc).isoformat(),
        }, returning="minimal"))
        return identifier

    def is_active(self, identifier, user_id):
        return _execute(lambda: _client(self._settings).rpc(
            "touch_portal_activity_session", {"p_login_id": identifier, "p_user_id": user_id},
        )) is True

    def close_session(self, identifier, actor_id, *, remote, reason):
        if reason not in LOGOUT_REASONS or remote != (reason == "forced_logout"):
            return False
        return _execute(lambda: _client(self._settings).rpc(
            "close_portal_activity_session",
            {
                "p_login_id": identifier,
                "p_actor_id": actor_id,
                "p_remote": remote,
                "p_reason": reason,
            },
        )) is True

    def list_events(self):
        now = datetime.now(timezone.utc)
        rows = _execute(lambda: self._table().select(
            "id,kind,occurred_at,actor_name,actor_role,target_name,last_seen_at,closed_at"
        ).gt("occurred_at", (now - timedelta(days=30)).isoformat())
            .order("occurred_at", desc=True).order("id", desc=True).limit(100))
        for row in rows:
            last_seen = row.pop("last_seen_at")
            row["can_revoke"] = (
                row.pop("closed_at") is None and row["kind"] == "session.login"
                and row["actor_role"] in ("Admin", "Teacher") and last_seen is not None
                and datetime.fromisoformat(last_seen) > now - timedelta(hours=12)
            )
        return rows

    def list_events_page(self, actor_id, cursor, limit):
        cursor_values = cursor or {}
        rows = _execute(lambda: _client(self._settings).rpc(
            "list_portal_activity_events",
            {
                "p_actor_id": actor_id,
                "p_cursor_at": cursor_values.get("occurred_at"),
                "p_cursor_source": cursor_values.get("source"),
                "p_cursor_id": cursor_values.get("id"),
                "p_limit": limit,
            },
        ))
        if not isinstance(rows, list):
            raise ActivityUnavailable("Activity storage returned invalid rows.")

        now = datetime.now(timezone.utc)
        events = []
        for row in rows:
            last_seen = row.pop("last_seen_at")
            closed_at = row.pop("closed_at")
            last_seen_at = (
                datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
                if isinstance(last_seen, str)
                else None
            )
            row["source"] = "session"
            row["can_revoke"] = (
                closed_at is None
                and row["kind"] == "session.login"
                and row["actor_role"] in ("Admin", "Teacher")
                and last_seen_at is not None
                and last_seen_at > now - timedelta(hours=12)
            )
            events.append(row)
        return events

    def event_details(self, identifier):
        cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        rows = _execute(lambda: self._table().select(
            "id,kind,occurred_at,actor_id,actor_name,actor_role,target_id,target_name,"
            "login_event_id,logout_reason,ip_address,browser,device"
        ).eq("id", identifier)
            .gt("occurred_at", cutoff).limit(1))
        if not rows:
            return None
        event = rows[0]
        login = event if event["kind"] == "session.login" else None
        login_event_id = event.get("login_event_id")
        if login is None and login_event_id:
            linked_rows = _execute(lambda: self._table().select(
                "occurred_at,actor_name,actor_role,ip_address,browser,device"
            ).eq("id", login_event_id).eq("kind", "session.login")
                .gt("occurred_at", cutoff).limit(1))
            login = linked_rows[0] if linked_rows else None
        return {
            **event,
            "session_user_name": (
                login.get("actor_name") if login else event.get("target_name")
            ),
            "session_user_role": (
                login.get("actor_role") if login else None
            ),
            "login_occurred_at": login.get("occurred_at") if login else None,
            "ip_address": login.get("ip_address") if login else None,
            "browser": login.get("browser") if login else None,
            "device": login.get("device") if login else None,
            "location": None,
        }


def _activity_response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.headers["Cache-Control"] = "no-store"
    return response, status


def _activity_cursor_serializer():
    return URLSafeSerializer(
        current_app.secret_key,
        salt=_ACTIVITY_CURSOR_SALT,
    )


def _parse_activity_cursor(value):
    if not value:
        return None
    if len(value) > 2048:
        raise ValueError("Invalid activity cursor.")
    try:
        cursor = _activity_cursor_serializer().loads(value)
        if not isinstance(cursor, dict):
            raise ValueError
        occurred_at = cursor.get("occurred_at")
        parsed_at = datetime.fromisoformat(
            occurred_at.replace("Z", "+00:00")
        )
        if parsed_at.tzinfo is None:
            raise ValueError
        source = cursor.get("source")
        if source not in {"session", "settings"}:
            raise ValueError
        identifier = str(UUID(cursor.get("id", "")))
    except (BadSignature, AttributeError, TypeError, ValueError):
        raise ValueError("Invalid activity cursor.") from None
    return {
        "occurred_at": parsed_at.astimezone(timezone.utc).isoformat(),
        "source": source,
        "id": identifier,
    }


def _parse_activity_page_args():
    if set(request.args) - {"cursor", "limit"}:
        raise ValueError("Unsupported activity query parameter.")
    if any(len(request.args.getlist(name)) != 1 for name in request.args):
        raise ValueError("Repeated activity query parameter.")

    raw_limit = request.args.get("limit")
    if raw_limit is None:
        limit = ACTIVITY_PAGE_DEFAULT
    elif _ACTIVITY_INTEGER_PATTERN.fullmatch(raw_limit):
        limit = int(raw_limit)
    else:
        raise ValueError("Invalid activity page size.")
    if not 1 <= limit <= ACTIVITY_PAGE_MAX:
        raise ValueError("Invalid activity page size.")

    return _parse_activity_cursor(request.args.get("cursor")), limit


def _activity_sort_key(event):
    occurred_at = datetime.fromisoformat(
        event["occurred_at"].replace("Z", "+00:00")
    )
    return (
        occurred_at,
        event["source"],
        UUID(event["id"]).int,
    )


def _encode_activity_cursor(event):
    return _activity_cursor_serializer().dumps({
        "occurred_at": event["occurred_at"],
        "source": event["source"],
        "id": event["id"],
    })


def register_activity_routes(app, render_page):
    def perform(operation):
        store = current_app.extensions.get("icare_activity_store")
        try:
            if store is not None:
                return operation(store)
        except ActivityUnavailable:
            current_app.logger.warning("Portal activity query unavailable")
        return _activity_response(error="The activity log is unavailable right now.", status=503)

    @app.get("/super_admin/activity-log")
    def superadmin_activity_log():
        return render_page("Activity log | Super Admin | iCare")

    @app.get("/api/superadmin/activity")
    def superadmin_activity_api():
        try:
            cursor, limit = _parse_activity_page_args()
        except ValueError:
            return _activity_response(
                error="Enter a valid Activity Log page request.",
                status=400,
            )

        session_store = current_app.extensions.get("icare_activity_store")
        settings_store = current_app.extensions.get(
            "icare_settings_audit_store"
        )
        if session_store is None and settings_store is None:
            return _activity_response(
                error="The activity log is unavailable right now.",
                status=503,
            )

        try:
            events = []
            actor_id = str(current_user.id)
            if session_store is not None:
                events.extend(session_store.list_events_page(
                    actor_id,
                    cursor,
                    limit + 1,
                ))
            if settings_store is not None:
                events.extend(settings_store.list_events_page(
                    actor_id,
                    cursor,
                    limit + 1,
                ))
        except (ActivityUnavailable, SettingsAuditUnavailable):
            current_app.logger.warning("Activity Log query unavailable")
            return _activity_response(
                error="The activity log is unavailable right now.",
                status=503,
            )
        except SettingsAuditForbidden:
            return _activity_response(
                error="This request is not authorized.",
                status=403,
            )
        except Exception:
            current_app.logger.warning("Activity Log query unavailable")
            return _activity_response(
                error="The activity log is unavailable right now.",
                status=503,
            )

        events.sort(key=_activity_sort_key, reverse=True)
        has_more = len(events) > limit
        page = events[:limit]
        next_cursor = _encode_activity_cursor(page[-1]) if has_more else None
        return _activity_response(data={
            "events": page,
            "next_cursor": next_cursor,
        })

    @app.get("/api/superadmin/activity/<uuid:event_id>")
    def superadmin_activity_details_api(event_id):
        def view(store):
            data = store.event_details(str(event_id))
            if data is None:
                return _activity_response(error="Activity details are no longer available.", status=404)
            return _activity_response(data=data)

        return perform(view)

    @app.post("/api/superadmin/activity/<uuid:event_id>/revoke")
    def superadmin_activity_revoke_api(event_id):
        validate_csrf_token()

        def revoke(store):
            if not store.close_session(
                str(event_id),
                current_user.id,
                remote=True,
                reason="forced_logout",
            ):
                return _activity_response(error="This session is no longer eligible for logout.", status=409)
            return _activity_response(data={"revoked": True})

        return perform(revoke)
