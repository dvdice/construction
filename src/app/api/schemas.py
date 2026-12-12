from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
)

from app.db.repository import Page
from app.domain.reviews import Review

MAX_ID = 2**31 - 1
MAX_INTEGER = 2**63 - 1


def _safe_text(value: str) -> str:
    if "\0" in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ValueError("Строка содержит недопустимый символ")
    return value


def _name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Укажите название")
    return _safe_text(value)


Name = Annotated[str, StringConstraints(min_length=1, max_length=100), AfterValidator(_name)]
Id = Annotated[int, Field(strict=True, ge=1, le=MAX_ID)]
Integer = Annotated[int, Field(strict=True, ge=-MAX_INTEGER - 1, le=MAX_INTEGER)]
Answer = Integer | StrictBool


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CategoryCreate(Input):
    name: Name


class ProductCreate(Input):
    name: Name
    category_id: Id


class CriterionCreate(Input):
    name: Name
    category_id: Id | None = None
    required: StrictBool = False
    low: Integer | None = None
    high: Integer | None = None


class ReviewCreate(Input):
    category_id: Id
    price: Annotated[int, Field(strict=True, ge=0, le=MAX_INTEGER)]
    taste: Annotated[
        str, StringConstraints(min_length=1, max_length=2000), AfterValidator(_safe_text)
    ]
    score: Annotated[int, Field(strict=True, ge=1, le=10)]
    answers: dict[str, Answer] = Field(default_factory=dict, max_length=100)
    photo_url: (
        Annotated[str, StringConstraints(min_length=1, max_length=500), AfterValidator(_safe_text)]
        | None
    ) = None


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CategoryOut(Output):
    id: int
    name: str


class ProductOut(Output):
    id: int
    name: str
    category_id: int


class CriterionOut(Output):
    id: int
    name: str
    category_id: int | None
    required: bool
    low: int | None
    high: int | None


class ReviewOut(Output):
    product_id: int
    price: int
    taste: str
    score: int
    answers: dict[str, int | bool]
    photo_url: str | None

    @classmethod
    def from_review(cls, review: Review) -> Self:
        return cls(
            product_id=review.product_id,
            price=review.price,
            taste=review.taste,
            score=review.score,
            answers=dict(review.answers),
            photo_url=review.photo_url,
        )


class PageOut[T: BaseModel](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int

    @classmethod
    def from_page[R](cls, page: Page[R], limit: int, offset: int) -> Self:
        return cls.model_validate(
            {"items": page.items, "total": page.total, "limit": limit, "offset": offset}
        )
