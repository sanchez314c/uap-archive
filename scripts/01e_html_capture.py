#!/usr/bin/env python3
"""
01e_html_capture.py — HTML Asset Capture

Scans HTML files in the UAP collection, extracts PDF/document URLs,
and attempts to download the actual assets. Files that fail due to
bot protection are flagged for Playwright follow-up.

Downloads are saved alongside the source HTML file.
"""

import os
import re
import time
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import requests

# ── Config ──────────────────────────────────────────────────────────────
COLLECTION_ROOT = Path("/home/user/RAID/Personal-Files/UAP-Files")
DOWNLOAD_EXTENSIONS = {
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".csv",
    ".txt",
}
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
REQUEST_TIMEOUT = 30
RETRY_DELAY = 2

# ── Helpers ─────────────────────────────────────────────────────────────


def format_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(size_bytes) < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} TB"


def find_html_files(root: Path) -> list[Path]:
    """Find all HTML files excluding node_modules and .git."""
    html = []
    for dirpath, _, filenames in os.walk(root):
        if "node_modules" in dirpath or ".git" in dirpath:
            continue
        for fn in filenames:
            if fn.lower().endswith(".html"):
                html.append(Path(dirpath) / fn)
    return sorted(html)


def extract_urls(html_content: str, base_url: str | None = None) -> list[dict]:
    """Extract downloadable asset URLs from HTML content."""
    urls = []
    seen = set()

    # href and src attributes
    patterns = [
        re.compile(r'href=["\']([^"\']+)["\']', re.IGNORECASE),
        re.compile(r'src=["\']([^"\']+)["\']', re.IGNORECASE),
    ]

    for pattern in patterns:
        for match in pattern.finditer(html_content):
            url = match.group(1).strip()

            # Skip anchors, javascript, mailto
            if url.startswith(("#", "javascript:", "mailto:")):
                continue

            # Check extension
            parsed = urlparse(url)
            path = unquote(parsed.path)
            ext = Path(path).suffix.lower()

            if ext not in DOWNLOAD_EXTENSIONS:
                continue

            # Resolve relative URLs if base_url provided
            if base_url and not url.startswith(("http://", "https://")):
                url = urljoin(base_url, url)

            if url in seen:
                continue
            seen.add(url)

            urls.append(
                {
                    "url": url,
                    "extension": ext,
                    "filename": Path(path).name or f"download{ext}",
                }
            )

    return urls


def infer_base_url(html_content: str) -> str | None:
    """Try to extract a base URL from the HTML content."""
    # Check for <base href="...">
    base_match = re.search(
        r'<base\s+href=["\']([^"\']+)["\']', html_content, re.IGNORECASE
    )
    if base_match:
        return base_match.group(1)

    # Check for canonical URL
    canon_match = re.search(
        r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']',
        html_content,
        re.IGNORECASE,
    )
    if canon_match:
        return canon_match.group(1)

    # Check for og:url
    og_match = re.search(
        r'<meta\s+property=["\']og:url["\']\s+content=["\']([^"\']+)["\']',
        html_content,
        re.IGNORECASE,
    )
    if og_match:
        return og_match.group(1)

    return None


