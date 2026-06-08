# Question schema — canonical & versioned (MCG-16)

`schema/pack.schema.json` is the **canonical** schema for authored packs (JSON Schema
Draft 2020-12). It is **native to Match Cut, not an open standard** — do not reuse
another project's namespace or licensing (mirror UMDP's schema-validated-in-git
*pattern* only, not its `umdp.org` namespace / CC BY / MIT).

## Single source of truth — no forks

- The validator (`tools/validate.py`) and the pack builder (`tools/build_packs.py`)
  load **this file directly** — there is no second copy. Consumers *reference* the
  canonical schema; they never redefine the shape. (UMDP's lesson: edit canonical
  first; a forked consumer copy silently drifts.)
- **The server re-scorer (MCG-11) does not consume this JSON Schema directly.** It
  re-scores submitted answers against the **pack answer key**, which ships inside the
  prebuilt pack SQLite — the `pack_format/` contract (MCG-26). So the contract shared
  between the client and the re-scorer is the **built pack**, not the JSON Schema. The
  JSON Schema governs *authoring*, upstream of the build:

  ```
  YAML  --(validate against schema/pack.schema.json)-->  build  -->  pack.sqlite (+ manifest)
                                                                         |            |
                                                                    client play   re-scorer key
  ```

  One source of truth end to end: the schema gates what gets built; the built pack is
  what both runtime consumers read.

## Versioning

Three independent versions — keep them distinct:

| Version | Where | Meaning |
| --- | --- | --- |
| `schemaVersion` | pack field (semver) | the version of **this** JSON Schema the pack was authored against |
| `packVersion` | pack field (int) | content version of the pack (MCG-27) |
| pack file-format | `PRAGMA user_version` in the SQLite | the pack on-disk layout version (MCG-26) |

### `schemaVersion` bump policy

- **Patch `x.y.Z`** — wording/`description` only, no shape change. Packs unaffected.
- **Minor `x.Y.0` — additive / backward-compatible** — a new **optional** field or a
  *relaxed* constraint. Already-valid packs stay valid; packs adopt the new field at
  their own pace.
- **Major `X.0.0` — breaking** — a new **required** field, a removed/renamed field, a
  *tightened* constraint, or a change to the closed `type` enum. Already-valid packs
  may fail validation → migrate packs and bump their `schemaVersion`.

**Rule of thumb:** if a pack that was valid yesterday could become invalid, it's a
**major** bump. Adding a new question `type` is major (consumers must learn to render
it). Example: making `packVersion` required (done) was a breaking change to a schema
with no published packs, so it was absorbed at `1.0.0`; the next such change bumps major.
