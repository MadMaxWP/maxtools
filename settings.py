import os

app_dir = os.path.dirname(os.path.abspath(__file__))

# who can open the users page
admins = ["Max"]
# who can't use the pages that need a login
blocked = []

# a folder for each, in the order of the first page
sections = {"tools": "Tools", "reports": "Reports", "bots": "Bots"}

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
    ("npptech", "Charts about new pages patrol.", "English Wikipedia", ""),
    ("ruleforge", "Make, check and test abuse filters.", "Global", ""),
    ("swmtwiki", "Private wiki for cross-wiki patrollers.", "Global", ""),
]

# tool account of each bot
bots = {"baranbot": "DreamRimmer bot", "galaxybots": "DreamRimmer bot II", "barantask": "DreamRimmer bot III"}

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
    "codex": cdn + "/codex/2.7.0/codex.min.js",
    "icons": cdn + "/codex-icons/2.7.0/codex-icons.min.js",
    "codex_css": cdn + "/codex/2.7.0/codex.style.css",
    "tokens": cdn + "/codex-design-tokens/2.7.0/theme-wikimedia-ui.css",
    "dark": cdn + "/codex-design-tokens/2.7.0/theme-wikimedia-ui-mode-dark.css",
    "chart": cdn + "/Chart.js/4.5.0/chart.umd.min.js",
}
