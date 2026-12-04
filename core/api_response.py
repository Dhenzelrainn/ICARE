from flask import jsonify


def api_response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def reject_duplicate_keys(pairs):
    """``object_pairs_hook`` for ``json.loads``."""
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON field")
        value[key] = item
    return value
