#!/usr/bin/env python3
"""arweave-verify — check that an Arweave transaction's data is intact and readable.

2026 architecture note: Arweave now serves each transaction from a *canonical
subdomain* — `https://arweave.net/<id>` 302-redirects to it, and the legacy
`/tx/<id>` metadata endpoint is retired. Transaction metadata is available from
the canonical subdomain root with `Accept: application/json`.

Usage:
  arweave_verify.py --txid <TXID>
  arweave_verify.py --txid <TXID> --file ./local-copy.bin
  arweave_verify.py --txid <TXID> --gateway https://your-gateway.example

Exit codes: 0 = verified, 1 = mismatch / not found / error.
Stdlib only. Unofficial tool. https://longdrive.cc
"""
import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request

PRIMARY = "https://arweave.net"
UA = "arweave-verify/2.0 (+https://longdrive.cc)"
TIMEOUT = 120


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http(url, accept=None, follow=True):
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect())
    headers = {"User-Agent": UA}
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    return opener.open(req, timeout=TIMEOUT)


def stream_sha256(url):
    with http(url) as r:
        h = hashlib.sha256()
        n = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def file_sha256(path):
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def _base_from_loc(loc):
    if loc.startswith("//"):
        loc = "https:" + loc
    return "/".join(loc.split("/")[:3])


def resolve_canonical(txid):
    """arweave.net/<id> 302s to the canonical subdomain; return its base URL."""
    try:
        with http(f"{PRIMARY}/{txid}", follow=False) as r:
            loc = r.headers.get("Location")
            if loc:
                return _base_from_loc(loc), None
            return PRIMARY, None
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location") if e.headers else None
        if e.code in (301, 302, 303, 307, 308) and loc:
            return _base_from_loc(loc), None
        return None, e.code
    except Exception as e:
        return None, str(e)


def fetch_meta(base, txid):
    try:
        with http(f"{base}/", accept="application/json") as r:
            d = json.loads(r.read().decode("utf-8"))
        return d, (d.get("commitments") or {}).get(txid) or {}
    except Exception:
        return None, None


def tag(commit, name):
    for t in (commit.get("original-tags") or {}).values():
        if (t.get("name") or "").lower() == name.lower():
            return t.get("value")
    return None


def main():
    ap = argparse.ArgumentParser(
        description="Verify Arweave permanent-storage integrity (canonical subdomain + gateway data check)"
    )
    ap.add_argument("--txid", required=True, help="Arweave transaction ID (43 chars)")
    ap.add_argument("--file", help="optional local file to compare against on-chain data")
    ap.add_argument("--gateway", action="append", default=[],
                    help="extra gateway base URL to cross-check (repeatable)")
    args = ap.parse_args()
    txid = args.txid.strip()

    print(f"Transaction : {txid}")
    base, err = resolve_canonical(txid)
    if base is None:
        if err == 404:
            print("RESULT: NOT FOUND — no such transaction on arweave.net")
        else:
            print(f"RESULT: ERROR — cannot resolve transaction ({err})")
        sys.exit(1)
    if base != PRIMARY:
        print(f"Canonical   : {base}")

    # --- metadata (best effort) ---
    meta, commit = fetch_meta(base, txid)
    if meta:
        app = meta.get("app-name") or tag(commit, "App-Name")
        ctype = tag(commit, "Content-Type")
        fname = tag(commit, "File-Name")
        if fname:
            print(f"File        : {fname}")
        if ctype:
            print(f"Content-Type: {ctype}")
        if app:
            print(f"App         : {app}")
        owner = commit.get("owner") or ""
        if owner:
            print(f"Owner key   : {owner[:32]}...")
        committed = commit.get("committed")
        if committed:
            print(f"Committed   : {', '.join(committed)}")
    else:
        print("Metadata    : (unavailable — continuing with data check)")

    # --- data integrity across sources ---
    sources = [(f"{PRIMARY}/{txid}/data", "arweave.net /data")]
    if base != PRIMARY:
        sources.append((f"{base}/{txid}", "canonical subdomain"))
    for gw in args.gateway:
        sources.append((gw.rstrip("/") + f"/{txid}", f"gateway {gw}"))

    hashes = {}
    print("\nData check:")
    rc = 0
    for url, label in sources:
        try:
            h, n = stream_sha256(url)
            hashes[label] = h
            print(f"  {label:28s} OK    sha256={h[:16]}...  bytes={n:,}")
        except Exception as e:
            hashes[label] = None
            print(f"  {label:28s} FAIL  {e}")
            rc = 1

    ok = [h for h in hashes.values() if h]
    if len(ok) >= 2 and len(set(ok)) == 1:
        print("\nRESULT: VERIFIED — all reachable sources return identical data")
    elif len(ok) == 1:
        print("\nRESULT: WARNING — only one source answered; cross-check unavailable")
    else:
        print("\nRESULT: MISMATCH or unreachable — inspect above")
        rc = 1

    # --- optional local file comparison ---
    if args.file:
        try:
            lh, ln = file_sha256(args.file)
        except OSError as e:
            print(f"RESULT: ERROR reading local file — {e}")
            sys.exit(1)
        print(f"\nLocal file  : {args.file}")
        print(f"            sha256={lh}  bytes={ln:,}")
        if rc == 0 and lh in set(ok):
            print("RESULT: LOCAL FILE MATCHES on-chain data")
        else:
            print("RESULT: LOCAL FILE DOES NOT MATCH on-chain data")
            rc = 1

    sys.exit(rc)


if __name__ == "__main__":
    main()
