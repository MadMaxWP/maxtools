import os

app_dir = os.path.dirname(os.path.abspath(__file__))

# who can open the users page
admins = ["Max"]
# who can't use the pages that need a login
blocked = []

# a folder for each, in the order of the first page
sections = {"tools": "Tools", "reports": "Reports"}

# other tools on the first page: name, what it does, which wikis, note
others = [
    ("arandomtest123", "Tools and bot task for WikiProject Unreferenced articles.", "English Wikipedia", ""),
    ("ftools", "Small JavaScript tools for Wikipedia.", "", "maintainer"),
    ("globalgroupsaudit", "Audit of the global groups.", "Global", ""),
    ("globalmassrollback", "Roll back many edits of a user at once.", "Global", ""),
    ("gs-steward-stats", "What stewards and global sysops did and are doing.", "GS", ""),
    ("insource", "Find pages by what is in their source.", "Global", ""),
    ("ipcheck", "Find proxies, VPNs and web hosts.", "Global", ""),
    ("nppbrowser", "Find new articles to review.", "English Wikipedia", ""),
    ("nppdash", "Reviewers, creators, backlog drives and reports for new pages patrol.", "English Wikipedia", ""),
    ("npptech", "Charts about new pages patrol.", "English Wikipedia", ""),
    ("ruleforge", "Make, check and test abuse filters.", "Global", ""),
    ("swmtwiki", "Private wiki for cross-wiki patrollers.", "Global", ""),
]

# my bots, each has its own page with its tasks: tool, name, what it does, which wikis
bots = [
    ("baranbot", "DreamRimmer bot", "Statistics, charts, archiving, redirect patrol and Discord bots.", "English Wikipedia, Meta-Wiki, Commons"),
    ("galaxybots", "DreamRimmer bot II", "Reports about drafts, proposed deletions and the database.", "English Wikipedia"),
    ("barantask", "DreamRimmer bot III", "Cleans the sandbox.", "Turkish Wikipedia"),
]

source_url = "https://github.com/MadMaxWP/maxtools"
user_agent = "maxtools (https://maxtools.toolforge.org; " + source_url + ")"

env = os.environ.get
secret_key = env("MAXTOOLS_SECRET_KEY", "")
consumer_key = env("MAXTOOLS_CONSUMER_KEY", "")
consumer_secret = env("MAXTOOLS_CONSUMER_SECRET", "")
proxycheck_key = env("MAXTOOLS_PROXYCHECK_KEY", "")
database = env("MAXTOOLS_DATABASE", "s58018__maxtools_p")
# every tool can read databases that end in _p, so logins are not in there
users_database = database.removesuffix("_p")
# toolforge sets the TOOL_ ones
toolsdb = (env("MAXTOOLS_DB_USER") or env("TOOL_TOOLSDB_USER", ""), env("MAXTOOLS_DB_PASSWORD") or env("TOOL_TOOLSDB_PASSWORD", ""))
replica = (env("TOOL_REPLICA_USER", ""), env("TOOL_REPLICA_PASSWORD", ""))

cdn = "https://tools-static.wmflabs.org/cdnjs/ajax/libs"
swagger = cdn + "/swagger-ui/5.29.1"
assets = {
    "vue": cdn + "/vue/3.5.44/vue.esm-browser.prod.min.js",
    "bootstrap": cdn + "/twitter-bootstrap/3.3.7/css/bootstrap.min.css",
    "bootstrap_theme": cdn + "/twitter-bootstrap/3.2.0/css/bootstrap-theme.min.css",
    "chart": cdn + "/Chart.js/4.5.0/chart.umd.min.js",
}
