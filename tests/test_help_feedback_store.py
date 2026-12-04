import unittest
from types import SimpleNamespace
from uuid import uuid4

from shared.help_feedback.store import (
    HelpFeedbackNotFound,
    HelpFeedbackStore,
    HelpFeedbackUnavailable,
)


def report_row(
    report_id,
    reporter_id,
    *,
    status="new",
    created_at="2026-11-30T04:00:00+00:00",
):
    return {
        "id": report_id,
        "reporter_id": reporter_id,
        "category": "bug",
        "title": f"Report {report_id}",
        "description": "The page does not load.",
        "status": status,
        "created_at": created_at,
        "updated_at": created_at,
        "resolved_at": None,
    }


class FakeQuery:
    def __init__(self, table, operation="select", payload=None, columns="*"):
        self.table = table
        self.operation = operation
        self.payload = payload
        self.columns = columns
        self.filters = []
        self.orders = []
        self.range_values = None

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def order(self, column, desc=False):
        self.orders.append((column, desc))
        return self

    def range(self, start, end):
        self.range_values = (start, end)
        return self

    def insert(self, payload):
        self.operation = "insert"
        self.payload = payload
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = payload
        return self

    def execute(self):
        if self.table.failure:
            raise RuntimeError("private database detail")

        if self.operation == "insert":
            row = {
                **self.payload,
                "id": str(uuid4()),
                "status": "new",
                "created_at": "2026-11-30T04:00:00+00:00",
                "updated_at": "2026-11-30T04:00:00+00:00",
                "resolved_at": None,
            }
            self.table.rows.append(row)
            rows = [row]
        else:
            rows = list(self.table.rows)
            for column, value in self.filters:
                rows = [row for row in rows if row.get(column) == value]
            if self.operation == "update":
                self.table.updates.append(dict(self.payload))
                for row in rows:
                    row.update(self.payload)
            else:
                for column, descending in reversed(self.orders):
                    rows.sort(
                        key=lambda row: row.get(column) or "",
                        reverse=descending,
                    )
                if self.range_values is not None:
                    start, end = self.range_values
                    rows = rows[start:end + 1]

        if self.columns == "*":
            selected = [dict(row) for row in rows]
        else:
            columns = self.columns.split(",")
            selected = [
                {column: row.get(column) for column in columns}
                for row in rows
            ]
        return SimpleNamespace(data=selected)


class FakeTable:
    def __init__(self, rows=()):
        self.rows = [dict(row) for row in rows]
        self.failure = False
        self.updates = []

    def select(self, columns):
        return FakeQuery(self, columns=columns)

    def insert(self, payload):
        return FakeQuery(self, operation="insert", payload=payload)

    def update(self, payload):
        return FakeQuery(self, operation="update", payload=payload)


class FakeClient:
    def __init__(self, reports=()):
        self.reports = FakeTable(reports)
        self.names = []

    def table(self, name):
        if name not in ("help_feedback_reports", "visible_help_feedback_reports"):
            raise AssertionError(f"Unexpected table: {name}")
        self.names.append(name)
        return self.reports


class HelpFeedbackStoreTests(unittest.TestCase):
    def make_store(self, reports=()):
        client = FakeClient(reports)
        store = HelpFeedbackStore(
            SimpleNamespace(),
            lambda _settings: client,
        )
        return store, client

    def test_list_filters_to_owner_and_returns_only_report_fields(self):
        owner_id = "user-a"
        store, _client = self.make_store([
            report_row("report-a1", owner_id),
            report_row("report-b1", "user-b"),
            report_row("report-a2", owner_id),
        ])

        result = store.list_reports(
            status="",
            cursor=0,
            limit=20,
            reporter_id=owner_id,
        )

        self.assertEqual(
            {report["id"] for report in result["reports"]},
            {"report-a1", "report-a2"},
        )
        self.assertNotIn("reporter_id", result["reports"][0])
        self.assertIsNone(result["next_cursor"])

    def test_superadmin_list_filters_status_and_paginates_newest_first(self):
        store, _client = self.make_store([
            report_row(
                "old",
                "user-a",
                status="resolved",
                created_at="2026-11-28T04:00:00+00:00",
            ),
            report_row("new-a", "user-a", created_at="2026-11-30T04:00:00+00:00"),
            report_row(
                "new-b",
                "user-b",
                created_at="2026-11-29T04:00:00+00:00",
            ),
            report_row(
                "review",
                "user-b",
                status="in_review",
                created_at="2026-11-30T05:00:00+00:00",
            ),
        ])

        first_page = store.list_reports(
            status="new",
            cursor=0,
            limit=1,
        )
        second_page = store.list_reports(
            status="new",
            cursor=1,
            limit=1,
        )

        self.assertEqual([item["id"] for item in first_page["reports"]], ["new-a"])
        self.assertEqual(first_page["next_cursor"], "1")
        self.assertEqual([item["id"] for item in second_page["reports"]], ["new-b"])
        self.assertIsNone(second_page["next_cursor"])

    def test_create_leaves_status_and_timestamps_to_the_database(self):
        store, client = self.make_store()
        payload = {
            "category": "feature_request",
            "title": "Add a weekly summary",
            "description": "Show the week's attendance in one view.",
        }

        created = store.create_report(payload, "student-profile-id")

        self.assertEqual(client.reports.rows[0], {
            **payload,
            "reporter_id": "student-profile-id",
            "id": created["id"],
            "status": "new",
            "created_at": "2026-11-30T04:00:00+00:00",
            "updated_at": "2026-11-30T04:00:00+00:00",
            "resolved_at": None,
        })
        self.assertNotIn("reporter_id", created)
        self.assertNotIn("status", payload)
        self.assertNotIn("created_at", payload)

    def test_status_update_sends_only_the_new_status(self):
        store, client = self.make_store([
            report_row("report-1", "user-a"),
        ])

        updated = store.set_status("report-1", "resolved")

        self.assertEqual(updated["status"], "resolved")
        self.assertEqual(client.reports.rows[0]["status"], "resolved")
        self.assertEqual(client.reports.updates, [{"status": "resolved"}])

    def test_reads_and_status_changes_use_the_expiry_aware_view(self):
        store, client = self.make_store([report_row("report-1", "user-a")])

        store.list_reports(status="", cursor=0, limit=20)
        store.set_status("report-1", "in_review")

        self.assertEqual(client.names, ["visible_help_feedback_reports"] * 2)

    def test_status_update_of_a_missing_report_is_not_found(self):
        store, _client = self.make_store()

        with self.assertRaises(HelpFeedbackNotFound):
            store.set_status("missing", "resolved")

    def test_storage_failure_is_replaced_with_a_safe_error(self):
        store, client = self.make_store()
        client.reports.failure = True

        with self.assertRaises(HelpFeedbackUnavailable) as raised:
            store.list_reports(status="", cursor=0, limit=20)

        self.assertEqual(
            str(raised.exception),
            "Help & Feedback storage is unavailable.",
        )
        self.assertNotIn("private database detail", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
