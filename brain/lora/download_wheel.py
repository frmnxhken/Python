"""Resumable downloader for the large CUDA torch wheel on slow connections.

Unlike pip, this keeps a .part file and uses HTTP Range requests, so an
interrupted download can be continued later without starting over.

Example:
  python brain/lora/download_wheel.py \
    --url "https://download.pytorch.org/whl/cu128/torch-2.11.0%2Bcu128-cp312-cp312-win_amd64.whl" \
    --out "$TEMP/opencode/wheels/torch-2.11.0+cu128-cp312-cp312-win_amd64.whl" \
    --sha256 7c78215c3af4f62e63f2b2e360f1722fc719b0853c7ac22666483d9810613a4c
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

CHUNK = 8 * 1024 * 1024  # 8 MiB per ranged request
MIB = 1024 * 1024


def fetch_exact(url: str, start: int, end: int, retries: int = 8,
                backoff: float = 2.0) -> bytes:
    want = end - start + 1
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"Range": f"bytes={start}-{end}",
                         "User-Agent": "Mozilla/5.0 (resumable-wheels)"},
            )
            with urllib.request.urlopen(req, timeout=60) as r:
                if r.status != 206:
                    raise OSError(f"expected HTTP 206, got {r.status}")
                data = r.read()
            if len(data) != want:
                raise OSError(f"short read {len(data)} != {want}")
            return data
        except Exception as exc:
            if attempt == retries:
                raise
            wait = min(backoff * (2 ** attempt), 30)
            print(f"  retry {attempt + 1}/{retries} after {wait:.0f}s: {exc}",
                  flush=True)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sha256", default=None, help="verify after download")
    ap.add_argument("--retries", type=int, default=8)
    args = ap.parse_args()

    out = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    status = out.with_name(out.name + ".status.json")

    existing = part.stat().st_size if part.exists() else 0
    # Any .part with a different Content-Length is restarted cleanly.
    req = urllib.request.Request(args.url, headers={"Range": f"bytes={existing}-"})
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status == 200 and existing:
            print("server ignored Range; restarting from 0", flush=True)
            existing = 0
            part.unlink(missing_ok=True)
        total = existing + int(r.headers["Content-Length"])

    if out.exists() and out.stat().st_size == total:
        if args.sha256 and sha256_file(out).lower() != args.sha256.lower():
            print("existing wheel failed SHA256; re-downloading", flush=True)
            out.unlink()
        else:
            print(f"already complete -> {out}", flush=True)
            return 0

    print(f"downloading {out.name}: {existing/MIB:.1f} / {total/MIB:.1f} MiB",
          flush=True)
    t0 = time.time()
    start_bytes = existing
    with part.open("ab" if existing else "wb") as fh:
        pos = existing
        while pos < total:
            end = min(pos + CHUNK, total) - 1
            data = fetch_exact(args.url, pos, end, args.retries)
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
            pos = end + 1
            now = time.time()
            elapsed = max(now - t0, 1e-6)
            speed = (pos - start_bytes) / elapsed / 1024
            eta = (total - pos) / max(speed * 1024, 1)
            pct = 100.0 * pos / total
            line = (f"  {pct:5.1f}%  {pos/MIB:8.1f}/{total/MIB:.1f} MiB  "
                    f"{speed:6.0f} KB/s  ETA {eta/60:5.1f} min")
            print(line, flush=True)
            status.write_text(json.dumps({
                "file": str(out), "bytes": pos, "total": total,
                "percent": round(pct, 2), "speed_kb_s": round(speed),
                "eta_min": round(eta / 60, 1),
                "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
            }, indent=2), encoding="utf-8")

    if part.stat().st_size != total:
        raise SystemExit(f"incomplete: {part.stat().st_size} != {total}")
    if args.sha256:
        digest = sha256_file(part)
        if digest.lower() != args.sha256.lower():
            raise SystemExit(f"SHA256 mismatch: {digest} != {args.sha256}")
        print(f"SHA256 OK: {digest}", flush=True)
    os.replace(part, out)
    status.write_text(json.dumps({
        "file": str(out), "bytes": total, "total": total, "percent": 100,
        "status": "COMPLETE", "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, indent=2), encoding="utf-8")
    print(f"DONE -> {out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
