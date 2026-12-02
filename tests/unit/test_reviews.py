import pytest

from app.adapters.catalog import MemoryCatalog, MemoryReviews
from app.domain.builder import ReviewBuilder
from app.domain.errors import DomainError, NotFoundError
from app.domain.reviews import Criterion, NumberScale, Product, Review, YesNo
from app.services.reviews import ComparisonService, ReviewService


@pytest.fixture
def catalog() -> MemoryCatalog:
    return MemoryCatalog(
        [
            Product(1, "Колумбия", "Кофе"),
            Product(2, "Кения", "Кофе"),
            Product(3, "Бразилия", "Кофе"),
            Product(4, "Сенча", "Чай"),
        ],
        [
            Criterion("Кислотность", "Кофе", True, NumberScale(2, 8)),
            Criterion("Куплю снова", None, False, YesNo()),
            Criterion("Крепость", "Чай", False, NumberScale(1, 5)),
        ],
    )


@pytest.fixture
def reviews() -> MemoryReviews:
    return MemoryReviews()


@pytest.fixture
def service(catalog: MemoryCatalog, reviews: MemoryReviews) -> ReviewService:
    return ReviewService(catalog, reviews)


def publish(
    service: ReviewService,
    answers: dict[str, int | bool],
    category: str = "Кофе",
    product_id: int = 1,
) -> Review:
    return service.publish(
        category,
        product_id,
        price=350,
        taste="цитрус",
        score=8,
        answers=answers,
        photo_url="/photo.jpg",
    )


@pytest.mark.parametrize("value", [2, 6, 8])
def test_publish_with_acidity(service: ReviewService, reviews: MemoryReviews, value: int) -> None:
    review = publish(service, {"Кислотность": value, "Куплю снова": False})
    assert reviews.for_product(1) == [review]
    assert dict(review.answers) == {"Кислотность": value, "Куплю снова": False}
    assert (review.price, review.score, review.photo_url) == (350, 8, "/photo.jpg")


@pytest.mark.parametrize("value", [1, 9, True, "высокая"])
def test_scale_rejects_bad_answer(value: object) -> None:
    with pytest.raises(DomainError, match="от 2 до 8"):
        NumberScale(2, 8).check(value)


def test_scale_rejects_reversed_limits() -> None:
    with pytest.raises(DomainError, match="граница"):
        NumberScale(8, 2)


def test_flag_rejects_integer() -> None:
    with pytest.raises(DomainError, match="да или нет"):
        YesNo().check(1)


@pytest.mark.parametrize(
    ("answers", "error"),
    [
        ({}, "Кислотность"),
        ({"Кислотность": 9}, "Кислотность"),
        ({"Кислотность": 4, "Крепость": 2}, "Крепость"),
    ],
)
def test_failed_review_leaves_no_record(
    service: ReviewService, reviews: MemoryReviews, answers: dict[str, int | bool], error: str
) -> None:
    with pytest.raises(DomainError, match=error):
        publish(service, answers)
    assert reviews.for_product(1) == []


def test_category_mismatch(service: ReviewService, reviews: MemoryReviews) -> None:
    with pytest.raises(DomainError, match="другой категории"):
        publish(service, {}, "Кофе", 4)
    assert reviews.for_product(4) == []


def test_unknown_product(service: ReviewService) -> None:
    with pytest.raises(NotFoundError, match="99"):
        publish(service, {}, product_id=99)


def test_optional_criteria_can_be_skipped(service: ReviewService) -> None:
    assert publish(service, {}, "Чай", 4).answers == ()


def test_edit_answer_keeps_previous_review(catalog: MemoryCatalog) -> None:
    builder = ReviewBuilder(catalog.product(1), catalog.criteria())
    builder.answer("Кислотность", 2)
    first = builder.build(350, "ягоды", 1)
    builder.answer("Кислотность", 8)
    second = builder.build(350, "ягоды", 10)
    assert first.answers == (("Кислотность", 2),)
    assert second.answers == (("Кислотность", 8),)


@pytest.mark.parametrize(
    ("price", "taste", "score", "error"),
    [
        (-1, "мята", 5, "Цена"),
        (0, " ", 5, "вкус"),
        (0, "мята", 0, "оценка"),
        (0, "мята", 11, "оценка"),
    ],
)
def test_review_fields(price: int, taste: str, score: int, error: str) -> None:
    with pytest.raises(DomainError, match=error):
        Review(1, price, taste, score, ())


def test_compare_by_count_then_average(catalog: MemoryCatalog, reviews: MemoryReviews) -> None:
    comparison = ComparisonService(catalog, reviews)
    for product_id, score in [(2, 7), (2, 8), (1, 9)]:
        reviews.add(Review(product_id, 350, "ягоды", score, ()))
    rows = comparison.by_rating("Кофе")
    assert [(r.product.id, r.count, r.average) for r in rows] == [
        (2, 2, 7.5),
        (1, 1, 9),
        (3, 0, None),
    ]
    reviews.add(Review(1, 350, "цитрус", 8, ()))
    assert [r.product.id for r in comparison.by_rating("Кофе")] == [1, 2, 3]
