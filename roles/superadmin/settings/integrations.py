import threading
from concurrent.futures import ThreadPoolExecutor, wait

import httpx
import redis
from flask import current_app, request
from redis.backoff import NoBackoff
from redis.retry import Retry

from core.api_response import api_response as _response
from core.app_config import RuntimeSettings


PROBE_DEADLINE_SECONDS = 2

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="integration-probe")
_inflight = {}
_inflight_lock = threading.Lock()


def _probe_supabase(settings):
    # Auth reachability only; the local gateway needs no key, so none is sent.
    response = httpx.get(
        settings.supabase_url.rstrip("/") + "/auth/v1/health",
        timeout=PROBE_DEADLINE_SECONDS,
        follow_redirects=False,
    )
    return response.status_code == 200 and response.json().get("name") == "GoTrue"


def _probe_redis(settings):
    # A separate client keeps these limits off the shared session client.
    client = redis.from_url(
        settings.redis_url,
        socket_connect_timeout=PROBE_DEADLINE_SECONDS,
        socket_timeout=PROBE_DEADLINE_SECONDS,
        retry=Retry(NoBackoff(), 0),
    )
    try:
        return bool(client.ping())
    finally:
        client.close()


def _submit(name, probe, settings):
    # One probe per service at a time, so a stalled one cannot pile up work.
    with _inflight_lock:
        future = _inflight.get(name)
        if future is None or future.done():
            future = _inflight[name] = _executor.submit(probe, settings)
        return future


def read_integration_statuses(settings):
    statuses = {"supabase": "not_configured", "redis": "not_configured"}
    futures = {}
    if settings.supabase_configured:
        futures["supabase"] = _submit("supabase", _probe_supabase, settings)
    if settings.redis_url:
        futures["redis"] = _submit("redis", _probe_redis, settings)

    done, _ = wait(futures.values(), timeout=PROBE_DEADLINE_SECONDS)
    for name, future in futures.items():
        healthy = (
            future in done
            and future.exception() is None
            and future.result()
        )
        statuses[name] = "healthy" if healthy else "unavailable"
        if not healthy:
            # Fixed identifier only: exception text can carry URLs.
            current_app.logger.warning("Integration probe failed: %s", name)
    return {name: {"status": status} for name, status in statuses.items()}


def register_superadmin_integration_status_routes(app):
    path = "/api/superadmin/settings/integrations"

    @app.after_request
    def prevent_integration_status_caching(response):
        if request.path == path:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get(path)
    def superadmin_integration_status_api():
        if request.args:
            return _response(
                error="The request contains unsupported query parameters.",
                status=400,
            )

        settings = current_app.extensions.get("icare_runtime_settings")
        if not isinstance(settings, RuntimeSettings):
            return _response(
                error="Integration status is unavailable right now.",
                status=503,
            )
        return _response(data=read_integration_statuses(settings))
