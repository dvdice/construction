from app.adapters.catalog import MemoryCatalog, MemoryReviews
from app.domain.reviews import Product, Review
from app.services.browse import BrowseService, CategorySummary


def test_search_ignores_case_within_category() -> None:
    coffee = Product(1, "Колумбия", "Кофе")
    capsules = Product(2, "Колумбия", "Капсулы")
    browse = BrowseService(MemoryCatalog([coffee, capsules], []), MemoryReviews())
    assert browse.search("Кофе", " КОЛУМ ") == [coffee]
    assert browse.search("Кофе", "сенча") == []


def test_overview_keeps_empty_category_and_unrated_product() -> None:
    catalog = MemoryCatalog(
        [Product(1, "Кения", "Кофе"), Product(2, "Бразилия", "Кофе")],
        [],
        categories=["Чай", "Кофе"],
    )
    reviews = MemoryReviews()
    for score in (7, 8, 9):
        reviews.add(Review(1, 200, "ягоды", score, ()))
    assert BrowseService(catalog, reviews).overview() == [
        CategorySummary("Чай", 0, 0),
        CategorySummary("Кофе", 2, 3),
    ]
