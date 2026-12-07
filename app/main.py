"""Application factory. Run with:  uvicorn app.main:app --reload"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .config import BASE_DIR, Settings, get_settings
from .core.rag import RagPipeline
from .core.store import DocumentStore


def create_app(settings: Settings | None = None, llm=None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = FastAPI(title="Redhill Ask", version="1.0.0", description="Grounded RAG Q&A with verified citations")

    store = DocumentStore(settings.data_dir / "store" / "documents.json", settings.data_dir / "sample")
    app.state.settings, app.state.store = settings, store
    app.state.llm_override = llm          # None normally; tests inject a fake LLM here
    app.state.rag = RagPipeline(store, None, settings.top_k)

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)
    app.mount("/", StaticFiles(directory=BASE_DIR / "frontend", html=True), name="frontend")
    if not settings.groq_api_key:
        logging.getLogger(__name__).warning("GROQ_API_KEY missing: set it in .env to enable answers")
    return app


app = create_app()
