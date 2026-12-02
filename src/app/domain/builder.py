from collections.abc import Iterable

from app.domain.errors import DomainError
from app.domain.reviews import Criterion, Product, Review


class ReviewBuilder:
    def __init__(self, product: Product, criteria: Iterable[Criterion]) -> None:
        self.product = product
        self._criteria = {c.name: c for c in criteria if c.category in (None, product.category)}
        self._answers: dict[str, int | bool] = {}

    def answer(self, name: str, value: int | bool) -> None:
        if name not in self._criteria:
            raise DomainError(f"Нет критерия «{name}» для категории {self.product.category}")
        self._criteria[name].check(value)
        self._answers[name] = value

    def build(self, price: int, taste: str, score: int, photo_url: str | None = None) -> Review:
        for criterion in self._criteria.values():
            if criterion.required and criterion.name not in self._answers:
                raise DomainError(f"Заполните критерий «{criterion.name}»")
        return Review(self.product.id, price, taste, score, tuple(self._answers.items()), photo_url)
