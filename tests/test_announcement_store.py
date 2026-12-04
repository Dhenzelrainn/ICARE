import unittest
from types import SimpleNamespace
from uuid import uuid4

from shared.announcements.store import (
    AnnouncementConflict,
    AnnouncementForbidden,
    AnnouncementNotFound,
    AnnouncementStore,
    AnnouncementUnavailable,
)


AUTHOR_ID = str(uuid4())
OTHER_AUTHOR_ID = str(uuid4())


def announcement_row(
    announcement_id,
    *,
    status="published",
    author_id=AUTHOR_ID,
    created_at="2026-11-30T04:00:00+00:00",
):
    return {
        "id": announcement_id,
        "title": "Holiday notice",
        "body": "The daycare will be closed.",
        "status": status,
        "author_id": author_id,
        "scheduled_at": None,
        "published_at": "2026-11-30T04:00:00+00:00",
        "expires_at": None,
        "created_at": created_at,
        "updated_at": "2026-11-30T04:00:00+00:00",
    }


class FakeQuery:
    def __init__(self, table, columns):
        self.table = table
        self.columns = columns
        self.filters = []
        self.orders = []
        self.operation = "select"
        self.payload = None
        self.limit_count = None
        self.range_values = None

    def eq(self, column, value):
        self.filters.append(("eq", column, value))
        return self

    def select(self, columns):
        self.columns = columns
        return self

    def in_(self, column, values):
        self.filters.append(("in", column, values))
        return self

    def order(self, column, desc=False):
        self.orders.append((column, desc))
        return self

    def range(self, start, end):
        self.range_values = (start, end)
        return self

    def limit(self, count):
        self.limit_count = count
        return self

    def update(self, payload):
        self.operation = "update"
        self.payload = payload
        return self

    def execute(self):
        if self.table.failure:
            raise RuntimeError("database unavailable")

        rows = self.table.rows
        for operation, column, value in self.filters:
            if operation == "eq":
                rows = [row for row in rows if row.get(column) == value]
            else:
                rows = [row for row in rows if row.get(column) in value]

        if self.operation == "update":
            for row in rows:
                row.update(self.payload)
        else:
            for column, descending in reversed(self.orders):
                rows = sorted(
                    rows,
                    key=lambda row: row.get(column) or "",
                    reverse=descending,
                )
            if self.range_values is not None:
                start, end = self.range_values
                rows = rows[start:end + 1]
            if self.limit_count is not None:
                rows = rows[: self.limit_count]

        columns = self.columns.split(",")
        projected = [
            {column: row.get(column) for column in columns}
            for row in rows
        ]
        return SimpleNamespace(data=projected)


class FakeTable:
    def __init__(self, rows=()):
        self.rows = list(rows)
        self.failure = False

    def select(self, columns):
        return FakeQuery(self, columns)

    def update(self, payload):
        return FakeQuery(self, "*").update(payload)

class FakeStorageBucket:
    def __init__(self, signed_url=None):
        self.signed_url = signed_url
        self.signed_paths = []

    def create_signed_url(self, object_path, lifetime):
        self.signed_paths.append((object_path, lifetime))
        return {"signedURL": self.signed_url}


class FakeStorage:
    def __init__(self, bucket):
        self.bucket = bucket

    def from_(self, _bucket_name):
        return self.bucket


class FakeClient:
    def __init__(self, announcements=(), attachments=(), signed_url=None):
        self.tables = {
            "announcements": FakeTable(announcements),
            "announcement_attachments": FakeTable(attachments),
        }
        self.bucket = FakeStorageBucket(signed_url)
        self.storage = FakeStorage(self.bucket)

    def table(self, name):
        return self.tables[name]


