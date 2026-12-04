REPORT_CATEGORIES = frozenset({"bug", "ui_ux", "feature_request"})
REPORT_STATUSES = frozenset({"new", "in_review", "resolved"})
MAX_REPORT_TITLE_LENGTH = 160
MAX_REPORT_DESCRIPTION_LENGTH = 4000


class HelpFeedbackValidationError(ValueError):
    pass


def build_report_payload(*, category, title, description):
    if not isinstance(category, str) or category not in REPORT_CATEGORIES:
        raise HelpFeedbackValidationError("Choose a valid report category.")

    return {
        "category": category,
        "title": _required_text(title, "Title", MAX_REPORT_TITLE_LENGTH),
        "description": _required_text(
            description,
            "Description",
            MAX_REPORT_DESCRIPTION_LENGTH,
        ),
    }


def validate_report_status(status):
    if not isinstance(status, str) or status not in REPORT_STATUSES:
        raise HelpFeedbackValidationError("Choose a valid report status.")
    return status


def _required_text(value, label, maximum):
    if not isinstance(value, str):
        raise HelpFeedbackValidationError(f"{label} is required.")
    value = value.strip()
    if not value:
        raise HelpFeedbackValidationError(f"{label} is required.")
    if len(value) > maximum:
        raise HelpFeedbackValidationError(
            f"{label} must be {maximum} characters or fewer."
        )
    return value
