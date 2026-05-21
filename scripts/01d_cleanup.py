#!/usr/bin/env python3
"""
01d_cleanup.py — UAP Collection Diagnostic Report

Scans the full UAP-Files collection and reports:
  1. Empty directories
  2. HTML files (legitimate content vs stubs)
  3. Files under 1KB (possibly broken downloads)
  4. Duplicate basenames across directories
  5. Git repos and node_modules in the tree

READ-ONLY. Does not delete, move, or modify anything.
"""

import os
import re
import sys
from pathlib import Path
from collections import defaultdict

# ── Config ──────────────────────────────────────────────────────────────
COLLECTION_ROOT = Path("/home/user/RAID/Personal-Files/UAP-Files")

# Regex to strip HTML tags
TAG_RE = re.compile(r"<[^>]+>")


def format_size(size_bytes: int) -> str:
    """Human-readable size."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size_bytes) < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} PB"


def find_empty_dirs(root: Path) -> list[Path]:
    """Find directories that contain no files (recursively empty)."""
    empty = []
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        p = Path(dirpath)
        # Skip node_modules and .git internals
        if "node_modules" in p.parts or ".git" in p.parts:
            continue
        # Empty if no files AND no non-empty subdirs
        if not filenames and not dirnames:
            empty.append(p)
    return sorted(empty)


def classify_html(filepath: Path) -> dict:
    """Read an HTML file and classify it."""
    result = {
        "path": str(filepath),
        "size": filepath.stat().st_size,
        "text_length": 0,
        "classification": "unknown",
        "title": None,
        "pdf_links": [],
    }

    try:
        content = filepath.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        result["classification"] = f"unreadable: {e}"
        return result

    # Extract title
    title_match = re.search(r"<title[^>]*>([^<]+)</title>", content, re.IGNORECASE)
    if title_match:
        result["title"] = title_match.group(1).strip()

    # Strip tags, measure meaningful text
    text = TAG_RE.sub(" ", content)
    text = re.sub(r"\s+", " ", text).strip()
    result["text_length"] = len(text)

    # Extract PDF links
    pdf_links = re.findall(r'href=["\']([^"\']*\.pdf[^"\']*)["\']', content, re.IGNORECASE)
    result["pdf_links"] = pdf_links

    if len(text) > 500:
        result["classification"] = "legitimate"
    elif len(text) > 100:
        result["classification"] = "minimal"
    else:
        result["classification"] = "stub/error"

    return result


def find_small_files(root: Path, max_bytes: int = 1024) -> list[dict]:
    """Find files under max_bytes that might be broken downloads."""
    small = []
    for dirpath, _, filenames in os.walk(root):
        # Skip node_modules and .git
        if "node_modules" in dirpath or ".git" in dirpath:
            continue
        for fn in filenames:
            fp = Path(dirpath) / fn
            try:
                size = fp.stat().st_size
            except OSError:
                continue
            if size < max_bytes and not fn.endswith(("-metadata.json",)):
                entry = {
                    "path": str(fp),
                    "size": size,
                    "ext": fp.suffix.lower(),
                    "valid_header": None,
                }
                # PDF header check
                if fp.suffix.lower() == ".pdf":
                    try:
                        with open(fp, "rb") as f:
                            header = f.read(5)
                        entry["valid_header"] = header == b"%PDF-"
                    except Exception:
                        entry["valid_header"] = False

                small.append(entry)
    return sorted(small, key=lambda x: x["size"])


def find_duplicate_basenames(root: Path) -> dict[str, list[str]]:
    """Find files with the same basename in different directories."""
    name_map: dict[str, list[str]] = defaultdict(list)
    for dirpath, _, filenames in os.walk(root):
        if "node_modules" in dirpath or ".git" in dirpath:
            continue
        for fn in filenames:
            fp = Path(dirpath) / fn
            name_map[fn].append(str(fp))

    # Only return dupes
    return {name: paths for name, paths in sorted(name_map.items()) if len(paths) > 1}


def find_git_and_nodemodules(root: Path) -> tuple[list[Path], list[Path]]:
    """Find .git directories and node_modules in the tree."""
    git_repos = []
    node_modules = []
    for dirpath, dirnames, _ in os.walk(root):
        p = Path(dirpath)
        if p.name == ".git":
            git_repos.append(p.parent)
            dirnames.clear()  # Don't descend into .git
        elif p.name == "node_modules":
            node_modules.append(p)
            dirnames.clear()  # Don't descend into node_modules
    return sorted(git_repos), sorted(node_modules)


def main():
    print("=" * 70)
    print("UAP COLLECTION DIAGNOSTIC REPORT")
    print("=" * 70)
    print(f"Collection root: {COLLECTION_ROOT}")
    print()

    # ── 1. Empty Directories ────────────────────────────────────────────
    print("ANALYZING... Empty directories")
    empty_dirs = find_empty_dirs(COLLECTION_ROOT)
    print(f"\n[1] EMPTY DIRECTORIES ({len(empty_dirs)} found)")
    print("-" * 50)
    if empty_dirs:
        for d in empty_dirs:
            rel = d.relative_to(COLLECTION_ROOT)
            print(f"  {rel}/")
    else:
        print("  None found.")
    print()

    # ── 2. HTML File Classification ─────────────────────────────────────
    print("ANALYZING... HTML files")
    html_files = []
    for dirpath, _, filenames in os.walk(COLLECTION_ROOT):
        if "node_modules" in dirpath or ".git" in dirpath:
            continue
        for fn in filenames:
            if fn.lower().endswith(".html"):
                html_files.append(Path(dirpath) / fn)

    print(f"\n[2] HTML FILES ({len(html_files)} found)")
    print("-" * 50)
    for hf in sorted(html_files):
        info = classify_html(hf)
        rel = Path(info["path"]).relative_to(COLLECTION_ROOT)
        status = info["classification"].upper()
        title = info["title"] or "(no title)"
        pdf_count = len(info["pdf_links"])

        print(f"  [{status}] {rel}")
        print(f"    Size: {format_size(info['size'])}  |  Text: {info['text_length']} chars  |  Title: {title}")
        if pdf_count:
            print(f"    PDF links found: {pdf_count}")
            for link in info["pdf_links"][:5]:
                print(f"      -> {link[:120]}")
            if pdf_count > 5:
                print(f"      ... and {pdf_count - 5} more")
        print()

    # ── 3. Small Files (<1KB) ───────────────────────────────────────────
    print("ANALYZING... Files under 1KB")
    small_files = find_small_files(COLLECTION_ROOT)
    print(f"\n[3] FILES UNDER 1KB ({len(small_files)} found)")
    print("-" * 50)
    if small_files:
        for sf in small_files:
            rel = Path(sf["path"]).relative_to(COLLECTION_ROOT)
            header_info = ""
            if sf["ext"] == ".pdf":
                header_info = f"  [{'VALID' if sf['valid_header'] else 'INVALID'} PDF header]"
            print(f"  {format_size(sf['size']):>8s}  {rel}{header_info}")
    else:
        print("  None found.")
    print()

    # ── 4. Duplicate Basenames ──────────────────────────────────────────
    print("ANALYZING... Duplicate filenames")
    dupes = find_duplicate_basenames(COLLECTION_ROOT)
    print(f"\n[4] DUPLICATE FILENAMES ({len(dupes)} names with duplicates)")
    print("-" * 50)
    if dupes:
        # Show top 30 by count
        for name, paths in sorted(dupes.items(), key=lambda x: -len(x[1]))[:30]:
            print(f"  {name} ({len(paths)} copies)")
            for p in paths[:5]:
                rel = Path(p).relative_to(COLLECTION_ROOT)
                print(f"    -> {rel}")
            if len(paths) > 5:
                print(f"    ... and {len(paths) - 5} more")
        if len(dupes) > 30:
            print(f"\n  ... {len(dupes) - 30} more duplicate names not shown")
    else:
        print("  None found.")
    print()

    # ── 5. Git Repos & node_modules ─────────────────────────────────────
    print("ANALYZING... Git repos and node_modules")
    git_repos, node_modules = find_git_and_nodemodules(COLLECTION_ROOT)
    print(f"\n[5] GIT REPOS & NODE_MODULES")
    print("-" * 50)
    print(f"  Git repositories ({len(git_repos)}):")
    if git_repos:
        for g in git_repos:
            rel = g.relative_to(COLLECTION_ROOT)
            print(f"    {rel}/")
    else:
        print("    None found.")

    print(f"\n  node_modules ({len(node_modules)}):")
    if node_modules:
        for nm in node_modules:
            rel = nm.relative_to(COLLECTION_ROOT)
            # Get size
            try:
                size = sum(
                    f.stat().st_size
                    for f in nm.rglob("*")
                    if f.is_file()
                )
                print(f"    {rel}/  ({format_size(size)})")
            except Exception:
                print(f"    {rel}/  (size unknown)")
    else:
        print("    None found.")
    print()

    # ── Summary ─────────────────────────────────────────────────────────
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"  Empty directories:     {len(empty_dirs)}")
    print(f"  HTML files:            {len(html_files)}")
    legitimate = sum(1 for h in html_files if classify_html(h)["classification"] == "legitimate")
    print(f"    Legitimate:          {legitimate}")
    print(f"    Stubs/minimal:       {len(html_files) - legitimate}")
    print(f"  Small files (<1KB):    {len(small_files)}")
    print(f"  Duplicate basenames:   {len(dupes)}")
    print(f"  Git repos:             {len(git_repos)}")
    print(f"  node_modules dirs:     {len(node_modules)}")
    print()
    print("PROTOCOL COMPLETE")
    print("END OF LINE.")


if __name__ == "__main__":
    main()
