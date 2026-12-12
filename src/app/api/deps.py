"""Зависимости FastAPI: сессия на запрос и сборка сервисов (composition root)."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from app.db.repository import SqlCatalog, SqlReviews


def get_session(request: Request) -> Iterator[Session]:
    factory: sessionmaker[Session] = request.app.state.session_factory
    # begin(): commit, если обработчик завершился без исключения, иначе rollback.
    with factory.begin() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def get_catalog(session: SessionDep) -> SqlCatalog:
    return SqlCatalog(session)


def get_reviews(session: SessionDep) -> SqlReviews:
    return SqlReviews(session)


CatalogDep = Annotated[SqlCatalog, Depends(get_catalog)]
ReviewsDep = Annotated[SqlReviews, Depends(get_reviews)]
