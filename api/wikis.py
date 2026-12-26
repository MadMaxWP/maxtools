from core import db

about = "Database names and addresses of all wikis"
params = {}
reply = {"wikis": {"enwiki": "https://en.wikipedia.org"}}


def run(args):
    return {"wikis": {name: url for name, (url, _) in sorted(db.wikis().items())}}
