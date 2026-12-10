from dataclasses import dataclass
from typing import Protocol, Self

from app.domain.reviews import Criterion, Product, Review


class Catalog(Protocol):
    def product(self, product_id: int) -> Product: ...
    def criteria(self) -> tuple[Criterion, ...]: ...


class ProductList(Protocol):
    def products(self, category: str) -> list[Product]: ...


class ReviewWriter(Protocol):
    def add(self, review: Review) -> None: ...


class ReviewReader(Protocol):
    def for_product(self, product_id: int) -> list[Review]: ...


@dataclass(frozen=True, slots=True)
class ProductSummary:
    product: Product
    count: int
    average: float | None

    def rating_key(self) -> tuple[int, float]:
        return self.count, self.average or 0

    @classmethod
    def from_reviews(cls, product: Product, reviews: list[Review]) -> Self:
        count = len(reviews)
        return cls(product, count, sum(r.score for r in reviews) / count if count else None)
