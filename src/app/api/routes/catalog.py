from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import CatalogDep, ReviewsDep
from app.api.schemas import (
    MAX_ID,
    MAX_INTEGER,
    CategoryCreate,
    CategoryOut,
    CriterionCreate,
    CriterionOut,
    PageOut,
    ProductCreate,
    ProductOut,
    ReviewCreate,
    ReviewOut,
)
from app.db.repository import Page
from app.domain.errors import DomainError
from app.domain.reviews import NumberScale, YesNo
from app.services.reviews import ReviewService

router = APIRouter()

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=MAX_INTEGER)]
ResourceId = Annotated[int, Path(ge=1, le=MAX_ID)]
CategoryFilter = Annotated[int | None, Query(ge=1, le=MAX_ID)]

BAD_JSON = {"description": "Некорректный JSON"}
MISSING = {"description": "Ресурс не найден"}
DUPLICATE = {"description": "Название уже существует"}


@router.get("/categories")
def categories(catalog: CatalogDep, limit: Limit = 20, offset: Offset = 0) -> PageOut[CategoryOut]:
    return PageOut[CategoryOut].from_page(catalog.categories_page(limit, offset), limit, offset)


@router.post("/categories", status_code=201, responses={400: BAD_JSON, 409: DUPLICATE})
def create_category(body: CategoryCreate, catalog: CatalogDep) -> CategoryOut:
    return CategoryOut.model_validate(catalog.add_category(body.name))


@router.get("/products")
def products(
    catalog: CatalogDep, category_id: CategoryFilter = None, limit: Limit = 20, offset: Offset = 0
) -> PageOut[ProductOut]:
    return PageOut[ProductOut].from_page(
        catalog.products_page(category_id, limit, offset), limit, offset
    )


@router.get("/products/{product_id}", responses={404: MISSING})
def product(product_id: ResourceId, catalog: CatalogDep) -> ProductOut:
    return ProductOut.model_validate(catalog.product_row(product_id))


@router.post("/products", status_code=201, responses={400: BAD_JSON, 404: MISSING})
def create_product(body: ProductCreate, catalog: CatalogDep) -> ProductOut:
    return ProductOut.model_validate(catalog.add_product(body.category_id, body.name))


@router.get("/criteria")
def criteria(catalog: CatalogDep, limit: Limit = 20, offset: Offset = 0) -> PageOut[CriterionOut]:
    return PageOut[CriterionOut].from_page(catalog.criteria_page(limit, offset), limit, offset)


def _rule(body: CriterionCreate) -> NumberScale | YesNo:
    if body.low is None and body.high is None:
        return YesNo()
    if body.low is None or body.high is None:
        raise DomainError("Укажите обе границы шкалы")
    return NumberScale(body.low, body.high)


@router.post("/criteria", status_code=201, responses={400: BAD_JSON, 404: MISSING, 409: DUPLICATE})
def create_criterion(body: CriterionCreate, catalog: CatalogDep) -> CriterionOut:
    return CriterionOut.model_validate(
        catalog.add_criterion(body.name, body.category_id, body.required, _rule(body))
    )


@router.get("/products/{product_id}/reviews", responses={404: MISSING})
def reviews(
    product_id: ResourceId,
    catalog: CatalogDep,
    store: ReviewsDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> PageOut[ReviewOut]:
    catalog.product_row(product_id)
    page = store.page(product_id, limit, offset)
    items = [ReviewOut.from_review(review) for review in page.items]
    return PageOut[ReviewOut].from_page(Page(items, page.total), limit, offset)


@router.post(
    "/products/{product_id}/reviews", status_code=201, responses={400: BAD_JSON, 404: MISSING}
)
def publish_review(
    product_id: ResourceId, body: ReviewCreate, catalog: CatalogDep, store: ReviewsDep
) -> ReviewOut:
    category = catalog.category(body.category_id)
    review = ReviewService(catalog, store).publish(
        category.name,
        product_id,
        price=body.price,
        taste=body.taste,
        score=body.score,
        answers=body.answers,
        photo_url=body.photo_url,
    )
    return ReviewOut.from_review(review)
