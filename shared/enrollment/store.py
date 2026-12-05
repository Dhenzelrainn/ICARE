from core.service_client import service_client


class EnrollmentUnavailable(Exception):
    pass


class TooManyCodes(Exception):
    pass


class EnrollmentRejected(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


DATABASE_REJECTIONS = frozenset({
    "not_admin", "not_found", "stale_settings", "another_year_open", "duplicate_name",
    "not_confirmed", "program_required", "overlapping_programs", "invalid_settings",
    "enrollment_closed", "age_ineligible", "privacy_consent_required", "invalid_application",
    "already_decided", "stale_application", "invalid_batch", "no_slots", "reason_required",
    "not_teacher", "staff_email",
    "upload_closed", "document_not_needed", "too_many_files",
})


BUCKET_NAME = "enrollment-documents"


class EnrollmentStore:
    def __init__(self, settings, client=None):
        self._client = client or service_client(settings)

    def _rpc(self, name, params, expected=dict):
        """The function's result: an ``expected`` value, or None when closed."""
        try:
            data = self._client.rpc(name, params).execute().data
        except Exception as exc:
            message = getattr(exc, "message", None)
            if message == "too_many_codes":
                raise TooManyCodes() from None
            if message in DATABASE_REJECTIONS:
                raise EnrollmentRejected(message) from None
            raise EnrollmentUnavailable() from exc
        if data is not None and not isinstance(data, expected):
            raise EnrollmentUnavailable()
        return data

    def open_enrollment(self):
        """The open school year's public settings, or None when intake is closed."""
        return self._rpc("open_enrollment", {})

    def check_eligibility(self, birth_date):
        return self._rpc("check_enrollment_eligibility", {"p_child_birth_date": birth_date})

    def create_email_challenge(self, email, code_hash, follow_up=False):
        return self._rpc(
            "create_enrollment_email_challenge",
            {"p_email": email, "p_code_hash": code_hash, "p_follow_up": follow_up},
            str,
        )

    def verify_email_code(self, challenge_id, code_hash, follow_up=False):
        return self._rpc(
            "verify_enrollment_email_code",
            {"p_challenge_id": challenge_id, "p_code_hash": code_hash, "p_follow_up": follow_up},
            bool,
        )

    def find_follow_up(self, reference, email=None, actor_id=None, birth_date=None):
        """The application and its documents, or None for any mismatch."""
        return self._rpc("find_enrollment_follow_up", {
            "p_reference": reference, "p_email": email,
            "p_actor_id": actor_id, "p_birth_date": birth_date,
        })

    def list_follow_ups(self, email=None, actor_id=None, child_name=None, birth_date=None):
        """{"applications": [...]} that can still receive documents."""
        return self._rpc("list_enrollment_follow_ups", {
            "p_email": email, "p_actor_id": actor_id,
            "p_child_name": child_name, "p_birth_date": birth_date,
        })

    def add_document(self, application_id, code, path, mime, content, actor_id=None):
        """Stores the file, then records it. A refused record removes the file."""
        try:
            bucket = self._client.storage.from_(BUCKET_NAME)
            bucket.upload(path, content, {"content-type": mime, "upsert": "false"})
        except Exception as exc:
            raise EnrollmentUnavailable() from exc
        try:
            data = self._rpc("add_enrollment_document", {
                "p_application_id": application_id, "p_code": code, "p_object_path": path,
                "p_mime_type": mime, "p_size_bytes": len(content), "p_actor_id": actor_id,
            }, list)
        except (EnrollmentRejected, EnrollmentUnavailable):
            try:
                bucket.remove([path])
            except Exception:
                # An orphan in the private bucket is unreachable.
                pass
            raise
        return data

    def review_document(self, actor_id, application_id, code, decision, reason):
        return self._rpc("review_enrollment_document", {
            "p_actor_id": actor_id, "p_application_id": application_id,
            "p_code": code, "p_decision": decision, "p_reason": reason,
        }, list)

    def read_document(self, actor_id, document_id):
        """(record, bytes) for a document in the Admin's daycare."""
        record = self._required(
            "get_enrollment_document", {"p_actor_id": actor_id, "p_document_id": document_id}
        )
        try:
            content = self._client.storage.from_(BUCKET_NAME).download(record["object_path"])
        except Exception as exc:
            raise EnrollmentUnavailable() from exc
        return record, content

    def admin_settings(self, actor_id):
        data = self._rpc("get_enrollment_admin_settings", {"p_actor_id": actor_id})
        if data is None:
            raise EnrollmentUnavailable()
        return data

    def save_settings(self, actor_id, school_year_id, revision, settings):
        data = self._rpc("save_enrollment_settings", {
            "p_actor_id": actor_id,
            "p_school_year_id": school_year_id,
            "p_expected_revision": revision,
            "p_settings": settings,
        })
        if data is None:
            raise EnrollmentUnavailable()
        return data

    def _required(self, name, params):
        data = self._rpc(name, params)
        if data is None:
            raise EnrollmentUnavailable()
        return data

    def submit(self, email, application, assisted_by=None):
        params = {"p_email": email, "p_application": application}
        if assisted_by is not None:
            params["p_assisted_by"] = assisted_by
        return self._required("submit_enrollment_application", params)

    def list_applications(self, actor_id):
        return self._required("list_enrollment_applications", {"p_actor_id": actor_id})

    def get_application(self, actor_id, application_id):
        return self._required(
            "get_enrollment_application",
            {"p_actor_id": actor_id, "p_application_id": application_id},
        )

    def decide(self, actor_id, application_id, revision, decision, batch_id, reason):
        return self._required("decide_enrollment_application", {
            "p_actor_id": actor_id, "p_application_id": application_id,
            "p_revision": revision, "p_decision": decision,
            "p_batch_id": batch_id, "p_reason": reason,
        })
