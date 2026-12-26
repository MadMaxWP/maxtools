from functools import wraps
from urllib.parse import urlencode

import mwoauth
import pymysql
from flask import Blueprint, abort, current_app, redirect, request, session

import settings
from core import db
from core.wiki import iso, meta, now

bp = Blueprint("auth", __name__)


def user():
    return session.get("user")


def is_admin():
    return user() in settings.admins


def handshaker():
    token = mwoauth.ConsumerToken(settings.consumer_key, settings.consumer_secret)
    return mwoauth.Handshaker(meta + "/w/index.php", token, user_agent=settings.user_agent)


# only pages of this tool
def safe(path):
    return path if path.startswith("/") and not path.startswith(("//", "/\\")) else "/"


def to_login():
    return redirect("/login?" + urlencode({"next": request.full_path.rstrip("?")}))


def admin_only(view):
    @wraps(view)
    def checked():
        if not user():
            return to_login()
        if not is_admin():
            abort(403)
        return view()
    return checked


@bp.route("/login")
def login():
    try:
        url, token = handshaker().initiate()
    except Exception:
        current_app.logger.exception("login")
        abort(502)
    session["token"] = list(token)
    session["next"] = safe(request.args.get("next", "/"))
    return redirect(url)


@bp.route("/oauth-callback")
def callback():
    token = session.pop("token", None)
    if not token:
        return redirect("/")
    try:
        access = handshaker().complete(mwoauth.RequestToken(*token), request.query_string)
        name = handshaker().identify(access)["username"]
    except Exception:
        current_app.logger.exception("login")
        abort(502)
    after = session.pop("next", "/")
    session.clear()
    session["user"] = name
    try:
        save_login(name)
    except pymysql.Error:
        current_app.logger.exception("saving the login")
    return redirect(after)


@bp.route("/logout")
def logout():
    session.clear()
    return redirect("/")


def save_login(name):
    with db.own() as conn:
        db.rows(conn, """
            INSERT INTO mt_oauth_users (username, first_login, last_login) VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE last_login = VALUES(last_login)
        """, (name, now(), now()))


def all_users():
    with db.own() as conn:
        found = db.rows(conn, "SELECT username, first_login, last_login FROM mt_oauth_users ORDER BY last_login DESC")
    return [{"user": name, "first": iso(first), "last": iso(last)} for name, first, last in found]
