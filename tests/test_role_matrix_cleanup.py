import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
import uuid


SCRIPT_PATH = (
    Path(__file__).parents[1]
    / "supabase"
    / "tests"
    / "verify_role_read_matrix.py"
)


class FailOnceRedisStore:
    def __init__(self):
        self.fail_next_scan = True

    def scan_iter(self):
        if self.fail_next_scan:
            self.fail_next_scan = False
            raise RuntimeError("temporary Redis failure")
        return iter(())


class DeletedAuthUserClient:
    def __init__(self):
        self.delete_calls = 0

    def delete(self, *args, **kwargs):
        self.delete_calls += 1
        return SimpleNamespace(status_code=204 if self.delete_calls == 1 else 404)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class RoleMatrixCleanupTests(unittest.TestCase):
    def test_cleanup_can_retry_after_a_partial_failure(self):
        # Execute the cleanup function alone to avoid importing its live services.
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        module = ast.parse(source)
        cleanup_function = next(
            node
            for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "cleanup"
        )
        namespace = {
            "BASELINE_COUNTS": "baseline",
            "CLEANED": False,
            "CREATED_DAYCARES": [],
            "CREATED_ROWS": {
                "student_batch_placements": [],
                "students": [],
                "teacher_batch_assignments": [],
                "batches": [],
                "sections": [],
                "school_years": [],
            },
            "CREATED_USERS": ["11111111-1111-4111-8111-111111111111"],
            "ADMIN_HEADERS": {},
            "URL": "http://localhost",
            "app": SimpleNamespace(extensions={}),
            "httpx": DeletedAuthUserClient(),
            "INITIAL_REDIS_KEYS": set(),
            "STORE": FailOnceRedisStore(),
            "database_counts": lambda: "baseline",
            "require": require,
            "print": lambda *args, **kwargs: None,
            "run_psql": lambda *args, **kwargs: SimpleNamespace(returncode=0),
            "_uuid_sql_list": lambda ids: ", ".join(
                f"'{uuid.UUID(identifier)}'" for identifier in ids
            ),
            "uuid": uuid,
        }
        code = compile(
            ast.Module(body=[cleanup_function], type_ignores=[]),
            str(SCRIPT_PATH),
            "exec",
        )
        exec(code, namespace)

        with self.assertRaisesRegex(
            RuntimeError, "could not remove newly created local Redis keys"
        ):
            namespace["cleanup"]()

        self.assertFalse(namespace["CLEANED"])
        namespace["cleanup"]()
        self.assertTrue(namespace["CLEANED"])
        self.assertEqual(namespace["httpx"].delete_calls, 2)


if __name__ == "__main__":
    unittest.main()
