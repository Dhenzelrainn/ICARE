import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import UUID, uuid4

from app import app
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationExpired,
    AuthenticationRejected,
    AuthenticationResult,
    SessionTokens,
)


class FakeIdentityProvider:
    def __init__(self):
        self.validation_error = None
        self.users = {
            role.lower(): AuthenticatedUser(
                id=str(uuid4()), username=role.lower(), role=role,
                daycare_id=None if role == "SuperAdmin" else str(uuid4()),
            )
            for role in ("SuperAdmin", "Admin", "Teacher", "Student")
        }

    def authenticate_credentials(self, username, password):
        user = self.users[username]
        return AuthenticationResult(user, SessionTokens(user.id, "refresh", None))

    def validate_session(self, access_token, refresh_token, user_id):
        if self.validation_error:
            raise self.validation_error
        user = next(user for user in self.users.values() if user.id == user_id)
        return AuthenticationResult(user, SessionTokens(access_token, refresh_token, None))

    def sign_out(self, access_token, refresh_token):
        pass


class FakeActivity:
    def __init__(self):
        self.sessions = {}
        self.events = {}

    def record_login(self, user, address, user_agent):
        identifier = str(uuid4())
        event = {
            "id": identifier,
            "kind": "session.login",
            "actor_id": user.id,
            "actor_name": user.username,
            "actor_role": user.role,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "ip_address": address,
            "browser": "Chrome",
            "device": "Windows",
            "logout_reason": None,
        }
        self.events[identifier] = event
        self.sessions[identifier] = {
            "user": user,
            "ip_address": address,
            "active": True,
            "last_seen_at": datetime.now(timezone.utc),
            "login_event": event,
        }
        return identifier

    def is_active(self, identifier, user_id):
        row = self.sessions[identifier]
        recent = row["last_seen_at"] > datetime.now(timezone.utc) - timedelta(hours=12)
        return row["active"] and row["user"].id == user_id and recent

    def close_session(self, identifier, actor_id, *, remote, reason):
        row = self.sessions[identifier]
        target = row["user"]
        if not row["active"]:
            return False
        if remote and (target.role not in ("Admin", "Teacher") or target.id == actor_id):
            return False
        if reason == "inactivity_timeout" and row["last_seen_at"] > (
            datetime.now(timezone.utc) - timedelta(hours=12)
        ):
            return False
        row["active"] = False
        row["reason"] = reason
        actor = next(
            (
                session["user"]
                for session in self.sessions.values()
                if session["user"].id == actor_id
            ),
            target,
        )
        event_id = str(uuid4())
        event = {
            "id": event_id,
            "kind": "session.revoked" if remote else "session.logout",
            "actor_id": actor.id,
            "actor_name": actor.username,
            "actor_role": actor.role,
            "target_name": target.username,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "login_event_id": identifier,
            "logout_reason": reason,
        }
        self.events[event_id] = event
        row["closure_event_id"] = event_id
        return True

    def list_events(self):
        now = datetime.now(timezone.utc)
        events = []
        for event in self.events.values():
            row = {
                key: value
                for key, value in event.items()
                if key in {
                    "id",
                    "kind",
                    "occurred_at",
                    "actor_name",
                    "actor_role",
                    "target_name",
                }
            }
            session = self.sessions.get(row["id"])
            row["can_revoke"] = bool(
                session
                and session["active"]
                and session["user"].role in ("Admin", "Teacher")
                and session["last_seen_at"] > now - timedelta(hours=12)
            )
            events.append(row)
        return events

    def list_events_page(self, actor_id, cursor, limit):
        rows = self.list_events()
        for row in rows:
            row["source"] = "session"
        if cursor:
            cursor_key = (
                datetime.fromisoformat(cursor["occurred_at"]),
                cursor["source"],
                UUID(cursor["id"]).int,
            )
            rows = [
                row for row in rows
                if (
                    datetime.fromisoformat(row["occurred_at"]),
                    row["source"],
                    UUID(row["id"]).int,
                ) < cursor_key
            ]
        rows.sort(
            key=lambda row: (
                datetime.fromisoformat(row["occurred_at"]),
                row["source"],
                UUID(row["id"]).int,
            ),
            reverse=True,
        )
        return rows[:limit]

    def event_details(self, identifier):
        event = self.events.get(identifier)
        if not event:
            return None
        login_id = event.get("login_event_id", event["id"])
        login = self.events.get(login_id)
        session = self.sessions.get(login_id)
        return {
            **event,
            "session_user_name": login["actor_name"] if login else None,
            "session_user_role": login["actor_role"] if login else None,
            "ip_address": session["ip_address"] if session else None,
            "browser": login.get("browser") if login else None,
            "device": login.get("device") if login else None,
            "location": None,
        }


