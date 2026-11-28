-- Gebeya Voice SQLite schema (version 1).
-- Design rules enforced here, not only in Python:
--   * a published listing always has a confirmation timestamp;
--   * a confirmed price observation always has a confirmation timestamp;
--   * unknown values are NULL, never a default (asking_price, listing_date, notes);
--   * seller asking prices (listings) and observed market prices (price_observations)
--     live in separate tables and are never mixed.

CREATE TABLE users (
    id           INTEGER PRIMARY KEY,
    telegram_id  INTEGER UNIQUE,
    display_name TEXT,
    role         TEXT    NOT NULL DEFAULT 'seller'
                 CHECK (role IN ('seller', 'buyer', 'enumerator', 'operator')),
    is_allowed   INTEGER NOT NULL DEFAULT 1 CHECK (is_allowed IN (0, 1)),
    created_at   TEXT    NOT NULL
);

CREATE TABLE crops (
    id      INTEGER PRIMARY KEY,
    key     TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL,
    name_am TEXT NOT NULL
);

-- alias_norm is the normalised spelling; one alias maps to exactly one crop.
CREATE TABLE crop_aliases (
    id          INTEGER PRIMARY KEY,
    crop_id     INTEGER NOT NULL REFERENCES crops(id) ON DELETE CASCADE,
    alias_norm  TEXT NOT NULL UNIQUE
);

CREATE TABLE markets (
    id      INTEGER PRIMARY KEY,
    key     TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL,
    name_am TEXT NOT NULL
);

CREATE TABLE market_aliases (
    id          INTEGER PRIMARY KEY,
    market_id   INTEGER NOT NULL REFERENCES markets(id) ON DELETE CASCADE,
    alias_norm  TEXT NOT NULL UNIQUE
);

-- A draft is a proposal (transcript + extracted fields) awaiting human review.
CREATE TABLE drafts (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    channel     TEXT NOT NULL CHECK (channel IN ('telegram', 'miniapp', 'streamlit')),
    input_type  TEXT NOT NULL CHECK (input_type IN ('voice', 'text')),
    transcript  TEXT,
    audio_path  TEXT,
    fields_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(fields_json)),
    status      TEXT NOT NULL DEFAULT 'pending_review'
                CHECK (status IN ('pending_review', 'confirmed', 'cancelled')),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX idx_drafts_status ON drafts(status, created_at);

-- Seller-confirmed listings. Seller asking price only; never an observed market price.
CREATE TABLE listings (
    id           INTEGER PRIMARY KEY,
    draft_id     INTEGER UNIQUE REFERENCES drafts(id),
    seller_id    INTEGER NOT NULL REFERENCES users(id),
    crop_id      INTEGER NOT NULL REFERENCES crops(id),
    quantity     REAL    NOT NULL CHECK (quantity > 0),
    unit         TEXT    NOT NULL CHECK (unit IN ('quintal', 'kg', 'sack')),
    market_id    INTEGER NOT NULL REFERENCES markets(id),
    asking_price REAL    CHECK (asking_price IS NULL OR asking_price > 0),
    currency     TEXT    NOT NULL DEFAULT 'ETB',
    listing_date TEXT,
    notes        TEXT,
    source_type  TEXT    NOT NULL CHECK (source_type IN ('voice', 'text')),
    status       TEXT    NOT NULL DEFAULT 'published'
                 CHECK (status IN ('published', 'withdrawn')),
    confirmed_at TEXT    NOT NULL,
    created_at   TEXT    NOT NULL,
    is_demo      INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1))
);
CREATE INDEX idx_listings_search ON listings(crop_id, market_id, status);
CREATE INDEX idx_listings_seller ON listings(seller_id, created_at);

-- Observed market prices with source and observation date.
CREATE TABLE price_observations (
    id            INTEGER PRIMARY KEY,
    crop_id       INTEGER NOT NULL REFERENCES crops(id),
    market_id     INTEGER NOT NULL REFERENCES markets(id),
    price         REAL    NOT NULL CHECK (price > 0),
    currency      TEXT    NOT NULL DEFAULT 'ETB',
    unit          TEXT    NOT NULL CHECK (unit IN ('quintal', 'kg', 'sack')),
    observed_on   TEXT    NOT NULL,
    source_name   TEXT    NOT NULL CHECK (length(trim(source_name)) > 0),
    source_type   TEXT    NOT NULL CHECK (source_type IN ('demo_seed', 'enumerator', 'partner')),
    status        TEXT    NOT NULL DEFAULT 'pending_review'
                  CHECK (status IN ('pending_review', 'confirmed', 'rejected')),
    entered_by    INTEGER REFERENCES users(id),
    confirmed_at  TEXT,
    created_at    TEXT    NOT NULL,
    is_demo       INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1)),
    CHECK (status <> 'confirmed' OR confirmed_at IS NOT NULL)
);
CREATE INDEX idx_prices_lookup ON price_observations(crop_id, market_id, status, observed_on);

-- Speech-recognition evaluation results (for the dashboard and the report).
CREATE TABLE asr_runs (
    id             INTEGER PRIMARY KEY,
    model_id       TEXT NOT NULL,
    model_revision TEXT,
    clip_ref       TEXT NOT NULL,
    reference_text TEXT NOT NULL,
    hypothesis     TEXT NOT NULL,
    wer            REAL NOT NULL CHECK (wer >= 0),
    cer            REAL NOT NULL CHECK (cer >= 0),
    runtime_s      REAL,
    created_at     TEXT NOT NULL
);
CREATE INDEX idx_asr_runs_model ON asr_runs(model_id, created_at);

PRAGMA user_version = 1;
