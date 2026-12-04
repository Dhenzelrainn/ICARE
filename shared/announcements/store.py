from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from supabase import ClientOptions, create_client


BUCKET_NAME = "announcement-attachments"
SIGNED_URL_LIFETIME_SECONDS = 300
PAGE_SIZE_MAX = 100
ANNOUNCEMENT_COLUMNS = (
    "id,title,body,status,author_id,scheduled_at,published_at,expires_at,"
    "created_at,updated_at"
)
ATTACHMENT_COLUMNS = (
    "id,announcement_id,filename,mime_type,size_bytes,object_path,created_at"
)


class AnnouncementUnavailable(RuntimeError):
    pass


class AnnouncementNotFound(RuntimeError):
    pass


class AnnouncementForbidden(RuntimeError):
    pass


class AnnouncementConflict(RuntimeError):
    pass


def _make_client(settings):
    options = ClientOptions(
        auto_refresh_token=False,
        persist_session=False,
        postgrest_client_timeout=5,
    )
    options.headers["Authorization"] = (
        f"Bearer {settings.supabase_auth_admin_jwt}"
    )
    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
        options=options,
    )


class AnnouncementStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _make_client

    def _client(self):
        return self._client_factory(self._settings)

    def _table(self, table_name):
        return self._client().table(table_name)

    @staticmethod
    def _execute(build_request):
        try:
            response = build_request().execute()
        except Exception:
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            ) from None
        return getattr(response, "data", None)

    def process_lifecycle(self):
        result = self._execute(
            lambda: self._client().rpc("process_announcement_lifecycle", {})
        )
        if not isinstance(result, int):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        return result

    def list_management(self, status, cursor, limit, author_id):
        query = (
            self._table("announcements")
            .select(ANNOUNCEMENT_COLUMNS)
            .order("created_at", desc=True)
            .order("id", desc=True)
            .range(cursor, cursor + limit)
        )
        if status:
            query = query.eq("status", status)
        rows = self._execute(lambda: query)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )

        has_more = len(rows) > limit
        page_rows = rows[:limit]
        attachments = self._attachments_for(
            [row.get("id") for row in page_rows]
        )
        items = [
            self._serialize_announcement(
                row,
                attachments.get(row["id"], []),
                can_edit=row.get("author_id") == author_id,
            )
            for row in page_rows
        ]
        return {
            "announcements": items,
            "next_cursor": str(cursor + limit) if has_more else None,
        }

    def create(self, payload, attachments, author_id):
        announcement_id = str(uuid4())
        initial_row = {
            "id": announcement_id,
            "title": payload["title"],
            "body": payload["body"],
            "status": "draft",
            "author_id": author_id,
            "expires_at": payload["expires_at"],
        }
        inserted = []
        uploaded_paths = []
        try:
            rows = self._execute(
                lambda: self._table("announcements")
                .insert(initial_row)
                .select(ANNOUNCEMENT_COLUMNS)
            )
            if not isinstance(rows, list) or len(rows) != 1:
                raise AnnouncementUnavailable(
                    "Announcement storage is unavailable."
                )
            row = rows[0]

            storage = self._client().storage.from_(BUCKET_NAME)
            for attachment in attachments:
                extension = _extension_for_mime(attachment["mime_type"])
                object_path = f"{announcement_id}/{uuid4()}{extension}"
                storage.upload(
                    object_path,
                    attachment["content"],
                    {
                        "content-type": attachment["mime_type"],
                        "upsert": "false",
                    },
                )
                uploaded_paths.append(object_path)
                inserted.append({
                    "id": str(uuid4()),
                    "announcement_id": announcement_id,
                    "filename": attachment["filename"],
                    "mime_type": attachment["mime_type"],
                    "size_bytes": attachment["size_bytes"],
                    "object_path": object_path,
                })

            if inserted:
                attachment_rows = self._execute(
                    lambda: self._table("announcement_attachments")
                    .insert(inserted)
                    .select(ATTACHMENT_COLUMNS)
                )
                if (
                    not isinstance(attachment_rows, list)
                    or len(attachment_rows) != len(inserted)
                ):
                    raise AnnouncementUnavailable(
                        "Announcement storage is unavailable."
                    )
                inserted = attachment_rows

            published_row = self._update_created_status(announcement_id, payload)
            if published_row is None:
                raise AnnouncementUnavailable(
                    "Announcement storage is unavailable."
                )
            row = published_row
            safe_attachments = [
                self._serialize_attachment(attachment)
                for attachment in inserted
            ]
            return self._serialize_announcement(
                row,
                safe_attachments,
                can_edit=True,
            )
        except AnnouncementUnavailable:
            self._cleanup_creation(announcement_id, uploaded_paths)
            raise
        except Exception:
            self._cleanup_creation(announcement_id, uploaded_paths)
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            ) from None

    def _update_created_status(self, announcement_id, payload):
        rows = self._execute(
            lambda: self._table("announcements")
            .update({
                "status": payload["status"],
                "scheduled_at": payload["scheduled_at"],
                "published_at": payload["published_at"],
                "expires_at": payload["expires_at"],
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            .eq("id", announcement_id)
            .eq("status", "draft")
            .select(ANNOUNCEMENT_COLUMNS)
        )
        return rows[0] if isinstance(rows, list) and len(rows) == 1 else None

    def _cleanup_creation(self, announcement_id, uploaded_paths):
        try:
            if uploaded_paths:
                self._client().storage.from_(BUCKET_NAME).remove(uploaded_paths)
        except Exception:
            pass
        try:
            self._table("announcements").delete().eq(
                "id", announcement_id
            ).execute()
        except Exception:
            pass

    def update(self, announcement_id, author_id, payload):
        current = self._get_announcement(announcement_id)
        if current is None:
            raise AnnouncementNotFound()
        self._require_author(current, author_id)
        current_status = current["status"]
        if current_status in {"expired", "archived"}:
            raise AnnouncementConflict()
        if current_status == "published":
            if payload["status"] != "published":
                raise AnnouncementConflict()
            update_payload = {
                "title": payload["title"],
                "body": payload["body"],
                "expires_at": payload["expires_at"],
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        else:
            update_payload = {
                "title": payload["title"],
                "body": payload["body"],
                "status": payload["status"],
                "scheduled_at": payload["scheduled_at"],
                "published_at": payload["published_at"],
                "expires_at": payload["expires_at"],
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

        rows = self._execute(
            lambda: self._table("announcements")
            .update(update_payload)
            .eq("id", announcement_id)
            .eq("author_id", author_id)
            .eq("status", current_status)
            .select(ANNOUNCEMENT_COLUMNS)
        )
        if not isinstance(rows, list) or len(rows) != 1:
            raise AnnouncementConflict()
        attachment_map = self._attachments_for([announcement_id])
        return self._serialize_announcement(
            rows[0],
            attachment_map.get(announcement_id, []),
            can_edit=True,
        )

    def archive(self, announcement_id, author_id):
        current = self._get_announcement(announcement_id)
        if current is None:
            raise AnnouncementNotFound()
        self._require_author(current, author_id)
        if current["status"] != "published":
            raise AnnouncementConflict()

        rows = self._execute(
            lambda: self._table("announcements")
            .update({
                "status": "archived",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            .eq("id", announcement_id)
            .eq("author_id", author_id)
            .eq("status", "published")
            .select(ANNOUNCEMENT_COLUMNS)
        )
        if not isinstance(rows, list) or len(rows) != 1:
            raise AnnouncementConflict()
        return self._serialize_announcement(
            rows[0],
            self._attachments_for([announcement_id]).get(announcement_id, []),
            can_edit=True,
        )

    def list_audience(self, profile_id, cursor, limit):
        now = _utc_iso(datetime.now(timezone.utc))
        query = (
            self._table("announcements")
            .select(ANNOUNCEMENT_COLUMNS)
            .eq("status", "published")
            .or_(f"expires_at.is.null,expires_at.gt.{now}")
            .order("published_at", desc=True)
            .order("id", desc=True)
            .range(cursor, cursor + limit)
        )
        rows = self._execute(lambda: query)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        has_more = len(rows) > limit
        page_rows = rows[:limit]
        identifiers = [row.get("id") for row in page_rows]
        attachments = self._attachments_for(identifiers)
        read_states = self._read_states(profile_id, identifiers)
        items = []
        for row in page_rows:
            announcement_id = row["id"]
            item = self._serialize_announcement(
                row,
                attachments.get(announcement_id, []),
                can_edit=False,
            )
            item["is_read"] = read_states.get(announcement_id, True)
            items.append(item)
        return {
            "announcements": items,
            "next_cursor": str(cursor + limit) if has_more else None,
        }

    def _read_states(self, profile_id, announcement_ids):
        if not announcement_ids:
            return {}
        rows = self._execute(
            lambda: self._table("announcement_notifications")
            .select("announcement_id,read_at")
            .eq("profile_id", profile_id)
            .in_("announcement_id", announcement_ids)
        )
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        return {
            row["announcement_id"]: row.get("read_at") is not None
            for row in rows
        }

    def unread_count(self, profile_id):
        result = self._execute(
            lambda: self._client().rpc(
                "get_announcement_unread_count",
                {"p_profile_id": profile_id},
            )
        )
        if not isinstance(result, int) or result < 0:
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        return result

    def mark_read(self, announcement_id, profile_id):
        result = self._execute(
            lambda: self._client().rpc(
                "mark_announcement_read",
                {
                    "p_announcement_id": announcement_id,
                    "p_profile_id": profile_id,
                },
            )
        )
        if result is not True:
            raise AnnouncementNotFound()
        return {"read": True}

    def signed_attachment(self, announcement_id, attachment_id, role):
        announcement = self._get_announcement(announcement_id)
        if announcement is None:
            raise AnnouncementNotFound()
        if role != "SuperAdmin" and not _is_visible(announcement):
            raise AnnouncementNotFound()

        rows = self._execute(
            lambda: self._table("announcement_attachments")
            .select(ATTACHMENT_COLUMNS)
            .eq("id", attachment_id)
            .eq("announcement_id", announcement_id)
            .limit(1)
        )
        if not isinstance(rows, list) or not rows:
            raise AnnouncementNotFound()
        attachment = rows[0]
        try:
            response = self._client().storage.from_(BUCKET_NAME).create_signed_url(
                attachment["object_path"],
                SIGNED_URL_LIFETIME_SECONDS,
            )
        except Exception:
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            ) from None

        signed_url = response.get("signedURL") or response.get("signedUrl")
        if not self._is_supabase_url(signed_url):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        return {
            "url": signed_url,
            "expires_in": SIGNED_URL_LIFETIME_SECONDS,
        }

    def _is_supabase_url(self, value):
        if not isinstance(value, str):
            return False
        try:
            expected = urlsplit(self._settings.supabase_url)
            actual = urlsplit(value)
        except (TypeError, ValueError):
            return False
        return (
            actual.scheme == expected.scheme
            and actual.netloc == expected.netloc
            and actual.path.startswith("/storage/v1/")
        )

    def _get_announcement(self, announcement_id):
        rows = self._execute(
            lambda: self._table("announcements")
            .select(ANNOUNCEMENT_COLUMNS)
            .eq("id", announcement_id)
            .limit(1)
        )
        if not isinstance(rows, list):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        if not rows:
            return None
        if not isinstance(rows[0], dict):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        return rows[0]

    def _attachments_for(self, announcement_ids):
        if not announcement_ids:
            return {}
        rows = self._execute(
            lambda: self._table("announcement_attachments")
            .select(ATTACHMENT_COLUMNS)
            .in_("announcement_id", announcement_ids)
            .order("created_at")
            .order("id")
        )
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise AnnouncementUnavailable(
                "Announcement storage is unavailable."
            )
        grouped = {identifier: [] for identifier in announcement_ids}
        for row in rows:
            if row.get("announcement_id") in grouped:
                grouped[row["announcement_id"]].append(
                    self._serialize_attachment(row)
                )
        return grouped

    @classmethod
    def _serialize_announcement(cls, row, attachments, *, can_edit):
        return {
            "id": row["id"],
            "title": row["title"],
            "body": row["body"],
            "status": row["status"],
            "scheduled_at": row.get("scheduled_at"),
            "published_at": row.get("published_at"),
            "expires_at": row.get("expires_at"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "attachments": attachments,
            "can_edit": can_edit,
        }

    @staticmethod
    def _serialize_attachment(row):
        return {
            "id": row["id"],
            "filename": row["filename"],
            "mime_type": row["mime_type"],
            "size_bytes": row["size_bytes"],
            "created_at": row["created_at"],
        }

    @staticmethod
    def _require_author(row, author_id):
        if row.get("author_id") != author_id:
            raise AnnouncementForbidden()


def _extension_for_mime(mime_type):
    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "application/pdf": ".pdf",
    }[mime_type]


def _utc_iso(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _is_visible(announcement):
    if announcement.get("status") != "published":
        return False
    expires_at = announcement.get("expires_at")
    if expires_at is None:
        return True
    try:
        expires = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return False
    return expires > datetime.now(timezone.utc)
