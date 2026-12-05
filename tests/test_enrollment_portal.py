import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import app, limiter
from core.maintenance_mode import MaintenanceCache, MaintenanceWindow
from core.session_policy import SecurityPolicyCache
from shared.enrollment.store import (
    EnrollmentRejected,
    EnrollmentUnavailable,
    TooManyCodes,
)
from shared.enrollment import places
from shared.mailer import Mailer, MailUnavailable
from tests import test_authorization as matrix
from tests.test_authorization import FakeAuthProvider


PAGE = "/enroll"
PORTAL = "/api/public/enrollment"
ELIGIBILITY = "/api/public/enrollment/eligibility"
TOKEN = "t" * 40
OPEN = {
    "school_year_id": "private-id",
    "school_year": "2026-2027",
    "age_cutoff_on": "2026-06-15",
    "eligibility_contact": None,
    "programs": [{"name": "Pre-Kindergarten 1", "min_age_months": 36, "max_age_months": 47}],
}
UNDERAGE = {"result": "underage", "age_months": 35, "program": None}
SEND = "/api/public/enrollment/email-code"
VERIFY = "/api/public/enrollment/email-code/verify"
CHALLENGE = "11111111-1111-4111-8111-111111111111"


class FakeMailer:
    def __init__(self):
        self.sent = []
        self.error = None

    def send(self, recipient, subject, body):
        if self.error:
            raise self.error
        self.sent.append((recipient, subject, body))


class FakeStore:
    def __init__(self):
        self.portal = OPEN
        self.assessment = UNDERAGE
        self.error = None
        self.checked = []
        self.open = True
        self.limited = False
        self.hashes = []
        self.used = False

    def open_enrollment(self):
        if self.error:
            raise self.error
        return self.portal

    def check_eligibility(self, birth_date):
        if self.error:
            raise self.error
        self.checked.append(birth_date)
        return self.assessment


def _create(self, email, code_hash):
    if self.limited:
        raise TooManyCodes()
    if not self.open:
        return None
    self.hashes.append((email, code_hash))
    self.used = False
    return CHALLENGE


def _verify(self, challenge_id, code_hash):
    if not self.open:
        return None
    if self.used or challenge_id != CHALLENGE or code_hash != self.hashes[-1][1]:
        return False
    self.used = True
    return True


FakeStore.create_email_challenge = _create
FakeStore.verify_email_code = _verify
# No documents to open unless a test says so.
FakeStore.find_follow_up = lambda self, reference, **who: None


