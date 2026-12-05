import unittest
from unittest.mock import patch

from app import app
from shared.enrollment.store import EnrollmentUnavailable, EnrollmentRejected
from tests import test_authorization as matrix
from tests.test_authorization import FakeAuthProvider


API = "/api/admin/enrollment/settings"
TOKEN = "t" * 40
YEAR = "11111111-1111-4111-8111-111111111111"


def payload(**changes):
    return {
        "school_year_id": None,
        "revision": 0,
        "settings": {
            "name": "2026-2027",
            "starts_on": "2026-06-15",
            "ends_on": "2027-03-19",
            "age_cutoff_on": "2026-06-15",
            "opens_at": "2026-05-01T08:00",
            "closes_at": "2026-06-30T17:00",
            "eligibility_contact": "",
            "enabled": False,
            "confirmed": False,
            "programs": [{"name": "Pre-K1", "min_age_months": 36, "max_age_months": 47}],
            "requirements": ["birth_certificate"],
            "batches": [],
            **changes,
        },
    }


class FakeStore:
    def __init__(self):
        self.error = None
        self.saved = []
        self.decided = []

    def decide(self, *args):
        if self.error:
            raise self.error
        self.decided.append(args)
        return {"status": "Approved", "revision": 2}

    def admin_settings(self, actor_id):
        if self.error:
            raise self.error
        return {"timezone": "Asia/Manila", "years": []}

    def save_settings(self, actor_id, school_year_id, revision, settings):
        if self.error:
            raise self.error
        self.saved.append((actor_id, school_year_id, revision, settings))
        return {"school_year_id": YEAR, "revision": revision + 1}


class AdminEnrollmentSettingsTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeAuthProvider()
        self.store = FakeStore()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.provider,
            "icare_enrollment_store": self.store,
        })
        extensions.start()
        self.addCleanup(extensions.stop)
        self.client = app.test_client()

    def sign_in(self, role="Admin"):
        identity = matrix.ROLE_IDENTITIES[role]
        self.provider.current = identity
        with self.client.session_transaction() as sess:
            sess["_user_id"] = identity.id
            sess["_fresh"] = True
            sess["access_token"] = "access"
            sess["refresh_token"] = "refresh"
            sess["role"] = identity.role
            sess["_csrf_token"] = TOKEN

    def save(self, body, token=TOKEN):
        return self.client.post(API, json=body, headers={"X-CSRF-Token": token})

    def test_only_admin_reads_or_saves(self):
        self.assertEqual(self.client.get(API).status_code, 401)
        for role in ("Teacher", "Student", "SuperAdmin"):
            with self.subTest(role=role):
                self.sign_in(role)
                self.assertEqual(self.client.get(API).status_code, 403)
                self.assertEqual(self.save(payload()).status_code, 403)
        self.assertEqual(self.store.saved, [])

    def test_read_includes_the_requirement_options(self):
        self.sign_in()
        data = self.client.get(API).get_json()["data"]
        self.assertEqual(data["years"], [])
        self.assertIn("birth_certificate", [o["code"] for o in data["requirement_options"]])

    def test_save_needs_the_csrf_token(self):
        self.sign_in()
        self.assertEqual(self.save(payload(), token="wrong").status_code, 400)
        self.assertEqual(self.store.saved, [])

    def test_save_uses_the_signed_in_admin_and_labels_every_requirement(self):
        self.sign_in()
        response = self.save(payload())
        self.assertEqual(response.status_code, 200)
        actor_id, year, revision, settings = self.store.saved[0]
        self.assertEqual((actor_id, year, revision), (matrix.ROLE_IDENTITIES["Admin"].id, None, 0))
        required = [r["code"] for r in settings["requirements"] if r["is_required"]]
        self.assertEqual(required, ["birth_certificate"])
        self.assertEqual(len(settings["requirements"]), 6)

    def test_malformed_bodies_are_not_saved(self):
        self.sign_in()
        extra = payload()
        extra["settings"]["daycare_id"] = YEAR
        for body in (
            [],
            {**payload(), "school_year_id": "nope"},
            {**payload(), "revision": True},
            extra,
            payload(requirements=["anything"]),
            payload(enabled="true"),
            payload(batches=[{}] * 21),
        ):
            with self.subTest(body=str(body)[:60]):
                self.assertEqual(self.save(body).status_code, 400)
        self.assertEqual(self.store.saved, [])

    def test_rejections_and_outages_are_explained(self):
        self.sign_in()
        self.store.error = EnrollmentRejected("stale_settings")
        response = self.save(payload())
        self.assertEqual(response.status_code, 409)
        self.assertIn("changed", response.get_json()["error"])
        self.store.error = EnrollmentUnavailable()
        self.assertEqual(self.save(payload()).status_code, 503)
        self.assertEqual(self.client.get(API).status_code, 503)


