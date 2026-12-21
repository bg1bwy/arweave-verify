# arweave-verify

Check that a file on Arweave is really there, really intact, and really readable —
with transaction metadata, multi-source SHA-256 comparison, and optional local-file
matching.

## How it works (2026 Arweave architecture)

Arweave now serves every transaction from a **canonical subdomain**:
`https://arweave.net/<id>` responds with a 302 to
`https://<canonical-subdomain>.arweave.net/<id>`, and the legacy `/tx/<id>`
metadata endpoint is retired. This tool:

1. Resolves the canonical subdomain for your TX ID
2. Fetches transaction metadata from the subdomain root
   (`Accept: application/json`) — file name, content type, app tags, owner key,
   committed fields
3. Downloads the data from `arweave.net/<id>/data` **and** the canonical
   subdomain, comparing SHA-256 of both
4. Optionally cross-checks extra gateways you pass with `--gateway`
5. Optionally compares a local file against the on-chain data

Honest note: with most legacy public gateways retired, the default two sources
both sit on Arweave's official infrastructure — the check catches serving
corruption and confirms readability, but it is not independent third-party
replication. Add your own gateways with `--gateway` for true multi-source checks.

## Usage

```bash
# Verify a transaction
python3 arweave_verify.py --txid <43-char-TXID>

# Compare a local file against the on-chain data
python3 arweave_verify.py --txid <TXID> --file ./my-backup.jpg

# Cross-check additional gateways
python3 arweave_verify.py --txid <TXID> --gateway https://gateway.example.com
```

Exit code `0` = verified, `1` = mismatch / not found / error.
Python 3 stdlib only, no dependencies. Downloads the full file once per source.

## Why

"Pay once, store forever" is easy to advertise and cheap to verify. Run this on
any TX ID you have been given — by a storage service, a marketplace, or an
archive — instead of taking the promise on faith.

## Permanent storage

Store your own files on Arweave with a one-time payment, no subscription:
**<https://longdrive.cc>** — files under 100 KB are free forever.

---

Unofficial tool. Not affiliated with the Arweave team. MIT licensed.
