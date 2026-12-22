import re

from flask import request

from utils.responses import ApiError

def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("invalid_request")
    return data


def text(data, key, minimum=1, maximum=120, default=None):
    value = data.get(key, default)
    if not isinstance(value, str) or len(value.strip()) < minimum:
        raise ApiError("required_fields", field=key)
    if len(value.strip()) > maximum:
        raise ApiError("too_long", field=key)
    return value.strip()


def phone(data, key="phone"):
    """Returns +<country><number>. A bare 10 digit number is taken as Indian."""
    raw = re.sub(r"[\s\-().]", "", str(data.get(key, "")))
    if re.fullmatch(r"0?[6-9]\d{9}", raw):
        return "+91" + raw[-10:]
    if re.fullmatch(r"91[6-9]\d{9}", raw):
        return "+" + raw
    if re.fullmatch(r"\+[1-9]\d{7,14}", raw) and (not raw.startswith("+91") or re.fullmatch(r"\+91[6-9]\d{9}", raw)):
        return raw
    raise ApiError("invalid_phone", field=key)


def choice(value, allowed, field):
    if not isinstance(value, str) or value not in allowed:
        raise ApiError("invalid_request", field=field)
    return value


def id_list(value, field, maximum=8):
    if not isinstance(value, list) or not 1 <= len(value) <= maximum \
            or not all(isinstance(x, int) and not isinstance(x, bool) for x in value) \
            or len(set(value)) != len(value):
        raise ApiError("select_items", field=field)
    return value
