"""Build a real news-article corpus for news-only AI analysis.

Source: the VIFX/fxstreet-id article URLs already captured in
``tools/scrapper/data/XAUUSD/vifx_XAUUSD_market_review.csv``. The pages carry a
JSON-LD ``NewsArticle`` block with a clean ``articleBody``, ``datePublished``
and ``headline``, so no HTML body guessing is needed.

No-look-ahead contract:
  * ``published_epoch`` comes from the page's own datePublished (UTC).
  * Consumers MUST select articles with published_epoch < event time.
  * The corpus keeps the raw fetched timestamp and a SHA256 of the body so a
    run can be audited later.

Run from the project root (stdlib only, no ML deps):

    python -m brain.article_feed --limit 5
    python -m brain.article_feed
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.scrapper import broker, http_fetch  # noqa: E402

REVIEW_CSV = ROOT / "tools" / "scrapper" / "data" / "XAUUSD" / "vifx_XAUUSD_market_review.csv"
OUT_CSV = Path(__file__).resolve().parent / "data" / "news_articles.csv"
MANIFEST = Path(__file__).resolve().parent / "data" / "article_fetch_manifest.jsonl"

FIELDS = [
    "article_id", "symbol", "published_epoch", "published_utc", "title",
    "author", "source_url", "text_source", "text", "char_count",
    "fetched_utc", "sha256",
]

_LD_JSON_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S,
)


def _epoch(iso: str) -> int:
    """Parse an ISO-8601 UTC timestamp to epoch seconds. 0 on failure."""
    if not iso:
        return 0
    s = str(iso).strip().replace("Z", "+00:00")
    # .NET-style 7-digit fractional seconds are not understood by fromisoformat.
    m = re.match(r"^(.*\.\d{6})\d+([+-]\d\d:\d\d)$", s)
    if m:
        s = m.group(1) + m.group(2)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return 0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _article_id(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    return re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")[:120]


def extract_jsonld_article(html: str) -> dict[str, Any]:
    """Return the first NewsArticle JSON-LD object, or {}."""
    for block in _LD_JSON_RE.findall(html):
        try:
            data = json.loads(block)
        except (ValueError, TypeError):
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and str(item.get("@type", "")).lower() == "newsarticle":
                return item
    return {}


def _source_urls(limit: int = 0) -> list[tuple[str, str]]:
    """Unique (url, fallback_title) pairs, oldest CSV order preserved."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    with REVIEW_CSV.open(newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            url = (row.get("url") or "").strip()
            if not url or url in seen:
                continue
            seen.add(url)
            out.append((url, (row.get("title") or "").strip()))
    return out[:limit] if limit else out


def _load_existing() -> dict[str, dict[str, str]]:
    if not OUT_CSV.exists():
        return {}
    with OUT_CSV.open(newline="", encoding="utf-8") as fh:
        return {r["source_url"]: {k: str(r.get(k, "") or "") for k in FIELDS}
                for r in csv.DictReader(fh)}


def _write(rows: list[dict[str, str]]) -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_CSV.with_suffix(".csv.tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    tmp.replace(OUT_CSV)


def _append_manifest(rec: dict[str, Any]) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")


def build(limit: int = 0, delay: float = 0.5, refresh: bool = False) -> dict[str, Any]:
    cfg = broker.load_config("vifx")
    opts = dict(
        timeout=int(cfg.get("timeout", 20)),
        user_agent=str(cfg.get("user_agent", "")),
        respect_robots=bool(cfg.get("respect_robots", True)),
        retries=2,
        backoff=0.5,
    )
    existing = {} if refresh else _load_existing()
    urls = _source_urls(limit)
    summary: dict[str, Any] = {"urls": len(urls), "kept": 0, "reused": 0,
                               "fetched": 0, "errors": 0, "no_article": 0}
    print(f"article feed: {len(urls)} unique URLs", flush=True)
    for i, (url, fallback_title) in enumerate(urls, 1):
        if url in existing and existing[url].get("text"):
            summary["reused"] += 1
            continue
        try:
            fetched = http_fetch.fetch(url, **opts)
            art = extract_jsonld_article(fetched.text())
            body = str(art.get("articleBody", "") or "").strip()
            source = "jsonld"
            if not body:
                body = fallback_title
                source = "headline_fallback"
            title = str(art.get("headline", "") or fallback_title).strip()
            author_raw = art.get("author", "")
            author = author_raw.get("name", "") if isinstance(author_raw, dict) else str(author_raw)
            pub_epoch = _epoch(str(art.get("datePublished", "") or ""))
            pub_iso = str(art.get("datePublished", "") or "")
            rec = {
                "article_id": _article_id(url),
                "symbol": "XAUUSD",
                "published_epoch": str(pub_epoch),
                "published_utc": pub_iso,
                "title": title,
                "author": str(author),
                "source_url": url,
                "text_source": source,
                "text": body,
                "char_count": str(len(body)),
                "fetched_utc": fetched.fetched_utc,
                "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            }
            existing[url] = rec
            if source == "jsonld":
                summary["fetched"] += 1
            else:
                summary["no_article"] += 1
            _append_manifest({"article_url": url, "status": "ok", "source": source,
                              "published_epoch": pub_epoch, "chars": len(body),
                              "fetched_utc": fetched.fetched_utc})
        except Exception as exc:  # keep crawling; report at the end
            summary["errors"] += 1
            _append_manifest({"article_url": url, "status": "error",
                              "error": f"{type(exc).__name__}: {exc}"})
            print(f"  [{i}/{len(urls)}] ERROR {type(exc).__name__}: {exc}", flush=True)
        if delay and i < len(urls):
            time.sleep(delay)
        if i % 10 == 0 or i == len(urls):
            print(f"  [{i}/{len(urls)}] kept={len(existing)} fetched={summary['fetched']} "
                  f"errors={summary['errors']}", flush=True)
    _write(list(existing.values()))
    summary["kept"] = len(existing)
    summary["out"] = str(OUT_CSV)
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build real news article corpus (JSON-LD bodies)")
    ap.add_argument("--limit", type=int, default=0, help="first N unique URLs (0 = all)")
    ap.add_argument("--delay", type=float, default=0.5)
    ap.add_argument("--refresh", action="store_true", help="refetch even cached URLs")
    args = ap.parse_args(argv)
    print(json.dumps(build(limit=args.limit, delay=args.delay, refresh=args.refresh),
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
