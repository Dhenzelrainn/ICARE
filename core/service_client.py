from supabase import ClientOptions, create_client


def service_client(settings):
    """Server-side Supabase client for the stores. Never expose it to a browser."""
    options = ClientOptions(
        auto_refresh_token=False,
        persist_session=False,
        postgrest_client_timeout=5,
    )
    options.headers["Authorization"] = (
        f"Bearer {settings.supabase_auth_admin_jwt}"
    )
    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
        options=options,
    )
