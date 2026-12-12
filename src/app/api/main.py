"""Точка сборки приложения.

Запуск для разработки: uv run uvicorn app.api.main:app --reload
"""

from fastapi import FastAPI

from app.api.problems import ProblemAwareFastAPI, install_problem_handlers
from app.api.routes import catalog, health
from app.config import Settings
from app.db.session import make_engine, make_session_factory


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)

    app = ProblemAwareFastAPI(
        title="ReviewHub", version="0.1.0", responses={500: {"description": "Ошибка сервера"}}
    )
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.include_router(health.router)
    app.include_router(catalog.router)
    install_problem_handlers(app)
    return app


app = create_app()
