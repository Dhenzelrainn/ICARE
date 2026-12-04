import os
import re

from flask import current_app, g, render_template
from jinja2.utils import htmlsafe_json_dumps
from markupsafe import escape

from core.auth import issue_csrf_token


def _append_json_script(document, element_id, value):
    """Add escaped JSON data before </body>, or return None without one."""
    payload = htmlsafe_json_dumps(value, dumps=current_app.json.dumps)
    script = f'<script id="{element_id}" type="application/json">{payload}</script>'
    document, count = re.subn(
        r"</body>",
        lambda _: f"{script}</body>",
        document,
        count=1,
        flags=re.IGNORECASE,
    )
    return document if count == 1 else None


def _react_page_response(
    title,
    preview_data=None,
    login_messages=None,
    *,
    page_data=None,
    body_class="superadmin-portal role-shell",
    status=200,
):
    g.is_react_page_response = True
    is_login_page = login_messages is not None
    if current_app.config["APP_ENV"] == "production":
        index_path = os.path.join(
            current_app.config["FRONTEND_DIST_DIR"],
            "index.html",
        )
        try:
            with open(index_path, encoding="utf-8") as index_file:
                document = index_file.read()
        except OSError:
            return "Frontend application is unavailable.", 503

        title_match = re.search(
            r"<title>.*?</title>",
            document,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if title_match is None or re.search(
            r"</head>",
            document,
            flags=re.IGNORECASE,
        ) is None:
            return "Frontend application is unavailable.", 503
        document = re.sub(
            r"<title>.*?</title>",
            f"<title>{escape(title)}</title>",
            document,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
        csrf_meta = (
            '<meta name="csrf-token" content="'
            f'{escape(issue_csrf_token())}">'
        )
        document = re.sub(
            r"</head>",
            f"{csrf_meta}</head>",
            document,
            count=1,
            flags=re.IGNORECASE,
        )
        rendered_body_class = "login-page" if is_login_page else body_class
        document, body_count = re.subn(
            r"<body\b[^>]*>",
            f'<body class="{escape(rendered_body_class)}">',
            document,
            count=1,
            flags=re.IGNORECASE,
        )
        if body_count != 1:
            return "Frontend application is unavailable.", 503

        if is_login_page:
            login_assets = (
                '<meta name="theme-color" content="#0b2c80">'
                '<link rel="preload" href="/static/fonts/fredoka-latin.woff2" '
                'as="font" type="font/woff2" crossorigin>'
                '<link rel="preload" href="/static/fonts/inter-latin-wght-normal.woff2" '
                'as="font" type="font/woff2" crossorigin>'
                '<link rel="stylesheet" href="/static/css/login.css">'
            )
            document = re.sub(
                r"</head>",
                f"{login_assets}</head>",
                document,
                count=1,
                flags=re.IGNORECASE,
            )
            document = _append_json_script(
                document, "icare-login-messages", login_messages
            )
            if document is None:
                return "Frontend application is unavailable.", 503
        # preview_data holds fixtures and never reaches a production document.
        if page_data is not None:
            document = _append_json_script(
                document, "icare-preview-data", page_data
            )
            if document is None:
                return "Frontend application is unavailable.", 503
        return document, status, {"Content-Type": "text/html; charset=utf-8"}

    host_context = {
        "title": title,
        "vite_dev_origin": current_app.config["VITE_DEV_SERVER_ORIGIN"].rstrip("/"),
        "body_class": "login-page" if is_login_page else body_class,
    }
    host_document = render_template(
        "react_host.html",
        **host_context,
        preview_data=preview_data if page_data is None else page_data,
        login_messages=login_messages,
    )
    if status == 200:
        return host_document
    return host_document, status
