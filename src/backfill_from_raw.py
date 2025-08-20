import os, argparse, json, re
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine, text

from src.scrape_rugg import parse_payload, maybe_round

def get_engine(url: str):
    if "sslmode" not in url:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}sslmode=require"
    return create_engine(url, pool_pre_ping=True, future=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL",""), required=False)
    ap.add_argument("--since-hours", type=int, default=24, help="only re-extract events from the last N hours")
    ap.add_argument("--limit", type=int, default=100000, help="max raw_events to scan")
    ap.add_argument("--dry-run", action="store_true", help="analyze without writing to rounds")
    args = ap.parse_args()
    if not args.database_url:
        raise SystemExit("DATABASE_URL required (env or --database-url)")

    eng = get_engine(args.database_url)
    since = datetime.now(timezone.utc) - timedelta(hours=args.since_hours)
    q = text("""        SELECT id, ts, kind, direction, url, payload::text AS payload
        FROM raw_events
        WHERE ts >= :since
        ORDER BY id ASC
        LIMIT :lim
    """)
    ins = text("""        INSERT INTO rounds (round_id, "timestamp", bust_multiplier, server_seed_hash, client_seed, nonce)
        VALUES (:round_id, :ts, :bust, :ssh, :cseed, :nonce)
        ON CONFLICT (round_id) DO NOTHING
    """)

    count = found = inserted = 0
    with eng.begin() as conn:
        rows = conn.execute(q, {"since": since, "lim": args.limit}).mappings().all()
        for r in rows:
            count += 1
            payload = r["payload"]
            for obj in parse_payload(payload):
                cand = maybe_round(obj)
                if cand:
                    found += 1
                    if not args.dry_run:
                        conn.execute(ins, cand)
                        inserted += 1
    print(f"Scanned {count} raw events; detected {found} rounds; inserted {inserted} (dry={args.dry_run}).")

if __name__ == "__main__":
    main()
