from sqlalchemy import create_engine, text

SCHEMA_ROUNDS = """CREATE TABLE IF NOT EXISTS rounds (
  id SERIAL PRIMARY KEY,
  round_id TEXT UNIQUE NOT NULL,
  "timestamp" TIMESTAMPTZ NOT NULL,
  bust_multiplier REAL NOT NULL,
  server_seed_hash TEXT,
  client_seed TEXT,
  nonce INTEGER
);
"""

SCHEMA_RAW = """CREATE TABLE IF NOT EXISTS raw_events (
  id BIGSERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  kind TEXT NOT NULL,              -- 'xhr' | 'ws'
  direction TEXT NOT NULL,         -- 'send' | 'recv' | 'response'
  url TEXT,
  payload JSONB
);
CREATE INDEX IF NOT EXISTS raw_events_ts_idx ON raw_events(ts);
"""

INSERT_ROUND = """INSERT INTO rounds (round_id, "timestamp", bust_multiplier, server_seed_hash, client_seed, nonce)
VALUES (:round_id, :ts, :bust, :ssh, :cseed, :nonce)
ON CONFLICT (round_id) DO NOTHING;
"""

INSERT_RAW = """INSERT INTO raw_events (kind, direction, url, payload)
VALUES (:kind, :direction, :url, CAST(:payload AS JSONB));
"""

def mk_engine(db_url: str):
    if "sslmode" not in db_url:
        sep = "&" if "?" in db_url else "?"
        db_url = f"{db_url}{sep}sslmode=require"
    eng = create_engine(db_url, pool_pre_ping=True)
    with eng.begin() as c:
        c.execute(text(SCHEMA_ROUNDS))
        c.execute(text(SCHEMA_RAW))
    return eng

def insert_raw(conn, kind, direction, url, payload_json_str):
    conn.execute(text(INSERT_RAW), {
        "kind": kind, "direction": direction, "url": url or "",
        "payload": payload_json_str
    })

def insert_round(conn, round_id, ts, bust, ssh=None, cseed=None, nonce=None):
    conn.execute(text(INSERT_ROUND), {
        "round_id": round_id, "ts": ts, "bust": float(bust),
        "ssh": ssh, "cseed": cseed, "nonce": nonce
    })