class EnrollmentPortalTests(unittest.TestCase):
    client_for = matrix.RouteMatrixTests.client_for

    def setUp(self):
        self.store = FakeStore()
        self.mailer = FakeMailer()
        self.window = MaintenanceWindow()
        for patcher in (
            patch.object(limiter, "enabled", False),
            patch.dict(app.extensions, {
                "icare_auth_provider": FakeAuthProvider(),
                "icare_enrollment_store": self.store,
                "icare_mailer": self.mailer,
                "icare_maintenance": MaintenanceCache(lambda: self.window, ttl=0),
                "icare_security_policy": SecurityPolicyCache(None),
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def check(self, body, token=TOKEN, role=None):
        client = self.client_for(role)
        with client.session_transaction() as stored:
            stored["_csrf_token"] = TOKEN
        return client.post(ELIGIBILITY, json=body, headers={"X-CSRF-Token": token})

    def test_the_page_and_settings_need_no_account(self):
        self.assertEqual(self.client_for().get(PAGE).status_code, 200)
        response = self.client_for().get(PORTAL)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["data"]["open"])
        self.assertNotIn("school_year_id", response.json["data"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_a_closed_portal_exposes_nothing_and_refuses_checks(self):
        self.store.portal = None
        self.store.assessment = None
        self.assertEqual(self.client_for().get(PORTAL).json["data"], {"open": False})
        response = self.check({"birth_date": "2023-06-16"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json, {"error": "Enrollment is closed."})

    def test_the_server_returns_the_assessment(self):
        response = self.check({"birth_date": "2023-06-16"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["data"], UNDERAGE)
        self.assertEqual(self.store.checked, ["2023-06-16"])

    def test_invalid_requests_never_reach_the_database(self):
        for body in (
            {}, [], {"birth_date": 5}, {"birth_date": "20230616"},
            {"birth_date": "2023-02-30"}, {"birth_date": "2999-01-01"},
            {"birth_date": "2023-06-16", "age_months": 40},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.check(body).status_code, 400)
        self.assertEqual(self.check({"birth_date": "2023-06-16"}, token="x").status_code, 400)
        self.assertEqual(self.store.checked, [])

    def test_storage_failure_is_not_reported_as_closed_or_eligible(self):
        self.store.error = EnrollmentUnavailable("private detail")
        for response in (self.client_for().get(PORTAL), self.check({"birth_date": "2023-06-16"})):
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("private detail", response.get_data(as_text=True))

    def test_maintenance_closes_the_portal_for_everyone(self):
        now = datetime.now(timezone.utc)
        self.window = MaintenanceWindow(now - timedelta(hours=1), now + timedelta(hours=1))
        for role in (None, "SuperAdmin", "Teacher"):
            with self.subTest(role=role):
                self.assertEqual(self.client_for(role).get(PAGE).status_code, 503)
                self.assertEqual(self.client_for(role).get(PORTAL).status_code, 503)
                self.assertEqual(
                    self.check({"birth_date": "2023-06-16"}, role=role).status_code, 503
                )
                self.assertEqual(
                    self.post(self.browser(), SEND, {"email": "a@b.test"}).status_code, 503
                )
        self.assertEqual(self.store.checked, [])

    def browser(self):
        client = self.client_for(None)
        with client.session_transaction() as stored:
            stored["_csrf_token"] = TOKEN
        return client

    def post(self, client, path, body, token=TOKEN):
        return client.post(path, json=body, headers={"X-CSRF-Token": token})

    def mailed_code(self):
        return re.search(r"\b\d{6}\b", self.mailer.sent[-1][2]).group()

    def test_a_mailed_code_verifies_that_browser_once(self):
        client = self.browser()
        response = self.post(client, SEND, {"email": " Parent@Example.test "})
        self.assertEqual(response.json, {"data": {"sent": True}})
        self.assertEqual(self.mailer.sent[0][0], "parent@example.test")
        code = self.mailed_code()
        self.assertNotIn(code, self.store.hashes[0][1])

        # Another browser does not hold the challenge.
        self.assertEqual(self.post(self.browser(), VERIFY, {"code": code}).status_code, 400)
        wrong = f"{(int(code) + 1) % 10**6:06d}"
        self.assertEqual(self.post(client, VERIFY, {"code": wrong}).status_code, 400)
        self.assertEqual(self.post(client, VERIFY, {"code": code}).json, {"data": {"verified": True}})
        with client.session_transaction() as stored:
            self.assertEqual(stored["enrollment_verified"]["email"], "parent@example.test")
        self.assertEqual(self.post(client, VERIFY, {"code": code}).status_code, 400)

    def test_bad_input_sends_nothing(self):
        client = self.browser()
        for body in ({}, {"email": 5}, {"email": "nope"}, {"email": "a@b.test\r\nBcc: x@y.test"},
                     {"email": "a" * 250 + "@b.test"}, {"email": "a@b.test", "x": 1}):
            with self.subTest(body=body):
                self.assertEqual(self.post(client, SEND, body).status_code, 400)
        self.assertEqual(self.post(client, SEND, {"email": "a@b.test"}, token="x").status_code, 400)
        self.assertEqual(self.mailer.sent, [])

    def test_closed_limited_and_failed_sends(self):
        client = self.browser()
        self.store.open = False
        self.assertEqual(self.post(client, SEND, {"email": "a@b.test"}).status_code, 403)
        self.store.open, self.store.limited = True, True
        self.assertEqual(self.post(client, SEND, {"email": "a@b.test"}).status_code, 429)
        self.store.limited = False
        self.mailer.error = MailUnavailable("private detail")
        response = self.post(client, SEND, {"email": "a@b.test"})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private detail", response.get_data(as_text=True))
        self.assertEqual(self.mailer.sent, [])

    def test_closing_after_the_code_was_sent_blocks_verification(self):
        client = self.browser()
        self.post(client, SEND, {"email": "a@b.test"})
        self.store.open = False
        self.assertEqual(self.post(client, VERIFY, {"code": self.mailed_code()}).status_code, 403)

    def test_no_mail_settings_means_no_code(self):
        with patch.dict(app.extensions, {"icare_mailer": None}):
            self.assertEqual(self.post(self.browser(), SEND, {"email": "a@b.test"}).status_code, 503)
        self.assertEqual(self.store.hashes, [])
        full = {f"ICARE_SMTP_{name}": "587" for name in ("HOST", "PORT", "USERNAME", "PASSWORD", "SENDER")}
        self.assertIsNotNone(Mailer.from_env(full))
        self.assertIsNone(Mailer.from_env({**full, "ICARE_SMTP_PASSWORD": " "}))
        self.assertIsNone(Mailer.from_env({**full, "ICARE_SMTP_PORT": "smtp"}))


SUBMIT = "/api/public/enrollment/applications"
APPLICATION = {
    "first_name": "Synthetic", "middle_name": "", "last_name": "Child", "suffix": "",
    "birth_date": "2023-06-15", "sex": "Female", "address_line": "1 Test Street",
    "barangay": "Test", "guardian_first_name": "Synthetic", "guardian_middle_name": "",
    "guardian_last_name": "Guardian", "guardian_suffix": "",
    "guardian_relationship": "Parent", "guardian_mobile": "09170000000",
    "emergency_name": "Synthetic Contact", "emergency_relationship": "Aunt",
    "emergency_mobile": "09170000001", "allergies": "", "medical_conditions": "",
    "preferred_session": "", "privacy_version": 1, "privacy_consent": True,
}
RECEIVED = {
    "reference": "ENR-TEST", "status": "Pending Review", "program": "Pre-K1",
    "already_received": False, "missing_documents": [], "age_months": 36,
}


def _submit(self, email, application):
    if self.error:
        raise self.error
    self.submitted.append((email, application))
    return RECEIVED


FakeStore.submit = _submit


class EnrollmentSubmitTests(unittest.TestCase):
    client_for = EnrollmentPortalTests.client_for

    def setUp(self):
        EnrollmentPortalTests.setUp(self)
        self.barangay_list = patch.object(places, "barangays", return_value=["Test"])
        self.barangays = self.barangay_list.start()
        self.addCleanup(self.barangay_list.stop)

    def send(self, body=APPLICATION, verified_ago=0, token=TOKEN):
        self.store.submitted = getattr(self.store, "submitted", [])
        client = self.client_for()
        with client.session_transaction() as stored:
            stored["_csrf_token"] = TOKEN
            if verified_ago is not None:
                stored["enrollment_verified"] = {
                    "email": "guardian@example.test",
                    "at": datetime.now(timezone.utc).timestamp() - verified_ago,
                }
        return client.post(SUBMIT, json=body, headers={"X-CSRF-Token": token})

    def test_the_verified_email_is_the_applicant(self):
        response = self.send()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["data"]["reference"], "ENR-TEST")
        self.assertNotIn("age_months", response.json["data"])
        self.assertEqual(self.store.submitted[0][0], "guardian@example.test")

    def test_unverified_or_stale_email_cannot_send(self):
        self.assertEqual(self.send(verified_ago=None).status_code, 401)
        self.assertEqual(self.send(verified_ago=3700).status_code, 401)
        self.assertEqual(self.send(token="x").status_code, 400)
        self.assertEqual(self.store.submitted, [])

    def test_bad_applications_never_reach_the_database(self):
        for change in (
            {"first_name": " "}, {"allergies": "a" * 501}, {"privacy_consent": False},
            {"privacy_version": "1"}, {"birth_date": "2999-01-01"}, {"email": "x@y.test"},
        ):
            with self.subTest(change=str(change)[:40]):
                self.assertEqual(self.send({**APPLICATION, **change}).status_code, 400)
        self.assertEqual(self.store.submitted, [])

    def test_mobile_numbers_are_normalized_and_checked(self):
        for bad in ("", "0917123456", "091712345678", "08171234567",
                    "639171234567", "0917123456a", "+639171234567x"):
            for field in ("guardian_mobile", "emergency_mobile"):
                with self.subTest(field=field, bad=bad):
                    self.assertEqual(self.send({**APPLICATION, field: bad}).status_code, 400)
        self.assertEqual(self.store.submitted, [])
        self.send({**APPLICATION, "guardian_mobile": " +63 917-123-4567 "})
        self.assertEqual(self.store.submitted[0][1]["guardian_mobile"], "+639171234567")

    def refused(self, **change):
        response = self.send({**APPLICATION, **change})
        self.assertEqual(response.status_code, 400, change)
        return response.json.get("field_errors", {})

    def stored(self, **change):
        response = self.send({**APPLICATION, **change})
        self.assertEqual(response.status_code, 200, (change, response.json))
        return self.store.submitted[-1][1]

    def test_each_bad_field_is_named_and_never_stored(self):
        for field, value in (
            ("first_name", "   "), ("last_name", "Cruz2"), ("first_name", "a" * 101),
            ("guardian_first_name", "a" * 61), ("guardian_last_name", "..."),
            ("emergency_name", "Juan 2 Cruz"), ("middle_name", "Bautista"),
            ("guardian_middle_name", "\u00df"), ("suffix", "22"), ("guardian_suffix", ".."),
            ("sex", "female"), ("preferred_session", "Noon"), ("barangay", "Elsewhere"),
            ("address_line", "Purok 2\nPila"), ("address_line", "a" * 201),
            ("guardian_relationship", " "), ("emergency_relationship", "a" * 51),
            ("allergies", "a" * 501), ("medical_conditions", "bad\u0000text"),
            ("guardian_mobile", "091712345678"), ("emergency_mobile", "++639171234567"),
            ("birth_date", "2023-02-29"), ("birth_date", "2999-01-01"),
            ("privacy_consent", False),
        ):
            with self.subTest(field=field, value=value[:20] if isinstance(value, str) else value):
                self.assertEqual(list(self.refused(**{field: value})), [field])
        self.assertEqual(self.store.submitted, [])

    def test_valid_values_are_normalized(self):
        stored = self.stored(
            first_name=" Mu\u00f1oz ", last_name="Dela Cruz", middle_name="n\u0303",
            guardian_middle_name="b.", emergency_name="Juan Cruz, 2nd",
            guardian_mobile="+63 (917) 123-4567", allergies="   ", birth_date="2020-02-29",
        )
        self.assertEqual(
            [stored[key] for key in ("first_name", "middle_name", "guardian_middle_name",
                                     "guardian_mobile", "allergies")],
            ["Mu\u00f1oz", "\u00d1.", "B.", "+639171234567", ""],
        )
        self.stored(first_name="a" * 100, allergies="a" * 500, address_line="Block 4 Lot 7")

    def test_malformed_shapes_get_a_form_error(self):
        for body in ([], {**APPLICATION, "extra": 1}, {**APPLICATION, "first_name": 5},
                     {**APPLICATION, "privacy_version": True},
                     {**APPLICATION, "privacy_consent": "yes"}):
            response = self.send(body)
            self.assertEqual(response.status_code, 400)
            self.assertNotIn("field_errors", response.json)
        self.assertEqual(self.store.submitted, [])

    def test_an_unavailable_barangay_list_is_retryable(self):
        self.barangays.side_effect = places.PlacesUnavailable("private detail")
        response = self.send()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private detail", response.get_data(as_text=True))
        self.assertNotIn("field_errors", response.json)
        self.assertEqual(self.refused(sex="x"), {"sex": "Choose one of the listed options."})
        self.assertEqual(self.store.submitted, [])
        self.barangays.side_effect = None
        self.assertEqual(self.send().status_code, 200)

    def test_database_age_and_notice_refusals_name_the_field(self):
        for code, field in (("age_ineligible", "birth_date"),
                            ("privacy_consent_required", "privacy_consent")):
            self.store.error = EnrollmentRejected(code)
            self.assertEqual(list(self.refused()), [field])

    def test_database_refusals_are_explained(self):
        for code, status in (
            ("enrollment_closed", 403), ("age_ineligible", 400),
            ("privacy_consent_required", 400), ("not_found", 503),
        ):
            with self.subTest(code=code):
                self.store.error = EnrollmentRejected(code)
                self.assertEqual(self.send().status_code, status)


if __name__ == "__main__":
    unittest.main()
