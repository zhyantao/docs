#!/usr/bin/env python3
"""Rebuild the subsetted Source Han Serif SC webfonts for the Tufte theme.

The full Noto Serif SC / Source Han Serif SC is ~11 MB per weight. Instead of
shipping it whole, this script subsets it to exactly the CJK characters that
appear in the built site (build/html) plus the docs sources, and writes a
compact woff2 per weight to docs/_static/fonts/source-han-serif-sc/.

Latin glyphs are deliberately excluded: Latin text renders in ET Book, and the
@font-face rules in css/tufte.css claim only the CJK Unicode blocks.

Usage:
    .venv/bin/python tools/subset_cjk_fonts.py \
        --regular /path/to/NotoSerifSC-Regular.otf \
        --semibold /path/to/NotoSerifSC-SemiBold.otf

Requires fonttools + brotli (pip install fonttools brotli).
"""

import argparse
import html
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
HTML_DIR = REPO / "build" / "html"
SRC_DIR = REPO / "docs"
OUT_DIR = REPO / "docs" / "_static" / "fonts" / "source-han-serif-sc"

# Unicode blocks the @font-face rules claim (see css/tufte.css).
CJK_RANGES = (
    (0x3000, 0x303F),  # CJK symbols & punctuation
    (0x3400, 0x4DBF),  # CJK Extension A
    (0x4E00, 0x9FFF),  # CJK Unified Ideographs
    (0xF900, 0xFAFF),  # CJK Compatibility Ideographs
    (0xFF00, 0xFFEF),  # Halfwidth & fullwidth forms
)

SKIP_DIRS = {"_build", "_static", "_tmp", ".git", ".venv", "node_modules", "build"}
SOURCE_SUFFIXES = {
    ".md", ".rst", ".ipynb", ".py", ".cpp", ".c", ".cc", ".h", ".hpp",
    ".java", ".json", ".yaml", ".yml", ".csv", ".txt", ".sh", ".js", ".vue",
}


def in_cjk(char: str) -> bool:
    return any(lo <= ord(char) <= hi for lo, hi in CJK_RANGES)


def read_text(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def collect_from_html(root: pathlib.Path) -> set[str]:
    chars: set[str] = set()
    for f in root.rglob("*.html"):
        text = read_text(f)
        # Strip scripts/styles/tags so we only subset what is rendered.
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        for c in html.unescape(text):
            if in_cjk(c):
                chars.add(c)
    return chars


def collect_from_sources(root: pathlib.Path) -> set[str]:
    chars: set[str] = set()
    for f in root.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in f.parts):
            continue
        for c in read_text(f):
            if in_cjk(c):
                chars.add(c)
    return chars


def subset(otf: pathlib.Path, chars: str, out: pathlib.Path) -> None:
    text_file = out.with_suffix(".chars.txt")
    text_file.write_text(chars, encoding="utf-8")
    subprocess.run(
        [
            sys.executable, "-m", "fontTools.subset",
            str(otf),
            f"--text-file={text_file}",
            "--layout-features=*",
            "--flavor=woff2",
            f"--output-file={out}",
        ],
        check=True,
    )
    text_file.unlink()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--regular", required=True, type=pathlib.Path)
    ap.add_argument("--semibold", required=True, type=pathlib.Path)
    args = ap.parse_args()

    if not HTML_DIR.is_dir():
        print(f"warning: {HTML_DIR} not found — run `make html` first so the "
              "inventory covers the rendered site; collecting sources only.")

    chars: set[str] = set()
    chars |= collect_from_html(HTML_DIR) if HTML_DIR.is_dir() else set()
    chars |= collect_from_sources(SRC_DIR)
    chars = set(sorted(chars))
    text = "".join(chars)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    weights = {"regular": args.regular, "semibold": args.semibold}
    for name, otf in weights.items():
        out = OUT_DIR / f"source-han-serif-sc-{name}.woff2"
        subset(otf, text, out)
        print(f"{out.relative_to(REPO)}  ({out.stat().st_size / 1024:.0f} KiB)")

    print(f"\n{len(chars)} unique CJK characters, "
          f"weights: {', '.join(weights)}")


if __name__ == "__main__":
    main()
