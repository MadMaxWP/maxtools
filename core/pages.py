import hashlib
from importlib import import_module
from pathlib import Path

import pymysql
import requests
from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, send_from_directory

import settings
from core import auth, cache, version, wiki
from core.errors import Problem

bp = Blueprint("pages", __name__)
root = Path(settings.app_dir)
names = ", ".join(settings.sections)


# every folder with a tool.py is a page
def find():
    found = {}
    for section in settings.sections:
        for file in sorted((root / section).glob("*/tool.py")):
            tool = import_module(f"{section}.{file.parent.name}.tool")
            found[f"/{section}/{file.parent.name.replace('_', '-')}/"] = tool
    return found


# changes with every edit, so nobody gets old js after a deploy
def files_version():
    h = hashlib.sha1()
    for folder in ["web", *settings.sections]:
        for file in sorted((root / folder).rglob("*.*")):
            if file.suffix in (".js", ".css", ".svg"):
                h.update(file.read_bytes())
    return h.hexdigest()[:10]


tools = find()
files = files_version()


def login_needed(tool):
    return getattr(tool, "login", False) or hasattr(tool, "groups")


# why a user who is logged in can't open a tool
def refused(tool):
    if login_needed(tool) and auth.user() in settings.blocked:
        return "You can't use this page."
    if hasattr(tool, "groups") and auth.user() not in getattr(tool, "allowed", []) and not set(tool.groups) & set(auth.groups()):
        return "This page is only for " + ", ".join(g.replace("-", " ") + "s" for g in tool.groups) + "."
    return ""


def where(tool):
    return getattr(tool, "where", "")


def show(title, script, data=None, where=""):
    page = {"script": f"{script}?v={files}", "chart": settings.assets["chart"], "data": data}
    return render_template("page.html", title=title, page=page, where=where)


@bp.app_context_processor
def for_templates():
    return {
        "assets": settings.assets, "v": files, "user": auth.user(), "is_admin": auth.is_admin(), "source": settings.source_url,
        "commit": version.commit(),
    }


@bp.after_app_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if resp.mimetype in ("text/html", "application/json"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/")
def home():
    groups = [(name, sorted(
        ({"url": url, "title": t.title, "about": t.about, "where": where(t), "login": login_needed(t)} for url, t in tools.items() if url.startswith(f"/{folder}/")),
        key=lambda t: t["title"].lower(),
    )) for folder, name in settings.sections.items()]
    others = [{"url": f"https://{name}.toolforge.org/", "title": name, "about": about, "where": on, "note": note} for name, about, on, note in settings.others]
    bots = [{"url": f"https://{tool}.toolforge.org/", "title": name, "about": about, "where": on} for tool, name, about, on in settings.bots]
    groups.insert(1, ("Other tools", others))
    groups.append(("Bots", bots))
    return render_template("home.html", groups=groups)


@bp.route(f"/<any({names}):section>/<name>/")
def tool_page(section, name):
    url = f"/{section}/{name}/"
    tool = tools.get(url) or abort(404)
    if login_needed(tool) and not auth.user():
        return auth.to_login()
    why = refused(tool)
    if why:
        return render_template("message.html", text=why), 403
    data = {"groups": auth.groups()} if hasattr(tool, "groups") else None
    return show(tool.title, url + "page.js", data, where(tool))


@bp.route(f"/<any({names}):section>/<name>/<file>.js")
def tool_script(section, name, file):
    if f"/{section}/{name}/" not in tools:
        abort(404)
    return send_from_directory(root / section / name.replace("-", "_"), file + ".js", etag=files, last_modified=0)


@bp.route(f"/<any({names}):section>/<name>/run", methods=["GET", "POST"])
def run(section, name):
    tool = tools.get(f"/{section}/{name}/") or abort(404)
    if login_needed(tool) and not auth.user():
        return jsonify({"error": "You are logged out. Please reload the page and log in again."}), 401
    try:
        why = refused(tool)
        if why:
            return jsonify({"error": why}), 403
        seconds = getattr(tool, "keep", 0)
        # a token opens an old saved result
        if not seconds or request.values.get("token"):
            return jsonify(tool.run(request.values))
        args = {k: "\n".join(" ".join(line.split()) for line in request.values.get(k, "").splitlines()) for k in tool.fields}
        if "user" in args:
            args["user"] = wiki.username(args)
        return Response(cache.answer(request.path, args, seconds, tool.run, "fresh" in request.values), mimetype="application/json")
    except Problem as e:
        return jsonify({"error": str(e)}), e.status
    except (requests.RequestException, pymysql.Error) as e:
        current_app.logger.exception(request.path)
        what = "database" if isinstance(e, pymysql.Error) else "wiki"
        return jsonify({"error": f"The {what} did not answer. Please try again."}), 502


# searches that are still kept, only for tools with recent = True
@bp.route(f"/<any({names}):section>/<name>/recent")
def recent(section, name):
    url = f"/{section}/{name}/"
    if not getattr(tools.get(url), "recent", False):
        abort(404)
    return jsonify(cache.recent(url + "run"))


@bp.route("/users/")
@auth.admin_only
def users():
    return show("Users", "/js/users.js", auth.all_users())


@bp.route("/<any(js, css):folder>/<path:name>")
def static_file(folder, name):
    return send_from_directory(root / "web" / folder, name, etag=files, last_modified=0)


@bp.route("/healthz")
def healthz():
    return "ok"


# old addresses
@bp.route("/admin/")
def old_admin():
    return redirect("/users/")


@bp.route("/tasks/")
@bp.route("/bots/tasks/")
def old_tasks():
    return redirect("/#bots")


@bp.app_errorhandler(403)
@bp.app_errorhandler(404)
@bp.app_errorhandler(500)
def failed(e):
    said = {403: "You can't open this page.", 404: "There is no such page."}
    return render_template("message.html", text=said.get(e.code, "Something went wrong. Please try again.")), e.code
