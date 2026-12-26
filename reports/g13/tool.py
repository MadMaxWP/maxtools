import json

from core import db, wiki

title = "G13 eligible drafts"
about = "Drafts that nobody has edited for six months."
where = "English Wikipedia"
login = True
fields = ()
keep = 600

# drafts on this page are left out
ignore_page = "User:Max/G13IGNORE.json"

# all drafts, and user pages that are sent to afc
drafts = """
    WITH afc AS (
        SELECT tl_from FROM templatelinks JOIN linktarget ON lt_id = tl_target_id
        WHERE lt_namespace = 10 AND lt_title IN ('AFC_submission', 'AfC_submission') AND tl_from_namespace IN (2, 118)
    ), special AS (
        SELECT cl_from FROM categorylinks JOIN linktarget ON lt_id = cl_target_id
        WHERE lt_namespace = 14 AND lt_title = 'All_drafts_subject_to_special_procedures'
    ), pages AS (
        SELECT page_id, CONCAT('Draft:', page_title) AS title FROM page
        WHERE page_namespace = 118 AND page_is_redirect = 0
        AND (page_id NOT IN (SELECT cl_from FROM special) OR page_id IN (SELECT tl_from FROM afc))
        UNION
        SELECT page_id, CONCAT('User:', page_title) FROM afc JOIN page ON page_id = tl_from
        WHERE page_namespace = 2 AND page_is_redirect = 0
    )
    SELECT REPLACE(title, '_', ' '), MAX(rev_timestamp) AS edited
    FROM pages
    JOIN revision ON rev_page = page_id
    JOIN actor_revision ON actor_id = rev_actor
    LEFT JOIN user_groups ON ug_user = actor_user AND ug_group = 'bot'
    WHERE ug_user IS NULL AND actor_name NOT IN ('CommonsDelinker', 'Qwerfjkl (bot)')
    AND NOT EXISTS (SELECT 1 FROM page AS mfd WHERE mfd.page_namespace = 4 AND mfd.page_title = CONCAT('Miscellany_for_deletion/', title))
    GROUP BY page_id, title
    HAVING edited < DATE_FORMAT(UTC_TIMESTAMP() - INTERVAL 6 MONTH, '%Y%m%d%H%i%s')
"""

restored = """
    SELECT CONCAT(IF(log_namespace = 2, 'User:', 'Draft:'), REPLACE(log_title, '_', ' '))
    FROM logging
    WHERE log_type = 'delete' AND log_action = 'restore' AND log_namespace IN (2, 118)
    AND log_timestamp > DATE_FORMAT(UTC_TIMESTAMP() - INTERVAL 2 HOUR, '%Y%m%d%H%i%s')
"""


def ignored():
    text = wiki.texts(wiki.enwiki, [ignore_page]).get(ignore_page, "")
    return {d["title"] for d in json.loads(text).get("ignored_drafts", [])} if text else set()


def run(args):
    skip = ignored()
    with db.wiki("enwiki", "analytics", 900) as conn:
        found = db.rows(conn, drafts)
        skip |= {page for page, in db.rows(conn, restored)}
    return {"rows": [{"title": page, "edited": wiki.iso(time)} for page, time in sorted(found) if page not in skip]}
