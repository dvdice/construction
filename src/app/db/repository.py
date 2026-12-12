from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.domain.errors import ConflictError, NotFoundError
from app.domain.reviews import Criterion, NumberScale, Product, Review, YesNo

from .models import AnswerRow, CategoryRow, CriterionRow, ProductRow, ReviewRow


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: list[T]
    total: int


def _read_page[T](session: Session, query: Select[T], *, limit: int, offset: int) -> Page[T]:
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = list(session.scalars(query.limit(limit).offset(offset)))
    return Page(items, total or 0)


class SqlCatalog:
    def __init__(self, session: Session) -> None:
        self._session = session

    def category(self, category_id: int) -> CategoryRow:
        row = self._session.get(CategoryRow, category_id)
        if row is None:
            raise NotFoundError("Нет такой категории")
        return row

    def categories_page(self, limit: int, offset: int) -> Page[CategoryRow]:
        return _read_page(
            self._session, select(CategoryRow).order_by(CategoryRow.id), limit=limit, offset=offset
        )

    def add_category(self, name: str) -> CategoryRow:
        row = CategoryRow(name=name)
        self._session.add(row)
        self._flush_name()
        return row

    def _flush_name(self) -> None:
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Такое название уже есть") from exc

    def product_row(self, product_id: int) -> ProductRow:
        row = self._session.get(ProductRow, product_id)
        if row is None:
            raise NotFoundError("Нет такого продукта")
        return row

    def product(self, product_id: int) -> Product:
        row = self.product_row(product_id)
        return Product(row.id, row.name, self.category(row.category_id).name)

    def products(self, category: str) -> list[Product]:
        query = (
            select(ProductRow)
            .join(CategoryRow)
            .where(CategoryRow.name == category)
            .order_by(ProductRow.id)
        )
        return [Product(row.id, row.name, category) for row in self._session.scalars(query)]

    def products_page(self, category_id: int | None, limit: int, offset: int) -> Page[ProductRow]:
        query = select(ProductRow).order_by(ProductRow.id)
        if category_id is not None:
            query = query.where(ProductRow.category_id == category_id)
        return _read_page(self._session, query, limit=limit, offset=offset)

    def add_product(self, category_id: int, name: str) -> ProductRow:
        self.category(category_id)
        row = ProductRow(category_id=category_id, name=name)
        self._session.add(row)
        self._session.flush()
        return row

    def criteria(self) -> tuple[Criterion, ...]:
        query = (
            select(CriterionRow, CategoryRow.name).outerjoin(CategoryRow).order_by(CriterionRow.id)
        )
        return tuple(
            self._criterion(row, category) for row, category in self._session.execute(query)
        )

    @staticmethod
    def _criterion(row: CriterionRow, category: str | None) -> Criterion:
        rule = (
            NumberScale(row.low, row.high)
            if row.low is not None and row.high is not None
            else YesNo()
        )
        return Criterion(row.name, category, row.required, rule)

    def criteria_page(self, limit: int, offset: int) -> Page[CriterionRow]:
        return _read_page(
            self._session,
            select(CriterionRow).order_by(CriterionRow.id),
            limit=limit,
            offset=offset,
        )

    def add_criterion(
        self, name: str, category_id: int | None, required: bool, rule: NumberScale | YesNo
    ) -> CriterionRow:
        if category_id is not None:
            self.category(category_id)
        row = CriterionRow(name=name, category_id=category_id, required=required)
        if isinstance(rule, NumberScale):
            row.low, row.high = rule.low, rule.high
        self._session.add(row)
        self._flush_name()
        return row


class SqlReviews:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, review: Review) -> None:
        row = ReviewRow(
            product_id=review.product_id,
            price=review.price,
            taste=review.taste,
            score=review.score,
            photo_url=review.photo_url,
        )
        names = [name for name, _ in review.answers]
        if names:
            query = select(CriterionRow.name, CriterionRow.id).where(CriterionRow.name.in_(names))
            ids = {name: criterion_id for name, criterion_id in self._session.execute(query)}
            for name, value in review.answers:
                row.answers.append(
                    AnswerRow(criterion_id=ids[name], flag=value)
                    if isinstance(value, bool)
                    else AnswerRow(criterion_id=ids[name], number=value)
                )
        self._session.add(row)
        self._session.flush()

    @staticmethod
    def _query(product_id: int) -> Select[ReviewRow]:
        return (
            select(ReviewRow)
            .where(ReviewRow.product_id == product_id)
            .order_by(ReviewRow.id)
            .options(selectinload(ReviewRow.answers))
        )

    @staticmethod
    def _review(row: ReviewRow) -> Review:
        answers: list[tuple[str, int | bool]] = []
        for answer in row.answers:
            value = answer.flag if answer.number is None else answer.number
            if value is not None:
                answers.append((answer.criterion.name, value))
        return Review(
            row.product_id, row.price, row.taste, row.score, tuple(answers), row.photo_url
        )

    def for_product(self, product_id: int) -> list[Review]:
        return [self._review(row) for row in self._session.scalars(self._query(product_id))]

    def page(self, product_id: int, limit: int, offset: int) -> Page[Review]:
        rows = _read_page(self._session, self._query(product_id), limit=limit, offset=offset)
        return Page([self._review(row) for row in rows.items], rows.total)