class AdminEnrollmentQueueTests(unittest.TestCase):
    setUp = AdminEnrollmentSettingsTests.setUp
    sign_in = AdminEnrollmentSettingsTests.sign_in

    def test_only_admin_reads_the_queue_and_details(self):
        self.store.list_applications = lambda actor_id: {"applications": []}
        self.store.get_application = lambda actor_id, application_id: {"id": application_id}
        paths = ("/api/admin/enrollment/applications", f"/api/admin/enrollment/applications/{YEAR}")
        for role in ("Teacher", "SuperAdmin"):
            self.sign_in(role)
            for path in paths:
                self.assertEqual(self.client.get(path).status_code, 403)
        self.sign_in()
        self.assertEqual(self.client.get(paths[0]).get_json()["data"], {"applications": []})
        self.assertEqual(self.client.get(paths[1]).get_json()["data"], {"id": YEAR})


class AdminEnrollmentDecisionTests(unittest.TestCase):
    URL = f"/api/admin/enrollment/applications/{YEAR}/decision"
    BODY = {"revision": 1, "decision": "approve", "batch_id": YEAR, "reason": ""}

    setUp = AdminEnrollmentSettingsTests.setUp
    sign_in = AdminEnrollmentSettingsTests.sign_in

    def decide(self, body, token=TOKEN):
        return self.client.post(self.URL, json=body, headers={"X-CSRF-Token": token})

    def test_only_an_admin_with_the_csrf_token_decides(self):
        self.assertEqual(self.decide(self.BODY).status_code, 401)
        for role in ("Teacher", "Student", "SuperAdmin"):
            with self.subTest(role=role):
                self.sign_in(role)
                self.assertEqual(self.decide(self.BODY).status_code, 403)
        self.sign_in()
        self.assertEqual(self.decide(self.BODY, token="wrong").status_code, 400)
        self.assertEqual(self.store.decided, [])

    def test_approval_and_rejection_use_the_signed_in_admin(self):
        self.sign_in()
        admin = matrix.ROLE_IDENTITIES["Admin"].id
        self.assertEqual(self.decide(self.BODY).status_code, 200)
        rejection = {"revision": 1, "decision": "reject", "batch_id": None, "reason": " Late "}
        self.assertEqual(self.decide(rejection).status_code, 200)
        self.assertEqual(self.store.decided, [
            (admin, YEAR, 1, "approve", YEAR, ""),
            (admin, YEAR, 1, "reject", None, "Late"),
        ])

    def test_malformed_decisions_are_refused(self):
        self.sign_in()
        reject = {**self.BODY, "decision": "reject", "batch_id": None}
        for body in (
            [],
            {**self.BODY, "actor_id": YEAR},
            {**self.BODY, "revision": True},
            {**self.BODY, "decision": "delete"},
            {**self.BODY, "batch_id": None},
            {**self.BODY, "batch_id": "nope"},
            {**reject, "reason": "  "},
            {**reject, "reason": "x" * 501},
            {**reject, "reason": "Late", "batch_id": YEAR},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.decide(body).status_code, 400)
        self.assertEqual(self.store.decided, [])

    def test_a_full_batch_is_a_conflict(self):
        self.sign_in()
        self.store.error = EnrollmentRejected("no_slots")
        response = self.decide(self.BODY)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["error"], "That batch is full. Choose another.")


if __name__ == "__main__":
    unittest.main()
