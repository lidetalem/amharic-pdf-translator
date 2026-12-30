from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.jobs import router as jobs_router
from app.api.routes import router
from app.core.config import get_settings

settings = get_settings()
app = FastAPI(
    title="Amharic PDF Translator API",
    version="0.1.0",
    description="AI-assisted English-to-Amharic PDF translation service.",
)

origins = [settings.frontend_origin.rstrip("/")]
if settings.app_env == "development":
    origins.extend(["http://127.0.0.1:5173", "http://localhost:4173"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(jobs_router)


@app.get("/")
def root():
    return {"name": "Amharic PDF Translator API", "status": "running", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.app_env}
