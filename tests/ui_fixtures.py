"""Test-only contexts for rendering templates without invoking application routes."""

from types import SimpleNamespace

from flask import render_template, session

from app import app as flask_app


flask_app.config.update(TESTING=True)


def render_with_fixture(template_name, context=None, flash_messages=()):
    """Render a template in a request context; no endpoint handler is called."""
    with flask_app.test_request_context("/"):
        if flash_messages:
            session["_flashes"] = list(flash_messages)
        return render_template(template_name, **(context or {}))


ROLE_TEMPLATE_FIXTURES = (
    (
        "ADMIN/admin_base.html",
        {
            "admin": {"first_name": "Mia", "surname": "Santos"},
            "details": {"profile_image": None},
        },
    ),
    ("TEACHER/teacher_Base.html", {}),
    ("SUPERADMIN/superadmin_base.html", {}),
)

ADMIN_DASHBOARD_FIXTURE = {
    "admin": SimpleNamespace(first_name="Mia", surname="Santos"),
    "details": SimpleNamespace(profile_image=None),
    "total_teachers": 3,
    "total_students": 24,
    "total_activities": 8,
    "request": SimpleNamespace(endpoint="admin_dashboard"),
}

STUDENT_FIXTURE = {
    "first_name": "Ava",
    "last_name": "Reyes",
}
