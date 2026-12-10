import pytest

from app.adapters.catalog import MemoryCatalog, MemoryReviews
from app.domain.builder import ReviewBuilder
from app.domain.errors import DomainError
from app.domain.reviews import Criterion, NumberScale, Product, Review, YesNo
from app.services.reviews import ComparisonService


def test_score_validation_precedes_price_and_taste() -> None:
    with pytest.raises(DomainError) as error:
        Review(1, -1, "", True, ())
    assert str(error.value) == "Общая оценка должна быть целым числом от 1 до 10"


def test_flag_is_not_a_number_even_when_one_fits_scale() -> None:
    scale = NumberScale(1, 1)
    scale.check(1)
    with pytest.raises(DomainError) as error:
        scale.check(True)
    assert str(error.value) == "Введите целое число от 1 до 1"


def test_required_answers_follow_catalog_order() -> None:
    builder = ReviewBuilder(
        Product(1, "Кения", "Кофе"),
        [
            Criterion("Настой", "Чай", True, YesNo()),
            Criterion("Куплю снова", None, True, YesNo()),
            Criterion("Кислотность", "Кофе", True, NumberScale(2, 8)),
        ],
    )
    with pytest.raises(DomainError) as first:
        builder.build(-1, "", 0)
    assert str(first.value) == "Заполните критерий «Куплю снова»"
    builder.answer("Куплю снова", False)
    with pytest.raises(DomainError) as second:
        builder.build(-1, "", 0)
    assert str(second.value) == "Заполните критерий «Кислотность»"


def test_equal_ranks_keep_catalog_order() -> None:
    products = [Product(i, str(i), "Кофе") for i in (4, 3, 2, 1)]
    reviews = MemoryReviews()
    for product_id in (1, 3):
        reviews.add(Review(product_id, 0, "какао", 8, ()))
    rows = ComparisonService(MemoryCatalog(products, []), reviews).by_rating("Кофе")
    assert [(r.product.id, r.count, r.average) for r in rows] == [
        (3, 1, 8),
        (1, 1, 8),
        (4, 0, None),
        (2, 0, None),
    ]
