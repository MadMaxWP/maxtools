import settings
from core import db
from core.wiki import iso

title = "Bot tasks"
about = "Jobs of my bots, when they ran and when they run next."
fields = ()
keep = 60


def run(args):
    names = list(settings.bots)
    with db.own() as conn:
        found = db.rows(conn, f"""
            SELECT tool_name, job_name, job_type, status, last_activity, next_run, schedule, updated_at
            FROM task_status
            WHERE tool_name IN ({", ".join(["%s"] * len(names))})
            ORDER BY job_name
        """, names)
    return {"bots": [{"tool": tool, "name": name, "jobs": [
        {"job": r[1], "type": r[2], "status": r[3] or "", "last": iso(r[4]), "next": iso(r[5]), "schedule": r[6] or "", "updated": iso(r[7])}
        for r in found if r[0] == tool
    ]} for tool, name in settings.bots.items()]}
