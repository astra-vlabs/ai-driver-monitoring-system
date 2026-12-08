"""FastAPI application entry point.

Run with:
    uvicorn backend.main:app --reload

On startup it creates tables and bootstraps a default manager account (override
via ADMIN_USERNAME / ADMIN_PASSWORD env vars).
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .database import SessionLocal, init_db
from .routers import auth, dashboard, drivers, incidents, vehicles


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        auth.ensure_default_manager(
            db,
            os.environ.get("ADMIN_USERNAME", "admin"),
            os.environ.get("ADMIN_PASSWORD", "admin123"),
        )
    finally:
        db.close()
    yield


app = FastAPI(
    title="Driver Monitoring — Fleet Backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(incidents.router)
app.include_router(drivers.router)
app.include_router(vehicles.router)
app.include_router(dashboard.router)


@app.get("/health", tags=["ops"])
def health():
    return {"status": "ok"}
