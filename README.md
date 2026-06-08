# Match Cut — content

[![validate](https://github.com/swordstream/matchcut-content/actions/workflows/validate.yml/badge.svg)](https://github.com/swordstream/matchcut-content/actions/workflows/validate.yml)

Private authored-content repo for [Match Cut](https://matchcutgame.app): the hand-written
question packs (YAML), the canonical question schema, and the CI that gates them. The
hand-authored questions are the product.

> Source of truth: the [Match Cut — Design](https://winberg.atlassian.net/wiki/spaces/SD/pages/33128450/Match+Cut+Design)
> Confluence page. Where this repo and that page conflict, the page wins.

## Layout

```
schema/pack.schema.json   canonical JSON Schema (Draft 2020-12) for a pack + its questions
packs/*.yaml              authored weekly packs; filename stem must equal the pack `id`
tools/validate.py         the gate: schema validation + non-schema lint
tools/build_packs.py      YAML -> SQLite packs + manifest.json w/ sha256 (dist/, gitignored) (MCG-27/28)
tests/                    unittest suite (validator fixtures, pack-format, builder); run in CI
tests/fixtures/           valid/ and invalid/ packs (invalid ones live here, NOT packs/)
pack_format/schema.sql    prebuilt-pack SQLite format — the distribution/runtime contract (MCG-26)
```

## Invariants (carried from the design page)

- **Ship gate** — a question with no `explanation` fails validation and never ships.
- **Exactly one correct** — exactly one option carries `correct: true`.
- **Facts = answer, claims = why** — the correct option is always a verifiable fact;
  contestable claims live only in `explanation` (editorial, enforced at PR review).
- **Closed taxonomy** — `type` is one of the ten locked values.
- **Filename stem == `id`** — CI-enforced.
- **Schema is canonical** — git-canonical YAML validated against `schema/pack.schema.json`.

## Validate locally

```sh
pip install -r requirements.txt
python3 tools/validate.py            # all packs/*.yaml ; non-zero exit on any failure
```

## Authoring (VS Code)

`.vscode/settings.json` points `yaml-language-server` at the canonical
`schema/pack.schema.json`, so editing any `packs/*.yaml` gives **autocomplete +
inline validation** against the schema as you type — the same schema CI gates on,
no fork. Install the recommended extension (`redhat.vscode-yaml`, prompted via
`.vscode/extensions.json`). The full editorial workflow is in
[`docs/authoring.md`](docs/authoring.md).

## Status (build-out against MCG-2)

| Story  | Scope                                             | State |
| ------ | ------------------------------------------------- | ----- |
| MCG-12 | Core schema: fields, closed enum, additionalProps | done  |
| MCG-13 | In-schema ship gate + exactly-one-correct         | done  |
| MCG-14 | Non-schema lint (filename==id, unique ids, dates) | done  |
| MCG-15 | CI validation gate (blocking, required check)     | done  |
| MCG-16 | Canonical schema shared with the server re-scorer | done  |
| MCG-17 | Golden + adversarial fixtures                     | done  |

`tools/validate.py` is the single gate: schema validation (MCG-12 structure +
MCG-13 ship gate / exactly-one-correct) plus non-schema lint (MCG-14: filename==id,
unique question/option ids, releaseDate <= opens <= closes). One pack fails if
either pass fails. CI runs this gate on every PR and push to `main`
(`.github/workflows/validate.yml`); a red run should block merge. After the gate +
test suite pass, CI builds the packs + `manifest.json`, uploads them as a `packs`
artifact (MCG-30), and — on push to `main` — publishes them to the Scaleway pack
bucket `matchcut-packs` (fr-par, EU) at `https://matchcut-packs.s3.fr-par.scw.cloud`
(MCG-32). Publish needs repo secrets `SCW_ACCESS_KEY` / `SCW_SECRET_KEY`; it skips
cleanly until those are set.
