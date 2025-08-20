import asyncio, json, os, re
from datetime import datetime, timezone
from playwright.async_api import async_playwright, BrowserContext
from src.db import mk_engine, insert_raw, insert_round

GAME_URL = os.environ.get("GAME_URL", "https://rugg.fun/crash")  # adjust if path differs
DATABASE_URL = os.environ["DATABASE_URL"]  # required

ROUND_KEYS = {"round", "round_id", "rid", "game_id", "id"}
BUST_KEYS  = {"bust", "bust_multiplier", "multiplier", "crash", "result"}
SEED_KEYS  = {"server_seed_hash", "server_seed", "seed_hash"}
CLIENT_KEYS= {"client_seed", "cseed"}
NONCE_KEYS = {"nonce"}

STATE = {
    "up_since": datetime.now(timezone.utc).isoformat(),
    "last_ok": None,
    "last_error": None,
    "frames_seen": 0,
    "xhr_seen": 0,
    "rounds_inserted": 0,
}

def extract_field(obj: dict, keys: set):
    for k in list(obj.keys()):
        if k.lower() in keys:
            return obj[k]
    return None

def parse_payload(payload: str):
    try:
        data = json.loads(payload)
    except Exception:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    return []

def maybe_round(doc: dict):
    rid = extract_field(doc, ROUND_KEYS) or doc.get("uuid") or doc.get("hash") or None
    bust = extract_field(doc, BUST_KEYS)
    ts = doc.get("timestamp") or doc.get("ts") or None
    ssh   = extract_field(doc, SEED_KEYS)
    cseed = extract_field(doc, CLIENT_KEYS)
    nonce = extract_field(doc, NONCE_KEYS)

    if isinstance(bust, str):
        m = re.search(r"(\d+(?:\.\d+)?)", bust)
        bust = float(m.group(1)) if m else None
    if isinstance(bust, (int, float)):
        bust = float(bust)

    if isinstance(ts, (int, float)) and ts > 10_000_000_000:
        ts = datetime.fromtimestamp(ts/1000, tz=timezone.utc)
    elif isinstance(ts, (int, float)) and ts > 1_000_000_000:
        ts = datetime.fromtimestamp(ts, tz=timezone.utc)
    elif isinstance(ts, str):
        try:
            ts = datetime.fromisoformat(ts.replace("Z","+00:00"))
        except Exception:
            ts = None

    if rid and bust and bust > 0:
        if not ts:
            ts = datetime.now(timezone.utc)
        return dict(round_id=str(rid), ts=ts, bust=bust, ssh=ssh, cseed=cseed, nonce=nonce)
    return None

async def run():
    eng = mk_engine(DATABASE_URL)
    backoff = 2
    while True:
        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True, args=[
                    "--no-sandbox","--disable-dev-shm-usage","--disable-gpu",
                    "--disable-blink-features=AutomationControlled"
                ])
                context: BrowserContext = await browser.new_context(user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"))
                page = await context.new_page()

                page.on("response", lambda resp: asyncio.create_task(on_response(eng, resp)))
                page.on("websocket", lambda ws: hook_ws(eng, ws))

                await page.goto(GAME_URL, wait_until="domcontentloaded")
                backoff = 2
                while True:
                    await asyncio.sleep(30)
        except Exception as e:
            STATE["last_error"] = f"{type(e).__name__}: {e}"
            await asyncio.sleep(backoff)
            backoff = min(backoff*2, 30)

async def on_response(eng, resp):
    try:
        ctype = (resp.headers or {}).get("content-type","").lower()
        if "application/json" not in ctype:
            return
        body = await resp.text()
        url = resp.url
        STATE["xhr_seen"] += 1
        with eng.begin() as conn:
            insert_raw(conn, "xhr", "response", url, body)
            for obj in parse_payload(body):
                ins = maybe_round(obj)
                if ins:
                    insert_round(conn, **ins)
                    STATE["rounds_inserted"] += 1
                    STATE["last_ok"] = datetime.now(timezone.utc).isoformat()
    except Exception as e:
        STATE["last_error"] = f"{type(e).__name__}: {e}"

def hook_ws(eng, ws):
    ws.on("framereceived", lambda frame: on_ws_frame(eng, ws, "recv", frame))
    ws.on("framesent",     lambda frame: on_ws_frame(eng, ws, "send", frame))

def on_ws_frame(eng, ws, direction, frame):
    payload = frame
    if not isinstance(payload, str):
        return
    try:
        STATE["frames_seen"] += 1
        with eng.begin() as conn:
            insert_raw(conn, "ws", direction, ws.url, payload)
            for obj in parse_payload(payload):
                ins = maybe_round(obj)
                if ins:
                    insert_round(conn, **ins)
                    STATE["rounds_inserted"] += 1
                    STATE["last_ok"] = datetime.now(timezone.utc).isoformat()
    except Exception as e:
        STATE["last_error"] = f"{type(e).__name__}: {e}"

def get_state():
    return STATE.copy()
