"""owner 26 Dec: the backend's Broadcast channel screen - what to copy into each page's Instagram channel, and what was sent already."""
import subprocess
from pathlib import Path

DASH = Path(__file__).resolve().parent.parent / "dashboard"


def test_store_and_page_logic():
    r = subprocess.run(["node", str(DASH / "channel_test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "FAIL" not in r.stdout, r.stdout[-3000:] + r.stderr[-1500:]
    assert r.stdout.count("PASS") >= 35


def test_the_same_pages_in_the_store_and_on_the_screen():
    gs, html = (DASH / "Code.gs").read_text(encoding="utf-8"), (DASH / "Index.html").read_text(encoding="utf-8")
    store = [x.strip(" '") for x in gs.split("var CHAN_PAGES = [")[1].split("]")[0].split(",")]
    screen = [x.split(":")[0].strip() for x in html.split("var CPAGES = {")[1].split("}")[0].split(",")]
    assert store == screen and len(store) == 8
