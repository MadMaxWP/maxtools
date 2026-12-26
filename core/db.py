import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pymysql

import settings

toolsdb = "tools.db.svc.wikimedia.cloud"
known = {"at": 0, "wikis": {}}
lock = threading.Lock()


def connect(host, name, login, seconds=300):
    return closing(pymysql.connect(
        host=host, database=name, user=login[0], password=login[1], charset="utf8mb4", connect_timeout=10,
        autocommit=True, init_command=f"SET SESSION max_statement_time = {seconds}",
    ))


def text(value):
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value


def rows(conn, sql, args=None):
    with conn.cursor() as cursor:
        cursor.execute(sql, args)
        return [tuple(text(v) for v in row) for row in cursor.fetchall()]


def own():
    return connect(toolsdb, settings.database, settings.toolsdb, 30)


def wiki(name, cluster="web", seconds=300):
    return connect(f"{name}.{cluster}.db.svc.wikimedia.cloud", name + "_p", settings.replica, seconds)


# name: (url, slice), read once a day
def wikis():
    with lock:
        if time.time() - known["at"] > 86400:
            with connect("s7.web.db.svc.wikimedia.cloud", "meta_p", settings.replica, 30) as conn:
                found = rows(conn, "SELECT dbname, url, slice FROM wiki WHERE url IS NOT NULL")
            known["wikis"] = {name: (url, part.split(".")[0]) for name, url, part in found}
            known["at"] = time.time()
        return known["wikis"]


# calls ask(conn, name) on every wiki. one connection for each slice, a user may have 800 wikis.
# gives the answers and the names of the wikis that failed
def on_wikis(names, ask):
    parts, answers, failed = defaultdict(list), {}, []
    for name in names:
        if name in wikis():
            parts[wikis()[name][1]].append(name)
        else:
            failed.append(name)

    def work(part):
        left = list(parts[part])
        try:
            with connect(f"{part}.web.db.svc.wikimedia.cloud", "information_schema", settings.replica) as conn:
                while left:
                    name = left.pop(0)
                    try:
                        conn.select_db(name + "_p")
                        answers[name] = ask(conn, name)
                    except pymysql.Error:
                        failed.append(name)
                        conn.ping(reconnect=True)
        except pymysql.Error:
            failed.extend(left)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(work, parts))
    return answers, sorted(failed)
