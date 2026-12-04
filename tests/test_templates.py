import json
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import mock_open, patch

from app import _react_page_response, super_admin_admin_registration
from ui_fixtures import (
    ADMIN_DASHBOARD_FIXTURE,
    ROLE_TEMPLATE_FIXTURES,
    STUDENT_FIXTURE,
    flask_app,
    render_with_fixture,
)

TEACHER_FIXTURE = SimpleNamespace(
    id=7,
    first_name="Ana",
    middle_name="Maria",
    surname="Santos",
    position="Lead Teacher",
    status="Active",
    age=36,
    birth_date="1990-05-12",
    gender="Female",
    mobile_number="09123456789",
    email="ana@example.test",
    username="ana.santos",
    plain_password="fixture-only-sensitive-password",
    barangay="San Antonio",
    street_address="12 Sample Street",
    profile_image=None,
)


class TemplateFixtureTests(unittest.TestCase):
    def test_superadmin_shell_has_accessible_navigation_and_global_typography(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_base.html",
            {"request": SimpleNamespace(endpoint="super_admin_dashboard")},
        )

        self.assertIn('src="/static/icare-logo3.png"', html)
        self.assertIn('width="218" height="73"', html)
        self.assertIn('alt="iCare Daycare Management System"', html)
        with flask_app.test_client() as client:
            logo_response = client.get("/static/icare-logo3.png")
            try:
                self.assertEqual(logo_response.status_code, 200)
            finally:
                logo_response.close()
        self.assertLess(
            html.index('class="sidebar-brand"'),
            html.index('id="toggleSidebar"'),
        )
        self.assertNotIn('class="sidebar-role"', html)
        self.assertLess(
            html.index('id="toggleSidebar"'),
            html.index('class="sidebar-nav"'),
        )
        self.assertIn('<link rel="icon" href="data:,">', html)
        self.assertIn('href="/static/css/superadmin.css"', html)
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertIn("<aside", html)
        self.assertIn("<nav", html)
        self.assertIn("<footer", html)
        self.assertIn('class="bi bi-chevron-left"', html)
        self.assertIn('class="bi bi-chevron-right"', html)
        self.assertNotIn("bi bi-list", html)
        self.assertIn('aria-label="Open navigation"', html)
        self.assertIn('aria-label="Collapse navigation"', html)
        self.assertIn('"Expand navigation"', html)
        self.assertIn('"Close navigation"', html)
        self.assertIn('aria-label="Dashboard"', html)
        self.assertIn('aria-label="Logout"', html)
        self.assertIn(
            'sidebar.classList.toggle("collapsed", !isMobile && !desktopExpanded)',
            html,
        )
        self.assertIn(
            'main.classList.toggle("collapsed-sidebar", !isMobile && !desktopExpanded)',
            html,
        )
        self.assertIn("sidebar.inert = isMobile && !mobileOpen", html)
        self.assertIn("main.inert = mobileNavigation.matches && open", html)
        self.assertIn('event.key === "Tab"', html)
        self.assertIn('aria-current="page"', html)
        self.assertIn('aria-controls="sidebar"', html)
        self.assertIn('href="/super_admin/admins/register"', html)
        self.assertIn('action="/logout"', html)
        self.assertIn('method="post"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertNotIn("logo.png", html)

    def test_superadmin_sidebar_marks_the_current_link_for_each_route(self):
        cases = (
            ("super_admin_dashboard", "/super_admin/dashboard", "Dashboard"),
            ("superadmins_admins", "/super_admin/admins", "Admins"),
            ("superadmin_archived_admins", "/super_admin/admins", "Admins"),
            ("superadmin_view_admin", "/super_admin/admins", "Admins"),
            (
                "super_admin_admin_registration",
                "/super_admin/admins/register",
                "Register Admin",
            ),
            ("superadmin_teachers", "/super_admin/teachers", "Teachers"),
            ("superadmin_archived_teachers", "/super_admin/teachers", "Teachers"),
            ("superadmin_view_teacher", "/super_admin/teachers", "Teachers"),
            ("superadmin_students", "/super_admin/students", "Students"),
            ("superadmin_students_archived", "/super_admin/students", "Students"),
            ("superadmin_view_student", "/super_admin/students", "Students"),
            ("superadmin_gamified", "/super_admin/gamified", "Gamified"),
        )

        for endpoint, href, label in cases:
            with self.subTest(endpoint=endpoint):
                html = render_with_fixture(
                    "SUPERADMIN/superadmin_base.html",
                    {"request": SimpleNamespace(endpoint=endpoint)},
                )
                navigation = html.split(
                    '<nav class="sidebar-nav"', 1
                )[1].split("</nav>", 1)[0]
                active_links = [
                    anchor
                    for anchor in navigation.split("<a ")
                    if 'class="nav-link active"' in anchor
                ]

                self.assertEqual(len(active_links), 1)
                self.assertIn(f'href="{href}"', active_links[0])
                self.assertIn(f'aria-label="{label}"', active_links[0])
                self.assertIn('aria-current="page"', active_links[0])

    def test_superadmin_dashboard_uses_reference_layout_with_labeled_fixture_data(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_dashboard.html",
            {
                "dashboard_is_fixture_preview": True,
                "total_admins": 1,
                "total_teachers": 3,
                "total_students": 24,
                "total_activities": 8,
                "enrollment_history": [
                    {"month": "Jan", "count": 12},
                    {"month": "Feb", "count": 8},
                    {"month": "Mar", "count": 17},
                    {"month": "Apr", "count": 20},
                    {"month": "May", "count": 26},
                    {"month": "Jun", "count": 24},
                ],
                "attendance_data": {"present": 18, "absent": 3, "late": 1},
                "recent_activities": [
                    {
                        "kind": "enrollment",
                        "icon": "bi-person-plus",
                        "label": "Enrollment",
                        "details": "New student enrolled",
                        "time": "Preview sample, 9:42 AM",
                    },
                    {
                        "kind": "attendance",
                        "icon": "bi-calendar-check",
                        "label": "Attendance",
                        "details": "Teacher attendance recorded",
                        "time": "Preview sample, 8:15 AM",
                    },
                    {
                        "kind": "learning",
                        "icon": "bi-book",
                        "label": "Learning",
                        "details": "Activity progress updated",
                        "time": "Preview sample, yesterday",
                    },
                    {
                        "kind": "teacher",
                        "icon": "bi-person-plus",
                        "label": "Teacher",
                        "details": "Teacher profile added",
                        "time": "Preview sample, Monday",
                    },
                    {
                        "kind": "class",
                        "icon": "bi-people",
                        "label": "Class",
                        "details": "Class roster updated",
                        "time": "Preview sample, Friday",
                    },
                ],
                "student_class_counts": [
                    {"class": "Class A", "count": 8},
                    {"class": "Class B", "count": 6},
                    {"class": "Class C", "count": 5},
                    {"class": "Class D", "count": 5},
                ],
                "learning_leaderboard": [
                    {"student": "Sample learner 01", "score": 96},
                    {"student": "Sample learner 02", "score": 92},
                    {"student": "Sample learner 03", "score": 89},
                    {"student": "Sample learner 04", "score": 86},
                ],
                "request": SimpleNamespace(endpoint="super_admin_dashboard"),
            },
        )

        self.assertIn('aria-label="Breadcrumb"', html)
        self.assertIn("Super Admin Dashboard", html)
        self.assertIn('class="superadmin-portal superadmin-dashboard"', html)
        self.assertIn('href="/static/css/fonts.css"', html)
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertIn("Demo preview: sample values, not live records", html)
        self.assertEqual(html.count('class="dashboard-metric"'), 4)
        self.assertEqual(html.count("dashboard-chart dashboard-chart--"), 3)
        self.assertNotIn('class="metric-sparkline"', html)
        for label, value in (
            ("Admins", 1),
            ("Teachers", 3),
            ("Enrolled students", 24),
            ("Activities", 8),
        ):
            self.assertIn(label, html)
            self.assertIn(f">{value}</span>", html)
        self.assertIn("Student enrollment", html)
        self.assertIn('class="enrollment-line-chart"', html)
        for month in ("Jan", "Feb", "Mar", "Apr", "May", "Jun"):
            self.assertIn(month, html)
        self.assertIn("Attendance today", html)
        self.assertEqual(html.count('class="attendance-donut__divider"'), 3)
        for attendance_value in (18, 3, 1):
            self.assertIn(f">{attendance_value}</strong>", html)
        self.assertIn("Recent activity", html)
        self.assertIn("New student enrolled", html)
        self.assertIn("Teacher attendance recorded", html)
        self.assertIn("Activity progress updated", html)
        self.assertIn("Teacher profile added", html)
        self.assertIn("Class roster updated", html)
        self.assertEqual(html.count('class="activity-feed__item"'), 5)
        self.assertIn("Preview sample, 9:42 AM", html)
        self.assertIn("Students per class", html)
        for class_name, count in (
            ("Class A", 8),
            ("Class B", 6),
            ("Class C", 5),
            ("Class D", 5),
        ):
            self.assertIn(class_name, html)
            self.assertIn(f">{count} students</span>", html)
        self.assertIn("Learning leaderboard", html)
        self.assertEqual(html.count('class="leaderboard__item"'), 4)
        for learner, score in (
            ("Sample learner 01", 96),
            ("Sample learner 02", 92),
            ("Sample learner 03", 89),
            ("Sample learner 04", 86),
        ):
            self.assertIn(learner, html)
            self.assertIn(f">{score} pts</span>", html)
        self.assertIn(
            '<label class="dashboard-search__label" for="dashboard-search">Search dashboard</label>',
            html,
        )
        self.assertIn(
            '<div class="dashboard-account" role="group" aria-label="Current account">',
            html,
        )
        self.assertEqual(html.count("Sample count"), 4)
        self.assertNotIn("Fixture count", html)
        self.assertIn("Notifications", html)
        self.assertIn("Super Admin", html)
        self.assertNotIn("Records by section", html)
        self.assertNotIn("Register New Admin", html)
        self.assertNotIn('action="/super_admin/admins/add"', html)

    def test_superadmin_dashboard_shows_unavailable_states_without_fixture_context(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_dashboard.html",
            {"request": SimpleNamespace(endpoint="super_admin_dashboard")},
        )

        self.assertIn(
            "Live dashboard data is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Enrollment data is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Attendance data is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Live activity is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Class counts are unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Learning scores are unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertNotIn("Demo preview: sample values, not live records", html)

    def test_superadmin_dashboard_hides_fixture_values_outside_local_preview(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_dashboard.html",
            {
                "total_admins": 4,
                "total_teachers": 5,
                "total_students": 6,
                "total_activities": 7,
                "enrollment_history": [{"month": "Jan", "count": 99}],
                "attendance_data": {"present": 4, "absent": 1, "late": 0},
                "recent_activities": [
                    {
                        "icon": "bi-book",
                        "label": "Sample",
                        "details": "Preview-only event",
                        "time": "Preview sample",
                    }
                ],
                "student_class_counts": [{"class": "Class A", "count": 99}],
                "learning_leaderboard": [
                    {"student": "Sample learner 99", "score": 99}
                ],
                "request": SimpleNamespace(endpoint="super_admin_dashboard"),
            },
        )

        self.assertIn(
            "Live dashboard data is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Enrollment data is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Attendance data is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Live activity is unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Class counts are unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertIn(
            "Learning scores are unavailable pending review of Super Admin read permissions",
            html,
        )
        self.assertNotIn("Demo preview: sample values, not live records", html)
        self.assertNotIn(">99</span>", html)
        self.assertNotIn("Preview-only event", html)
        self.assertNotIn("Class A", html)
        self.assertNotIn("Sample learner 99", html)

    def test_superadmin_dashboard_supports_zero_fixture_counts(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_dashboard.html",
            {
                "dashboard_is_fixture_preview": True,
                "total_admins": 0,
                "total_teachers": 0,
                "total_students": 0,
                "total_activities": 0,
                "request": SimpleNamespace(endpoint="super_admin_dashboard"),
            },
        )

        self.assertEqual(html.count('class="dashboard-metric__value">0</span>'), 4)
        self.assertIn("Student enrollment", html)

    def test_superadmin_dashboard_renders_empty_attendance_sample_without_division(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_dashboard.html",
            {
                "dashboard_is_fixture_preview": True,
                "attendance_data": {"present": 0, "absent": 0, "late": 0},
                "request": SimpleNamespace(endpoint="super_admin_dashboard"),
            },
        )

        self.assertIn("Attendance today", html)
        self.assertEqual(html.count('stroke-dasharray="0 282.74"'), 6)
        self.assertEqual(
            html.count('class="attendance-donut__segment-outline"'),
            3,
        )
        self.assertIn("<strong>0</strong>", html)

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

    def test_superadmin_registration_page_uses_five_step_preview_without_writes(self):
        html = render_with_fixture(
            "SUPERADMIN/superadmin_register_admin.html",
            {"request": SimpleNamespace(endpoint="super_admin_admin_registration")},
        )

        self.assertIn("<title>Register admin | iCare</title>", html)
        self.assertIn("<h1>Register admin</h1>", html)
        self.assertIn("Super Admin", html)
        self.assertIn("Enter administrator details for a registration preview.", html)
        self.assertIn(
            "Preview mode — no account will be created.",
            html,
        )
        self.assertIn('data-preview-only="true"', html)
        self.assertIn('action="/super_admin/admins/add"', html)
        self.assertIn('id="registration-preview-form"', html)
        self.assertNotIn('class="registration-fields" disabled="disabled"', html)
        self.assertRegex(html, r'id="preview-registration"\s+type="button"')
        self.assertIn("Preview registration", html)
        self.assertIn('href="/super_admin/admins"', html)
        self.assertIn('href="/static/css/superadmin-register-admin.css"', html)
        self.assertIn('src="/static/js/superadmin-register-admin.js"', html)
        self.assertIn('data-barangays-url="/superadmin/api/barangays"', html)
        for step_id in range(1, 6):
            self.assertIn(f'id="registration-step-{step_id}"', html)
        for step_label in (
            "Personal details",
            "Address",
            "LGU / work details",
            "Account details",
            "Review",
        ):
            self.assertIn(step_label, html)
        for field_name in (
            "profile_image",
            "first_name",
            "middle_name",
            "surname",
            "birth_date",
            "age",
            "gender",
            "mobile",
            "email",
            "username",
            "password",
            "confirm_password",
            "barangay",
            "street",
        ):
            self.assertIn(f'name="{field_name}"', html)
        self.assertIn('pattern="[0-9]{11}"', html)
        self.assertIn("Enter 11 digits.", html)
        self.assertIn("Hidden for privacy", html)
        for unsupported_field in ("municipality", "office", "position", "daycare_id"):
            self.assertNotIn(f'name="{unsupported_field}"', html)
        self.assertIn('href="/super_admin/admins/register"', html)
        self.assertEqual(
            flask_app.test_client().post("/super_admin/admins/add", data={}).status_code,
            503,
        )

    def test_superadmin_registration_get_renders_without_database_reads(self):
        with flask_app.test_request_context("/super_admin/admins/register"):
            html = super_admin_admin_registration()

        self.assertIsInstance(html, str)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn('href="/static/css/superadmin-register-admin.css"', html)
        self.assertIn("/src/main.jsx", html)
        self.assertNotIn('id="registration-preview-form"', html)

    def test_shared_shell_renders_accessible_navigation_and_flash_message(self):
        html = render_with_fixture(
            "base.html",
            {
                "page_title": "Fixture page",
                "primary_nav_items": [
                    {"label": "Home", "href": "/fixture-home", "current": True}
                ],
            },
            flash_messages=(("info", "Fixture-only notice"),),
        )

        self.assertIn("<title>Fixture page</title>", html)
        self.assertIn('rel="icon"', html)
        self.assertIn('href="/static/css/app.css"', html)
        self.assertIn('href="#main-content"', html)
        self.assertIn('aria-current="page"', html)
        self.assertIn('role="status"', html)
        self.assertIn("Fixture-only notice", html)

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

    def test_error_flash_is_announced_as_an_alert(self):
        html = render_with_fixture(
            "base.html", flash_messages=(("error", "Unavailable"),)
        )

        self.assertIn('role="alert"', html)
        self.assertIn('aria-live="assertive"', html)
        self.assertIn("Unavailable", html)

    def test_existing_role_shells_render_from_test_contexts(self):
        for template_name, context in ROLE_TEMPLATE_FIXTURES:
            with self.subTest(template=template_name):
                html = render_with_fixture(template_name, context)
                self.assertIn("<html", html.lower())
                self.assertIn("</html>", html.lower())
                self.assertIn('action="/logout"', html)
                self.assertIn('method="post"', html)
                self.assertIn('name="csrf_token"', html)

    def test_admin_shell_keeps_original_sidebar_and_navigation_routes(self):
        html = render_with_fixture(
            "ADMIN/admin_base.html",
            {
                "admin": {"first_name": "Mia", "surname": "Santos"},
                "details": {"profile_image": None},
                "request": SimpleNamespace(endpoint="admin_dashboard"),
            },
        )

        self.assertIn('class="sidebar"', html)
        self.assertIn(".sidebar .nav-link {", html)
        self.assertIn(".sidebar .nav-link:hover {", html)
        self.assertNotIn("\n    .nav-link {", html)
        self.assertNotIn('/static/logo.png', html)
        self.assertNotIn('/static/uploads/default.png', html)
        self.assertIn('href="/static/css/app.css"', html)
        self.assertIn('href="/static/css/legacy-overrides.css"', html)
        self.assertIn('href="/admin_dashboard"', html)
        self.assertIn('href="/admin_teachers"', html)
        self.assertIn('href="/admin_students"', html)
        self.assertIn('aria-label="Hide navigation"', html)
        self.assertIn("matchMedia('(max-width: 768px)')", html)
        self.assertIn('href="/admin/profile"', html)
        self.assertIn('action="/logout"', html)
        self.assertIn('method="post"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertIn("Mia Santos", html)

    def test_admin_dashboard_renders_fixture_stats_and_quick_action_routes(self):
        html = render_with_fixture(
            "ADMIN/admin_dashboard.html", ADMIN_DASHBOARD_FIXTURE
        )

        self.assertIn("<h2", html)
        self.assertIn("Admin Dashboard", html)
        self.assertIn(">3</div>", html)
        self.assertIn(">24</div>", html)
        self.assertIn('href="/admin_students"', html)
        self.assertIn('href="/admin_teachers"', html)
        self.assertIn('href="/admin_activities"', html)

    def test_admin_activities_has_an_explicit_non_fake_empty_state(self):
        html = render_with_fixture("ADMIN/admin_activities.html")

        self.assertIn("<h1", html)
        self.assertIn("Activity history is not available", html)
        self.assertIn('role="status"', html)

    def test_admin_teacher_list_preserves_original_search_and_actions(self):
        html = render_with_fixture(
            "ADMIN/admin_teachers.html",
            {
                "request": SimpleNamespace(endpoint="admin_teachers"),
                "search_query": "ana",
                "teachers": [
                    SimpleNamespace(
                        id=7,
                        first_name="Ana",
                        surname="Santos",
                        position="Lead Teacher",
                        status="Active",
                    )
                ],
            },
        )

        self.assertIn("<h2", html)
        self.assertIn('id="searchTeacher"', html)
        self.assertIn('value="ana"', html)
        self.assertIn("Ana Santos", html)
        self.assertIn('href="/view_teacher/7"', html)
        self.assertIn('href="/edit_teacher/7"', html)
        self.assertIn('href="/archive_teacher/7"', html)
        self.assertIn('href="/delete_teacher/7"', html)
        self.assertIn('href="/admin/archived_teachers"', html)
        self.assertIn('href="/add_teacher_admin"', html)

    def test_admin_archived_teacher_list_preserves_original_restore_actions(self):
        html = render_with_fixture(
            "ADMIN/admin_archived_teachers.html",
            {
                "request": SimpleNamespace(endpoint="admin_archived_teachers"),
                "search_query": "ana",
                "teachers": [
                    SimpleNamespace(
                        id=12,
                        first_name="Ana",
                        surname="Santos",
                        position="Lead Teacher",
                    )
                ],
            },
        )

        self.assertIn("<h2", html)
        self.assertIn("Ana Santos", html)
        self.assertIn('href="/restore_teacher/12"', html)
        self.assertIn('href="/delete_teacher_permanent/12"', html)
        self.assertIn('href="/admin_teachers"', html)

    def test_teacher_directories_show_explicit_empty_states(self):
        active_html = render_with_fixture(
            "ADMIN/admin_teachers.html",
            {
                "request": SimpleNamespace(endpoint="admin_teachers"),
                "search_query": "Zoe",
                "teachers": [],
            },
        )
        archived_html = render_with_fixture(
            "ADMIN/admin_archived_teachers.html",
            {
                "request": SimpleNamespace(endpoint="admin_archived_teachers"),
                "search_query": "",
                "teachers": [],
            },
        )

        self.assertIn("No teacher found", active_html)
        self.assertIn("No archived teachers", archived_html)

    def test_add_teacher_form_keeps_original_submission_contract(self):
        html = render_with_fixture(
            "ADMIN/add_teacher_admin.html",
            {"request": SimpleNamespace(endpoint="add_teacher_admin")},
        )

        self.assertIn('action="/save_teacher"', html)
        self.assertIn('method="POST"', html)
        self.assertIn('enctype="multipart/form-data"', html)
        for field_name in (
            "profile_picture",
            "first_name",
            "middle_name",
            "surname",
            "birth_date",
            "age",
            "gender",
            "mobile_number",
            "email",
            "username",
            "password",
            "confirm_password",
            "barangay",
            "street_address",
        ):
            self.assertIn(f'name="{field_name}"', html)

    def test_edit_teacher_form_keeps_original_fields_and_values(self):
        html = render_with_fixture(
            "ADMIN/edit_teacher.html",
            {
                "teacher": TEACHER_FIXTURE,
                "request": SimpleNamespace(endpoint="edit_teacher"),
            },
        )

        self.assertIn('method="POST"', html)
        self.assertIn("Edit Teacher", html)
        for field_name in (
            "profile_image",
            "first_name",
            "middle_name",
            "surname",
            "age",
            "birth_date",
            "gender",
            "mobile_number",
            "email",
            "username",
            "barangay",
            "street_address",
        ):
            self.assertIn(f'name="{field_name}"', html)
        self.assertIn("Ana", html)
        self.assertIn("Santos", html)

    def test_teacher_profile_does_not_render_plaintext_credentials(self):
        html = render_with_fixture(
            "ADMIN/view_teacher.html",
            {
                "teacher": TEACHER_FIXTURE,
                "request": SimpleNamespace(endpoint="view_teacher"),
            },
        )

        self.assertIn("<h2", html)
        self.assertIn("Ana Santos", html)
        self.assertIn("ana.santos", html)
        self.assertIn("12 Sample Street", html)
        self.assertNotIn("fixture-only-sensitive-password", html)
        self.assertNotIn("Password:", html)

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

    def test_login_matches_reference_and_preserves_post_field_contract(self):
        html = render_with_fixture("Login.html")

        self.assertIn("iCare Daycare | Login", html)
        self.assertIn('href="/static/css/app.css"', html)
        self.assertIn('href="/static/css/login.css"', html)
        self.assertIn('<link rel="icon" href="data:,">', html)
        self.assertNotIn('href="/static/logo.png"', html)
        self.assertIn('<body class="login-page">', html)
        self.assertIn('name="csrf-token"', html)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn(
            '<script id="icare-login-messages" type="application/json">[]</script>',
            html,
        )
        self.assertIn('src="/src/main.jsx"', html)
        self.assertNotIn("<form", html)
        self.assertNotIn("<script>", html)

    def test_login_renders_flashed_errors_as_accessible_alerts(self):
        html = render_with_fixture(
            "Login.html", flash_messages=(("error", "Login unavailable"),)
        )
        messages = re.search(
            r'<script id="icare-login-messages" type="application/json">'
            r"(.*?)</script>",
            html,
            re.DOTALL,
        )

        self.assertIsNotNone(messages)
        self.assertEqual(
            json.loads(messages.group(1)),
            [["error", "Login unavailable"]],
        )

    def test_student_dashboard_keeps_game_routes_and_scoped_profile_dialog(self):
        html = render_with_fixture(
            "Dashboard.html",
            {
                "student": STUDENT_FIXTURE,
                "student_read_state": "ready",
            },
        )

        self.assertIn("Ava Reyes", html)
        self.assertIn('href="/static/css/app.css"', html)
        self.assertIn('href="/static/css/legacy-overrides.css"', html)
        self.assertIn('href="/static/css/student.css"', html)
        self.assertIn('class="student-dashboard-document"', html)
        self.assertIn('href="/Dashboard"', html)
        self.assertIn('aria-label="Student navigation"', html)
        self.assertIn('aria-current="page"', html)
        self.assertIn('action="/logout"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertIn('src="/static/icare_logo2.png"', html)
        for game_path in (
            "/colors",
            "/shapes",
            "/letters",
            "/animals",
            "/fruitsveg",
            "/daysmonths",
            "/weather",
            "/opposites",
            "/numbers",
            "/bodyparts",
        ):
            self.assertIn(f'href="{game_path}"', html)
        self.assertIn('id="studentProfileDialog"', html)
        self.assertIn('<dialog', html)
        self.assertIn('aria-labelledby="student-profile-title"', html)
        self.assertIn('id="openStudentProfile"', html)
        self.assertIn('method="dialog"', html)
        self.assertIn("function openStudentProfile()", html)
        self.assertNotIn('href="#"', html)
        self.assertNotIn("Mother:", html)
        self.assertNotIn("Father:", html)
        self.assertNotIn("years old", html)
        self.assertNotIn("/static/logo.png", html)
        self.assertNotIn("default_student.png", html)

    def test_student_dashboard_prioritizes_header_art_without_layout_shift(self):
        html = render_with_fixture(
            "Dashboard.html",
            {
                "student": STUDENT_FIXTURE,
                "student_read_state": "ready",
            },
        )
        hero_image = re.search(
            r'<img\b(?=[^>]*class="student-games-banner")[^>]*>',
            html,
        )

        self.assertIsNotNone(hero_image)
        self.assertIn('width="612"', hero_image.group(0))
        self.assertIn('height="408"', hero_image.group(0))
        self.assertIn('fetchpriority="high"', hero_image.group(0))
        self.assertNotIn('loading="lazy"', hero_image.group(0))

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
