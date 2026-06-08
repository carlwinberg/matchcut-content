# Pack SQLite format

The on-disk format for a **prebuilt pack** — one weekly Match Cut quiz per `.sqlite`
file. This is the distribution/runtime contract; the authored source of truth stays the
YAML in `packs/` validated by the JSON Schema (`schema/pack.schema.json`).

- **Built by** the pack builder (MCG-27) from schema-valid YAML.
- **Listed in** `manifest.json` with a checksum (MCG-28).
- **Read by** the client for offline play (MCG-5) and the server re-scorer (MCG-11) —
  the *same file* serves both. Read-only at runtime.

Canonical DDL: [`schema.sql`](schema.sql).

## Soft board

The **full answer key** (`option.is_correct`) ships inside the file. The live week is
complete on-device so play *and reveal* stay offline — the board is built for honest
players by design, not made cheat-proof. The builder must never strip the key.

## Three versions (do not conflate)

| Concept | Where | Meaning |
| --- | --- | --- |
| Pack **file format** version | `PRAGMA user_version` | the version of this DDL; bump when the table layout changes (client must understand it) |
| Question **schema** version | `pack.schema_version` | the JSON Schema the YAML was authored against (provenance) |
| Pack **content** version | `pack.pack_version` | bumped whenever this pack's content changes; drives manifest "this pack updated" |

## Shape

- `pack` — exactly one row: id, title, theme, the three dates (release + leaderboard
  open/close), `schema_version`, `pack_version`.
- `question` — one row per question, `ordinal` 1..N for stable order; `explanation` and
  `source` always present; the optional TMDB `entity_*` columns are all-or-nothing.
- `option` — one row per option, `ordinal` 1..M within its question; `is_correct` 0/1
  with exactly one `1` per question (enforced upstream by the validator, MCG-13).

`ordinal` columns make row order explicit (not insertion-dependent), which the
reproducible build (MCG-29) relies on for stable checksums.

## Reproducibility (MCG-29)

Building the same YAML twice must produce a **byte-identical** `.sqlite`, so a
manifest `sha256` only changes when content changes. The build pins the bytes via:

- **page size 4096** and **UTF-8 encoding**, set before any page is written;
- **explicit `ordinal`** columns so row order is authored, not insertion-luck;
- a final **`VACUUM`** to canonicalize/compact the file.

`tests/test_reproducible.py` builds a pack three times and asserts one hash.

**Boundary — depends on the SQLite library version.** SQLite's *file format* is
stable, but the exact bytes a build emits can differ across SQLite library
versions. So byte-identity is guaranteed **for a fixed SQLite version**, not
universally. This is not load-bearing: the **manifest is generated in the same
build run as the packs** (it hashes the files it just built), so a distributed
pack and its checksum always agree. The authoritative checksums are whatever the
build environment (CI, MCG-30) produces — don't hand-compare hashes built on a
different machine/SQLite version.
