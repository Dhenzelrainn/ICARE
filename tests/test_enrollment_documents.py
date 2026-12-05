import io
import time
import unittest

from shared.enrollment import documents
from shared.enrollment.store import EnrollmentRejected
from tests import test_authorization as matrix
from tests import test_enrollment_portal as portal


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
PUBLIC = "/api/public/enrollment/documents"
TEACHER = "/api/teacher/enrollment/documents"
STATES = [{
    "code": "birth_certificate", "label": "Birth Certificate", "state": "uploaded",
    "reason": None, "files": [{"id": "secret-id", "mime_type": "image/png"}],
}]
FOUND = {
    "application_id": "private-application", "reference": "ENR-1",
    "child_name": "Synthetic Child", "documents": STATES,
}


class EnrollmentDocumentTests(unittest.TestCase):
    client_for = matrix.RouteMatrixTests.client_for

    def setUp(self):
        portal.EnrollmentPortalTests.setUp(self)
        self.added, self.searched, self.refusal = [], [], None
        self.found = FOUND

        def find(reference, **who):
            self.searched.append((reference, who))
            return self.found

        def add(application_id, code, path, mime, content, actor_id=None):
            if self.refusal:
                raise EnrollmentRejected(self.refusal)
            self.added.append((application_id, code, mime, actor_id))
            return STATES

        self.store.find_follow_up = find
        self.store.add_document = add
        self.store.read_document = lambda actor, doc: (
            {"code": "birth_certificate", "mime_type": "image/png"}, PNG)

    def client(self, role=None, verified=None, grant=None):
        client = self.client_for(role)
        with client.session_transaction() as stored:
            stored["_csrf_token"] = portal.TOKEN
            if verified:
                stored["enrollment_verified"] = {"email": verified, "at": time.time()}
            if grant is not None:
                stored[documents.GRANT_KEY] = {
                    "application": "private-application", "reference": "ENR-1",
                    "child_name": "Synthetic Child", "at": time.time(), **grant,
                }
        return client

    def upload(self, client, path=PUBLIC, content=PNG, name="a.png"):
        return client.post(
            path, headers={"X-CSRF-Token": portal.TOKEN},
            data={"code": "birth_certificate", "file": (io.BytesIO(content), name)},
        )

    def test_the_content_decides_the_type_and_size(self):
        self.assertEqual(documents.file_type(PNG), "image/png")
        self.assertEqual(documents.file_type(b"%PDF-1.7"), "application/pdf")
        self.assertIsNone(documents.file_type(b"<svg></svg>"))
        self.assertIsNone(documents.file_type(b""))
        self.assertIsNone(documents.file_type(PNG + b"0" * documents.MAX_FILE_BYTES))

    def test_a_reference_alone_opens_nothing(self):
        self.assertEqual(self.upload(self.client()).status_code, 401)
        response = self.client().post(
            "/api/public/enrollment/follow-up", json={"reference": "ENR-1"},
            headers={"X-CSRF-Token": portal.TOKEN})
        self.assertEqual(response.status_code, 401)
        self.assertEqual((self.added, self.searched), ([], []))

    def fake_list(self):
        listed = []

        def list_follow_ups(**who):
            listed.append(who)
            return {"applications": [{
                "reference": "ENR-1", "child_name": "Synthetic Child",
                "birth_date": "2023-01-15", "guardian_name": "Synthetic Guardian",
                "missing_documents": 1, "id": "private-application",
            }]}

        self.store.list_follow_ups = list_follow_ups
        return listed

    def post_list(self, client, role="public", body=None, token=portal.TOKEN):
        return client.post(
            f"/api/{role}/enrollment/follow-up/list", json=body or {},
            headers={"X-CSRF-Token": token} if token else {})

    def test_listing_needs_a_verified_email(self):
        listed = self.fake_list()
        self.assertEqual(self.post_list(self.client()).status_code, 401)
        self.assertEqual(listed, [])

    def test_the_list_uses_only_the_session_email(self):
        listed = self.fake_list()
        response = self.post_list(
            self.client(verified="guardian@example.test"), body={"email": "other@example.test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(listed, [{"email": "guardian@example.test"}])
        self.assertNotIn(b"Synthetic Guardian", response.data)
        self.assertNotIn(b"private-application", response.data)

    def test_a_teacher_lists_by_name_and_birth_date(self):
        listed = self.fake_list()
        body = {"child_name": " Synthetic Child ", "birth_date": "2023-01-15"}
        response = self.post_list(self.client("Teacher"), "teacher", body)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Synthetic Guardian", response.data)
        self.assertNotIn(b"private-application", response.data)
        self.assertEqual(listed, [{
            "actor_id": matrix.ROLE_IDENTITIES["Teacher"].id,
            "child_name": "Synthetic Child", "birth_date": "2023-01-15",
        }])
        self.assertEqual(self.post_list(self.client(), "teacher", body).status_code, 401)
        self.assertEqual(self.post_list(self.client("Admin"), "teacher", body).status_code, 403)

    def test_a_short_name_or_bad_date_searches_nothing(self):
        listed = self.fake_list()
        client = self.client("Teacher")
        for name, birth_date in (
            (" a ", "2023-01-15"), ("a e", "2023-01-15"), ("a" * 101, "2023-01-15"),
            ("Child", "15/01/2023"), (7, "2023-01-15"),
        ):
            body = {"child_name": name, "birth_date": birth_date}
            self.assertEqual(self.post_list(client, "teacher", body).status_code, 400, name)
        self.assertEqual(listed, [])

    def test_listing_needs_the_csrf_token(self):
        listed = self.fake_list()
        guardian = self.client(verified="guardian@example.test")
        self.assertEqual(self.post_list(guardian, token=None).status_code, 400)
        self.assertEqual(self.post_list(self.client("Teacher"), "teacher", token=None).status_code, 400)
        self.assertEqual(listed, [])

    def test_a_verified_guardian_finds_and_uploads_without_seeing_ids(self):
        client = self.client(verified="guardian@example.test")
        headers = {"X-CSRF-Token": portal.TOKEN}
        found = client.post(
            "/api/public/enrollment/follow-up", json={"reference": "ENR-1"}, headers=headers)
        self.assertEqual(found.get_json()["data"]["documents"][0]["files"], 1)
        self.assertNotIn(b"private-application", found.data)
        self.assertNotIn(b"secret-id", found.data)
        self.assertEqual(self.searched[0][1], {"email": "guardian@example.test"})
        self.assertEqual(self.upload(client).status_code, 200)
        self.assertEqual(self.added[0][2:], ("image/png", None))

    def test_a_teacher_grant_belongs_to_that_teacher(self):
        teacher = matrix.ROLE_IDENTITIES["Teacher"].id
        mine = self.client("Teacher", grant={"actor": teacher})
        self.assertEqual(self.upload(mine, TEACHER).status_code, 200)
        self.assertEqual(self.added[0][3], teacher)
        self.assertEqual(self.upload(self.client("Teacher", grant={"actor": "x"}), TEACHER).status_code, 401)
        self.assertEqual(self.upload(self.client(grant={"actor": teacher})).status_code, 401)
        self.assertEqual(self.upload(self.client("Admin", grant={"actor": None}), TEACHER).status_code, 403)

    def test_bad_files_and_refusals(self):
        client = self.client(grant={"actor": None})
        self.assertEqual(self.upload(client, content=b"MZ...", name="a.png").status_code, 400)
        self.assertEqual(
            self.upload(client, content=PNG + b"0" * (documents.MAX_FILE_BYTES + 70000)).status_code, 413)
        self.refusal = "too_many_files"
        self.assertEqual(self.upload(client).status_code, 409)
        self.assertEqual(self.added, [])

    def test_only_the_admin_reads_a_file(self):
        path = "/api/admin/enrollment/documents/11111111-1111-4111-8111-111111111111"
        for role, status in ((None, 401), ("Teacher", 403), ("SuperAdmin", 403), ("Admin", 200)):
            self.assertEqual(self.client_for(role).get(path).status_code, status, role)
        response = self.client_for("Admin").get(path)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertTrue(response.headers["Content-Disposition"].startswith("inline"))


if __name__ == "__main__":
    unittest.main()
