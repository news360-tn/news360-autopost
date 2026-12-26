"""26 Dec: shows where the shared code of the 7 page repositories differs, so a fix that reached only one page is seen.
Compares every function of the shared .py files by its LOGIC: texts, place names, comments and docstrings are ignored. A difference is not
always a mistake - some are a page's own design (Rasipuram on Namakkal, music by mood on Karur / Trichy, the extra pages on Trichy).

  python3 tools/drift_check.py                 all differences (the 7 repositories lie side by side in one folder; git pull them first)
  python3 tools/drift_check.py post.py pick    only files / functions whose name contains one of these words

It only reads files; it changes nothing."""
import ast
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
REPOS = ("news360", "coimbatore360", "erode360", "karur360", "salem360", "tirupur360", "trichy360")
FOLDERS = ("poster", "reel", "research_free", "rasipalan", "goldrate", "kit", "tools")


class Logic(ast.NodeTransformer):
    """every text becomes 'S', a list of texts one 'S*', docstrings go"""

    def visit_Constant(self, node):
        return ast.Constant("S") if isinstance(node.value, (str, bytes)) else node

    def _body(self, node):
        first = node.body[0] if node.body else None
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
            node.body = node.body[1:] or [ast.Pass()]
        self.generic_visit(node)
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _body

    def _texts(self, node):
        self.generic_visit(node)
        if node.elts and all(isinstance(e, ast.Constant) and e.value == "S" for e in node.elts):
            node.elts = [ast.Constant("S*")]
        return node

    visit_Tuple = visit_List = visit_Set = _texts


def functions(source):
    """{function / class name: fingerprint of its logic}"""
    return {n.name: hashlib.sha1(ast.dump(Logic().visit(n)).encode()).hexdigest()[:10] for n in ast.parse(source).body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}


def compare(sources):
    """sources {repo: text of the same file} -> [(function, groups of repos with the same logic, repos without it)]"""
    found = defaultdict(dict)
    for repo, text in sources.items():
        for name, mark in functions(text).items():
            found[name][repo] = mark
    out = []
    for name, marks in found.items():
        groups = defaultdict(list)
        for repo, mark in marks.items():
            groups[mark].append(repo)
        missing = [r for r in sources if r not in marks]
        if len(groups) > 1 or missing:
            out.append((name, sorted(groups.values(), key=len, reverse=True), missing))
    return out


def main(words):
    roots = {r: BASE / f"{r}-autopost" for r in REPOS if (BASE / f"{r}-autopost").is_dir()}
    if len(roots) < 2:
        print(f"the page repositories are not side by side in {BASE}")
        return 1
    files = sorted({str(p.relative_to(root)) for root in roots.values() for d in FOLDERS for p in (root / d).glob("*.py")})
    n = 0
    for f in files:
        have = {r: (root / f).read_text(encoding="utf-8") for r, root in roots.items() if (root / f).exists()}
        lines = []
        if len(have) < len(roots):
            lines.append(("", "only in " + ", ".join(have)))
        if len(have) > 1:
            lines += [(name, " | ".join("+".join(g) for g in groups) + (f"   MISSING in {', '.join(missing)}" if missing else ""))
                      for name, groups, missing in compare(have)]
        for name, text in lines:
            if words and not any(w in f"{f}::{name}" for w in words):
                continue
            n += 1
            print(f"{f}{'::' + name if name else ''}: {text}")
    print(f"{n} difference(s) in {len(files)} files of {len(roots)} repositories")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
