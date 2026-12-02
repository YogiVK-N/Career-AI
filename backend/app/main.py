import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import models  # noqa: F401  (register tables)
from .config import get_settings
from .database import Base, engine
from .routers import analysis, auth, career, content, resumes

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title=settings.app_name, version="1.0.0", description="AI Career Automation & Agentic AI Platform API")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

Base.metadata.create_all(bind=engine)  # for production use Alembic migrations instead

for r in (auth.router, resumes.router, analysis.router, career.router, content.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_configured": settings.llm_configured, "llm_model": settings.llm_model if settings.llm_configured else None,
            "github_token_configured": bool(settings.github_token)}


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    # never leak internals or user data in responses/logs
    logging.getLogger("app").error("Unhandled error: %s", type(exc).__name__)
    return JSONResponse({"detail": "Internal server error"}, status_code=500)
