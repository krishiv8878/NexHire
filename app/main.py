from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth, config, database, extras, scans

database.init()
app = FastAPI(title="KRISHIV ATS Checker")


@app.middleware("http")
async def protect(request: Request, call_next):
    # Only our own pages can add this header, which blocks cross-site form posts.
    if (request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS")
            and request.headers.get("x-requested-with") != "krishiv"):
        return JSONResponse({"detail": "Request blocked."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.include_router(auth.router)
app.include_router(scans.router)
app.include_router(extras.router)
app.mount("/", StaticFiles(directory=config.BASE / "static", html=True), name="static")
