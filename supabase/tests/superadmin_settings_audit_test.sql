begin;
select plan(5);

select ok(to_regclass('public.app_settings') is not null,
    'the registered settings table exists');
select ok(to_regclass('public.settings_audit_events') is not null,
    'the append-only Settings event table exists');
select ok(to_regclass('public.settings_audit_mutations') is not null,
    'the actor-scoped mutation receipt table exists');
select ok(to_regclass('public.settings_audit_investigation_holds') is not null,
    'the investigation-hold association table exists');
select ok(to_regclass('public.settings_audit_cleanup_runs') is not null,
    'the cleanup-run evidence table exists');

select * from finish();
rollback;
