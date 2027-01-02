"""the pages' public repositories: read one file, list one folder, read a time (used by link_sync.py)"""
import os
from datetime import datetime, timezone

import requests
from pathlib import Path as _Here      # noqa: E402
from sys import path as _path      # noqa: E402
_path.append(str(_Here(__file__).resolve().parent.parent / "poster"))
import safeerr      # noqa: E402,F401 - errors without the token (public logs)

OWNER = "news360-tn"


def log(*a):
    print(*a, flush=True)


def raw(repo, path, ref="main"):
    """the file from the public repository (main branch, or an older version `ref`), or None"""
    try:
        r = requests.get(f"https://raw.githubusercontent.com/{OWNER}/{repo}/{ref}/{path}", timeout=60)
        return r.json() if r.status_code == 200 else None
    except Exception as e:
        log(f"{repo}/{path}: not read ({str(e)[:80]})")
        return None


def listing(repo, path):
    try:
        r = requests.get(f"https://api.github.com/repos/{OWNER}/{repo}/contents/{path}", timeout=60,
                         headers={"Accept": "application/vnd.github+json", **({"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]}
                                                                              if os.environ.get("GITHUB_TOKEN") else {})})
        return r.json() if r.status_code == 200 else []
    except Exception:
        return []


def when(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00").replace("+0000", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None
