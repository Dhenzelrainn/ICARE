"""Stop a slow request from writing back a session that has since ended."""


def discard_ended_sessions(interface):
    """Skip saving when login or logout retired the session mid-request.

    Without this, a request still running during logout restores the old
    session cookie and CSRF token, and the next login is rejected as expired.
    """
    open_session = interface.open_session
    save_session = interface.save_session

    def open_and_remember(app, request):
        session = open_session(app, request)
        # Only a session read from storage can later turn out to be retired.
        session.loaded_sid = session.sid if session else None
        return session

    def save_unless_ended(app, session, response):
        if getattr(session, "loaded_sid", None) == session.sid:
            store_id = interface._get_store_id(session.sid)
            if interface._retrieve_session_data(store_id) is None:
                return
        save_session(app, session, response)

    interface.open_session = open_and_remember
    interface.save_session = save_unless_ended
