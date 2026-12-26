from importlib import import_module

import pymysql
import requests
from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request

import settings
from core import cache
from core.errors import Problem
from core.pages import root

bp = Blueprint("apis", __name__, url_prefix="/api")

# every file in the api folder is an address
apis = {f.stem.replace("_", "-"): import_module("api." + f.stem) for f in sorted((root / "api").glob("*.py")) if f.stem != "__init__"}


@bp.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


@bp.route("/")
def docs():
    return render_template("api.html", title="API", swagger=settings.swagger)


@bp.route("/v1/<name>")
def run(name):
    api = apis.get(name) or abort(404)
    args = {p: " ".join(request.args.get(p, "").split()) for p in api.params}
    try:
        for p, (_, _, needed) in api.params.items():
            if needed and not args[p]:
                raise Problem(f"{p} is missing.")
        return Response(cache.answer("/api/" + name, args, 600, api.run), mimetype="application/json")
    except Problem as e:
        return jsonify({"error": str(e)}), e.status
    except (requests.RequestException, pymysql.Error):
        current_app.logger.exception(request.path)
        return jsonify({"error": "The wiki or the database did not answer. Please try again."}), 502


@bp.route("/openapi.json")
def openapi():
    error = {"description": "Error", "content": {"application/json": {"example": {"error": "What went wrong."}}}}
    return jsonify({
        "openapi": "3.0.3",
        "info": {
            "title": "Maxtools API", "version": "1",
            "description": "Free to use, no key needed. Answers are kept for 10 minutes, `at` is when it was checked. "
            "Please send a user agent with a way to contact you.",
        },
        "servers": [{"url": "/api/v1"}],
        "paths": {"/" + name: {"get": {
            "summary": api.about,
            "parameters": [
                {"name": p, "in": "query", "required": needed, "description": about, "schema": {"type": "string"}, "example": sample}
                for p, (about, sample, needed) in api.params.items()
            ],
            "responses": {
                "200": {"description": "OK", "content": {"application/json": {"example": {"at": "2026-12-26T12:00:00Z", **api.reply}}}},
                "400": error, "404": error, "502": error, "503": error,
            },
        }} for name, api in apis.items()},
    })
