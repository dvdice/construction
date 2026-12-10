from collections import defaultdict
from collections.abc import Iterable

from app.domain.errors import NotFoundError
from app.domain.reviews import Criterion, Product, Review


class MemoryCatalog:
    def __init__(
        self,
        products: Iterable[Product],
        criteria: Iterable[Criterion],
        *,
        categories: Iterable[str] = (),
    ) -> None:
        self._products = {product.id: product for product in products}
        self._criteria = tuple(criteria)
        self._categories = tuple(
            dict.fromkeys((*categories, *(p.category for p in self._products.values())))
        )

    def categories(self) -> tuple[str, ...]:
        return self._categories

    def product(self, product_id: int) -> Product:
        try:
            return self._products[product_id]
        except KeyError as exc:
            raise NotFoundError(f"В каталоге нет продукта {product_id}") from exc

    def products(self, category: str) -> list[Product]:
        return [p for p in self._products.values() if p.category == category]

    def criteria(self) -> tuple[Criterion, ...]:
        return self._criteria


class MemoryReviews:
    def __init__(self) -> None:
        self._reviews: dict[int, list[Review]] = defaultdict(list)

    def add(self, review: Review) -> None:
        self._reviews[review.product_id].append(review)

    def for_product(self, product_id: int) -> list[Review]:
        return self._reviews.get(product_id, []).copy()
