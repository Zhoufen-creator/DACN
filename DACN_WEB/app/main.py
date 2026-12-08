import asyncio
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.core.database import engine
from app.core.errors import AppError, register_error_handlers, unexpected_error
from app.controllers import (
    audit, auth, catalogs, dashboard, demo, health, policies, predictions, registry, reviews, runs,
    transactions, users,
)
from app.services.accounts import bootstrap
from app.services.runs import worker
from app.services.registry import bootstrap_models


@asynccontextmanager
async def lifespan(app: FastAPI):
    with Session(engine()) as db:
        bootstrap(db)
        bootstrap_models(db)
    stop = asyncio.Event()
    task = asyncio.create_task(worker(stop))
    try:
        yield
    finally:
        stop.set()
        await task
        engine().dispose()


app = FastAPI(title="DACN Web – Giao dịch thẻ", version="1.0.0", lifespan=lifespan)
for router in (auth.router, transactions.router, predictions.router, catalogs.router, users.router,
               reviews.router, audit.router, policies.router, registry.router, runs.router,
               dashboard.router, demo.router, health.router):
    app.include_router(router, prefix="/api")


register_error_handlers(app)


@app.middleware("http")
async def protect_responses(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception as error:
        response = await unexpected_error(request, error)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


frontend = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (frontend / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="frontend-assets")

    @app.get("/{page:path}", include_in_schema=False)
    def spa(page: str):
        if page == "api" or page.startswith("api/"):
            raise AppError(404, "not_found", "Không tìm thấy API.")
        return FileResponse(frontend / "index.html", headers={
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            "Cache-Control": "no-cache",
        })
