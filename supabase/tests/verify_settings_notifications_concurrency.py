import json
import re
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "supabase" / "config.toml"
PROJECT_ID = re.search(
    r'^\s*project_id\s*=\s*"([^"]+)"',
    CONFIG.read_text(encoding="utf-8"),
    re.MULTILINE,
).group(1)
CONTAINER = f"supabase_db_{PROJECT_ID}"
SLEEP_SECONDS = 2
EVENT_KEY = "settings_audit_retention_changed"
SETTING_KEY = "settings_audit.retention_days"


def run_psql(sql, *, check=True, timeout=30):
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            CONTAINER,
            "psql",
            "-X",
            "-A",
            "-t",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "postgres",
        ],
        input=f"\\set VERBOSITY verbose\n{sql}",
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def transaction(sql):
    return f"""
begin isolation level read committed;
{sql}
commit;
"""


def apply_statement(actor_id, target_days, revision, mutation_id, digest):
    return f"""
select public.apply_settings_audit_retention(
    '{actor_id}',
    {target_days},
    {revision},
    '{mutation_id}',
    '{digest}',
    null
);
"""


def run_blocked_race(first_sql, second_sql):
    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(run_psql, first_sql)
        time.sleep(0.25)
        started = time.monotonic()
        second_result = run_psql(second_sql, check=False)
        wait_seconds = time.monotonic() - started
        first_result = first.result(timeout=30)
    return first_result, second_result, wait_seconds


def recipient_notification_count(mutation_id, recipient_id):
    result = run_psql(
        f"""
select count(*)::text
from public.superadmin_notifications as notification
join public.settings_audit_events as event
    on event.id = notification.source_event_id
where event.mutation_id = '{mutation_id}'
  and notification.recipient_profile_id = '{recipient_id}';
"""
    )
    return int(result.stdout.strip())


def create_test_profile_ids():
    prefix = "00000000-0000-4000-8000-"
    lower_bound = 0x100000000000
    upper_bound = 0x5FFFFFFFFFFE
    actor_tail = lower_bound + (uuid.uuid4().int % (upper_bound - lower_bound))
    return (
        f"{prefix}{actor_tail:012x}",
        f"{prefix}{actor_tail + 1:012x}",
    )