class FakeSettingsActivity:
    def __init__(self, events=None, details=None):
        self.events = events or []
        self.details = details or {}
        self.calls = []

    def list_events_page(self, actor_id, cursor, limit):
        self.calls.append(("list", actor_id, cursor, limit))
        rows = [dict(event) for event in self.events]
        if cursor:
            cursor_key = (
                datetime.fromisoformat(cursor["occurred_at"]),
                cursor["source"],
                UUID(cursor["id"]).int,
            )
            rows = [
                row for row in rows
                if (
                    datetime.fromisoformat(row["occurred_at"]),
                    row["source"],
                    UUID(row["id"]).int,
                ) < cursor_key
            ]
        rows.sort(
            key=lambda row: (
                datetime.fromisoformat(row["occurred_at"]),
                row["source"],
                UUID(row["id"]).int,
            ),
            reverse=True,
        )
        return rows[:limit]

    def event_details(self, actor_id, event_id):
        self.calls.append(("detail", actor_id, event_id))
        return self.details.get(event_id)


class ActivityLogTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeActivity()
        self.identity = FakeIdentityProvider()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.identity,
            "icare_activity_store": self.store,
            "icare_settings_audit_store": None,
        })
        settings = patch.dict(app.config, {"AUTH_LOGIN_ENABLED": True})
        extensions.start()
        settings.start()
        self.addCleanup(extensions.stop)
        self.addCleanup(settings.stop)

    def sign_in(self, username):
        client = app.test_client()
        source = f"192.0.2.{uuid4().int % 254 + 1}"
        response = client.get("/login")
        csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', response.text)
        result = client.post(
            "/login",
            data={"username": username, "password": "fixture-password", "csrf_token": csrf[1]},
            environ_overrides={"REMOTE_ADDR": source},
            headers={"X-Forwarded-For": "203.0.113.99"},
        )
        self.assertEqual(result.status_code, 302)
        with client.session_transaction() as state:
            return client, state.get("activity_session_id"), state[CSRF_SESSION_KEY], source

    def test_remote_logout_rejects_only_the_selected_session(self):
        admin, _, csrf, _ = self.sign_in("superadmin")
        first, target, _, _ = self.sign_in("admin")
        second, _, _, _ = self.sign_in("admin")
        path = f"/api/superadmin/activity/{target}/revoke"
        self.assertEqual(admin.post(path).status_code, 400)
        self.assertEqual(admin.post(path, data={"csrf_token": csrf}).status_code, 200)
        self.assertEqual(first.get("/api/admin/profile").status_code, 401)
        self.assertEqual(second.get("/api/admin/profile").status_code, 200)
        self.assertEqual(admin.post(path, data={"csrf_token": csrf}).status_code, 409)
        self.assertEqual(self.store.sessions[target]["reason"], "forced_logout")
        revoked_event = self.store.sessions[target]["closure_event_id"]
        details = admin.get(f"/api/superadmin/activity/{revoked_event}")
        self.assertEqual(details.get_json()["data"]["kind"], "session.revoked")
        self.assertEqual(
            details.get_json()["data"]["logout_reason"],
            "forced_logout",
        )

    def test_full_address_is_available_in_superadmin_details_only(self):
        owner, _, _, _ = self.sign_in("superadmin")
        teacher, target, _, source = self.sign_in("teacher")
        path = f"/api/superadmin/activity/{target}"
        self.assertNotIn(source, owner.get("/api/superadmin/activity").text)
        response = owner.get(path)
        self.assertEqual(response.get_json()["data"]["ip_address"], source)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(teacher.get(path).status_code, 403)
        self.assertEqual(app.test_client().get(path).status_code, 401)

    def test_logout_details_include_reason_and_linked_login_metadata(self):
        owner, _, _, _ = self.sign_in("superadmin")
        teacher, login_event, csrf, source = self.sign_in("teacher")
        response = teacher.post("/logout", data={"csrf_token": csrf})
        self.assertEqual(response.status_code, 303)
        logout_event = self.store.sessions[login_event]["closure_event_id"]

        listing = owner.get("/api/superadmin/activity")
        details = owner.get(f"/api/superadmin/activity/{logout_event}")

        self.assertNotIn(source, listing.text)
        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.get_json()["data"]["kind"], "session.logout")
        self.assertEqual(
            details.get_json()["data"]["logout_reason"],
            "manual_logout",
        )
        self.assertEqual(details.get_json()["data"]["session_user_name"], "teacher")
        self.assertEqual(details.get_json()["data"]["ip_address"], source)
        student, _, _, _ = self.sign_in("student")
        self.assertEqual(
            student.get(f"/api/superadmin/activity/{logout_event}").status_code,
            403,
        )

    def test_inactivity_timeout_closes_the_session_and_records_its_reason(self):
        teacher, login_event, _, _ = self.sign_in("teacher")
        self.store.sessions[login_event]["last_seen_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=12, minutes=1)
        )

        response = teacher.get("/api/admin/profile")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            self.store.sessions[login_event]["reason"],
            "inactivity_timeout",
        )
        self.assertIsNotNone(
            self.store.sessions[login_event]["closure_event_id"],
        )

    def test_explicit_auth_expiry_is_recorded_separately_from_unknown_failure(self):
        for error, expected_reason in (
            (AuthenticationExpired(), "session_expired"),
            (AuthenticationRejected(), "unknown"),
        ):
            with self.subTest(reason=expected_reason):
                teacher, login_event, _, _ = self.sign_in("teacher")
                self.identity.validation_error = error

                response = teacher.get("/api/admin/profile")

                self.assertEqual(response.status_code, 401)
                self.assertEqual(
                    self.store.sessions[login_event]["reason"],
                    expected_reason,
                )
                self.identity.validation_error = None

    def test_superadmin_cannot_end_a_student_session_or_their_own(self):
        owner, own_event, csrf, _ = self.sign_in("superadmin")
        _, student_event, _, _ = self.sign_in("student")
        for event in (own_event, student_event):
            response = owner.post(
                f"/api/superadmin/activity/{event}/revoke", data={"csrf_token": csrf},
            )
            self.assertEqual(response.status_code, 409)
            self.assertTrue(self.store.sessions[event]["active"])

    def test_merged_activity_uses_source_order_and_keyset_cursor(self):
        owner, _, _, _ = self.sign_in("superadmin")
        _, admin_login, _, _ = self.sign_in("admin")
        occurred_at = self.store.events[admin_login]["occurred_at"]
        settings_event = {
            "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
            "source": "settings",
            "kind": "settings.changed",
            "occurred_at": occurred_at,
            "actor_name": "superadmin.one",
            "actor_role": "SuperAdmin",
            "summary": "Audit event retention changed to 400 days.",
            "can_revoke": False,
        }
        settings_store = FakeSettingsActivity([settings_event])
        with patch.dict(app.extensions, {
            "icare_settings_audit_store": settings_store,
        }):
            first = owner.get("/api/superadmin/activity?limit=1")
            first_data = first.get_json()["data"]
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first_data["events"][0]["source"], "settings")
            self.assertFalse(first_data["events"][0]["can_revoke"])
            self.assertTrue(first_data["next_cursor"])

            second = owner.get(
                "/api/superadmin/activity"
                f"?limit=1&cursor={first_data['next_cursor']}"
            )

        second_event = second.get_json()["data"]["events"][0]
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second_event["source"], "session")
        self.assertEqual(second_event["id"], admin_login)
        self.assertTrue(second_event["can_revoke"])
        self.assertNotEqual(first_data["events"][0]["id"], second_event["id"])

    def test_settings_events_are_listed_when_session_capture_is_disabled(self):
        owner = None
        settings_event = {
            "id": str(uuid4()),
            "source": "settings",
            "kind": "settings.changed",
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "actor_name": "superadmin.one",
            "actor_role": "SuperAdmin",
            "summary": "Audit event retention changed to 400 days.",
            "can_revoke": False,
        }
        settings_store = FakeSettingsActivity([settings_event])
        with patch.dict(app.extensions, {
            "icare_activity_store": None,
            "icare_settings_audit_store": settings_store,
        }):
            owner, _, _, _ = self.sign_in("superadmin")
            response = owner.get("/api/superadmin/activity")

        data = response.get_json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual([event["source"] for event in data["events"]], ["settings"])
        self.assertEqual(data["next_cursor"], None)

    def test_settings_details_use_the_source_specific_activity_route(self):
        owner, _, _, _ = self.sign_in("superadmin")
        event_id = str(uuid4())
        details = {
            "id": event_id,
            "source": "settings",
            "kind": "settings.changed",
            "actor_name": "superadmin.one",
            "before_value": {"active_days": 365},
            "after_value": {"active_days": 400},
        }
        settings_store = FakeSettingsActivity(details={event_id: details})

        with patch.dict(app.extensions, {
            "icare_settings_audit_store": settings_store,
        }):
            response = owner.get(
                f"/api/superadmin/activity/settings/{event_id}"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"]["source"], "settings")
        self.assertNotIn("ip_address", response.get_json()["data"])
        self.assertEqual(settings_store.calls[-1][0], "detail")
