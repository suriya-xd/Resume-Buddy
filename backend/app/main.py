"""
FastAPI main application for Resume Optimizer.
"""
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db.session import init_db
from .routers import resume, sessions, prompts, settings as settings_router

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    init_db()
    yield


app = FastAPI(
    title="Resume Optimizer API",
    description="Local AI-powered resume tailoring for ATS optimization",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for local dev (Vite frontend on port 5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(resume.router)
app.include_router(sessions.router)
app.include_router(prompts.router)
app.include_router(settings_router.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": "Resume Optimizer"}
