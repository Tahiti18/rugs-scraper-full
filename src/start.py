import asyncio, os
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse, JSONResponse
import uvicorn

from src.scrape_rugg import run as scrape_run, get_state

app = FastAPI(title="rugs-scraper health")

@app.get("/healthz")
def healthz():
    st = get_state()
    ok = bool(st.get("last_ok"))
    return {"ok": ok, **st}

@app.get("/readyz")
def readyz():
    st = get_state()
    ok = st.get("rounds_inserted", 0) > 0 or st.get("frames_seen", 0) > 0
    return {"ready": ok, **st}

@app.get("/stats")
def stats():
    return JSONResponse(get_state())

@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    st = get_state()
    lines = [
        "# HELP rugs_rounds_total Total rounds inserted",
        "# TYPE rugs_rounds_total counter",
        f"rugs_rounds_total {st.get('rounds_inserted',0)}",
        "# HELP rugs_frames_total WebSocket frames observed",
        "# TYPE rugs_frames_total counter",
        f"rugs_frames_total {st.get('frames_seen',0)}",
        "# HELP rugs_xhr_total XHR/Fetch JSON responses observed",
        "# TYPE rugs_xhr_total counter",
        f"rugs_xhr_total {st.get('xhr_seen',0)}",
    ]
    return "\n".join(lines) + "\n"

async def serve():
    port = int(os.environ.get("PORT", "8000"))
    cfg = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    srv = uvicorn.Server(cfg)
    await srv.serve()

async def main():
    await asyncio.gather(scrape_run(), serve())

if __name__ == "__main__":
    asyncio.run(main())
