import os
import re

import settings

# commit for the footer, the build keeps .git in the image


def from_git():
    git = os.path.join(settings.app_dir, ".git")
    try:
        with open(os.path.join(git, "HEAD"), encoding="utf-8") as f:
            head = f.read().strip()
        if not head.startswith("ref: "):
            return head
        ref = head[5:]
        path = os.path.join(git, ref)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return f.read().strip()
        with open(os.path.join(git, "packed-refs"), encoding="utf-8") as f:
            for line in f:
                if line.strip().endswith(" " + ref):
                    return line.split()[0]
    except OSError:
        pass
    return ""


def find():
    found = (os.environ.get("MAXTOOLS_COMMIT") or "").strip() or from_git()
    return found if re.fullmatch(r"[0-9a-f]{7,40}", found) else ""


_commit = find()


def commit():
    return _commit
