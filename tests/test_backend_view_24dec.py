"""owner 24 Dec: the page-wise backend (posts, comments, messages, insights) with made-up platform answers"""
import shutil
import subprocess
from pathlib import Path

import pytest

DASH = Path(__file__).resolve().parent.parent / "dashboard"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_view_with_made_up_answers():
    r = subprocess.run(["node", str(DASH / "view_test.mjs")], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0 and "FAIL" not in r.stdout and r.stdout.count("PASS") > 60, r.stdout[-1500:] + r.stderr[-1500:]


def test_tokens_stay_in_the_store():
    page = (DASH / "Index.html").read_text(encoding="utf-8") + (DASH / "worker_template.js").read_text(encoding="utf-8")
    assert "access_token" not in page and "graph.facebook" not in page and "graph.instagram" not in page


def test_nothing_reads_messages_through_github():
    flows = "".join(f.read_text(encoding="utf-8") for f in (DASH.parent / ".github" / "workflows").glob("*.yml"))
    assert "inbox" not in flows and "inbox_put" not in (DASH / "Code.gs").read_text(encoding="utf-8")
