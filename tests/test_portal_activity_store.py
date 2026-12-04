import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from roles.superadmin.activity.portal_activity import ActivityStore


class FakeQuery:
    def __init__(self, table, columns):
        self.table = table
        self.columns = columns
        self.filters = {}
        self.limit_count = None

    def eq(self, column, value):
        self.filters[column] = value
        return self

    def gt(self, column, value):
        self.filters[f"{column}_gt"] = value
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, count):
        self.limit_count = count
        return self

    def execute(self):
        rows = self.table.rows
        if "id" in self.filters:
            rows = [row for row in rows if row["id"] == self.filters["id"]]
        if "kind" in self.filters:
            rows = [row for row in rows if row["kind"] == self.filters["kind"]]
        selected_columns = self.columns.split(",")
        projected = [
            {key: row.get(key) for key in selected_columns}
            for row in rows
        ]
        return SimpleNamespace(data=projected[: self.limit_count])


class FakeTable:
    def __init__(self, rows):
        self.rows = rows
        self.select_calls = []

    def select(self, columns):
        self.select_calls.append(columns)
        return FakeQuery(self, columns)


class FakeClient:
    def __init__(self, rows):
        self.activity_table = FakeTable(rows)
        self.rpc_calls = []

    def table(self, name):
        if name != "portal_activity":
            raise AssertionError(f"Unexpected table: {name}")
        return self.activity_table

    def rpc(self, name, arguments):
        self.rpc_calls.append((name, arguments))
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=True))


class ActivityStoreTests(unittest.TestCase):
    def setUp(self):
        self.login_id = str(uuid4())
        self.logout_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        self.client = FakeClient([
            {
                "id": self.login_id,
                "kind": "session.login",
                "occurred_at": now,
                "actor_name": "teacher.one",
                "actor_role": "Teacher",
                "target_name": None,
                "login_event_id": None,
                "logout_reason": None,
                "ip_address": "192.0.2.20",
                "browser": "Chrome",
                "device": "Windows",
                "last_seen_at": now,
                "closed_at": now,
            },
            {
                "id": self.logout_id,
                "kind": "session.logout",
                "occurred_at": now,
                "actor_name": "teacher.one",
                "actor_role": "Teacher",
                "target_name": "teacher.one",
                "login_event_id": self.login_id,
                "logout_reason": "manual_logout",
                "ip_address": None,
                "browser": None,
                "device": None,
                "last_seen_at": None,
                "closed_at": None,
            },
        ])
        self.client_patch = patch(
            "roles.superadmin.activity.portal_activity._client",
            return_value=self.client,
        )
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        self.store = ActivityStore(SimpleNamespace())

    def test_logout_details_include_reason_and_linked_login_metadata(self):
        details = self.store.event_details(self.logout_id)

        self.assertEqual(details["kind"], "session.logout")
        self.assertEqual(details["logout_reason"], "manual_logout")
        self.assertEqual(details["ip_address"], "192.0.2.20")
        self.assertEqual(details["browser"], "Chrome")
        self.assertEqual(details["device"], "Windows")
        self.assertEqual(details["login_occurred_at"], details["occurred_at"])
        self.assertIn("login_event_id", self.client.activity_table.select_calls[0])

    def test_event_list_omits_full_ip_addresses(self):
        events = self.store.list_events()

        self.assertNotIn("ip_address", events[0])
        self.assertTrue(
            all("ip_address" not in columns for columns in self.client.activity_table.select_calls)
        )

    def test_close_session_passes_server_reason_to_the_rpc(self):
        actor_id = str(uuid4())

        closed = self.store.close_session(
            self.login_id,
            actor_id,
            remote=True,
            reason="forced_logout",
        )

        self.assertTrue(closed)
        self.assertEqual(
            self.client.rpc_calls,
            [(
                "close_portal_activity_session",
                {
                    "p_login_id": self.login_id,
                    "p_actor_id": actor_id,
                    "p_remote": True,
                    "p_reason": "forced_logout",
                },
            )],
        )


if __name__ == "__main__":
    unittest.main()
