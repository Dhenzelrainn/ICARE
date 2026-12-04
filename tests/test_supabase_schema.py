import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROFILE_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261122000000_create_profiles.sql"
)
DAYCARE_SCOPE_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261123000000_add_daycare_scope.sql"
)
SCHOOL_STRUCTURE_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261123010000_create_school_structure.sql"
)
STUDENT_PLACEMENT_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261123020000_create_students_and_placements.sql"
)
TEACHER_ASSIGNMENTS_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261123030000_create_teacher_assignments_and_schedules.sql"
)
TIMETABLE_SERIALIZATION_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261123040000_serialize_timetable_writes_before_rows.sql"
)
ATTENDANCE_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261123050000_create_attendance_and_correction_history.sql"
)
SUPERADMIN_SCOPE_MIGRATION = (
    ROOT / "supabase" / "migrations" / "20261124010000_harden_superadmin_read_scope.sql"
)
ROLE_READ_SCOPE_MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261127000000_scope_daycare_and_teacher_roster_reads.sql"
)
ROSTER_RECURSION_MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261127010000_break_teacher_roster_policy_recursion.sql"
)
PRIVATE_SCHEMA_SCOPE_MIGRATION = (
    ROOT
    / "supabase"
    / "migrations"
    / "20261127020000_restrict_private_schema_access.sql"
)
PROFILE_RLS_TEST = ROOT / "supabase" / "tests" / "profiles_rls_test.sql"
SCHOOL_STRUCTURE_RLS_TEST = (
    ROOT / "supabase" / "tests" / "school_structure_rls_test.sql"
)
STUDENT_PLACEMENT_RLS_TEST = (
    ROOT / "supabase" / "tests" / "student_placements_rls_test.sql"
)
TEACHER_ASSIGNMENTS_RLS_TEST = (
    ROOT / "supabase" / "tests" / "teacher_assignments_schedules_rls_test.sql"
)
TIMETABLE_CONCURRENCY_TEST = (
    ROOT / "supabase" / "tests" / "verify_timetable_concurrency.py"
)
ATTENDANCE_RLS_TEST = (
    ROOT / "supabase" / "tests" / "attendance_rls_test.sql"
)


class SupabaseProfileSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = re.sub(
            r"\s+",
            " ",
            PROFILE_MIGRATION.read_text(encoding="utf-8").lower(),
        )
        cls.daycare_scope_sql = re.sub(
            r"\s+",
            " ",
            (
                DAYCARE_SCOPE_MIGRATION.read_text(encoding="utf-8")
                if DAYCARE_SCOPE_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.school_structure_sql = re.sub(
            r"\s+",
            " ",
            (
                SCHOOL_STRUCTURE_MIGRATION.read_text(encoding="utf-8")
                if SCHOOL_STRUCTURE_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.student_placement_sql = re.sub(
            r"\s+",
            " ",
            (
                STUDENT_PLACEMENT_MIGRATION.read_text(encoding="utf-8")
                if STUDENT_PLACEMENT_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.teacher_assignments_sql = re.sub(
            r"\s+",
            " ",
            (
                TEACHER_ASSIGNMENTS_MIGRATION.read_text(encoding="utf-8")
                if TEACHER_ASSIGNMENTS_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.timetable_serialization_sql = re.sub(
            r"\s+",
            " ",
            (
                TIMETABLE_SERIALIZATION_MIGRATION.read_text(encoding="utf-8")
                if TIMETABLE_SERIALIZATION_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.attendance_sql = re.sub(
            r"\s+",
            " ",
            (
                ATTENDANCE_MIGRATION.read_text(encoding="utf-8")
                if ATTENDANCE_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.superadmin_scope_sql = re.sub(
            r"\s+",
            " ",
            (
                SUPERADMIN_SCOPE_MIGRATION.read_text(encoding="utf-8")
                if SUPERADMIN_SCOPE_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.role_read_scope_sql = re.sub(
            r"\s+",
            " ",
            (
                ROLE_READ_SCOPE_MIGRATION.read_text(encoding="utf-8")
                if ROLE_READ_SCOPE_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.roster_recursion_sql = re.sub(
            r"\s+",
            " ",
            (
                ROSTER_RECURSION_MIGRATION.read_text(encoding="utf-8")
                if ROSTER_RECURSION_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.private_schema_scope_sql = re.sub(
            r"\s+",
            " ",
            (
                PRIVATE_SCHEMA_SCOPE_MIGRATION.read_text(encoding="utf-8")
                if PRIVATE_SCHEMA_SCOPE_MIGRATION.exists()
                else ""
            ).lower(),
        )
        cls.rls_test = PROFILE_RLS_TEST.read_text(encoding="utf-8").lower()
        cls.school_structure_rls_test = (
            SCHOOL_STRUCTURE_RLS_TEST.read_text(encoding="utf-8").lower()
            if SCHOOL_STRUCTURE_RLS_TEST.exists()
            else ""
        )
        cls.student_placement_rls_test = (
            STUDENT_PLACEMENT_RLS_TEST.read_text(encoding="utf-8").lower()
            if STUDENT_PLACEMENT_RLS_TEST.exists()
            else ""
        )
        cls.teacher_assignments_rls_test = (
            TEACHER_ASSIGNMENTS_RLS_TEST.read_text(encoding="utf-8").lower()
            if TEACHER_ASSIGNMENTS_RLS_TEST.exists()
            else ""
        )
        cls.attendance_rls_test = (
            ATTENDANCE_RLS_TEST.read_text(encoding="utf-8").lower()
            if ATTENDANCE_RLS_TEST.exists()
            else ""
        )

    def test_profiles_link_to_auth_users_and_do_not_store_passwords(self):
        self.assertRegex(
            self.sql,
            r"id uuid primary key references auth\.users \(id\) on delete cascade",
        )
        self.assertIn("username text not null", self.sql)
        self.assertNotRegex(self.sql, r"\bpassword\b")

    def test_role_and_account_state_are_constrained_separately(self):
        self.assertRegex(
            self.sql,
            r"constraint profiles_role_check check \(role in "
            r"\('superadmin', 'admin', 'teacher', 'student'\)\)",
        )
        self.assertRegex(
            self.sql,
            r"constraint profiles_status_check check "
            r"\(status in \('active', 'inactive', 'archived'\)\)",
        )
        self.assertIn("role text not null", self.sql)
        self.assertIn("status text not null", self.sql)
        self.assertNotRegex(self.sql, r"\b(role|status)\s+text\s+not null\s+default")

    def test_username_check_rejects_whitespace_only_and_edge_whitespace(self):
        self.assertIn("[:space:]", self.sql)
        self.assertIn("empty usernames are rejected", self.rls_test)
        self.assertIn("a tab-only username is rejected", self.rls_test)
        self.assertIn("leading tab whitespace is rejected", self.rls_test)
        self.assertIn("trailing tab whitespace is rejected", self.rls_test)

    def test_required_role_and_status_have_no_null_or_omitted_value_path(self):
        for description in (
            "a null role is rejected",
            "a null status is rejected",
            "an omitted role is rejected",
            "an omitted status is rejected",
        ):
            with self.subTest(description=description):
                self.assertIn(description, self.rls_test)

    def test_profile_reads_are_limited_to_the_authenticated_owner(self):
        self.assertIn(
            "alter table public.profiles enable row level security;",
            self.sql,
        )
        self.assertRegex(
            self.sql,
            r"create policy profiles_select_own on public\.profiles "
            r"for select to authenticated using "
            r"\(\(select auth\.uid\(\)\) = id\)",
        )
        self.assertNotRegex(
            self.sql,
            r"create policy [^;]+ for (insert|update|delete|all)\b",
        )

    def test_grants_deny_public_and_client_writes(self):
        self.assertIn(
            "revoke all on table public.profiles "
            "from public, anon, authenticated, service_role;",
            self.sql,
        )
        self.assertIn(
            "grant select (id, username, role, status) "
            "on table public.profiles to authenticated;",
            self.sql,
        )
        self.assertIn(
            "grant select (id, username) "
            "on table public.profiles to service_role;",
            self.sql,
        )
        self.assertIn(
            "select,insert,update,delete,truncate,references,trigger",
            self.rls_test,
        )
        self.assertEqual(
            self.rls_test.count(
                "'insert,update,delete,truncate,references,trigger'"
            ),
            3,
        )
        self.assertIn("anon has no column-level profile read grants", self.rls_test)
        self.assertIn(
            "authenticated can read only approved profile identity, status, tenant, and creation fields",
            self.rls_test,
        )
        self.assertIn(
            "service_role can read only the username-to-identity mapping columns",
            self.rls_test,
        )
        self.assertIn(
            "no role has column-level insert, update, or references grants",
            self.rls_test,
        )

    def test_superadmin_admin_list_uses_a_field_limited_paginated_rpc(self):
        for contract in (
            "create function public.superadmin_admin_accounts(",
            "p_search text",
            "p_page_size integer",
            "p_offset integer",
            "returns table ( id uuid, username text, role text, status text, created_at timestamptz )",
            "security definer",
            "set search_path = ''",
            "where viewer.id = (select auth.uid())",
            "and viewer.role = 'superadmin'",
            "and viewer.status = 'active'",
            "account.role = 'admin'",
            "and account.status in ('active', 'inactive')",
            "revoke all on function public.superadmin_admin_accounts(text, integer, integer)",
            "from public, anon, authenticated, service_role",
            "grant execute on function public.superadmin_admin_accounts(text, integer, integer)",
            "to authenticated",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.superadmin_scope_sql)
        self.assertNotIn("daycare_id", self.superadmin_scope_sql)
        self.assertIn(
            "the Admin Accounts RPC exposes only the five approved fields".lower(),
            (ROOT / "supabase" / "tests" / "profiles_superadmin_admin_read_rls_test.sql")
            .read_text(encoding="utf-8")
            .lower(),
        )

    def test_superadmin_operational_read_policies_are_removed(self):
        for policy, table in (
            ("profiles_superadmin_read_admin_accounts", "profiles"),
            ("students_select_superadmin", "students"),
            ("student_batch_placements_select_superadmin", "student_batch_placements"),
            ("teacher_batch_assignments_select_superadmin", "teacher_batch_assignments"),
            ("batch_schedule_slots_select_superadmin", "batch_schedule_slots"),
            ("school_years_select_superadmin", "school_years"),
            ("sections_select_superadmin", "sections"),
            ("batches_select_superadmin", "batches"),
            ("attendance_records_select_superadmin", "attendance_records"),
        ):
            with self.subTest(policy=policy):
                self.assertIn(
                    f"drop policy {policy} on public.{table}",
                    self.superadmin_scope_sql,
                )

    def test_each_non_superadmin_profile_belongs_to_one_daycare(self):
        self.assertIn("create table public.daycares", self.daycare_scope_sql)
        self.assertRegex(
            self.daycare_scope_sql,
            r"alter table public\.profiles add column daycare_id uuid "
            r"references public\.daycares \(id\) on delete restrict",
        )
        self.assertIn("constraint profiles_daycare_role_check check", self.daycare_scope_sql)
        self.assertIn("(role = 'superadmin' and daycare_id is null)", self.daycare_scope_sql)
        self.assertIn("role in ('admin', 'teacher', 'student')", self.daycare_scope_sql)
        self.assertIn("daycare_id is not null", self.daycare_scope_sql)

    def test_daycare_reads_are_authenticated_and_tenant_scoped(self):
        self.assertIn(
            "alter table public.daycares enable row level security",
            self.daycare_scope_sql,
        )
        self.assertIn(
            "create policy daycares_select_own",
            self.daycare_scope_sql,
        )
        self.assertIn("p.id = (select auth.uid())", self.daycare_scope_sql)
        self.assertIn("p.status = 'active'", self.daycare_scope_sql)
        self.assertIn("p.daycare_id = daycares.id", self.daycare_scope_sql)
        self.assertRegex(
            self.daycare_scope_sql,
            r"grant select on table public\.daycares to authenticated",
        )
        self.assertNotRegex(
            self.daycare_scope_sql,
            r"create policy [^;]+ for (insert|update|delete|all)\b",
        )

    def test_final_daycare_reads_are_role_and_column_scoped(self):
        for contract in (
            "drop policy daycares_select_own on public.daycares",
            "revoke select on table public.daycares from authenticated",
            "grant select (id, timezone_name) on table public.daycares to authenticated",
            "create policy daycares_select_admin_teacher_scope",
            "p.status = 'active'",
            "p.role in ('admin', 'teacher')",
            "p.daycare_id = daycares.id",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.role_read_scope_sql)

    def test_daycare_rls_test_covers_cross_tenant_and_inactive_access(self):
        self.assertIn(
            "an admin can read only their daycare identity and timezone",
            self.rls_test,
        )
        self.assertIn(
            "an admin cannot read unneeded daycare name metadata",
            self.rls_test,
        )
        self.assertIn(
            "an admin cannot read another daycare",
            self.rls_test,
        )
        self.assertIn(
            "an inactive teacher cannot read daycare data",
            self.rls_test,
        )
        self.assertIn("tenant roles require a daycare", self.rls_test)
        self.assertIn("superadmin cannot be bound to one daycare", self.rls_test)

    def test_teacher_roster_reads_require_overlapping_assignments(self):
        for contract in (
            "create policy students_select_assigned_teacher",
            "from public.student_batch_placements as placement",
            "join public.teacher_batch_assignments as assignment",
            "assignment.teacher_profile_id = (select auth.uid())",
            "assignment.starts_on <= coalesce(",
            "assignment.ends_on >= placement.starts_on",
            "create policy sections_select_assigned_teacher",
            "b.section_id = sections.id",
            "b.daycare_id = sections.daycare_id",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.role_read_scope_sql)
        for contract in (
            "a teacher can read roster students from current and ended assignments",
            "a teacher can read only sections containing assigned batches",
            "a teacher cannot read roster students outside their own assignments",
            "a teacher can read roster students only in their daycare",
            "an unassigned teacher cannot read student records",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.teacher_assignments_rls_test)

    def test_roster_policy_helper_breaks_rls_recursion_without_public_access(self):
        for contract in (
            "create function private.teacher_can_read_student_roster(",
            "security definer",
            "set search_path = ''",
            "assignment.teacher_profile_id = (select auth.uid())",
            "assignment.starts_on <= coalesce(",
            "assignment.ends_on >= placement.starts_on",
            "revoke all on function private.teacher_can_read_student_roster(uuid, uuid)",
            "grant execute on function private.teacher_can_read_student_roster(uuid, uuid) to authenticated",
            "private.teacher_can_read_student_roster(students.id, students.daycare_id)",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.roster_recursion_sql)
        self.assertIn(
            "revoke usage on schema private from authenticated",
            self.private_schema_scope_sql,
        )
        self.assertIn(
            "authenticated users cannot call the private roster policy helper directly",
            self.teacher_assignments_rls_test,
        )

    def test_pgtap_plan_matches_assertion_count(self):
        for sql in (
            self.rls_test,
            self.school_structure_rls_test,
            self.student_placement_rls_test,
            self.teacher_assignments_rls_test,
            self.attendance_rls_test,
        ):
            with self.subTest(test_file=sql[:40]):
                plan = re.search(r"select plan\((\d+)\);", sql)
                assertions = re.findall(
                    r"^select (?:ok|results_eq|is_empty|throws_ok)\(",
                    sql,
                    re.MULTILINE,
                )
                self.assertIsNotNone(plan)
                self.assertEqual(int(plan.group(1)), len(assertions))

    def test_school_structure_keeps_tenant_and_year_relationships_consistent(self):
        for table in ("school_years", "sections", "batches"):
            with self.subTest(table=table):
                self.assertIn(f"create table public.{table}", self.school_structure_sql)
                self.assertIn(f"alter table public.{table} enable row level security", self.school_structure_sql)
                self.assertRegex(
                    self.school_structure_sql,
                    rf"create table public\.{table} \(.*?archived_at timestamptz",
                )
        self.assertIn("starts_on <= ends_on", self.school_structure_sql)
        self.assertIn(
            "foreign key (school_year_id, daycare_id) references public.school_years",
            self.school_structure_sql,
        )
        self.assertIn(
            "foreign key (section_id, daycare_id) references public.sections",
            self.school_structure_sql,
        )

    def test_school_structure_admin_policies_are_tenant_scoped_and_no_delete(self):
        for table in ("school_years", "sections", "batches"):
            for operation in ("select", "insert", "update"):
                self.assertIn(f"{table}_{operation}_admin", self.school_structure_sql)
            self.assertRegex(
                self.school_structure_sql,
                rf"revoke all on table public\.{table} from public, anon, "
                r"authenticated, service_role",
            )
        self.assertIn("p.role = 'admin'", self.school_structure_sql)
        self.assertIn("p.daycare_id =", self.school_structure_sql)
        self.assertIn(
            "grant update (name, starts_on, ends_on, archived_at)",
            self.school_structure_sql,
        )
        self.assertEqual(
            self.school_structure_sql.count("grant update (name, archived_at)"),
            2,
        )
        self.assertNotRegex(
            self.school_structure_sql,
            r"grant [^;]*delete[^;]* on table public\.(school_years|sections|batches)",
        )

    def test_school_structure_pgtap_covers_cross_tenant_denials(self):
        self.assertIn("an admin can create a school year in their daycare", self.school_structure_rls_test)
        self.assertIn("an admin cannot create a school year for another daycare", self.school_structure_rls_test)
        self.assertIn("a section cannot reference a school year from another daycare", self.school_structure_rls_test)
        self.assertIn("a batch cannot reference a section from another daycare", self.school_structure_rls_test)
        self.assertIn("authenticated cannot hard-delete school structure", self.school_structure_rls_test)

    def test_student_identity_and_placement_history_are_canonical(self):
        self.assertIn("create table public.students", self.student_placement_sql)
        self.assertIn("profile_id uuid", self.student_placement_sql)
        self.assertIn(
            "create unique index students_profile_id_unique",
            self.student_placement_sql,
        )
        self.assertIn("where profile_id is not null", self.student_placement_sql)
        self.assertIn(
            "foreign key (profile_id, daycare_id, profile_role) "
            "references public.profiles (id, daycare_id, role)",
            self.student_placement_sql,
        )
        self.assertIn(
            "profiles_id_daycare_role_unique unique (id, daycare_id, role)",
            self.student_placement_sql,
        )
        self.assertIn(
            "profile_role text generated always as ('student'::text) stored",
            self.student_placement_sql,
        )
        self.assertIn("create table public.student_batch_placements", self.student_placement_sql)
        self.assertIn("isfinite(starts_on)", self.student_placement_sql)
        self.assertIn("isfinite(ends_on)", self.student_placement_sql)
        self.assertIn("exclude using gist", self.student_placement_sql)
        self.assertIn("student_id with =", self.student_placement_sql)
        self.assertIn("batch_id with =", self.student_placement_sql)
        self.assertIn("daterange(", self.student_placement_sql)
        self.assertIn(
            "coalesce(ends_on, 'infinity'::date)",
            self.student_placement_sql,
        )
        self.assertIn("'[]'", self.student_placement_sql)
        self.assertIn("foreign key (student_id, daycare_id) references public.students", self.student_placement_sql)
        self.assertIn("foreign key (batch_id, daycare_id) references public.batches", self.student_placement_sql)

    def test_student_rls_is_tenant_scoped_and_self_read_only(self):
        for policy in (
            "students_select_admin",
            "students_select_superadmin",
            "students_select_own",
            "students_insert_admin",
            "students_update_admin",
            "student_batch_placements_select_admin",
            "student_batch_placements_select_superadmin",
            "student_batch_placements_select_own",
            "student_batch_placements_insert_admin",
            "student_batch_placements_update_admin",
        ):
            self.assertIn(f"create policy {policy}", self.student_placement_sql)
        self.assertIn("p.role = 'admin'", self.student_placement_sql)
        self.assertIn("p.status = 'active'", self.student_placement_sql)
        self.assertIn("p.daycare_id = students.daycare_id", self.student_placement_sql)
        self.assertIn("p.role = 'superadmin'", self.student_placement_sql)
        self.assertIn("p.daycare_id is null", self.student_placement_sql)
        self.assertNotRegex(
            self.student_placement_sql,
            r"grant [^;]*delete[^;]* on table public\.(students|student_batch_placements)",
        )

    def test_student_placement_pgtap_covers_identity_and_no_duplicate_pairs(self):
        for assertion in (
            "a student may exist before login provisioning",
            "a student profile cannot link multiple student records",
            "a student profile must belong to the same daycare",
            "overlapping placements for the same student and batch are rejected",
            "one student may have placements in multiple batches",
            "an admin cannot read another daycare student",
        ):
            self.assertIn(assertion, self.student_placement_rls_test)

    def test_teacher_assignments_and_schedules_keep_history_and_daycare_scope(self):
        for table in ("teacher_batch_assignments", "batch_schedule_slots"):
            self.assertIn(f"create table public.{table}", self.teacher_assignments_sql)
            self.assertIn(
                f"alter table public.{table} enable row level security",
                self.teacher_assignments_sql,
            )
        self.assertIn(
            "profile_role text generated always as ('teacher'::text) stored",
            self.teacher_assignments_sql,
        )
        self.assertIn(
            "references public.profiles (id, daycare_id, role)",
            self.teacher_assignments_sql,
        )
        self.assertIn(
            "references public.batches (id, daycare_id)",
            self.teacher_assignments_sql,
        )
        self.assertIn("exclude using gist", self.teacher_assignments_sql)
        self.assertIn("teacher_profile_id with =", self.teacher_assignments_sql)
        self.assertIn("weekday with =", self.teacher_assignments_sql)
        self.assertIn("daterange(", self.teacher_assignments_sql)
        self.assertIn("numrange(", self.teacher_assignments_sql)
        self.assertIn("update private.teacher_schedule_write_guard", self.teacher_assignments_sql)

    def test_teacher_assignment_rls_and_atomic_schedule_guards_are_covered(self):
        for policy in (
            "teacher_batch_assignments_select_admin",
            "teacher_batch_assignments_select_superadmin",
            "teacher_batch_assignments_select_own",
            "teacher_batch_assignments_insert_admin",
            "teacher_batch_assignments_update_admin",
            "batch_schedule_slots_select_admin",
            "batch_schedule_slots_select_superadmin",
            "batch_schedule_slots_select_assigned_teacher",
            "batch_schedule_slots_insert_admin",
            "batch_schedule_slots_update_admin",
            "batches_select_superadmin",
            "batches_select_assigned_teacher",
        ):
            self.assertIn(f"create policy {policy}", self.teacher_assignments_sql)
        self.assertIn("before insert or update", self.teacher_assignments_sql)
        self.assertIn("after insert or update", self.teacher_assignments_sql)
        self.assertIn("teacher_batch_assignments", self.teacher_assignments_rls_test)
        self.assertIn("overlapping teacher schedules across batches are rejected on assignment", self.teacher_assignments_rls_test)
        self.assertIn("overlapping teacher schedules across batches are rejected on schedule insert", self.teacher_assignments_rls_test)
        self.assertIn("schedule history cannot be extended after creation", self.teacher_assignments_rls_test)
        self.assertIn("new assignments to archived school structure are rejected", self.teacher_assignments_rls_test)

    def test_timetable_serialization_precedes_row_locks_and_has_a_local_race_check(self):
        for table, trigger in (
            ("teacher_batch_assignments", "a_serialize_teacher_batch_assignment"),
            ("batch_schedule_slots", "a_serialize_batch_schedule_slot"),
            ("student_batch_placements", "a_serialize_student_placement_insert"),
            ("school_years", "a_serialize_school_year_timetable_update"),
            ("sections", "a_serialize_section_archive_update"),
            ("batches", "a_serialize_batch_archive_update"),
        ):
            with self.subTest(table=table):
                self.assertIn(f"drop trigger if exists {trigger}", self.timetable_serialization_sql)
                self.assertRegex(
                    self.timetable_serialization_sql,
                    rf"create trigger {trigger} before .*? on public\.{table} "
                    r"for each statement execute function "
                    r"private\.serialize_timetable_statement_mutation\(\)",
                )
        self.assertIn(
            "create function private.serialize_timetable_statement_mutation()",
            self.timetable_serialization_sql,
        )
        self.assertTrue(TIMETABLE_CONCURRENCY_TEST.exists())

    def test_attendance_is_placement_scoped_and_corrections_are_audited(self):
        self.assertIn("create table public.attendance_records", self.attendance_sql)
        self.assertIn("unique (placement_id, attendance_date)", self.attendance_sql)
        self.assertIn(
            "foreign key (placement_id, daycare_id) "
            "references public.student_batch_placements (id, daycare_id)",
            self.attendance_sql,
        )
        self.assertIn("status in ('present', 'absent')", self.attendance_sql)
        self.assertIn(
            "create table public.attendance_correction_history",
            self.attendance_sql,
        )
        self.assertIn("old_status text not null", self.attendance_sql)
        self.assertIn("new_status text not null", self.attendance_sql)
        self.assertIn("changed_by uuid not null", self.attendance_sql)
        self.assertIn("changed_at timestamptz not null", self.attendance_sql)
        self.assertIn("create policy attendance_records_insert_assigned_teacher", self.attendance_sql)
        self.assertIn("create policy attendance_records_update_assigned_teacher", self.attendance_sql)
        self.assertIn("create policy attendance_correction_history_select_authorized", self.attendance_sql)
        self.assertIn("create trigger a_serialize_attendance_record", self.attendance_sql)
        self.assertIn("create trigger c_audit_attendance_correction", self.attendance_sql)
        self.assertIn("alter table public.daycares add column timezone_name text", self.attendance_sql)
        self.assertIn("clock_timestamp() at time zone", self.attendance_sql)
        self.assertIn("current assignment", self.attendance_rls_test)


if __name__ == "__main__":
    unittest.main()
