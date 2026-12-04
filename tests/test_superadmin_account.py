import io
import unittest
from types import SimpleNamespace

from PIL import Image

from app import app as flask_app
from core.auth import (
    AuthenticatedUser,
    AuthenticationRejected,
    AuthenticationResult,
    SessionTokens,
)
from core.login_attempts import LoginAttempts
from core.session_policy import SecurityPolicyCache
from roles.superadmin.account import PHOTO_BUCKET, SuperAdminAccountStore
from tests.test_superadmin_admin_accounts import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    SUPERADMIN_ID,
    FakeAuthProvider,
)


PATH = "/api/superadmin/account"
PHOTO_PATH = f"{PATH}/photo"
COVER_PATH = f"{PATH}/cover"
PASSWORD_PATH = f"{PATH}/password"
DEACTIVATE_PATH = f"{PATH}/deactivate"
PASSWORD = "current-password"
CSRF = "account-test-csrf-token-0123456789abcdef"


class DatabaseError(Exception):
    def __init__(self, code):
        super().__init__("database detail that must not leak")
        self.code = code


class AccountAuthProvider(FakeAuthProvider):
    def __init__(self, role="SuperAdmin"):
        super().__init__(role=role)
        self.password = PASSWORD
        self.signed_out = []

    def authenticate_credentials(self, username, password):
        if password != self.password:
            raise AuthenticationRejected()
        return AuthenticationResult(
            user=AuthenticatedUser(SUPERADMIN_ID, username, "SuperAdmin", None),
            tokens=SessionTokens("reauth-access", "reauth-refresh", None),
        )

    def sign_out_local(self, access_token, refresh_token):
        return None

    def sign_out(self, access_token, refresh_token):
        self.signed_out.append(access_token)

    def set_password(self, user_id, password):
        if password == "rejected-by-auth":
            raise AuthenticationRejected()
        self.password_owner, self.password = user_id, password


class FakeSupabase:
    """The account RPCs and photo bucket, in memory."""

    def __init__(self):
        self.last_super_admin = False
        self.deactivated = []
        self.row = {
            "first_name": "",
            "middle_name": "",
            "last_name": "",
            "contact_number": "",
            "contact_email": "",
            "photo_path": None,
            "cover_path": None,
            "version": 0,
        }
        self.objects = {}
        self.cleanup = []
        self.actors = []
        self.failing = set()
        self.storage = SimpleNamespace(from_=self._bucket)

    def _bucket(self, name):
        if name != PHOTO_BUCKET:
            raise AssertionError(name)
        return self

    def _fail(self, operation):
        if operation in self.failing:
            raise RuntimeError("storage detail that must not leak")

    def upload(self, path, content, options):
        self._fail("upload")
        self.objects[path] = (content, options["content-type"])

    def download(self, path):
        self._fail("download")
        return self.objects[path][0]

    def remove(self, paths):
        self._fail("remove")
        for path in paths:
            self.objects.pop(path, None)

    def rpc(self, name, arguments):
        return SimpleNamespace(
            execute=lambda: SimpleNamespace(data=self._call(name, arguments))
        )

    def _call(self, name, arguments):
        self.actors.append(arguments["p_actor_id"])
        self._fail(name)
        if name == "get_superadmin_account":
            return dict(self.row)
        if name == "stage_superadmin_photo":
            return None
        if name == "list_superadmin_photo_cleanup":
            return list(self.cleanup)
        if name == "finish_superadmin_photo_cleanup":
            self.cleanup = [
                path for path in self.cleanup
                if path not in arguments["p_object_paths"]
            ]
            return len(arguments["p_object_paths"])
        if name == "deactivate_superadmin_account":
            if self.last_super_admin:
                raise DatabaseError("P0002")
            self.deactivated.append(arguments["p_actor_id"])
            return None
        if name != "save_superadmin_account":
            raise AssertionError(name)
        if arguments["p_expected_version"] != self.row["version"]:
            raise DatabaseError("P0001")
        for kind in ("photo", "cover"):
            if arguments[f"p_{kind}_action"] != "keep":
                if self.row[f"{kind}_path"]:
                    self.cleanup.append(self.row[f"{kind}_path"])
                self.row[f"{kind}_path"] = arguments[f"p_{kind}_path"]
        for field in (
            "first_name", "middle_name", "last_name",
            "contact_number", "contact_email",
        ):
            self.row[field] = arguments[f"p_{field}"]
        self.row["version"] += 1
        return dict(self.row)


