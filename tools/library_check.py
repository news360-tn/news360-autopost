#!/usr/bin/env python3
"""Try the picture library on given headlines (owner 26 Dec): prints which ready pictures the vision check would take. Nothing is made, posted or
saved. HEADLINES = JSON list of Tamil headlines; run by .github/workflows/library_check.yml."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research_free"))
import imagelib      # noqa: E402

own = imagelib.settings()
imagelib.settings = lambda: {**own, "on": True}
for h in json.loads(os.environ["HEADLINES"])[:60]:
    print("NEWS", h, flush=True)
    got = imagelib.plan(h, "", os.environ.get("PAGE", "Namakkal 360"), 3)
    print("USED", json.dumps([v[0] for v in got.values()]), flush=True)
