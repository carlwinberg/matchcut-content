#!/usr/bin/env python3
"""Build authored YAML packs into prebuilt SQLite packs + manifest (MCG-27, MCG-28).

Reads packs/*.yaml, validates each with the SAME gate as tools/validate.py
(schema + lint — no second source of truth), writes one
dist/<id>-<packVersion>.sqlite per pack in the pack_format/schema.sql format, and
emits dist/manifest.json (the surface the client polls — MCG-4) listing each pack
with its size + sha256. The build self-verifies the manifest against the files.
The full answer key ships in the file (soft board); it is never stripped.

packVersion: authored in the YAML and required by the schema (start at 1, bump
when a shipped pack is revised). The manifest (MCG-28) reads this value.

Byte-level reproducibility (stable checksums) is MCG-29; this builder is
functionally idempotent (same input -> same filenames + rows).

Usage:
  python tools/build_packs.py [--out dist] [pack.yaml ...]   # defaults to packs/*.yaml
Exit non-zero if any pack is invalid or fails to build.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

# Make `tools` importable when run as a script (python tools/build_packs.py).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.validate import ROOT, check_pack, load_pack, load_validator  # noqa: E402

PACK_FORMAT_SQL = (ROOT / "pack_format" / "schema.sql").read_text()
MANIFEST_VERSION = 1
MANIFEST_NAME = "manifest.json"


def build_pack(data: dict, out_dir: Path, pack_version: int | None = None) -> Path:
    """Write one pack dict into a SQLite file in the MCG-26 format. Returns the path.

    pack_version defaults to the authored packVersion (required by the schema);
    pass an explicit value only to override (e.g. determinism tests, MCG-29).
    """
    pack_version = pack_version if pack_version is not None else data["packVersion"]
    out_path = out_dir / f"{data['id']}-{pack_version}.sqlite"
    if out_path.exists():
        out_path.unlink()

    con = sqlite3.connect(out_path)
    try:
        # Determinism (MCG-29): fixed page size + encoding before any page is
        # written, explicit row order on insert, VACUUM to canonicalize at the
        # end. See pack_format/README.md "Reproducibility".
        con.execute("PRAGMA page_size = 4096")
        con.execute("PRAGMA encoding = 'UTF-8'")
        con.executescript(PACK_FORMAT_SQL)
        lb = data["leaderboard"]
        con.execute(
            "INSERT INTO pack VALUES (?,?,?,?,?,?,?,?)",
            (data["id"], data["title"], data["theme"], data["schemaVersion"],
             pack_version, data["releaseDate"], lb["opens"], lb["closes"]),
        )
        for q_ordinal, q in enumerate(data["questions"], start=1):
            entity = q.get("entity")
            con.execute(
                "INSERT INTO question "
                "(id, ordinal, type, difficulty, prompt, explanation, source, "
                " entity_tmdb_id, entity_tmdb_type, entity_title, entity_year) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (q["id"], q_ordinal, q["type"], q["difficulty"], q["prompt"],
                 q["explanation"], q["source"],
                 entity["tmdbId"] if entity else None,
                 entity["tmdbType"] if entity else None,
                 entity["title"] if entity else None,
                 entity["year"] if entity else None),
            )
            for o_ordinal, o in enumerate(q["options"], start=1):
                con.execute(
                    "INSERT INTO option VALUES (?,?,?,?,?)",
                    (q["id"], o["id"], o_ordinal, o["text"], 1 if o.get("correct") else 0),
                )
        con.commit()
        con.execute("VACUUM")  # canonical, compact layout (deterministic)
    finally:
        con.close()
    return out_path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_entry(data: dict, pack_path: Path) -> dict:
    """Manifest record for one built pack — what the client polls (MCG-28)."""
    return {
        "id": data["id"],
        "packVersion": data["packVersion"],
        "schemaVersion": data["schemaVersion"],
        "releaseDate": data["releaseDate"],
        "leaderboard": {
            "opens": data["leaderboard"]["opens"],
            "closes": data["leaderboard"]["closes"],
        },
        "file": pack_path.name,
        "size": pack_path.stat().st_size,
        "sha256": sha256_file(pack_path),
    }


def write_manifest(out_dir: Path, entries: list[dict]) -> Path:
    """Write manifest.json over all built packs. Deterministic: packs sorted by
    (releaseDate, id), keys sorted, trailing newline."""
    manifest = {
        "manifestVersion": MANIFEST_VERSION,
        "packs": sorted(entries, key=lambda e: (e["releaseDate"], e["id"])),
    }
    path = out_dir / MANIFEST_NAME
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return path


def verify_manifest(out_dir: Path) -> list[str]:
    """Confirm every pack in manifest.json exists with the listed size + sha256.
    Returns a list of problems (empty == all good)."""
    manifest = json.loads((out_dir / MANIFEST_NAME).read_text())
    problems = []
    for e in manifest["packs"]:
        p = out_dir / e["file"]
        if not p.exists():
            problems.append(f"{e['file']}: missing")
            continue
        if p.stat().st_size != e["size"]:
            problems.append(f"{e['file']}: size {p.stat().st_size} != manifest {e['size']}")
        actual = sha256_file(p)
        if actual != e["sha256"]:
            problems.append(f"{e['file']}: sha256 mismatch")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build YAML packs into SQLite packs.")
    parser.add_argument("--out", default=str(ROOT / "dist"), help="output directory")
    parser.add_argument("packs", nargs="*", help="pack YAML files (default: packs/*.yaml)")
    args = parser.parse_args(argv)

    paths = [Path(p) for p in args.packs] or sorted((ROOT / "packs").glob("*.yaml"))
    if not paths:
        print("no packs to build", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    validator = load_validator()

    failed = 0
    entries = []
    for path in paths:
        errs = check_pack(validator, path)
        if errs:
            failed += 1
            print(f"FAIL {path.name} (invalid; not built)")
            print("\n".join(errs))
            continue
        data = load_pack(path)
        out = build_pack(data, out_dir)
        entries.append(manifest_entry(data, out))
        print(f"built {out.relative_to(ROOT)}")

    if failed:
        print(f"\n{failed} pack(s) failed validation; not built", file=sys.stderr)
        return 1

    write_manifest(out_dir, entries)
    problems = verify_manifest(out_dir)
    if problems:
        print("manifest verification FAILED:", file=sys.stderr)
        print("\n".join(f"  {p}" for p in problems), file=sys.stderr)
        return 1

    print(f"\n{len(entries)} pack(s) + {MANIFEST_NAME} built into {out_dir.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
