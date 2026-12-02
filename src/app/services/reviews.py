from collections.abc import Mapping

from app.domain.builder import ReviewBuilder
from app.domain.catalog import Catalog, ProductList, ProductSummary, ReviewReader, ReviewWriter
from app.domain.errors import DomainError
from app.domain.reviews import Review


class ReviewService:
    def __init__(self, catalog: Catalog, reviews: ReviewWriter) -> None:
        self._catalog = catalog
        self._reviews = reviews

    def publish(
        self,
        category: str,
        product_id: int,
        *,
        price: int,
        taste: str,
        score: int,
        answers: Mapping[str, int | bool],
        photo_url: str | None = None,
    ) -> Review:
        product = self._catalog.product(product_id)
        if product.category != category:
            raise DomainError("Продукт относится к другой категории")
        builder = ReviewBuilder(product, self._catalog.criteria())
        for name, value in answers.items():
            builder.answer(name, value)
        review = builder.build(price, taste, score, photo_url)
        self._reviews.add(review)
        return review


class ComparisonService:
    def __init__(self, catalog: ProductList, reviews: ReviewReader) -> None:
        self._catalog = catalog
        self._reviews = reviews

    def by_rating(self, category: str) -> list[ProductSummary]:
        rows = [
            ProductSummary.from_reviews(product, self._reviews.for_product(product.id))
            for product in self._catalog.products(category)
        ]
        return sorted(rows, key=lambda row: (row.count, row.average or 0), reverse=True)
