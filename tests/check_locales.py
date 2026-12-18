"""Texts of the program for app/locales/<language>.json.

  python tests/check_locales.py de    # what is missing in de.json, ready to paste and translate
  python tests/check_locales.py xx    # a new language: every text

The tests use the functions below to find outdated keys and broken placeholders.
"""
import ast
import json
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
# calls whose arguments end up in t(): function -> positions of the English arguments
CALLS = {"t": (1,), "step": (2,), "guided": (1, 4)}
TABLES = ("KIND_LABEL", "LANGS")     # {key: ("Polish", "English")} used as t(*TABLE[key])


def english_texts() -> list[str]:
    """Every English message, in the order of the files."""
    out = []

    def add(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
        elif isinstance(node, ast.List):
            for x in node.elts:
                add(x)
        elif isinstance(node, ast.JoinedStr):
            raise ValueError(f"line {node.lineno}: put values into t(pl, en, value) as {{0}}, not into an f-string")
    for path in sorted(APP.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CALLS:
                for i in CALLS[node.func.id]:
                    if i < len(node.args):
                        add(node.args[i])
            elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in TABLES \
                    and isinstance(node.value, ast.Dict):
                for v in node.value.values:
                    if isinstance(v, ast.Tuple) and len(v.elts) == 2:
                        add(v.elts[1])
    return [x for x in dict.fromkeys(out) if re.search(r"[A-Za-z]", x)]


def placeholders(text: str) -> tuple:
    """What a translation must keep: {0}, %s in the same order, launcher names and the letters to type (s = skip)."""
    return (sorted(re.findall(r"\{\d\}", text)), re.findall(r"%[-\d]*[sd%]", text),
            sorted(re.findall(r"[123] - (?:Setup|Translate|Report)(?:\.bat)?", text)),
            sorted(re.findall(r"(?<![\w-])([a-z]) = ", text)), text.count("\n"))


def load(lang: str) -> dict:
    path = APP / "locales" / f"{lang}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    have = load(sys.argv[1])
    missing = {x: "" for x in english_texts() if not have.get(x)}
    print(json.dumps(missing if have else {"_name": "", **missing}, ensure_ascii=False, indent=1))
    print(f"{len(missing)} missing", file=sys.stderr)
