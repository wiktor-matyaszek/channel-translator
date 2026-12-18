"""The program supports Python 3.11, but most people develop on a newer one, where f-strings allow more."""
import sys
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def newer_fstrings(path: Path) -> list[str]:
    """f-strings that Python 3.11 cannot read: line breaks, backslashes or the same quotes inside {...}."""
    found, open_ones = [], []
    with path.open(encoding="utf-8") as f:
        for tok in tokenize.generate_tokens(f.readline):
            kind, line = tokenize.tok_name[tok.type], f"{path.name}:{tok.start[0]}"
            if kind == "FSTRING_START":
                quote = tok.string.lstrip("fFrRbB")
                if quote in [q for q, _ in open_ones]:
                    found.append(f"{line} same quotes")
                open_ones.append((quote, tok.start[0]))
            elif kind == "FSTRING_END":
                quote, start = open_ones.pop()
                if len(quote) == 1 and tok.start[0] != start:
                    found.append(f"{path.name}:{start} line break")
            elif kind == "STRING" and open_ones and ("\\" in tok.string or any(q in tok.string for q, _ in open_ones)):
                found.append(f"{line} {tok.string}")
    return found


@pytest.mark.skipif(sys.version_info < (3, 12), reason="Python 3.11 reports these itself")
def test_no_fstrings_that_need_python_312(tmp_path):
    assert [x for p in [*ROOT.glob("app/*.py"), *ROOT.glob("tests/*.py")] for x in newer_fstrings(p)] == []
    sample = tmp_path / "x.py"
    sample.write_text("a = f'{len(\n  \"b\")}'\n", encoding="utf-8")
    assert newer_fstrings(sample) == ["x.py:1 line break"]      # the check itself works
