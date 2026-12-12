"""Таблицы базы данных. Стиль SQLAlchemy 2.x: Mapped[...] и mapped_column()."""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class NoteRow(Base):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CategoryRow(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class ProductRow(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))


class CriterionRow(Base):
    __tablename__ = "criteria"
    __table_args__ = (
        CheckConstraint(
            "(low IS NULL AND high IS NULL) OR "
            "(low IS NOT NULL AND high IS NOT NULL AND low <= high)",
            name="bounds",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    required: Mapped[bool]
    low: Mapped[int | None] = mapped_column(BigInteger)
    high: Mapped[int | None] = mapped_column(BigInteger)


class ReviewRow(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("score BETWEEN 1 AND 10", name="score"),
        CheckConstraint("price >= 0", name="price"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    price: Mapped[int] = mapped_column(BigInteger)
    taste: Mapped[str] = mapped_column(Text)
    score: Mapped[int]
    photo_url: Mapped[str | None] = mapped_column(String(500))
    answers: Mapped[list[AnswerRow]] = relationship(order_by=lambda: AnswerRow.criterion_id)


class AnswerRow(Base):
    __tablename__ = "review_answers"
    __table_args__ = (
        CheckConstraint(
            "(number IS NULL AND flag IS NOT NULL) OR (number IS NOT NULL AND flag IS NULL)",
            name="one_value",
        ),
    )

    review_id: Mapped[int] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), primary_key=True
    )
    criterion_id: Mapped[int] = mapped_column(ForeignKey("criteria.id"), primary_key=True)
    number: Mapped[int | None] = mapped_column(BigInteger)
    flag: Mapped[bool | None]
    criterion: Mapped[CriterionRow] = relationship(lazy="joined")
