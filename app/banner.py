"""Violet pixel-font banner shown when the setup wizard starts.

Each console cell shows two square pixels (the half-block characters), so the letters
keep their shape in any font. Colour: a top-to-bottom violet gradient with a darker
shadow one pixel down and right. Falls back to plain text when the console is narrow,
not interactive, or NO_COLOR is set.
"""
import os
import shutil
import sys

GLYPHS = {
    "A": [".####.", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "C": [".#####", "##....", "##....", "##....", "##....", "##....", ".#####"],
    "E": ["######", "##....", "##....", "#####.", "##....", "##....", "######"],
    "H": ["##..##", "##..##", "##..##", "######", "##..##", "##..##", "##..##"],
    "I": ["####", ".##.", ".##.", ".##.", ".##.", ".##.", "####"],
    "K": ["##..##", "##.##.", "####..", "###...", "####..", "##.##.", "##..##"],
    "L": ["##....", "##....", "##....", "##....", "##....", "##....", "######"],
    "M": ["##...##", "###.###", "##.#.##", "##.#.##", "##...##", "##...##", "##...##"],
    "N": ["##...##", "###..##", "####.##", "##.####", "##..###", "##...##", "##...##"],
    "O": [".####.", "##..##", "##..##", "##..##", "##..##", "##..##", ".####."],
    "R": ["#####.", "##..##", "##..##", "#####.", "##.##.", "##..##", "##..##"],
    "S": [".#####", "##....", "##....", ".####.", "....##", "....##", "#####."],
    "T": ["######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."],
    "W": ["##...##", "##...##", "##.#.##", "##.#.##", "#######", "###.###", "##...##"],
    "Y": ["##..##", "##..##", ".####.", "..##..", "..##..", "..##..", "..##.."],
    "Z": ["######", "....##", "...##.", "..##..", ".##...", "##....", "######"],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
}
TOP, BOTTOM, SHADOW = (0xED, 0xE9, 0xFE), (0x8B, 0x5C, 0xF6), (0x2E, 0x10, 0x65)
SUBTITLE_COLOUR = (0xA7, 0x8B, 0xFA)
ESC = "\033["


def pixels(text: str) -> list[list[int]]:
    """Grid of 0 = empty, 1..7 = letter pixel in that row (for the gradient), -1 = shadow."""
    rows = [""] * 7
    for ch in text.upper():
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        rows = [r + g + "." for r, g in zip(rows, glyph)]
    width = len(rows[0]) + 1
    grid = [[0] * width for _ in range(8)]
    for y, row in enumerate(rows):
        for x, p in enumerate(row):
            if p == "#":
                grid[y][x] = y + 1
                if grid[y + 1][x + 1] == 0:
                    grid[y + 1][x + 1] = -1
    return grid


def colour(v: int) -> tuple[int, int, int] | None:
    if v == 0:
        return None
    if v < 0:
        return SHADOW
    k = (v - 1) / 6
    return tuple(round(a + (b - a) * k) for a, b in zip(TOP, BOTTOM))


def render(text: str) -> list[str]:
    grid = pixels(text)
    lines = []
    for y in range(0, len(grid), 2):
        out = []
        for top, bottom in zip(grid[y], grid[y + 1]):
            t, b = colour(top), colour(bottom)
            if t and b:
                out.append(f"{ESC}38;2;{t[0]};{t[1]};{t[2]}m{ESC}48;2;{b[0]};{b[1]};{b[2]}m▀{ESC}0m")
            elif t:
                out.append(f"{ESC}38;2;{t[0]};{t[1]};{t[2]}m▀{ESC}0m")
            elif b:
                out.append(f"{ESC}38;2;{b[0]};{b[1]};{b[2]}m▄{ESC}0m")
            else:
                out.append(" ")
        lines.append("".join(out).rstrip())
    return lines


def width_of(text: str) -> int:
    return len(pixels(text)[0])


def show(lines_of_text: list[str], subtitle: str) -> None:
    """Print the banner; each item of lines_of_text is one row of big letters."""
    fancy = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    columns = shutil.get_terminal_size((80, 24)).columns
    if fancy:
        for rows in (lines_of_text, [w for line in lines_of_text for w in line.split()]):
            if max(width_of(r) for r in rows) + 2 <= columns:
                for r in rows:
                    print()
                    for line in render(r):
                        print("  " + line)
                c = SUBTITLE_COLOUR
                print(f"\n  {ESC}38;2;{c[0]};{c[1]};{c[2]}m{subtitle}{ESC}0m")
                return
    print("\n" + " ".join(lines_of_text).title())
    print(subtitle)


def logo() -> None:
    """The Channel Translator banner used by the wizard and by 2 - Translate.bat."""
    show(["Channel Translator"], "by Wiktor Matyaszek  ·  wiktormatyaszek.pl")


if __name__ == "__main__":
    if sys.platform == "win32":
        os.system("")
    sys.stdout.reconfigure(encoding="utf-8")
    logo()
