from dataclasses import dataclass
from typing import Protocol

from app.domain.catalog import ProductList, ReviewReader
from app.domain.reviews import Product


class CategoryCatalog(ProductList, Protocol):
    def categories(self) -> tuple[str, ...]: ...


@dataclass(frozen=True, slots=True)
class CategorySummary:
    category: str
    products: int
    reviews: int


class BrowseService:
    def __init__(self, catalog: CategoryCatalog, reviews: ReviewReader) -> None:
        self._catalog = catalog
        self._reviews = reviews

    def search(self, category: str, query: str) -> list[Product]:
        fragment = query.strip().casefold()
        return [
            product
            for product in self._catalog.products(category)
            if fragment in product.name.casefold()
        ]

    def overview(self) -> list[CategorySummary]:
        result = []
        for category in self._catalog.categories():
            products = self._catalog.products(category)
            reviews = sum(len(self._reviews.for_product(product.id)) for product in products)
            result.append(CategorySummary(category, len(products), reviews))
        return result
