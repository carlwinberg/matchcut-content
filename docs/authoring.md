# Authoring a Match Cut pack

The hand-authored questions **are** the product. This is the editorial playbook
for writing one week's pack — lean by design (VS Code + a few scripts, no bespoke
app in v1; that's deferred until the weekly rhythm earns it).

## The loop

1. **Write** `packs/<id>.yaml` in VS Code. `yaml-language-server` is wired to the
   canonical schema (`.vscode/settings.json` → `schema/pack.schema.json`), so you
   get autocomplete + inline validation as you type (MCG-48). Install the prompted
   extension (`redhat.vscode-yaml`).
2. **Fact-check** the TMDB anchors:
   `TMDB_READ_ACCESS_TOKEN=… python3 tools/tmdb_verify.py`
   confirms each `entity`'s canonical title/year (MCG-49). Report-only — it never
   edits packs or gates the build, but it now **exits non-zero if no credential is
   set**, so a skipped fact-check can no longer look like a passed one.

   Use `TMDB_READ_ACCESS_TOKEN` (the v4 token, sent as an `Authorization: Bearer`
   header), *not* `TMDB_API_KEY` — that one is the v3 key and travels in the URL
   as `?api_key=`. Passing a v4 token under that name is refused outright, since
   it would put the credential into access logs and shell history (WBG-86).
3. **Validate**: `python3 tools/validate.py` — schema + non-schema lint, plus the
   cross-pack no-reuse guard (a film already used as an answer can't be answered
   again). Must pass. List what's spent with `python3 tools/spent_films.py`, and
   refresh the ledger with `python3 tools/spent_films.py --write`
   (→ `docs/spent-films.md`).
4. **Build** (optional, to preview the artifact): `python3 tools/build_packs.py`
   → `dist/<id>-<packVersion>.sqlite` + `manifest.json`.
5. **PR** to `main`. CI re-runs validate + tests + build and, on merge, publishes
   to the pack bucket. A red run blocks.

## Anatomy

Required pack fields: `id`, `title`, `theme`, `schemaVersion`, `packVersion`,
`releaseDate`, `leaderboard` (`opens`/`closes`), `questions`. The schema
(`schema/pack.schema.json`) is the source of truth — don't restate it here; the
editor and CI enforce it.

Each question: `id`, `type` (one of the ten below), `difficulty`, `prompt`, four
`options` (**exactly one** `correct: true`), an `explanation`, a `source`, and an
optional `entity`.

## The ten question types (closed taxonomy)

| Type | The hook |
| --- | --- |
| `scene` | Identify the film/work from a described scene or image. |
| `quote` | Identify the work from a line of dialogue. |
| `connection` | What links these works/people (shared DP, composer, location…). |
| `odd-one-out` | Three belong, one doesn't — name the outlier. |
| `lineage` | Influence/remake chains — what came from what. |
| `adaptation` | Source ↔ adaptation (novel, play, real event → film). |
| `partnership` | Recurring creative pairs (director–actor, director–composer…). |
| `production` | Behind-the-camera facts (shooting, budget, on-set lore). |
| `fate` | What happens to a character/film/figure (in-story or real). |
| `reception` | Critical/awards/box-office afterlife. |

Adding a type is a **major** schema bump (the client must learn to render it) —
see `schema/README.md`.

## Voice — the reveal is the payoff

Being wrong should feel like *learning*, not buzzing out. The `explanation` is
read in serif under a generated "why it's `<answer>`" headline, so write it as a
small payoff: the satisfying detail, not a dry gloss. Keep it self-contained and
value-independent (no "as shown above" / option-letter references).

## Invariants (enforced)

- **Ship gate** — no `explanation` ⇒ fails validation, never ships.
- **Exactly one correct** — exactly one option carries `correct: true`.
- **Facts = answer, claims = why** — the correct option is a verifiable fact;
  contestable/editorial claims live only in `explanation`.
- **`entity` is fact-check only** — a TMDB anchor for a single titled work
  (movie/tv); nothing in the game depends on it. Omit it when the answer isn't a
  single title (a `connection`'s shared DP, a `partnership`'s pair). `source` is
  required regardless.
- **No film spent twice** — a film used as a correct answer is *spent* and can't
  be the answer in another pack (keyed on the answer's `entity` TMDB id;
  entity-less answers like people, novels and plays are not spent). Enforced
  across the whole `packs/` corpus by `validate.py`; the derived ledger lives in
  `docs/spent-films.md` (`tools/spent_films.py`). It's a film, not a *theme*,
  rule: marquee themes still recur a year apart, just with fresh answers.

## Weekly cadence

- **`id`** = `<theme-slug>_<year>-w<ISO-week>` (e.g. `noir_shadows_2026-w23`); the
  filename stem must equal `id` (CI-enforced).
- **`releaseDate`** = the day it goes live; **`leaderboard.opens` ≤ `closes`**
  bound the ranked window. The client selects "this week's" pack as the latest
  `releaseDate ≤ today` and counts down to `closes` (app cadence, MCG-44/47).
- One set a week — keep difficulty varied across the set.

## Not yet

A bespoke authoring app is **explicitly deferred** for v1. VS Code + these scripts
are the workflow until the cadence proves a richer tool earns the effort (MCG-8).
