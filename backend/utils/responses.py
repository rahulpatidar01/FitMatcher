from flask import jsonify


class ApiError(Exception):
    def __init__(self, code, status=400, field=None):
        super().__init__(code)
        self.code, self.status, self.field = code, status, field


def ok(data=None, status=200):
    return jsonify({"success": True, "data": data if data is not None else {}}), status


def fail(code, status=400, field=None):
    # The frontend translates `code`, so no English sentences are sent.
    return jsonify({"success": False, "error": {"code": code, "field": field}}), status