class AnnouncementStoreTests(unittest.TestCase):
    def make_store(self, *, announcements=(), attachments=(), signed_url=None):
        client = FakeClient(
            announcements,
            attachments,
            signed_url=signed_url,
        )
        settings = SimpleNamespace(
            supabase_url="http://127.0.0.1:54321",
        )
        return AnnouncementStore(settings, lambda _settings: client), client

    def test_editing_published_announcement_preserves_its_lifecycle_state(self):
        announcement_id = str(uuid4())
        store, client = self.make_store(
            announcements=[announcement_row(announcement_id)],
        )
        payload = {
            "title": "Updated holiday notice",
            "body": "The daycare opens again on Monday.",
            "status": "published",
            "scheduled_at": None,
            "published_at": "2026-11-30T04:00:00+00:00",
            "expires_at": "2026-12-02T04:00:00+00:00",
        }

        updated = store.update(announcement_id, AUTHOR_ID, payload)

        self.assertEqual(updated["title"], payload["title"])
        self.assertEqual(updated["status"], "published")
        self.assertEqual(
            client.tables["announcements"].rows[0]["published_at"],
            payload["published_at"],
        )
        self.assertEqual(updated["expires_at"], payload["expires_at"])

    def test_only_the_author_can_edit_or_archive_an_announcement(self):
        announcement_id = str(uuid4())
        store, _client = self.make_store(
            announcements=[announcement_row(announcement_id)],
        )

        with self.assertRaises(AnnouncementForbidden):
            store.update(
                announcement_id,
                OTHER_AUTHOR_ID,
                {"title": "Changed", "body": "Changed", "status": "published"},
            )
        with self.assertRaises(AnnouncementForbidden):
            store.archive(announcement_id, OTHER_AUTHOR_ID)

    def test_archiving_a_published_announcement_keeps_it_in_history(self):
        announcement_id = str(uuid4())
        store, client = self.make_store(
            announcements=[announcement_row(announcement_id)],
        )

        archived = store.archive(announcement_id, AUTHOR_ID)

        self.assertEqual(archived["status"], "archived")
        self.assertEqual(
            client.tables["announcements"].rows[0]["status"],
            "archived",
        )

    def test_terminal_announcements_cannot_be_edited_or_archived_again(self):
        for status in ("expired", "archived"):
            with self.subTest(status=status):
                announcement_id = str(uuid4())
                store, _client = self.make_store(
                    announcements=[
                        announcement_row(announcement_id, status=status),
                    ],
                )
                with self.assertRaises(AnnouncementConflict):
                    store.update(
                        announcement_id,
                        AUTHOR_ID,
                        {"title": "Changed", "body": "Changed", "status": "draft"},
                    )

        archived_id = str(uuid4())
        store, _client = self.make_store(
            announcements=[announcement_row(archived_id, status="archived")],
        )
        with self.assertRaises(AnnouncementConflict):
            store.archive(archived_id, AUTHOR_ID)

    def test_management_pagination_returns_only_the_requested_page(self):
        rows = [
            announcement_row(
                str(uuid4()),
                created_at=f"2026-11-{day:02d}T04:00:00+00:00",
            )
            for day in (28, 29, 30)
        ]
        store, _client = self.make_store(announcements=rows)

        first_page = store.list_management("", 0, 2, AUTHOR_ID)
        second_page = store.list_management("", 2, 2, AUTHOR_ID)

        self.assertEqual(len(first_page["announcements"]), 2)
        self.assertEqual(first_page["next_cursor"], "2")
        self.assertEqual(len(second_page["announcements"]), 1)
        self.assertIsNone(second_page["next_cursor"])
        self.assertEqual(
            first_page["announcements"][0]["created_at"],
            "2026-11-30T04:00:00+00:00",
        )

    def test_signed_attachment_requires_a_visible_announcement_for_readers(self):
        announcement_id = str(uuid4())
        attachment_id = str(uuid4())
        attachment = {
            "id": attachment_id,
            "announcement_id": announcement_id,
            "filename": "notice.pdf",
            "mime_type": "application/pdf",
            "size_bytes": 8,
            "object_path": f"{announcement_id}/notice.pdf",
            "created_at": "2026-11-30T04:00:00+00:00",
        }
        signed_url = (
            "http://127.0.0.1:54321/storage/v1/object/sign/"
            "announcement-attachments/notice.pdf?token=local"
        )
        store, client = self.make_store(
            announcements=[
                announcement_row(announcement_id, status="archived"),
            ],
            attachments=[attachment],
            signed_url=signed_url,
        )

        with self.assertRaises(AnnouncementNotFound):
            store.signed_attachment(
                announcement_id,
                attachment_id,
                "Teacher",
            )
        self.assertEqual(client.bucket.signed_paths, [])

        historical_file = store.signed_attachment(
            announcement_id,
            attachment_id,
            "SuperAdmin",
        )

        self.assertEqual(historical_file["url"], signed_url)
        self.assertEqual(
            client.bucket.signed_paths,
            [(attachment["object_path"], 300)],
        )

    def test_non_supabase_signed_urls_are_not_returned(self):
        announcement_id = str(uuid4())
        attachment_id = str(uuid4())
        store, _client = self.make_store(
            announcements=[announcement_row(announcement_id)],
            attachments=[{
                "id": attachment_id,
                "announcement_id": announcement_id,
                "filename": "notice.pdf",
                "mime_type": "application/pdf",
                "size_bytes": 8,
                "object_path": f"{announcement_id}/notice.pdf",
                "created_at": "2026-11-30T04:00:00+00:00",
            }],
            signed_url="https://example.invalid/private-file",
        )

        with self.assertRaises(AnnouncementUnavailable):
            store.signed_attachment(
                announcement_id,
                attachment_id,
                "Admin",
            )

    def test_database_errors_are_reported_as_storage_unavailable(self):
        store, client = self.make_store(
            announcements=[announcement_row(str(uuid4()))],
        )
        client.tables["announcements"].failure = True

        with self.assertRaises(AnnouncementUnavailable):
            store.list_management("", 0, 20, AUTHOR_ID)


if __name__ == "__main__":
    unittest.main()
