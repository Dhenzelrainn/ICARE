import json
import re
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

from app import _react_page_response, super_admin_admin_registration
from app import app as flask_app

class TemplateFixtureTests(unittest.TestCase):
    def test_superadmin_dashboard_styles_reflow_charts_and_activity_feed(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/superadmin.css")
            try:
                stylesheet = response.get_data(as_text=True)
            finally:
                response.close()
            app_styles_response = client.get("/static/css/app.css")
            try:
                app_stylesheet = app_styles_response.get_data(as_text=True)
            finally:
                app_styles_response.close()

        self.assertIn(".superadmin-portal .dashboard-metrics", stylesheet)
        self.assertIn(".superadmin-portal .dashboard-chart-grid", stylesheet)
        self.assertIn(".superadmin-dashboard .enrollment-line-chart", stylesheet)
        self.assertIn(".superadmin-portal .attendance-layout", stylesheet)
        self.assertIn(".superadmin-dashboard .dashboard-chart--attendance", stylesheet)
        self.assertIn(".superadmin-dashboard .activity-feed__item", stylesheet)
        self.assertIn(".superadmin-dashboard .class-count-chart__row", stylesheet)
        self.assertIn("--dashboard-canvas: var(--color-surface)", stylesheet)
        dashboard_page_rules = stylesheet.split(
            ".superadmin-dashboard .superadmin-page {", 1
        )[1].split("}", 1)[0]
        self.assertIn("max-width: none", dashboard_page_rules)
        self.assertIn("margin-inline: 0", dashboard_page_rules)
        dashboard_welcome_rules = stylesheet.split(
            ".superadmin-dashboard .dashboard-welcome {", 1
        )[1].split("}", 1)[0]
        self.assertIn("background: var(--color-info-surface)", dashboard_welcome_rules)
        self.assertNotIn("background-image:", dashboard_welcome_rules)
        self.assertNotIn("superadmin%20header%20background.png", dashboard_welcome_rules)
        self.assertNotIn("linear-gradient", dashboard_welcome_rules)
        self.assertNotIn("background-position:", dashboard_welcome_rules)
        self.assertNotIn("background-size:", dashboard_welcome_rules)
        welcome_heading_rules = stylesheet.split(
            ".superadmin-dashboard .dashboard-welcome h1 {", 1
        )[1].split("}", 1)[0]
        self.assertIn("color: var(--color-ink)", welcome_heading_rules)
        self.assertIn('font-family: "Fredoka", var(--font-family)', welcome_heading_rules)
        self.assertIn(
            "font-size: clamp(1.75rem, 1.45rem + 1vw, 2.25rem)",
            welcome_heading_rules,
        )
        self.assertIn("font-weight: 600", welcome_heading_rules)
        self.assertIn("line-height: 1.15", welcome_heading_rules)
        welcome_copy_rules = stylesheet.split(
            ".superadmin-dashboard .dashboard-welcome > div > p {", 1
        )[1].split("}", 1)[0]
        self.assertIn("color: var(--color-muted)", welcome_copy_rules)
        mobile_welcome_rules = stylesheet.rsplit(
            "@media (max-width: 768px)", 1
        )[1].split("@media (max-width: 520px)", 1)[0]
        self.assertIn("align-items: flex-start", mobile_welcome_rules)
        self.assertIn("flex-direction: column", mobile_welcome_rules)
        dashboard_body_rules = stylesheet.split(
            "body.superadmin-dashboard {", 1
        )[1].split("}", 1)[0]
        self.assertIn("min-width: 0", dashboard_body_rules)
        self.assertIn("--dashboard-control-border: #7f8c96", stylesheet)
        self.assertEqual(
            stylesheet.count("border: 1px solid var(--dashboard-control-border);"),
            1,
        )
        toolbar_tools_rules = stylesheet.split(
            ".superadmin-dashboard .dashboard-toolbar__tools {", 1
        )[1].split("}", 1)[0]
        self.assertIn("align-items: flex-end", toolbar_tools_rules)
        notification_summary_rules = stylesheet.split(
            ".superadmin-dashboard .dashboard-notifications summary {", 1
        )[1].split("}", 1)[0]
        self.assertIn("border: 0", notification_summary_rules)
        self.assertIn("background: transparent", notification_summary_rules)
        self.assertIn(
            ":is(.role-shell, .superadmin-portal) .sidebar.collapsed",
            stylesheet,
        )
        self.assertIn("--sidebar-rail-width: 76px", stylesheet)
        self.assertIn("margin-left: var(--sidebar-rail-width)", stylesheet)
        self.assertIn('grid-template-areas: "brand toggle";', stylesheet)
        self.assertIn("min-height: 8.5rem", stylesheet)
        self.assertIn("font-size: 1.25rem", stylesheet)
        self.assertIn("font-size: var(--font-size-md)", stylesheet)
        self.assertIn("font-family: var(--font-family)", stylesheet)
        self.assertIn("-webkit-text-stroke: 0.5px currentColor", stylesheet)
        self.assertIn(
            "padding: var(--space-6) var(--space-4)",
            stylesheet,
        )
        self.assertIn("padding: 4rem 1rem var(--space-6)", stylesheet)
        toggle_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .toggle-btn,\n"
            ":is(.role-shell, .superadmin-portal) .floating-btn {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("min-width: 44px", toggle_rules)
        self.assertIn("border: 0", toggle_rules)
        self.assertIn("background: transparent", toggle_rules)
        sidebar_link_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .sidebar-nav "
            ":is(.nav-link, .role-sidebar-link) {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("font-weight: 600", sidebar_link_rules)
        self.assertNotIn(".superadmin-portal .sidebar-role", stylesheet)
        sidebar_font_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .nav-section-label,\n"
            ":is(.role-shell, .superadmin-portal) .sidebar-nav "
            ":is(.nav-link, .role-sidebar-link),\n"
            ":is(.role-shell, .superadmin-portal) .sidebar-footer "
            ":is(.nav-link, .role-sidebar-link) {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("font-family: var(--font-family)", sidebar_font_rules)
        self.assertNotIn('font-family: "Fredoka"', sidebar_font_rules)
        self.assertNotIn(
            ".superadmin-dashboard .sidebar-nav .nav-link", stylesheet
        )
        section_label_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .nav-section-label {", 1
        )[1].split("}", 1)[0]
        self.assertIn("font-size: var(--font-size-sm)", section_label_rules)
        self.assertIn("font-weight: 700", section_label_rules)
        self.assertIn("--color-surface-hover: #e8f0fa", app_stylesheet)
        sidebar_hover_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .sidebar-nav "
            ":is(.nav-link, .role-sidebar-link):hover,\n"
            ":is(.role-shell, .superadmin-portal) .sidebar-footer "
            ":is(.nav-link, .role-sidebar-link):hover {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("background: var(--color-surface-hover)", sidebar_hover_rules)
        self.assertIn("color: var(--color-primary)", sidebar_hover_rules)
        sidebar_hover_icon_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .sidebar-nav "
            ":is(.nav-link, .role-sidebar-link):hover:not(.active):not([aria-current=\"page\"]):not([data-active]) i,\n"
            ":is(.role-shell, .superadmin-portal) .sidebar-footer "
            ":is(.nav-link, .role-sidebar-link):hover:not(.active):not([aria-current=\"page\"]):not([data-active]) i {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("color: var(--color-primary)", sidebar_hover_icon_rules)
        footer_rules = stylesheet.rsplit(
            ":is(.role-shell, .superadmin-portal) .sidebar-footer "
            ":is(.nav-link, .role-sidebar-link) {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("display: flex", footer_rules)
        self.assertIn("align-items: center", footer_rules)
        self.assertIn("font-weight: 600", footer_rules)
        active_link_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .sidebar-nav .nav-link.active,\n"
            ':is(.role-shell, .superadmin-portal) .sidebar-nav .nav-link[aria-current="page"],\n'
            ":is(.role-shell, .superadmin-portal) .sidebar-nav .role-sidebar-link[data-active],\n"
            ':is(.role-shell, .superadmin-portal) .sidebar-nav .role-sidebar-link[aria-current="page"],\n'
            ":is(.role-shell, .superadmin-portal) .sidebar-footer .nav-link.active,\n"
            ':is(.role-shell, .superadmin-portal) .sidebar-footer .nav-link[aria-current="page"],\n'
            ":is(.role-shell, .superadmin-portal) .sidebar-footer .role-sidebar-link[data-active],\n"
            ':is(.role-shell, .superadmin-portal) .sidebar-footer .role-sidebar-link[aria-current="page"] {',
            1,
        )[1].split("}", 1)[0]
        self.assertIn("font-weight: 700", active_link_rules)
        self.assertIn("background: #eff6ff", active_link_rules)
        self.assertIn("box-shadow: inset 3px 0 0 #3a82fc", active_link_rules)
        icon_rules = stylesheet.split(
            ":is(.role-shell, .superadmin-portal) .sidebar-nav "
            ":is(.nav-link, .role-sidebar-link) i,\n"
            ":is(.role-shell, .superadmin-portal) .sidebar-footer "
            ":is(.nav-link, .role-sidebar-link) i {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("color: var(--color-primary)", icon_rules)
        metric_rules = stylesheet.split(
            ".superadmin-portal .dashboard-metrics {", 1
        )[1].split("}", 1)[0]
        self.assertIn("gap: var(--space-4)", metric_rules)
        self.assertIn("margin-bottom: var(--space-6)", metric_rules)
        attendance_legend_rules = stylesheet.split(
            ".superadmin-portal .attendance-legend li {", 1
        )[1].split("}", 1)[0]
        self.assertIn(
            "grid-template-columns: 0.75rem max-content max-content",
            attendance_legend_rules,
        )
        self.assertIn("justify-content: start", attendance_legend_rules)
        self.assertIn("--color-attendance-present: #3fc249", stylesheet)
        self.assertIn("--color-attendance-late: #fdc003", stylesheet)
        outline_rules = stylesheet.split(
            ".superadmin-portal .attendance-donut__segment-outline {", 1
        )[1].split("}", 1)[0]
        self.assertIn("stroke: var(--color-ink)", outline_rules)
        self.assertIn("stroke-width: 18", outline_rules)
        page_rules = stylesheet.split(
            ".superadmin-portal .superadmin-page {", 1
        )[1].split("}", 1)[0]
        self.assertIn("width: 100%", page_rules)
        self.assertIn("margin-inline: 0", page_rules)
        activity_row_rules = stylesheet.split(
            ".superadmin-dashboard .activity-feed__item {",
            1,
        )[1].split("}", 1)[0]
        self.assertIn("min-height: 4.5rem", activity_row_rules)
        compact_attendance_rules = stylesheet.split(
            "@media (max-width: 360px)", 1
        )[1]
        self.assertIn(".superadmin-portal .attendance-layout", compact_attendance_rules)
        self.assertIn("grid-template-columns: minmax(0, 1fr)", compact_attendance_rules)
        self.assertIn("@media (max-width: 768px)", stylesheet)
        mobile_metric_rules = stylesheet.rsplit(
            "@media (max-width: 520px)", 1
        )[1].split("@media (max-width: 360px)", 1)[0]
        self.assertIn(
            "grid-template-columns: repeat(2, minmax(0, 1fr))",
            mobile_metric_rules,
        )
        compact_metric_rules = stylesheet.split(
            "@media (max-width: 360px)", 1
        )[1]
        self.assertIn(".superadmin-dashboard .dashboard-metrics", compact_metric_rules)
        self.assertIn("grid-template-columns: minmax(0, 1fr)", compact_metric_rules)
        self.assertIn(
            "@media (min-width: 769px) and (max-width: 1100px)",
            stylesheet,
        )
        self.assertIn("@media (min-width: 769px)", stylesheet)

    def test_superadmin_registration_get_renders_without_database_reads(self):
        with flask_app.test_request_context("/super_admin/admins/register"):
            html = super_admin_admin_registration()

        self.assertIsInstance(html, str)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn('href="/static/css/superadmin-register-admin.css"', html)
        self.assertIn("/src/main.jsx", html)
        self.assertNotIn('id="registration-preview-form"', html)

    def test_development_login_host_preserves_its_document_contract(self):
        with patch.dict(flask_app.config, {"APP_ENV": "development"}):
            with flask_app.test_request_context("/login"):
                html = _react_page_response(
                    "iCare Daycare | Login",
                    login_messages=[("error", "</script> unavailable")],
                )

        self.assertIn("<title>iCare Daycare | Login</title>", html)
        self.assertIn('class="login-document"', html)
        self.assertIn('<body class="login-page">', html)
        self.assertIn('href="/static/css/login.css"', html)
        self.assertNotIn('href="/static/css/superadmin.css"', html)
        self.assertIn('name="csrf-token"', html)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn("login-noscript", html)
        self.assertIn('id="icare-login-messages"', html)
        self.assertNotIn("</script> unavailable", html)
        self.assertIn("/src/main.jsx", html)

    def test_shared_stylesheet_is_available_from_flask_static_route(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/app.css")
            try:
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"--color-brand: #1e90ff", response.data)
            finally:
                response.close()

    def test_shared_font_stylesheet_serves_local_inter_and_fredoka(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/fonts.css")
            try:
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'font-family: "Inter"', response.data)
                self.assertIn(b'font-family: "Fredoka"', response.data)
                self.assertIn(b"inter-latin-wght-normal.woff2", response.data)
                self.assertIn(b"fredoka-latin.woff2", response.data)
                self.assertIn(b"h1,", response.data)
                self.assertIn(b"h6 {", response.data)
            finally:
                response.close()

    def test_production_login_uses_only_local_global_fonts(self):
        frontend_document = (
            '<!doctype html><html><head><title>iCare</title>'
            '<link rel="stylesheet" href="/static/css/fonts.css">'
            "</head><body><div id=\"root\"></div></body></html>"
        )

        with flask_app.test_request_context("/login"):
            with patch.dict(flask_app.config, {"APP_ENV": "production"}):
                with patch(
                    "builtins.open",
                    mock_open(read_data=frontend_document),
                ):
                    html, status, _headers = _react_page_response(
                        "iCare Daycare | Login",
                        login_messages=[],
                    )

        self.assertEqual(status, 200)
        self.assertIn('href="/static/css/fonts.css"', html)
        self.assertIn(
            'href="/static/fonts/inter-latin-wght-normal.woff2"',
            html,
        )
        self.assertIn('href="/static/fonts/fredoka-latin.woff2"', html)
        self.assertNotIn("poppins-", html.lower())

    def test_form_controls_keep_visible_keyboard_focus_with_bootstrap_loaded(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/app.css")
            try:
                self.assertIn(b".form-control:focus-visible", response.data)
                self.assertIn(b"outline: 3px solid var(--color-focus)", response.data)
            finally:
                response.close()

    def test_legacy_stylesheet_preserves_layouts_with_responsive_focus_support(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/legacy-overrides.css")
            try:
                self.assertEqual(response.status_code, 200)
                self.assertIn(b".student-dashboard .navbar", response.data)
                self.assertIn(b"min-width: 0", response.data)
                self.assertIn(b"width: min(40vw, 13.75rem)", response.data)
                self.assertIn(b"student-dashboard-document", response.data)
                self.assertIn(b"prefers-reduced-motion", response.data)
            finally:
                response.close()

    def test_login_stylesheet_has_responsive_layout_and_accessible_focus(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/login.css")
            try:
                self.assertEqual(response.status_code, 200)
                self.assertIn(b".login-layout", response.data)
                self.assertIn(b"@media (max-width: 54rem)", response.data)
                self.assertIn(b":focus-visible", response.data)
                self.assertIn(b"outline: 3px solid var(--login-focus)", response.data)
                self.assertIn(b'input[type="password"]::-ms-reveal', response.data)
                self.assertIn(
                    b'.password-toggle[aria-pressed="true"] .password-eye-slash',
                    response.data,
                )
                self.assertIn(b"prefers-reduced-motion", response.data)
                self.assertIn(b'font-family: "Fredoka"', response.data)
                self.assertIn(b'font-family: "Inter"', response.data)
                self.assertNotIn(b"Poppins", response.data)
                self.assertNotIn(b"fonts.googleapis.com", response.data)
                self.assertIn(b"--login-action: #0b4fce", response.data)
                self.assertIn(b"--login-action-hover: #083c9e", response.data)
                self.assertIn(b"--login-field-border: #8492a6", response.data)
                self.assertIn(b"rgb(252 62 61 / 48%)", response.data)
                self.assertIn(b"rgb(63 194 73 / 60%)", response.data)
                self.assertIn(b"rgb(253 192 3 / 72%)", response.data)
                self.assertIn(b"rgb(58 130 252 / 52%)", response.data)
                self.assertIn(b"rgb(0 174 159 / 58%)", response.data)
                self.assertIn(b"rgb(158 54 177 / 62%)", response.data)
                self.assertIn(b"at 50% 102%", response.data)
                self.assertIn(
                    b"background-blend-mode: normal, screen, screen, screen, "
                    b"screen, screen, screen, screen, normal;",
                    response.data,
                )
                eyebrow_styles = (
                    response.data.split(b".brand-eyebrow {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(b"font-size: 1.1rem", eyebrow_styles)
                self.assertIn(b"text-align: center", eyebrow_styles)
                self.assertIn(b"transform: translateY(-0.25rem)", eyebrow_styles)
                logo_styles = (
                    response.data.split(b".brand-logo {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(b"width: min(100%, 34rem)", logo_styles)
                self.assertIn(b"margin-top: -1.5rem", logo_styles)
                self.assertIn(b"margin-bottom: 0", logo_styles)
                card_title_styles = (
                    response.data.split(b".login-card__header h1 {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(b'font-family: "Fredoka"', card_title_styles)
                self.assertIn(
                    b"linear-gradient(135deg, #15449f 0%, #0b2c80 55%, #071d59 100%)",
                    response.data,
                )
                self.assertNotIn(b".login-orb", response.data)
                self.assertNotIn(b".brand-spectrum", response.data)
                layout_styles = (
                    response.data.split(b".login-layout {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(
                    b"grid-template-columns: minmax(0, 1fr) minmax(0, 30rem)",
                    layout_styles,
                )
                self.assertIn(b"gap: clamp(3rem, 5vw, 4.5rem)", layout_styles)
                card_styles = (
                    response.data.split(b".login-card {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(b"border-radius: var(--login-card-radius)", card_styles)
                self.assertIn(b"rgb(2 11 38 / 42%)", card_styles)
                submit_styles = (
                    response.data.split(b".login-submit {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(b"background: var(--login-action)", submit_styles)
                self.assertIn(b"rgb(11 79 206 / 26%)", submit_styles)
                self.assertNotIn(b"linear-gradient", submit_styles)
                stripe_styles = (
                    response.data.split(b".login-stripe {", 1)[1]
                    .split(b"}", 1)[0]
                )
                self.assertIn(
                    b"grid-template-columns: repeat(5, minmax(0, 1fr))",
                    stripe_styles,
                )
                self.assertIn(
                    b"  .brand-eyebrow,\n"
                    b"  .brand-heading,\n"
                    b"  .brand-copy {\n"
                    b"    display: none;\n"
                    b"  }",
                    response.data,
                )
                for brand_color in (
                    b"--login-red: #fc3e3d",
                    b"--login-green: #3fc249",
                    b"--login-blue: #3a82fc",
                    b"--login-yellow: #fdc003",
                    b"--login-purple: #9e36b1",
                ):
                    self.assertIn(brand_color, response.data)
            finally:
                response.close()

    def test_admin_action_colors_keep_text_contrast_within_brand_palette(self):
        with flask_app.test_client() as client:
            response = client.get("/static/css/legacy-overrides.css")
            try:
                self.assertIn(b".admin-portal .btn-warning.text-white", response.data)
                self.assertIn(b"color: #17324d !important", response.data)
            finally:
                response.close()

    def test_teacher_create_route_stays_unavailable_without_database(self):
        response = flask_app.test_client().post("/save_teacher", data={})

        self.assertEqual(response.status_code, 503)

    def test_game_page_renders_without_calling_a_database_route(self):
        with patch.dict(flask_app.config, {"APP_ENV": "development"}):
            response = flask_app.test_client().get("/animals")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Animals | Choose Difficulty", html)
        self.assertIn('id="root"', html)
        self.assertIn('href="/static/css/fonts.css"', html)

    def test_student_sidebar_has_no_list_marker_and_allows_zoom_reflow(self):
        css = Path(
            flask_app.root_path,
            "static",
            "css",
            "student.css",
        ).read_text(encoding="utf-8")
        sidebar_list_rule = css.split(
            ".student-portal .sidebar-nav .nav {",
            1,
        )[1].split("}", 1)[0]
        student_body_rule = css.split(
            "body.student-portal {",
            1,
        )[1].split("}", 1)[0]

        self.assertRegex(sidebar_list_rule, r"list-style:\s*none;")
        self.assertRegex(sidebar_list_rule, r"padding:\s*0;")
        self.assertRegex(student_body_rule, r"min-width:\s*0;")
        self.assertRegex(
            css,
            r"\.student-portal \.student-topbar,\s*"
            r"\.student-portal \.student-page-header\s*\{"
            r"[^}]*flex-wrap:\s*wrap;",
        )

    def test_student_skip_link_has_minimum_target_padding(self):
        css = Path(
            flask_app.root_path,
            "static",
            "css",
            "student.css",
        ).read_text(encoding="utf-8")

        self.assertRegex(
            css,
            r"\.student-portal \.skip-link\s*\{"
            r"[^}]*padding-block:\s*var\(--space-3\);",
        )


if __name__ == "__main__":
    unittest.main()
