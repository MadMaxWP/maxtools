import time
from contextlib import contextmanager
from datetime import timedelta
from functools import wraps
from urllib.parse import urlencode

import mwoauth
import pymysql
from flask import Blueprint, abort, current_app, redirect, render_template, request, session

import settings
from core import db
from core.wiki import global_user, iso, meta, now

bp = Blueprint("auth", __name__)

# users are forgotten this long after their last login
keep_days = 7
known = {}


def user():
    return session.get("user")


def is_admin():
    return user() in settings.admins


# global groups of the user, asked again after 10 minutes
def groups():
    now, name = time.time(), user()
    if name not in known or now - known[name][0] > 600:
        known[name] = now, global_user(name, "groups").get("groups", [])
    return known[name][1]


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
    after = safe(request.args.get("next", "/"))
    if user():
        return redirect(after)
    return render_template("login.html", title="Log in", after=after, failed="failed" in request.args, admins=settings.admins)


@bp.route("/login/start")
def start():
    try:
        url, token = handshaker().initiate()
    except Exception:
        current_app.logger.exception("login")
        return redirect("/login?failed")
    session["token"] = list(token)
    session["next"] = safe(request.args.get("next", "/"))
    return redirect(url)


@bp.route("/oauth-callback")
def callback():
    token = session.pop("token", None)
    if not token:
        return redirect("/login?failed")
    try:
        access = handshaker().complete(mwoauth.RequestToken(*token), request.query_string)
        name = handshaker().identify(access)["username"]
    except Exception:
        current_app.logger.exception("login")
        return redirect("/login?failed")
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
    with users_table() as conn:
        db.rows(conn, "REPLACE INTO users (username, last_login) VALUES (%s, %s)", (name, now()))


def all_users():
    with users_table() as conn:
        found = db.rows(conn, "SELECT username, last_login FROM users ORDER BY last_login DESC")
    return [{"user": name, "last": iso(last)} for name, last in found]


# makes the table when it's not there, and drops old logins
@contextmanager
def users_table():
    with db.connect(db.toolsdb, None, settings.toolsdb, 30) as conn:
        db.rows(conn, f"CREATE DATABASE IF NOT EXISTS {settings.users_database}")
        conn.select_db(settings.users_database)
        db.rows(conn, "CREATE TABLE IF NOT EXISTS users (username VARCHAR(255) NOT NULL PRIMARY KEY, last_login DATETIME NOT NULL)")
        db.rows(conn, "DELETE FROM users WHERE last_login < %s", (now() - timedelta(days=keep_days),))
        yield conn
