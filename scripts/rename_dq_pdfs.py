"""
Safe dry-run PDF reorganization and consolidation utility for INTX-IQ Dhi Qar studies.

Reads `data/dq_registry.csv`, searches one or more PDF directories for each
`original_filename`, and prints a planned move/rename table WITHOUT touching any
files unless `--apply` is explicitly supplied.

When `--dest-dir` is provided (recommended: `raw_pdfs/dhi_qar`, gitignored),
all matched PDFs (including valid PDFs currently saved with `.bin` extensions)
are consolidated cleanly into that single directory using `proposed_filename`.

When run with `--apply`:
  - Moves/renames matched files safely (never overwrites an existing destination).
  - Writes `rename_rollback_log.json` mapping old paths to new paths for instant undo.

Usage:
    # Preview only (safe default)
    python scripts/rename_dq_pdfs.py --pdf-dir <dir1> --pdf-dir <dir2> --dest-dir raw_pdfs/dhi_qar

    # Apply consolidation & renames and write rollback log
    python scripts/rename_dq_pdfs.py --pdf-dir <dir1> --pdf-dir <dir2> --dest-dir raw_pdfs/dhi_qar --apply

    # Undo a previous apply run
    python scripts/rename_dq_pdfs.py --rollback rename_rollback_log.json
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


def load_registry(registry_path: Path) -> list[dict[str, str]]:
    with registry_path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def find_source_file(filename: str, search_dirs: list[Path]) -> Path | None:
    for d in search_dirs:
        candidate = d / filename
        if candidate.is_file():
            return candidate
    return None


def plan_renames(
    rows: list[dict[str, str]],
    search_dirs: list[Path],
    dest_dir: Path | None = None,
) -> tuple[list[tuple[Path, Path, dict[str, str]]], list[str]]:
    planned: list[tuple[Path, Path, dict[str, str]]] = []
    missing: list[str] = []
    for row in rows:
        orig = (row.get("original_filename") or "").strip()
        prop = (row.get("proposed_filename") or "").strip()
        if not orig or not prop:
            continue
        src = find_source_file(orig, search_dirs)
        if src is None:
            missing.append(orig)
            continue
        target_parent = dest_dir if dest_dir is not None else src.parent
        dst = target_parent / prop
        planned.append((src, dst, row))
    return planned, missing


def execute_rollback(rollback_log: Path) -> int:
    data = json.loads(rollback_log.read_text(encoding="utf-8"))
    entries = data.get("mappings", [])
    restored = 0
    for entry in reversed(entries):
        old_path = Path(entry["old_path"])
        new_path = Path(entry["new_path"])
        if not new_path.exists():
            print(f"[SKIP] Missing renamed file: {new_path}")
            continue
        if old_path.exists():
            print(f"[SKIP] Original path already exists: {old_path}")
            continue
        old_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(new_path), str(old_path))
        print(f"[ROLLBACK] {new_path} -> {old_path}")
        restored += 1
    print(f"Rollback complete: {restored}/{len(entries)} file(s) restored.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Safely preview or apply standardized INTX-IQ Dhi Qar PDF consolidation & renaming."
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path("data/dq_registry.csv"),
        help="Path to dq_registry.csv (default: data/dq_registry.csv)",
    )
    parser.add_argument(
        "--pdf-dir",
        type=Path,
        action="append",
        required=False,
        help="Directory containing source PDFs (repeatable).",
    )
    parser.add_argument(
        "--dest-dir",
        type=Path,
        default=None,
        help="Optional single target directory to consolidate all PDFs into (e.g., raw_pdfs/dhi_qar).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Preview planned renames without modifying files (default).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Execute moves/renames and write rename_rollback_log.json.",
    )
    parser.add_argument(
        "--rollback-log",
        type=Path,
        default=Path("rename_rollback_log.json"),
        help="Path to write rollback JSON on --apply (default: rename_rollback_log.json).",
    )
    parser.add_argument(
        "--rollback",
        type=Path,
        default=None,
        help="Restore original paths/filenames using a previously written rollback JSON.",
    )
    args = parser.parse_args(argv)

    if args.rollback is not None:
        return execute_rollback(args.rollback)

    if not args.pdf_dir:
        parser.error("Provide at least one --pdf-dir (or use --rollback <log.json>).")

    rows = load_registry(args.registry)
    planned, missing = plan_renames(rows, args.pdf_dir, args.dest_dir)

    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"=== INTX-IQ PDF Reorganization ({mode}) ===")
    print(f"Registry entries : {len(rows)}")
    print(f"Matched files    : {len(planned)}")
    print(f"Missing files    : {len(missing)}")
    if args.dest_dir is not None:
        print(f"Target directory : {args.dest_dir}")
    print()

    if args.apply and args.dest_dir is not None:
        args.dest_dir.mkdir(parents=True, exist_ok=True)

    mappings: list[dict[str, str]] = []
    for src, dst, row in planned:
        sid = row.get("study_id", "")
        tier = row.get("tier", "")
        status = row.get("status", "")
        if src.resolve() == dst.resolve():
            print(f"[NOOP]     {sid} ({tier}|{status}): {src.name}")
            continue
        if dst.exists():
            print(f"[CONFLICT] Destination already exists, skipping: {dst}")
            continue
        if args.apply:
            old_resolved = str(src.resolve())
            shutil.move(str(src), str(dst))
            new_resolved = str(dst.resolve())
            print(f"[MOVED]    {sid} ({tier}|{status}): {src.name} -> {dst}")
            mappings.append(
                {
                    "study_id": sid,
                    "old_path": old_resolved,
                    "new_path": new_resolved,
                }
            )
        else:
            print(f"[PLAN]     {sid} ({tier}|{status}): {src.name} -> {dst}")

    if missing:
        print("\nUnmatched original_filename entries:")
        for name in missing:
            print(f"  - {name}")

    if args.apply:
        payload = {
            "applied_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "registry": str(args.registry),
            "dest_dir": str(args.dest_dir) if args.dest_dir is not None else None,
            "mappings": mappings,
        }
        args.rollback_log.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"\nRollback log saved to: {args.rollback_log}")
    else:
        print("\nDry-run complete. No files were renamed, moved, or deleted.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
