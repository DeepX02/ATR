"""Consistent JSON response envelopes for the REST API."""

from flask import jsonify


def success(data=None, status: int = 200, meta=None):
    payload = {"success": True}
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status


def error(code: str, message: str, status: int = 400, fields=None):
    err = {"code": code, "message": message}
    if fields:
        err["fields"] = fields
    return jsonify({"success": False, "error": err}), status
