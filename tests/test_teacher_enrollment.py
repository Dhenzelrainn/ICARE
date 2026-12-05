import unittest
from unittest.mock import patch

from shared.enrollment import places
from shared.enrollment.store import EnrollmentRejected
from tests import test_authorization as matrix
from tests import test_enrollment_portal as portal


ASSIST = "/api/teacher/enrollment/applications"
PUBLIC = "/api/public/enrollment/applications"
PAGES = ("/enroll/assisted", "/teacher/enrollment")
BODY = {
    "first_name": "Synthetic", "middle_name": "", "last_name": "Child", "suffix": "",
    "birth_date": "2023-01-15", "sex": "Female", "barangay": "Test",
    "address_line": "1 Test Street", "guardian_first_name": "Synthetic",
    "guardian_middle_name": "", "guardian_last_name": "Guardian", "guardian_suffix": "",
    "guardian_relationship": "Parent", "guardian_mobile": "09170000000",
    "emergency_name": "Synthetic Contact", "emergency_relationship": "Aunt",
    "emergency_mobile": "09170000001", "allergies": "", "medical_conditions": "",
    "preferred_session": "", "privacy_version": 1, "privacy_consent": True,
    "guardian_email": "", "guardian_attested": True,
}
RESULT = {
    "reference": "ENR-1", "status": "Pending Review", "program": "Pre-K",
    "already_received": False, "missing_documents": [], "age_months": 40,
}


class TeacherEnrollmentTests(unittest.TestCase):
    client_for = matrix.RouteMatrixTests.client_for

    def setUp(self):
        portal.EnrollmentPortalTests.setUp(self)
        self.sent = []
        self.refusal = None

        def submit(email, application, assisted_by=None):
            if self.refusal:
                raise EnrollmentRejected(self.refusal)
            self.sent.append((email, application, assisted_by))
            return RESULT

        self.store.submit = submit
        patcher = patch.object(places, "barangays", lambda: ["Test"])
        patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, role, body=BODY, path=ASSIST, token=portal.TOKEN):
        client = self.client_for(role)
        with client.session_transaction() as stored:
            stored["_csrf_token"] = portal.TOKEN
        return client.post(path, json=body, headers={"X-CSRF-Token": token})

    def test_a_teacher_sends_without_an_email_and_is_recorded_from_the_session(self):
        response = self.post("Teacher")
        self.assertEqual(response.status_code, 200)
        email, application, assisted_by = self.sent[0]
        self.assertIsNone(email)
        self.assertEqual(assisted_by, matrix.ROLE_IDENTITIES["Teacher"].id)
        self.assertNotIn("guardian_email", application)

    def test_no_one_else_can_use_assisted_mode(self):
        for role, status in ((None, 401), ("Admin", 403), ("SuperAdmin", 403), ("Student", 403)):
            self.assertEqual(self.post(role).status_code, status, role)
        for page in PAGES:
            self.assertEqual(self.client_for(None).get(page).status_code, 302, page)
            self.assertEqual(self.client_for("Admin").get(page).status_code, 403, page)
            self.assertEqual(self.client_for("Teacher").get(page).status_code, 200, page)
        # The public route still wants a verified email, whatever the body claims.
        self.assertEqual(self.post(None, path=PUBLIC).status_code, 401)
        self.assertEqual(self.sent, [])

    def test_the_client_cannot_name_the_assisting_teacher(self):
        response = self.post("Teacher", {**BODY, "assisted_by": "someone-else"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.sent, [])

    def test_attestation_email_shape_and_csrf_are_required(self):
        for body, field in (
            ({**BODY, "guardian_attested": False}, "guardian_attested"),
            ({**BODY, "guardian_email": "nope"}, "guardian_email"),
        ):
            response = self.post("Teacher", body)
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.get_json()["field_errors"])
        self.assertEqual(self.post("Teacher", token="x" * 40).status_code, 400)
        self.assertEqual(self.sent, [])

    def test_database_refusals(self):
        self.refusal = "staff_email"
        self.assertIn("guardian_email", self.post("Teacher").get_json()["field_errors"])
        self.refusal = "not_teacher"
        self.assertEqual(self.post("Teacher").status_code, 403)


if __name__ == "__main__":
    unittest.main()
