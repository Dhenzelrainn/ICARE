-- Lists the applications that can still receive documents, so nobody types a reference.
-- The caller has verified either the guardian's email or the Teacher's session.
create function public.list_enrollment_follow_ups(
    p_email text default null, p_actor_id uuid default null,
    p_child_name text default null, p_birth_date date default null
)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
    select jsonb_build_object('applications', coalesce(jsonb_agg(
        row_data order by submitted_at desc, id), '[]'::jsonb))
    from (
        select a.id, a.submitted_at, jsonb_build_object(
            'reference', a.reference,
            'child_name', concat_ws(' ', a.child_first_name, a.child_middle_name,
                a.child_last_name, a.child_suffix),
            'birth_date', a.child_birth_date,
            'guardian_name', a.guardian_name,
            'missing_documents', (
                select count(*)
                from jsonb_array_elements(public.enrollment_document_states(a.id)) as d
                where d ->> 'state' in ('missing', 'returned')
            )
        ) as row_data
        from public.enrollment_applications as a
        where a.status = 'Pending Review'
          and case
              when p_actor_id is null then a.guardian_email = lower(btrim(p_email))
              else a.child_birth_date = p_birth_date
                  -- Single letters alone would match almost every child.
                  and p_child_name ~ '\S{2}'
                  -- strpos, so % and _ are plain characters.
                  and not exists (
                      select 1
                      from regexp_split_to_table(lower(btrim(p_child_name)), '\s+') as word
                      where strpos(lower(concat_ws(' ', a.child_first_name, a.child_middle_name,
                          a.child_last_name, a.child_suffix)), word) = 0
                  )
                  and exists (
                      select 1 from public.profiles as p
                      where p.id = p_actor_id and p.role = 'Teacher' and p.status = 'active'
                        and p.daycare_id = a.daycare_id
                  )
          end
        order by a.submitted_at desc, a.id
        limit 20
    ) as matches
$function$;

revoke all on function public.list_enrollment_follow_ups(text, uuid, text, date)
    from public, anon, authenticated, service_role;
grant execute on function public.list_enrollment_follow_ups(text, uuid, text, date) to service_role;
