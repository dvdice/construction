from collections.abc import Iterable

from app.domain.errors import DomainError
from app.domain.reviews import Criterion, Product, Review


class _AnswerSheet:
    def __init__(self, category: str, criteria: Iterable[Criterion]) -> None:
        self._category = category
        self._criteria = {c.name: c for c in criteria if c.applies_to(category)}
        self._answers: dict[str, int | bool] = {}

    def answer(self, name: str, value: int | bool) -> None:
        if name not in self._criteria:
            raise DomainError(f"Нет критерия «{name}» для категории {self._category}")
        self._criteria[name].check(value)
        self._answers[name] = value

    def completed_answers(self) -> tuple[tuple[str, int | bool], ...]:
        for criterion in self._criteria.values():
            if criterion.required and criterion.name not in self._answers:
                raise DomainError(f"Заполните критерий «{criterion.name}»")
        return tuple(self._answers.items())


class ReviewBuilder:
    def __init__(self, product: Product, criteria: Iterable[Criterion]) -> None:
        self.product = product
        self._sheet = _AnswerSheet(product.category, criteria)

    def answer(self, name: str, value: int | bool) -> None:
        self._sheet.answer(name, value)

    def build(self, price: int, taste: str, score: int, photo_url: str | None = None) -> Review:
        answers = self._sheet.completed_answers()
        return Review(self.product.id, price, taste, score, answers, photo_url)
