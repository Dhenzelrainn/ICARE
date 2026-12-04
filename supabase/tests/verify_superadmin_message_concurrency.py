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
SLEEP_SECONDS = 3


def run_psql(sql, *, check=True, timeout=20):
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


def run_blocked_race(first_sql, second_sql):
    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(run_psql, first_sql)
        time.sleep(0.25)
        started = time.monotonic()
        second_result = run_psql(second_sql, check=False)
        wait_seconds = time.monotonic() - started
        first_result = first.result(timeout=20)
    return first_result, second_result, wait_seconds


def returned_ids(result):
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    records = [line for line in lines if re.fullmatch(r"[0-9a-f-]{36}:[0-9a-f-]{36}", line)]
    require(len(records) == 1, f"expected one returned message, got {lines!r}")
    return records[0].split(":")


def send_statement(sender_id, recipient_id, client_message_id, body):
    return f"""
select sent.id::text || ':' || sent.conversation_id::text
from public.send_direct_message(
    '{sender_id}',
    '{recipient_id}',
    '{client_message_id}',
    '{body}'
) as sent;
"""


def transaction(sql):
    return f"""
begin isolation level read committed;
{sql}
commit;
"""


def main():
    sender_id, recipient_id, daycare_id = [str(uuid.uuid4()) for _ in range(3)]
    suffix = uuid.uuid4().hex
    pair_key_a, pair_key_b, replay_key, conflict_key = [
        str(uuid.uuid4()) for _ in range(4)
    ]
    cleanup_sql = f"""
delete from public.direct_conversations
where participant_a_id in ('{sender_id}', '{recipient_id}')
   or participant_b_id in ('{sender_id}', '{recipient_id}');
delete from public.profiles where id in ('{sender_id}', '{recipient_id}');
delete from auth.users where id in ('{sender_id}', '{recipient_id}');
delete from public.daycares where id = '{daycare_id}';
"""
    setup_sql = f"""
insert into auth.users (id, email) values
    ('{sender_id}', 'dm-sender-{suffix}@example.test'),
    ('{recipient_id}', 'dm-recipient-{suffix}@example.test');
insert into public.daycares (id, name, timezone_name)
values ('{daycare_id}', 'DM Concurrency {suffix}', 'UTC');
insert into public.profiles (id, username, role, status, daycare_id) values
    ('{sender_id}', 'dm_sender_{suffix[:20]}', 'SuperAdmin', 'active', null),
    ('{recipient_id}', 'dm_recipient_{suffix[:20]}', 'Student', 'archived', '{daycare_id}');
"""

    try:
        run_psql(setup_sql)

        pair_first_sql = transaction(
            send_statement(
                sender_id, recipient_id, pair_key_a, "Concurrent first send A"
            )
            + f"select pg_catalog.pg_sleep({SLEEP_SECONDS});"
        )
        pair_second_sql = transaction(
            send_statement(
                sender_id, recipient_id, pair_key_b, "Concurrent first send B"
            )
        )
        first, second, wait_seconds = run_blocked_race(
            pair_first_sql, pair_second_sql
        )
        require(first.returncode == 0, "first concurrent pair send failed")
        require(second.returncode == 0, "second concurrent pair send failed")
        require(wait_seconds >= 1, "first-send requests did not contend")
        first_message, conversation_id = returned_ids(first)
        second_message, second_conversation_id = returned_ids(second)
        require(
            conversation_id == second_conversation_id,
            "concurrent first sends created different conversations",
        )
        pair_state = run_psql(
            f"""
select
    (select count(*)::text from public.direct_conversations
     where participant_a_id = least('{sender_id}'::uuid, '{recipient_id}'::uuid)
       and participant_b_id = greatest('{sender_id}'::uuid, '{recipient_id}'::uuid))
    || ',' ||
    (select count(*)::text from public.direct_messages
     where conversation_id = '{conversation_id}'
       and client_message_id in ('{pair_key_a}', '{pair_key_b}'));
"""
        ).stdout.strip()
        require(pair_state == "1,2", f"unexpected first-send state {pair_state!r}")
        print("PASS concurrent first sends: one pair, two durable messages")

        replay_first_sql = transaction(
            send_statement(
                sender_id, recipient_id, replay_key, "Concurrent idempotent payload"
            )
            + f"select pg_catalog.pg_sleep({SLEEP_SECONDS});"
        )
        replay_second_sql = transaction(
            send_statement(
                sender_id, recipient_id, replay_key, "Concurrent idempotent payload"
            )
        )
        first, second, wait_seconds = run_blocked_race(
            replay_first_sql, replay_second_sql
        )
        require(first.returncode == 0, "first idempotent send failed")
        require(second.returncode == 0, "same-payload retry did not replay")
        require(wait_seconds >= 1, "same-key retries did not contend")
        first_message, conversation_id = returned_ids(first)
        replayed_message, replayed_conversation_id = returned_ids(second)
        require(
            (first_message, conversation_id)
            == (replayed_message, replayed_conversation_id),
            "concurrent same-payload retry did not return the original record",
        )
        replay_count = run_psql(
            f"""
select count(*)::text
from public.direct_messages
where sender_id = '{sender_id}'
  and client_message_id = '{replay_key}';
"""
        ).stdout.strip()
        require(replay_count == "1", f"retry created {replay_count} messages")
        print("PASS concurrent same-key retry: original message returned once")

        conflict_first_sql = transaction(
            send_statement(
                sender_id, recipient_id, conflict_key, "Original conflict payload"
            )
            + f"select pg_catalog.pg_sleep({SLEEP_SECONDS});"
        )
        conflict_second_sql = transaction(
            send_statement(
                sender_id, recipient_id, conflict_key, "Changed conflict payload"
            )
        )
        first, second, wait_seconds = run_blocked_race(
            conflict_first_sql, conflict_second_sql
        )
        require(first.returncode == 0, "original conflict-key send failed")
        require(second.returncode != 0, "different-payload retry unexpectedly succeeded")
        require(wait_seconds >= 1, "different-payload retry did not contend")
        require(
            "Client message ID was reused with a different payload" in second.stderr,
            f"unexpected conflict error: {second.stderr.strip()}",
        )
        conflict_state = run_psql(
            f"""
select count(*)::text || ',' ||
       (select body from public.direct_messages
        where sender_id = '{sender_id}' and client_message_id = '{conflict_key}')
from public.direct_messages
where sender_id = '{sender_id}' and client_message_id = '{conflict_key}';
"""
        ).stdout.strip()
        require(
            conflict_state == "1,Original conflict payload",
            f"changed-payload retry altered the original message: {conflict_state!r}",
        )
        print("PASS concurrent changed-payload retry: conflict preserves original")
    finally:
        cleanup = run_psql(cleanup_sql, check=False)
        if cleanup.returncode:
            print(f"Cleanup warning: {cleanup.stderr or cleanup.stdout}")


if __name__ == "__main__":
    main()
