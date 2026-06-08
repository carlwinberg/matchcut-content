-- Match Cut — prebuilt pack SQLite format (MCG-26)
--
-- One weekly quiz pack per file. Built from authored YAML (MCG-27) and listed with
-- a checksum in manifest.json (MCG-28). Read-only on the client (MCG-5) and by the
-- server re-scorer (MCG-11) — the same file serves both. The full answer key
-- (option.is_correct) ships in the file: this is the deliberate "soft board"
-- tradeoff — the live week is complete on-device, the board is built for honest
-- players, not made cheat-proof.
--
-- Three INDEPENDENT versions — do not conflate:
--   * pack FILE FORMAT version -> PRAGMA user_version (the version of THIS DDL)
--   * question SCHEMA version  -> pack.schema_version (the JSON Schema the YAML used)
--   * pack CONTENT version     -> pack.pack_version  (bumped when this pack's content changes)

PRAGMA user_version = 1;

-- Pack-level metadata. Exactly one row per file.
CREATE TABLE pack (
    id                 TEXT    NOT NULL PRIMARY KEY,
    title              TEXT    NOT NULL,
    theme              TEXT    NOT NULL,
    schema_version     TEXT    NOT NULL,   -- question JSON Schema version (provenance)
    pack_version       INTEGER NOT NULL,   -- content version of this pack
    release_date       TEXT    NOT NULL,   -- ISO-8601 date
    leaderboard_opens  TEXT    NOT NULL,   -- ISO-8601 date
    leaderboard_closes TEXT    NOT NULL    -- ISO-8601 date; after close: archived, practice-only
);

CREATE TABLE question (
    id          TEXT    NOT NULL PRIMARY KEY,
    ordinal     INTEGER NOT NULL UNIQUE,   -- 1..N, stable authored order
    type        TEXT    NOT NULL,          -- one of the ten taxonomy values
    difficulty  INTEGER NOT NULL,
    prompt      TEXT    NOT NULL,
    explanation TEXT    NOT NULL,          -- the authored "why" (ship gate: always present)
    source      TEXT    NOT NULL,          -- provenance
    -- Optional TMDB fact-check anchor. entity is optional (MCG-13); when present,
    -- all four columns are set, otherwise all NULL.
    entity_tmdb_id   INTEGER,
    entity_tmdb_type TEXT,
    entity_title     TEXT,
    entity_year      INTEGER
);

CREATE TABLE option (
    question_id TEXT    NOT NULL REFERENCES question(id),
    id          TEXT    NOT NULL,
    ordinal     INTEGER NOT NULL,           -- 1..M, stable authored order within the question
    text        TEXT    NOT NULL,
    is_correct  INTEGER NOT NULL DEFAULT 0, -- 0/1; exactly one per question (enforced upstream, MCG-13)
    PRIMARY KEY (question_id, id)
);