def image_bytes(image_format="PNG", size=(200, 120), **options):
    buffer = io.BytesIO()
    Image.new("RGB", size, "#004085").save(buffer, image_format, **options)
    return buffer.getvalue()


class SuperAdminAccountTests(unittest.TestCase):
    def setUp(self):
        extensions = flask_app.extensions
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED")
        self.original_extensions = {
            key: extensions.get(key)
            for key in (
                "icare_auth_provider",
                "icare_superadmin_account_store",
                "icare_activity_store",
                "icare_login_attempts",
                "icare_security_policy",
            )
        }
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        extensions.pop("icare_activity_store", None)
        extensions["icare_login_attempts"] = LoginAttempts()
        extensions["icare_security_policy"] = SecurityPolicyCache(None)
        self.database = FakeSupabase()
        extensions["icare_superadmin_account_store"] = SuperAdminAccountStore(
            None, client_factory=lambda _: self.database
        )
        self.client = self.signed_in("SuperAdmin")

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        for key, value in self.original_extensions.items():
            if value is None:
                flask_app.extensions.pop(key, None)
            else:
                flask_app.extensions[key] = value

    def signed_in(self, role):
        self.provider = AccountAuthProvider(role=role)
        flask_app.extensions["icare_auth_provider"] = self.provider
        client = flask_app.test_client()
        with client.session_transaction() as state:
            state["_user_id"] = SUPERADMIN_ID
            state["_fresh"] = True
            state["access_token"] = ACCESS_TOKEN
            state["refresh_token"] = REFRESH_TOKEN
            state["_csrf_token"] = CSRF
        return client

    def save(self, photo=None, cover=None, client=None, **overrides):
        form = {
            "csrf_token": CSRF,
            "version": str(self.database.row["version"]),
            "first_name": "Ana",
            "middle_name": "",
            "last_name": "Reyes",
            "contact_number": "+63 917 000 0000",
            "contact_email": "ana@example.test",
            "photo_action": "replace" if photo is not None else "keep",
            "cover_action": "replace" if cover is not None else "keep",
        }
        form.update(overrides)
        form = {key: value for key, value in form.items() if value is not None}
        if photo is not None:
            form["photo"] = (io.BytesIO(photo), "me.png")
        if cover is not None:
            form["cover"] = (io.BytesIO(cover), "cover.png")
        return (client or self.client).put(
            PATH, data=form, content_type="multipart/form-data"
        )

    def test_page_is_served_to_a_super_admin(self):
        response = self.client.get("/super_admin/account")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Account | Super Admin | iCare", response.data)

    def test_reads_an_empty_account_with_read_only_identity(self):
        response = self.client.get(PATH)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        data = response.get_json()["data"]
        self.assertEqual(data.pop("username"), "root.owner")
        self.assertEqual(
            data,
            {
                "role": "SuperAdmin",
                "first_name": "",
                "middle_name": "",
                "last_name": "",
                "contact_number": "",
                "contact_email": "",
                "has_photo": False,
                "has_cover": False,
                "version": 0,
            },
        )

    def test_saved_details_are_trimmed_and_persist_for_a_new_session(self):
        response = self.save(first_name="  Ana  ", contact_number="0917 000 0000")
        self.assertEqual(response.status_code, 200)

        data = self.signed_in("SuperAdmin").get(PATH).get_json()["data"]
        self.assertEqual(data["first_name"], "Ana")
        self.assertEqual(data["contact_number"], "0917 000 0000")
        self.assertEqual(data["username"], "root.owner")
        self.assertEqual(data["version"], 1)
        self.assertEqual(set(self.database.actors), {SUPERADMIN_ID})

    def test_optional_values_can_be_cleared(self):
        self.save()
        response = self.save(first_name="", last_name="", contact_number="", contact_email="")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.database.row["first_name"], "")
        self.assertEqual(self.database.row["contact_email"], "")

    def test_invalid_values_are_rejected_without_saving(self):
        cases = {
            "first_name": ["a" * 61, "Ana\nReyes", "Ana\x00"],
            "middle_name": ["a" * 61],
            "last_name": ["a" * 61],
            "contact_number": ["abc", "123", "+" + "1" * 16, "1" * 33],
            "contact_email": ["ana", "ana@example", "a b@example.test", "a" * 250 + "@x.test"],
            "version": ["", "-1", "one", "9" * 20],
            "photo_action": ["delete"],
            "cover_action": ["delete", "replace"],
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    response = self.save(**{field: value})
                    self.assertEqual(response.status_code, 400)
                    self.assertTrue(response.get_json()["error"])
        self.assertEqual(self.database.row["version"], 0)

    def test_identity_fields_and_missing_fields_are_rejected(self):
        for field in ("id", "profile_id", "username", "role", "status", "email"):
            with self.subTest(field=field):
                self.assertEqual(self.save(**{field: "x"}).status_code, 400)
        self.assertEqual(self.save(first_name=None).status_code, 400)
        self.assertEqual(self.database.actors, [])

    def test_missing_or_wrong_csrf_fails(self):
        for token in (None, "wrong"):
            with self.subTest(token=token):
                self.assertEqual(self.save(csrf_token=token).status_code, 400)
        self.assertEqual(self.database.actors, [])

    def test_anonymous_and_other_roles_cannot_read_or_write(self):
        anonymous = flask_app.test_client()
        for response in (
            anonymous.get(PATH),
            anonymous.get(PHOTO_PATH),
            self.save(client=anonymous),
        ):
            self.assertEqual(response.status_code, 401)
        for role in ("Admin", "Teacher", "Student"):
            client = self.signed_in(role)
            for response in (
                client.get(PATH),
                client.get(PHOTO_PATH),
                self.save(client=client),
            ):
                self.assertEqual(response.status_code, 403, role)
        self.assertEqual(self.database.actors, [])

    def test_a_stale_save_is_a_conflict(self):
        self.save()
        response = self.save(version="0", first_name="Old Tab")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.database.row["first_name"], "Ana")

    def test_database_failure_is_unavailable_without_detail(self):
        self.database.failing.add("get_superadmin_account")
        response = self.client.get(PATH)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"must not leak", response.data)

    def test_uploads_serves_replaces_and_removes_the_photo(self):
        response = self.save(photo=image_bytes("PNG"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["data"]["has_photo"])
        self.assertNotIn("photo_path", response.get_json()["data"])
        first = self.database.row["photo_path"]
        self.assertTrue(first.startswith(f"{SUPERADMIN_ID}/"))
        self.assertTrue(first.endswith(".png"))

        photo = self.client.get(PHOTO_PATH)
        self.assertEqual(photo.status_code, 200)
        self.assertEqual(photo.mimetype, "image/png")
        self.assertEqual(photo.headers["Cache-Control"], "no-store")
        self.assertEqual(photo.data, self.database.objects[first][0])

        self.assertEqual(self.save(photo=image_bytes("WEBP")).status_code, 200)
        second = self.database.row["photo_path"]
        self.assertNotEqual(second, first)
        self.assertEqual(list(self.database.objects), [second])

        removed = self.save(photo_action="remove")
        self.assertFalse(removed.get_json()["data"]["has_photo"])
        self.assertEqual(self.database.objects, {})
        self.assertEqual(self.client.get(PHOTO_PATH).status_code, 404)

    def test_stored_photo_drops_metadata_and_is_downsized(self):
        exif = Image.Exif()
        exif[0x010F] = "Secret Camera"
        self.save(photo=image_bytes("JPEG", (3000, 1500), exif=exif.tobytes()))

        content, content_type = self.database.objects[self.database.row["photo_path"]]
        self.assertEqual(content_type, "image/jpeg")
        stored = Image.open(io.BytesIO(content))
        self.assertEqual(stored.size, (1024, 512))
        self.assertEqual(dict(stored.getexif()), {})

    def test_bad_photos_are_rejected_and_the_saved_photo_stays(self):
        self.save(photo=image_bytes())
        saved = self.database.row["photo_path"]
        cases = {
            "unsupported": (image_bytes("GIF"), 400),
            "not an image": (b"\x89PNG\r\n\x1a\nnope", 400),
            "truncated": (image_bytes("PNG", (400, 400))[:60], 400),
            "empty": (b"", 400),
            "too small": (image_bytes("PNG", (16, 16)), 400),
            "too wide": (image_bytes("PNG", (8200, 40)), 400),
            "over 5 MB": (b"x" * (5 * 1024 * 1024 + 1), 413),
            "over the request limit": (b"x" * (6 * 1024 * 1024), 413),
        }
        for name, (content, status) in cases.items():
            with self.subTest(name):
                response = self.save(photo=content)
                self.assertEqual(response.status_code, status)
                self.assertTrue(response.get_json()["error"])
        self.assertEqual(self.database.row["photo_path"], saved)
        self.assertEqual(list(self.database.objects), [saved])

    def test_photo_file_and_action_must_agree(self):
        self.assertEqual(self.save(photo_action="replace").status_code, 400)
        self.assertEqual(
            self.save(photo=image_bytes(), photo_action="keep").status_code, 400
        )
        self.assertEqual(self.database.objects, {})

    def test_failed_upload_or_save_keeps_the_previous_photo(self):
        self.save(photo=image_bytes())
        saved = self.database.row["photo_path"]
        for operation in ("stage_superadmin_photo", "upload", "save_superadmin_account"):
            with self.subTest(operation):
                self.database.failing = {operation}
                response = self.save(photo=image_bytes("WEBP"))
                self.assertEqual(response.status_code, 503)
                self.assertNotIn(b"must not leak", response.data)
                self.assertEqual(self.database.row["photo_path"], saved)
                self.assertIn(saved, self.database.objects)

    def test_a_stale_upload_does_not_replace_the_photo(self):
        self.save(photo=image_bytes())
        saved = self.database.row["photo_path"]
        response = self.save(photo=image_bytes("WEBP"), version="0")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.database.row["photo_path"], saved)
        self.assertIn(saved, self.database.objects)

    def post(self, path, body, client=None, token=CSRF):
        return (client or self.client).post(
            path, json=body, headers={"X-CSRF-Token": token}
        )

    def change_password(self, current=PASSWORD, new="a-new-password", confirm=None, **options):
        return self.post(PASSWORD_PATH, {
            "current_password": current,
            "new_password": new,
            "confirm_password": new if confirm is None else confirm,
        }, **options)

    def signed_in_user(self):
        with self.client.session_transaction() as state:
            return state.get("_user_id")

    def test_cover_photo_is_saved_served_and_removed_on_its_own(self):
        self.save(photo=image_bytes())
        photo = self.database.row["photo_path"]
        response = self.save(cover=image_bytes("JPEG", (3200, 800)))

        self.assertTrue(response.get_json()["data"]["has_cover"])
        cover = self.database.row["cover_path"]
        self.assertEqual(self.database.row["photo_path"], photo)
        served = self.client.get(COVER_PATH)
        self.assertEqual(served.mimetype, "image/jpeg")
        self.assertEqual(Image.open(io.BytesIO(served.data)).size, (1600, 400))

        removed = self.save(cover_action="remove")
        self.assertFalse(removed.get_json()["data"]["has_cover"])
        self.assertNotIn(cover, self.database.objects)
        self.assertIn(photo, self.database.objects)
        self.assertEqual(self.client.get(COVER_PATH).status_code, 404)

    def test_photo_and_cover_can_be_saved_together(self):
        response = self.save(photo=image_bytes(), cover=image_bytes("WEBP"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.database.objects), 2)

    def test_password_change_needs_the_current_password_and_signs_out(self):
        provider = self.provider
        response = self.change_password()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(provider.password, "a-new-password")
        self.assertEqual(provider.password_owner, SUPERADMIN_ID)
        self.assertIsNone(self.signed_in_user())

    def test_password_change_rejections_leave_the_password_alone(self):
        cases = {
            "wrong current": (dict(current="nope"), 403),
            "too short": (dict(new="short"), 400),
            "too long": (dict(new="a" * 73), 400),
            "mismatch": (dict(confirm="different-password"), 400),
            "unchanged": (dict(new=PASSWORD), 400),
            "refused by auth": (dict(new="rejected-by-auth"), 400),
            "no csrf": (dict(token="wrong"), 400),
        }
        for name, (options, status) in cases.items():
            with self.subTest(name):
                response = self.change_password(**options)
                self.assertEqual(response.status_code, status)
                self.assertTrue(response.get_json()["error"])
        self.assertEqual(self.provider.password, PASSWORD)
        self.assertEqual(self.signed_in_user(), SUPERADMIN_ID)
        for body in ({}, {"current_password": 1}, []):
            self.assertEqual(self.post(PASSWORD_PATH, body).status_code, 400)

    def test_deactivation_needs_the_password_and_signs_out(self):
        wrong = self.post(DEACTIVATE_PATH, {"password": "nope"})
        self.assertEqual(wrong.status_code, 403)
        self.assertEqual(
            self.post(DEACTIVATE_PATH, {"password": PASSWORD}, token="x").status_code,
            400,
        )
        self.assertEqual(self.database.deactivated, [])

        provider = self.provider
        response = self.post(DEACTIVATE_PATH, {"password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.database.deactivated, [SUPERADMIN_ID])
        self.assertIn(ACCESS_TOKEN, provider.signed_out)
        self.assertIsNone(self.signed_in_user())

    def test_the_last_super_admin_stays_active_and_signed_in(self):
        self.database.last_super_admin = True
        response = self.post(DEACTIVATE_PATH, {"password": PASSWORD})

        self.assertEqual(response.status_code, 409)
        self.assertIn("only active Super Admin", response.get_json()["error"])
        self.assertEqual(self.signed_in_user(), SUPERADMIN_ID)

    def test_other_roles_cannot_change_passwords_or_deactivate(self):
        for client, status in (
            (flask_app.test_client(), 401),
            (self.signed_in("Admin"), 403),
        ):
            self.assertEqual(self.change_password(client=client).status_code, status)
            self.assertEqual(
                self.post(DEACTIVATE_PATH, {"password": PASSWORD}, client=client).status_code,
                status,
            )
        self.assertEqual(self.database.actors, [])

    def test_failed_cleanup_does_not_fail_the_save_and_is_retried(self):
        self.save(photo=image_bytes())
        first = self.database.row["photo_path"]
        self.database.failing = {"remove"}
        self.assertEqual(self.save(photo_action="remove").status_code, 200)
        self.assertEqual(self.database.cleanup, [first])

        self.database.failing = set()
        self.save()
        self.assertEqual(self.database.cleanup, [])
        self.assertEqual(self.database.objects, {})


if __name__ == "__main__":
    unittest.main()
