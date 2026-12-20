"""
Standalone manual CLI utility to check DOIs in INTX-IQ for Crossref retraction
or update notices.

Design invariants:
  - NEVER imported or executed by `scripts/audit.py` or automated offline CI.
  - Uses Python standard library only (zero extra package dependencies).
  - Applies explicit network timeouts and degrades gracefully when offline,
    recording errors cleanly in `data/retraction_check_report.csv`.

Usage:
    python scripts/check_retractions.py
    python scripts/check_retractions.py --input data/raw_extracted.csv --output data/retraction_check_report.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_RETRACTION_TYPES = frozenset(
    {
        "retraction",
        "withdrawal",
        "removal",
        "expression_of_concern",
        "expression-of-concern",
        "retracted",
    }
)


def _extract_doi(raw_value: str) -> str:
    s = (raw_value or "").strip()
    if not s:
        return ""
    lower = s.lower()
    if lower.startswith("https://doi.org/"):
        s = s[len("https://doi.org/") :].strip()
    elif lower.startswith("http://doi.org/"):
        s = s[len("http://doi.org/") :].strip()
    elif lower.startswith("doi:"):
        s = s[len("doi:") :].strip()
    return s if _DOI_RE.match(s) else ""


def check_doi_crossref(
    doi: str, *, timeout: float = 10.0, user_agent: str = "INTX-IQ-RetractionChecker/0.1 (mailto:research@intx-iq.local)"
) -> dict[str, str]:
    """Query Crossref Works API for a single DOI and return structured status."""
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    encoded = urllib.parse.quote(doi, safe="")
    url = f"https://api.crossref.org/works/{encoded}"
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = getattr(resp, "status", 200)
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {
            "doi": doi,
            "status": f"HTTP_{exc.code}",
            "is_retracted": "unknown",
            "update_types": "",
            "notice_dois": "",
            "detail": str(exc.reason),
            "checked_at_utc": checked_at,
        }
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {
            "doi": doi,
            "status": "CHECK_FAILED_OFFLINE",
            "is_retracted": "unknown",
            "update_types": "",
            "notice_dois": "",
            "detail": f"{type(exc).__name__}: {exc}",
            "checked_at_utc": checked_at,
        }

    if status_code != 200:
        return {
            "doi": doi,
            "status": f"HTTP_{status_code}",
            "is_retracted": "unknown",
            "update_types": "",
            "notice_dois": "",
            "detail": "Unexpected HTTP status",
            "checked_at_utc": checked_at,
        }

    message = payload.get("message", {}) if isinstance(payload, dict) else {}
    updates = message.get("update-to") or []
    relation = message.get("relation") or {}

    update_types: list[str] = []
    notice_dois: list[str] = []
    retracted_flag = False

    if isinstance(updates, list):
        for upd in updates:
            if not isinstance(upd, dict):
                continue
            utype = str(upd.get("type") or "").strip().lower()
            if utype:
                update_types.append(utype)
            if utype in _RETRACTION_TYPES:
                retracted_flag = True
            udoi = str(upd.get("DOI") or "").strip()
            if udoi:
                notice_dois.append(udoi)

    if isinstance(relation, dict):
        for rel_key in ("is-retracted-by", "is-withdrawn-by", "has-expression-of-concern"):
            rel_items = relation.get(rel_key)
            if isinstance(rel_items, list) and rel_items:
                retracted_flag = True
                update_types.append(rel_key)
                for item in rel_items:
                    if isinstance(item, dict) and item.get("id"):
                        notice_dois.append(str(item["id"]))

    return {
        "doi": doi,
        "status": "RETRACTION_OR_CONCERN_FOUND" if retracted_flag else "OK_NO_RETRACTION_FOUND",
        "is_retracted": "true" if retracted_flag else "false",
        "update_types": "; ".join(dict.fromkeys(update_types)),
        "notice_dois": "; ".join(dict.fromkeys(notice_dois)),
        "detail": "",
        "checked_at_utc": checked_at,
    }


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(
        description="Manually check DOIs in raw_extracted.csv against Crossref retraction notices."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw_extracted.csv"),
        help="Input CSV containing a 'doi_or_url' column (default: data/raw_extracted.csv)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/retraction_check_report.csv"),
        help="Output report CSV path (default: data/retraction_check_report.csv)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="HTTP timeout per DOI request in seconds (default: 10.0)",
    )
    args = parser.parse_args(argv)

    dois: list[str] = []
    if args.input.exists():
        with args.input.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                doi = _extract_doi(row.get("doi_or_url", ""))
                if doi and doi not in dois:
                    dois.append(doi)

    fieldnames = [
        "doi",
        "status",
        "is_retracted",
        "update_types",
        "notice_dois",
        "detail",
        "checked_at_utc",
    ]
    rows = [check_doi_crossref(doi, timeout=args.timeout) for doi in dois]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return args.output


if __name__ == "__main__":
    main()