def main():
    actor_id, recipient_id = create_test_profile_ids()
    suffix = uuid.uuid4().hex[:16]
    actor_mutations = [str(uuid.uuid4()) for _ in range(4)]
    digests = [uuid.uuid4().hex * 2 for _ in range(4)]
    trigger_name = f"settings_notifications_test_pause_{suffix}"
    trigger_function = f"private.{trigger_name}_fn"
    original_policy = json.loads(
        run_psql(
            f"""
select pg_catalog.json_build_object(
    'active_days', setting.active_days,
    'pending_days', setting.pending_days,
    'pending_effective_at', setting.pending_effective_at,
    'revision', setting.revision,
    'pending_activation_revision', setting.pending_activation_revision
)::text
from public.app_settings as setting
where setting.setting_key = '{SETTING_KEY}';
"""
        ).stdout.strip()
    )

    def cleanup():
        cleanup_sql = f"""
drop trigger if exists {trigger_name} on public.superadmin_notifications;
drop function if exists {trigger_function}();

delete from public.settings_audit_events
where actor_id = '{actor_id}'
  and mutation_id in ({", ".join(f"'{item}'" for item in actor_mutations)});
delete from public.settings_audit_mutations
where actor_id = '{actor_id}'
  and mutation_id in ({", ".join(f"'{item}'" for item in actor_mutations)});
delete from public.profiles where id in ('{actor_id}', '{recipient_id}');
delete from auth.users where id in ('{actor_id}', '{recipient_id}');

update public.app_settings
set active_days = {original_policy["active_days"]},
    pending_days = {(
        "null"
        if original_policy["pending_days"] is None
        else str(original_policy["pending_days"])
    )},
    pending_effective_at = {(
        "null"
        if original_policy["pending_effective_at"] is None
        else f"'{original_policy['pending_effective_at']}'::timestamptz"
    )},
    revision = {original_policy["revision"]},
    pending_activation_revision = {(
        "null"
        if original_policy["pending_activation_revision"] is None
        else str(original_policy["pending_activation_revision"])
    )}
where setting_key = '{SETTING_KEY}';
"""
        result = run_psql(cleanup_sql, check=False)
        if result.returncode:
            print(f"Cleanup warning: {result.stderr or result.stdout}")

    try:
        run_psql(
            f"""
insert into auth.users (id, email) values
    ('{actor_id}', 'notifications-actor-{suffix}@example.test'),
    ('{recipient_id}', 'notifications-recipient-{suffix}@example.test');
insert into public.profiles (id, username, role, status, daycare_id) values
    ('{actor_id}', 'notification_actor_{suffix}', 'SuperAdmin', 'active', null),
    ('{recipient_id}', 'notification_recipient_{suffix}', 'SuperAdmin', 'active', null);
update public.app_settings
set active_days = 365,
    pending_days = null,
    pending_effective_at = null,
    revision = 0,
    pending_activation_revision = null
where setting_key = '{SETTING_KEY}';
"""
        )

        preference_wins = transaction(
            f"""
select public.set_superadmin_notification_preference(
    '{recipient_id}', '{EVENT_KEY}', false
);
select pg_catalog.pg_sleep({SLEEP_SECONDS});
"""
        )
        first, second, wait_seconds = run_blocked_race(
            preference_wins,
            transaction(
                apply_statement(
                    actor_id, 400, 0, actor_mutations[0], digests[0]
                )
            ),
        )
        require(first.returncode == 0, "the preference-first transaction failed")
        require(second.returncode == 0, "retention did not wait for the preference change")
        require(wait_seconds >= 1, "the preference update did not hold the profile lock")
        require(
            recipient_notification_count(actor_mutations[0], recipient_id) == 0,
            "a preference change that locked first was ignored for delivery",
        )
        print("PASS preference wins first: the event respects the committed opt-out")

        run_psql(
            f"""
select public.set_superadmin_notification_preference(
    '{recipient_id}', '{EVENT_KEY}', true
);
create function {trigger_function}()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    if new.recipient_profile_id = '{recipient_id}' then
        perform pg_catalog.pg_sleep({SLEEP_SECONDS});
    end if;
    return new;
end;
$function$;
revoke all on function {trigger_function}()
    from public, anon, authenticated, service_role;
create trigger {trigger_name}
before insert on public.superadmin_notifications
for each row
execute function {trigger_function}();
"""
        )

        retention_wins_preference = transaction(
            apply_statement(actor_id, 401, 1, actor_mutations[1], digests[1])
        )
        first, second, wait_seconds = run_blocked_race(
            retention_wins_preference,
            transaction(
                f"""
select public.set_superadmin_notification_preference(
    '{recipient_id}', '{EVENT_KEY}', false
);
"""
            ),
        )
        require(first.returncode == 0, "the retention-first transaction failed")
        require(second.returncode == 0, "the preference update failed after waiting")
        require(wait_seconds >= 1, "retention did not hold the profile before preference locks")
        require(
            recipient_notification_count(actor_mutations[1], recipient_id) == 1,
            "a preference update that waited on retention incorrectly suppressed its alert",
        )
        print("PASS retention wins first: the alert commits before the later opt-out")

        run_psql(
            f"""
select public.set_superadmin_notification_preference(
    '{recipient_id}', '{EVENT_KEY}', true
);
"""
        )
        profile_change_wins = transaction(
            f"""
update public.profiles set status = 'inactive' where id = '{recipient_id}';
select pg_catalog.pg_sleep({SLEEP_SECONDS});
"""
        )
        first, second, wait_seconds = run_blocked_race(
            profile_change_wins,
            transaction(
                apply_statement(
                    actor_id, 402, 2, actor_mutations[2], digests[2]
                )
            ),
        )
        require(first.returncode == 0, "the status-first transaction failed")
        require(second.returncode == 0, "retention did not wait for the status change")
        require(wait_seconds >= 1, "the status update did not hold the profile lock")
        require(
            recipient_notification_count(actor_mutations[2], recipient_id) == 0,
            "a status change that locked first was ignored for delivery",
        )
        print("PASS profile change wins first: the newly inactive profile is skipped")

        run_psql(
            f"""
update public.profiles set status = 'active' where id = '{recipient_id}';
select public.set_superadmin_notification_preference(
    '{recipient_id}', '{EVENT_KEY}', true
);
"""
        )
        retention_wins_profile = transaction(
            apply_statement(actor_id, 403, 3, actor_mutations[3], digests[3])
        )
        profile_change = transaction(
            f"""
update public.profiles set status = 'inactive' where id = '{recipient_id}';
"""
        )
        first, second, wait_seconds = run_blocked_race(
            retention_wins_profile,
            profile_change,
        )
        require(first.returncode == 0, "retention failed while holding the profile lock")
        require(second.returncode == 0, "the waiting status change did not complete")
        require(wait_seconds >= 1, "the status change did not wait for retention")
        require(
            recipient_notification_count(actor_mutations[3], recipient_id) == 1,
            "a status change that waited on retention suppressed an eligible alert",
        )
        final_status = run_psql(
            f"select status from public.profiles where id = '{recipient_id}';"
        ).stdout.strip()
        require(final_status == "inactive", "the waiting profile change was not preserved")
        print("PASS retention wins first: delivery completes before deactivation")
    finally:
        cleanup()


if __name__ == "__main__":
    main()
