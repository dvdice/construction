from dataclasses import dataclass
from typing import Protocol

from app.domain.errors import DomainError


class AnswerRule(Protocol):
    def check(self, value: object) -> None: ...


@dataclass(frozen=True, slots=True)
class NumberScale:
    low: int
    high: int

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise DomainError("Нижняя граница выше верхней")

    def check(self, value: object) -> None:
        if type(value) is not int or not self.low <= value <= self.high:
            raise DomainError(f"Введите целое число от {self.low} до {self.high}")


REVIEW_SCORE = NumberScale(1, 10)


class YesNo:
    def check(self, value: object) -> None:
        if not isinstance(value, bool):
            raise DomainError("Выберите да или нет")


@dataclass(frozen=True, slots=True)
class Criterion:
    name: str
    category: str | None
    required: bool
    rule: AnswerRule

    def check(self, value: object) -> None:
        try:
            self.rule.check(value)
        except DomainError as exc:
            raise DomainError(f"{self.name}: {exc}") from exc


@dataclass(frozen=True, slots=True)
class Product:
    id: int
    name: str
    category: str


@dataclass(frozen=True, slots=True)
class Review:
    product_id: int
    price: int
    taste: str
    score: int
    answers: tuple[tuple[str, int | bool], ...]
    photo_url: str | None = None

    def __post_init__(self) -> None:
        if type(self.score) is not int or not REVIEW_SCORE.low <= self.score <= REVIEW_SCORE.high:
            raise DomainError(
                f"Общая оценка должна быть целым числом от {REVIEW_SCORE.low} до {REVIEW_SCORE.high}"
            )
        if self.price < 0:
            raise DomainError("Цена не может быть отрицательной")
        if not self.taste.strip():
            raise DomainError("Опишите вкус продукта")
