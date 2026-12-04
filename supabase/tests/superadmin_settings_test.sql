begin;
select plan(9);

select ok(
    to_regclass('public.app_settings') is not null,
    'the durable settings table exists'
);

select is(
    (
        select count(*)::integer
        from public.app_settings
    ),
    1,
    'only the registered V1 setting is stored'
);

select is(
    (
        select setting_key || ':' || active_days::text
        from public.app_settings
        where setting_key = 'settings_audit.retention_days'
    ),
    'settings_audit.retention_days:365',
    'audit retention is seeded with its feature-owned default'
);

select ok(
    (
        select count(*) = 5 and bool_and(relation.relrowsecurity)
        from pg_class as relation
        join pg_namespace as schema
          on schema.oid = relation.relnamespace
        where schema.nspname = 'public'
          and relation.relname = any (array[
              'app_settings',
              'settings_audit_mutations',
              'settings_audit_events',
              'settings_audit_investigation_holds',
              'settings_audit_cleanup_runs'
          ])
    ),
    'RLS is enabled on every Settings and audit table'
);

select ok(
    not exists (
        select 1
        from pg_class as relation
        join pg_namespace as schema
          on schema.oid = relation.relnamespace
        cross join (values ('anon'), ('authenticated')) as browser_role(role_name)
        cross join (values
            ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE'),
            ('TRUNCATE'), ('REFERENCES'), ('TRIGGER'), ('MAINTAIN')
        ) as privilege(privilege_name)
        where schema.nspname = 'public'
          and relation.relname = any (array[
              'app_settings',
              'settings_audit_mutations',
              'settings_audit_events',
              'settings_audit_investigation_holds',
              'settings_audit_cleanup_runs'
          ])
          and has_table_privilege(
              browser_role.role_name,
              relation.oid,
              privilege.privilege_name
          )
    ),
    'anon and authenticated have no direct Settings or audit table privileges'
);

select ok(
    not exists (
        select 1
        from pg_class as relation
        join pg_namespace as schema
          on schema.oid = relation.relnamespace
        cross join (values
            ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE'),
            ('TRUNCATE'), ('REFERENCES'), ('TRIGGER'), ('MAINTAIN')
        ) as privilege(privilege_name)
        where schema.nspname = 'public'
          and relation.relname = any (array[
              'app_settings',
              'settings_audit_mutations',
              'settings_audit_events',
              'settings_audit_investigation_holds',
              'settings_audit_cleanup_runs'
          ])
          and has_table_privilege(
              'service_role',
              relation.oid,
              privilege.privilege_name
          )
    )
    and not has_sequence_privilege(
        'service_role',
        'public.settings_audit_cleanup_runs_id_seq',
        'USAGE'
    )
    and not has_sequence_privilege(
        'service_role',
        'public.settings_audit_cleanup_runs_id_seq',
        'SELECT'
    ),
    'the Flask service role has no direct table or cleanup-sequence access'
);

select ok(
    has_function_privilege(
        'service_role',
        'public.get_settings_audit_retention(uuid)',
        'EXECUTE'
    )
    and has_function_privilege(
        'service_role',
        'public.preview_settings_audit_retention(uuid,numeric)',
        'EXECUTE'
    )
    and has_function_privilege(
        'service_role',
        'public.apply_settings_audit_retention(uuid,numeric,bigint,uuid,text,jsonb)',
        'EXECUTE'
    )
    and not has_function_privilege(
        'service_role',
        'public.cleanup_settings_audit_retention()',
        'EXECUTE'
    )
    and has_function_privilege(
        'postgres',
        'public.cleanup_settings_audit_retention()',
        'EXECUTE'
    ),
    'Flask can invoke policy/mutation RPCs but not the cleanup job'
);

select throws_ok(
    $$insert into public.app_settings (setting_key, active_days)
      values ('security.session_timeout', 365)$$,
    '23514',
    null,
    'unregistered setting keys are rejected by Postgres'
);

select throws_ok(
    $$update public.app_settings
      set active_days = 179
      where setting_key = 'settings_audit.retention_days'$$,
    '23514',
    null,
    'values outside the feature-owned range are rejected by Postgres'
);

select * from finish();
rollback;
