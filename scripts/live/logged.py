"""Note when a day's file entered Sigstore's public log, from the proof that GitHub's attestation step leaves behind.

    python scripts/live/logged.py --store live --day 2026-12-30 --bundle attestation.json --url https://github.com/...

The time comes from the log's entry, not from our clock. The whole proof is kept in proofs/DAY.json, so it can be checked without GitHub.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path

import pandas as pd

from maloti import live


def log_time(bundle: dict) -> pd.Timestamp:
    """The log's own time, or the signed time stamp that newer logs use instead."""
    m = bundle["verificationMaterial"]
    for e in m.get("tlogEntries", []):
        if int(e.get("integratedTime") or 0):
            return pd.Timestamp(int(e["integratedTime"]), unit="s")
    for s in m.get("timestampVerificationData", {}).get("rfc3161Timestamps", []):  # the first time in the signed statement
        if found := re.search(rb"\x18\x0f(\d{14})Z", base64.b64decode(s["signedTimestamp"])):
            return pd.to_datetime(found[1].decode(), format="%Y%m%d%H%M%S")
    raise SystemExit("The proof holds no time")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("store", "bundle"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    ap.add_argument("--day", required=True)
    ap.add_argument("--url", required=True)
    a = ap.parse_args(argv)
    text = a.bundle.read_text(encoding="utf-8").strip().splitlines()[-1]
    bundle, digest = json.loads(text), live.sha256(a.store / "outlooks" / f"{a.day}.json")
    said = json.loads(base64.b64decode(bundle["dsseEnvelope"]["payload"]))["subject"][0]["digest"]["sha256"]
    if said != digest:
        raise SystemExit("The proof is for another file")
    (a.store / "proofs").mkdir(exist_ok=True)
    (a.store / "proofs" / f"{a.day}.json").write_text(text + "\n", encoding="utf-8")
    f = a.store / "attested.json"
    log = json.loads(f.read_text()) if f.exists() else {}
    at = log_time(bundle)
    log[a.day] = {"sha256": digest, "logged_at": f"{at:%Y-%m-%dT%H:%M:%SZ}", "url": a.url, "in_time": bool(at <= pd.Timestamp(a.day) + live.DEADLINE)}
    f.write_text(json.dumps(dict(sorted(log.items())), indent=1) + "\n", encoding="utf-8")
    print(log[a.day])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
