"""26 Dec: tools/drift_check.py - a different text is no difference, a different logic or a missing function is"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("drift_check", ROOT / "tools" / "drift_check.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def test_texts_and_place_names_are_ignored():
    a = 'def f(x):\n    """Erode"""\n    return x in ("a", "b")\n'
    b = 'def f(x):\n    # Karur\n    return x in ("c", "d", "e")\n'
    assert M.compare({"one": a, "two": b}) == []


def test_logic_and_missing_functions_are_shown():
    a = "def f(x):\n    return x + 1\n\n\ndef g():\n    return 0\n"
    b = "def f(x):\n    return x + 2\n"
    assert M.compare({"one": a, "two": b}) == [("f", [["one"], ["two"]], []), ("g", [["one"]], ["two"])]