def download_asset(url: str, save_dir: Path, filename: str) -> dict:
    """Download a single asset. Returns result dict."""
    result = {
        "url": url,
        "filename": filename,
        "status": "unknown",
        "size": 0,
        "saved_to": None,
        "needs_playwright": False,
    }

    # Sanitize filename
    safe_name = re.sub(r"[^\w\-.]", "_", filename)
    if not safe_name:
        safe_name = "download.pdf"
    save_path = save_dir / safe_name

    # Don't re-download if already exists and non-empty
    if save_path.exists() and save_path.stat().st_size > 0:
        result["status"] = "already_exists"
        result["size"] = save_path.stat().st_size
        result["saved_to"] = str(save_path)
        return result

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/pdf,application/octet-stream,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        resp = requests.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
            stream=True,
            allow_redirects=True,
        )

        if resp.status_code == 200:
            content_type = resp.headers.get("content-type", "").lower()

            # Check if we got HTML back instead of a document (bot protection / redirect)
            if "text/html" in content_type:
                # Read first chunk to verify
                chunk = resp.content[:2000]
                if b"%PDF" in chunk[:10]:
                    # Actually a PDF with wrong content-type
                    pass
                else:
                    result["status"] = "bot_protection"
                    result["needs_playwright"] = True
                    return result

            # Save
            with open(save_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)

            result["status"] = "downloaded"
            result["size"] = save_path.stat().st_size
            result["saved_to"] = str(save_path)

            # Validate PDF header
            if save_path.suffix.lower() == ".pdf":
                with open(save_path, "rb") as f:
                    header = f.read(5)
                if header != b"%PDF-":
                    result["status"] = "invalid_content"
                    result["needs_playwright"] = True
                    save_path.unlink()  # Remove invalid file
                    result["saved_to"] = None

        elif resp.status_code == 403:
            result["status"] = "forbidden"
            result["needs_playwright"] = True
        elif resp.status_code == 404:
            result["status"] = "not_found"
        elif resp.status_code == 429:
            result["status"] = "rate_limited"
            result["needs_playwright"] = True
        else:
            result["status"] = f"http_{resp.status_code}"

    except requests.Timeout:
        result["status"] = "timeout"
        result["needs_playwright"] = True
    except requests.ConnectionError:
        result["status"] = "connection_error"
    except Exception as e:
        result["status"] = f"error: {type(e).__name__}: {e}"

    return result


def main():
    print("=" * 70)
    print("HTML ASSET CAPTURE")
    print("=" * 70)
    print(f"Collection: {COLLECTION_ROOT}")
    print()

    html_files = find_html_files(COLLECTION_ROOT)
    print(f"Found {len(html_files)} HTML files")
    print()

    total_urls = 0
    total_downloaded = 0
    total_failed = 0
    total_playwright = 0
    total_skipped = 0
    all_results = []

    for html_path in html_files:
        rel = html_path.relative_to(COLLECTION_ROOT)
        print(f"ANALYZING... {rel}")

        try:
            content = html_path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"  Could not read: {e}")
            continue

        base_url = infer_base_url(content)
        urls = extract_urls(content, base_url)

        if not urls:
            print("  No downloadable asset URLs found")
            print()
            continue

        print(
            f"  Found {len(urls)} asset URL(s)  (base: {base_url or 'none detected'})"
        )
        total_urls += len(urls)

        save_dir = html_path.parent
        for url_info in urls:
            result = download_asset(url_info["url"], save_dir, url_info["filename"])
            all_results.append({**result, "source_html": str(rel)})

            status_icon = {
                "downloaded": "+",
                "already_exists": "=",
                "bot_protection": "!",
                "forbidden": "!",
                "not_found": "x",
                "rate_limited": "!",
                "invalid_content": "!",
            }.get(result["status"], "?")

            size_str = format_size(result["size"]) if result["size"] else ""
            print(
                f"  [{status_icon}] {result['status']:20s}  {url_info['url'][:80]}  {size_str}"
            )

            if result["status"] == "downloaded":
                total_downloaded += 1
            elif result["needs_playwright"]:
                total_playwright += 1
            elif result["status"] == "already_exists":
                total_skipped += 1
            else:
                total_failed += 1

            # Polite delay between downloads
            if result["status"] == "downloaded":
                time.sleep(0.5)

        print()

    # ── Summary ─────────────────────────────────────────────────────────
    print("=" * 70)
    print("CAPTURE SUMMARY")
    print("=" * 70)
    print(f"  HTML files processed:    {len(html_files)}")
    print(f"  Asset URLs found:        {total_urls}")
    print(f"  Downloads succeeded:     {total_downloaded}")
    print(f"  Already existed:         {total_skipped}")
    print(f"  Failed (not found etc):  {total_failed}")
    print(f"  Needs Playwright:        {total_playwright}")
    print()

    if total_playwright > 0:
        print("PLAYWRIGHT FOLLOW-UP NEEDED:")
        for r in all_results:
            if r.get("needs_playwright"):
                print(f"  [{r['status']}] {r['url']}")
                print(f"    Source: {r['source_html']}")
        print()

    print("PROTOCOL COMPLETE")
    print("END OF LINE.")


if __name__ == "__main__":
    main()
