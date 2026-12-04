import copy
import unittest
from types import SimpleNamespace

from app import app as flask_app
from tests.test_superadmin_admin_accounts import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    SUPERADMIN_ID,
    FakeAuthProvider,
)


TOTALS = {
    "metrics": {"admins": 1, "teachers": 1, "students": 0, "activities": 0},
    "enrollmentHistory": [
        {"month": f"{month} 2026", "count": 0}
        for month in ("Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    ],
    "attendance": {"present": 0, "absent": 0},
    "classCounts": [{"class": "Section / Batch", "count": 0}],
    "helpReports": {"new": 0, "inReview": 0},
    "activeUsers": 1,
    "schoolYear": None,
    "recentActivity": [
        {"kind": "teacher", "occurred_at": "2026-12-04T10:00:00.5+00:00"},
    ],
}


class FakeTotalsClient:
    def __init__(self, data=None, error=False):
        self.data = data
        self.error = error
        self.calls = []

    def rpc(self, name, parameters):
        self.calls.append((name, parameters))

        def execute():
            if self.error:
                raise RuntimeError("database detail that must not leak")
            return SimpleNamespace(data=self.data)

        return SimpleNamespace(execute=execute)


class SuperAdminDashboardApiTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED")
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        self.client = flask_app.test_client()
        self.use(FakeTotalsClient(copy.deepcopy(TOTALS)))

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider

    def use(self, totals_client, role="SuperAdmin"):
        self.provider = FakeAuthProvider(role=role)
        self.provider.client = totals_client
        flask_app.extensions["icare_auth_provider"] = self.provider

    def sign_in(self):
        with self.client.session_transaction() as state:
            state["_user_id"] = SUPERADMIN_ID
            state["_fresh"] = True
            state["access_token"] = ACCESS_TOKEN
            state["refresh_token"] = REFRESH_TOKEN

    def test_returns_totals_with_the_users_token_and_no_store(self):
        self.sign_in()
        response = self.client.get("/api/superadmin/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"data": TOTALS})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.provider.scoped_client_tokens, [ACCESS_TOKEN])
        self.assertEqual(
            self.provider.client.calls,
            [("superadmin_dashboard_totals", {})],
        )

    def test_refuses_anonymous_and_other_roles_without_querying(self):
        anonymous = self.client.get("/api/superadmin/dashboard")
        self.assertNotEqual(anonymous.status_code, 200)

        for role in ("Admin", "Teacher", "Student"):
            self.use(FakeTotalsClient(copy.deepcopy(TOTALS)), role=role)
            self.sign_in()
            response = self.client.get("/api/superadmin/dashboard")
            self.assertEqual(response.status_code, 403, role)
            self.assertEqual(self.provider.client.calls, [])

    def test_unusable_totals_are_unavailable_not_zero(self):
        def changed(mutate):
            data = copy.deepcopy(TOTALS)
            mutate(data)
            return FakeTotalsClient(data)

        cases = {
            "rpc error": FakeTotalsClient(error=True),
            "null": FakeTotalsClient(None),
            "extra key": changed(lambda d: d.update(students=[])),
            "negative": changed(lambda d: d["metrics"].update(admins=-1)),
            "boolean": changed(lambda d: d["attendance"].update(present=True)),
            "bad school year": changed(lambda d: d.update(schoolYear={"name": 1})),
            "unknown event": changed(
                lambda d: d["recentActivity"][0].update(kind="login")
            ),
            "named event": changed(
                lambda d: d["recentActivity"][0].update(name="Ava")
            ),
            "short history": changed(lambda d: d["enrollmentHistory"].pop()),
            "extra row field": changed(
                lambda d: d["classCounts"][0].update(first_name="Ava")
            ),
        }
        self.sign_in()
        for name, totals_client in cases.items():
            with self.subTest(name):
                self.use(totals_client)
                response = self.client.get("/api/superadmin/dashboard")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(
                    response.get_json(),
                    {"error": "Dashboard totals are unavailable."},
                )


if __name__ == "__main__":
    unittest.main()
