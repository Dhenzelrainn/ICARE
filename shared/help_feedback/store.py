from supabase import ClientOptions, create_client


REPORT_TABLE = "help_feedback_reports"
REPORT_COLUMNS = (
    "id,category,title,description,status,created_at,updated_at,resolved_at"
)
PAGE_SIZE_MAX = 100


class HelpFeedbackUnavailable(RuntimeError):
    pass


class HelpFeedbackNotFound(RuntimeError):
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


class HelpFeedbackStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _make_client

    def _table(self):
        return self._client_factory(self._settings).table(REPORT_TABLE)

    @staticmethod
    def _execute(build_request):
        try:
            response = build_request().execute()
        except Exception:
            raise HelpFeedbackUnavailable(
                "Help & Feedback storage is unavailable."
            ) from None
        return getattr(response, "data", None)

    def list_reports(self, *, status, cursor, limit, reporter_id=None):
        def build_query():
            query = (
                self._table()
                .select(REPORT_COLUMNS)
                .order("created_at", desc=True)
                .order("id", desc=True)
                .range(cursor, cursor + limit)
            )
            if reporter_id is not None:
                query = query.eq("reporter_id", reporter_id)
            if status:
                query = query.eq("status", status)
            return query

        rows = self._execute(build_query)
        if not isinstance(rows, list) or any(
            not isinstance(row, dict) for row in rows
        ):
            raise HelpFeedbackUnavailable(
                "Help & Feedback storage is unavailable."
            )

        has_more = len(rows) > limit
        reports = [
            _serialize_report(row)
            for row in rows[:limit]
        ]
        return {
            "reports": reports,
            "next_cursor": str(cursor + limit) if has_more else None,
        }

    def create_report(self, payload, reporter_id):
        insert_payload = {
            "reporter_id": reporter_id,
            "category": payload["category"],
            "title": payload["title"],
            "description": payload["description"],
        }
        rows = self._execute(
            lambda: self._table()
            .insert(insert_payload)
            .select(REPORT_COLUMNS)
        )
        if not isinstance(rows, list) or len(rows) != 1:
            raise HelpFeedbackUnavailable(
                "Help & Feedback storage is unavailable."
            )
        return _serialize_report(rows[0])

    def set_status(self, report_id, status):
        rows = self._execute(
            lambda: self._table()
            .update({"status": status})
            .eq("id", report_id)
            .select(REPORT_COLUMNS)
        )
        if not isinstance(rows, list):
            raise HelpFeedbackUnavailable(
                "Help & Feedback storage is unavailable."
            )
        if not rows:
            raise HelpFeedbackNotFound()
        if len(rows) != 1 or not isinstance(rows[0], dict):
            raise HelpFeedbackUnavailable(
                "Help & Feedback storage is unavailable."
            )
        return _serialize_report(rows[0])


def _serialize_report(row):
    fields = (
        "id",
        "category",
        "title",
        "description",
        "status",
        "created_at",
        "updated_at",
        "resolved_at",
    )
    if any(field not in row for field in fields):
        raise HelpFeedbackUnavailable(
            "Help & Feedback storage is unavailable."
        )
    return {field: row[field] for field in fields}
