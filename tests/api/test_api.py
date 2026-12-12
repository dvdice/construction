"""Интеграционные тесты HTTP-слоя на временной базе."""

import pytest
from fastapi.testclient import TestClient

from app.db.repository import SqlReviews
from app.domain.errors import DomainError
from app.domain.reviews import Review


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def _coffee(client: TestClient) -> tuple[int, int]:
    category = client.post("/categories", json={"name": "Кофе"})
    assert category.status_code == 201
    category_id = category.json()["id"]
    product = client.post("/products", json={"category_id": category_id, "name": "Колумбия"})
    assert product.status_code == 201
    return category_id, product.json()["id"]


def test_product_page_uses_filter_and_offset(client: TestClient) -> None:
    category_id, first = _coffee(client)
    second = client.post("/products", json={"category_id": category_id, "name": "Кения"})
    tea = client.post("/categories", json={"name": "Чай"}).json()["id"]
    assert client.post("/products", json={"category_id": tea, "name": "Сенча"}).status_code == 201
    assert client.get(f"/products/{first}").json()["name"] == "Колумбия"
    response = client.get("/products", params={"limit": 1, "offset": 1, "category_id": category_id})
    assert response.status_code == 200
    assert response.json() == {"items": [second.json()], "total": 2, "limit": 1, "offset": 1}


def test_review_round_trip_and_rejected_review_leaves_no_rows(client: TestClient) -> None:
    category_id, product_id = _coffee(client)
    acidity = {
        "category_id": category_id,
        "name": "Кислотность",
        "low": 2,
        "high": 8,
        "required": True,
    }
    assert client.post("/criteria", json=acidity).status_code == 201
    assert client.post("/criteria", json={"name": "Куплю снова"}).status_code == 201
    path = f"/products/{product_id}/reviews"
    review = {"category_id": category_id, "price": 350, "taste": "цитрус", "score": 8}
    missing = client.post(path, json=review)
    assert missing.status_code == 422
    assert "Кислотность" in missing.json()["detail"]
    assert client.get(path).json()["total"] == 0
    answers = {"Кислотность": 6, "Куплю снова": False}
    created = client.post(path, json={**review, "answers": answers})
    assert created.status_code == 201
    page = client.get(path, params={"limit": 1}).json()
    assert page["total"] == 1
    assert page["items"] == [created.json()]
    assert type(page["items"][0]["answers"]["Кислотность"]) is int
    assert page["items"][0]["answers"]["Куплю снова"] is False
    assert client.get(path, params={"offset": 1}).json()["items"] == []


def test_conflict_does_not_change_category_list(client: TestClient) -> None:
    category_id, _ = _coffee(client)
    duplicate = client.post("/categories", json={"name": " Кофе "})
    assert duplicate.status_code == 409
    assert duplicate.headers["content-type"] == "application/problem+json"
    assert client.get("/categories").json()["items"] == [{"id": category_id, "name": "Кофе"}]


def test_missing_resource_uses_problem_details(client: TestClient) -> None:
    response = client.get("/products/999")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Нет такого продукта",
        "instance": "/products/999",
    }


def test_malformed_json_and_invalid_body_have_different_status(client: TestClient) -> None:
    malformed = client.post(
        "/categories", content=b"{", headers={"Content-Type": "application/json"}
    )
    invalid = client.post("/products", json={"name": "Кофе", "category_id": True})
    assert malformed.status_code == 400
    assert invalid.status_code == 422
    for response in (malformed, invalid):
        assert response.headers["content-type"] == "application/problem+json"
        assert response.json()["status"] == response.status_code


def test_partial_or_reversed_scale_is_rejected(client: TestClient) -> None:
    assert client.post("/criteria", json={"name": "Крепость", "low": 2}).status_code == 422
    assert (
        client.post("/criteria", json={"name": "Крепость", "low": 8, "high": 2}).status_code == 422
    )
    assert client.get("/criteria").json()["items"] == []


def test_request_rolls_back_after_flush(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    category_id, product_id = _coffee(client)
    assert client.post("/criteria", json={"name": "Куплю снова"}).status_code == 201
    add = SqlReviews.add

    def fail_after_flush(store: SqlReviews, review: Review) -> None:
        add(store, review)
        raise DomainError("Отзыв не сохранился")

    monkeypatch.setattr(SqlReviews, "add", fail_after_flush)
    path = f"/products/{product_id}/reviews"
    response = client.post(
        path,
        json={
            "category_id": category_id,
            "price": 350,
            "taste": "цитрус",
            "score": 8,
            "answers": {"Куплю снова": True},
        },
    )
    assert response.status_code == 422
    assert client.get(path).json()["total"] == 0
