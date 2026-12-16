# Архитектура ReviewHub

## Контекст системы (C4, уровень 1)

```mermaid
C4Context
    title ReviewHub: пользователи и клиент API
    Person(reader, "Читатель", "Смотрит карточки продуктов и отзывы")
    Person(author, "Автор", "Оценивает продукт и описывает вкус")
    Person(curator, "Ведущий каталога", "Ведёт каталог и задаёт шкалы")
    System_Ext(client, "HTTP-клиент", "Например, curl")
    System(reviewhub, "ReviewHub", "Хранит каталог и проверяет отзывы")
    Rel(reader, client, "Запрашивает продукты и отзывы")
    Rel(author, client, "Передаёт оценку и ответы")
    Rel(curator, client, "Добавляет категории, продукты и критерии")
    Rel(client, reviewhub, "Отправляет запросы и получает ответы", "HTTP, JSON")
```

Читатель, автор и ведущий каталога обозначают роли в сценариях. ReviewHub не требует регистрации. Клиент может передать ссылку на фото в `photo_url`. Сервер хранит только ссылку и не загружает файл.

## Контейнеры (C4, уровень 2)

```mermaid
C4Container
    title ReviewHub: локальный запуск
    System_Ext(client, "HTTP-клиент", "Например, curl")
    System_Boundary(reviewhub, "ReviewHub") {
        Container(api, "API", "Python, FastAPI, Uvicorn", "Проверяет запросы, ведёт каталог и принимает отзывы")
        ContainerDb(db, "База каталога", "SQLite, app.db", "Хранит категории, продукты, критерии, отзывы и ответы")
    }
    Rel(client, api, "Читает и добавляет данные", "HTTP, JSON")
    Rel(api, db, "Читает и записывает данные через SQLAlchemy", "SQL")
```

По умолчанию API открывает файл `app.db`. SQLite работает внутри процесса приложения, а на диаграмме файл обозначает отдельное хранилище. [Настройки](../src/app/config.py) читают адрес базы из `DATABASE_URL`. В CI [грейдер](../.github/workflows/grade.yml) проверяет миграции ещё и на PostgreSQL 18.

## Диаграмма классов предметной области

```mermaid
classDiagram
    class Product {
        +int id
        +str name
        +str category
    }
    class Review {
        +int product_id
        +int price
        +str taste
        +int score
        +tuple answers
        +str photo_url
    }
    class ReviewBuilder {
        +answer(name, value)
        +build(price, taste, score, photo_url) Review
    }
    class Criterion {
        +str name
        +str category
        +bool required
        +applies_to(category) bool
        +check(value)
    }
    class AnswerRule {
        <<interface>>
        +check(value)
    }
    class NumberScale {
        +int low
        +int high
        +accepts(value) bool
        +check(value)
    }
    class YesNo {
        +check(value)
    }
    Product "1" <-- "0..*" Review : относится к
    ReviewBuilder --> "1" Product : готовит отзыв о продукте
    ReviewBuilder ..> Review : создаёт
    ReviewBuilder ..> Criterion : проверяет ответы
    Criterion --> "1" AnswerRule : применяет правило
    AnswerRule <|.. NumberScale
    AnswerRule <|.. YesNo
```

`ReviewBuilder` выбирает общие вопросы и вопросы категории продукта. `NumberScale` проверяет целое число и границы шкалы, `YesNo` принимает только логические значения. `Review` хранит пары «название критерия, ответ». Связи таблиц показывает [ER-диаграмма](api.md#модель-данных).

## Диаграмма последовательности: US-06, отзыв о существующем продукте

```mermaid
sequenceDiagram
    actor Author as Автор через HTTP-клиент
    participant API as FastAPI
    participant Catalog as SqlCatalog
    participant Service as ReviewService
    participant Builder as ReviewBuilder
    participant Store as SqlReviews
    participant DB as База данных
    Author->>API: POST /products/{product_id}/reviews
    API->>Catalog: category(category_id)
    Catalog->>DB: SELECT категории
    Catalog-->>API: Категория
    API->>Service: publish(category, product_id, ...)
    Service->>Catalog: product(product_id)
    Catalog->>DB: SELECT продукта и его категории
    Catalog-->>Service: Product
    alt Категории не совпадают
        Service-->>API: DomainError
        API-->>Author: 422 с причиной отказа
    else Категории совпадают
        Service->>Catalog: criteria()
        Catalog->>DB: SELECT критериев и названий категорий
        Catalog-->>Service: Критерии
        Service->>Builder: answer для каждого ответа, затем build
        alt Автор пропустил обязательный вопрос или вышел за шкалу
            Builder-->>Service: DomainError
            Service-->>API: Ошибка с названием критерия
            API-->>Author: 422 без записи
        else Все ответы подходят
            Builder-->>Service: Review
            Service->>Store: add(review)
            Store->>DB: INSERT в reviews и review_answers при flush
            Store-->>Service: Запись прошла без ошибок
            Service-->>API: Review
            API->>DB: COMMIT через get_session
            API-->>Author: 201 с отзывом
        end
    end
```

Пример предполагает, что категория и продукт существуют. Для шкалы кислотности от 2 до 8 сервис принимает 6 и отклоняет 9. Если база не находит категорию или продукт, API возвращает `404`. Если запись ответов завершается ошибкой, `get_session` откатывает и сам отзыв.

## Архитектурный стиль

ReviewHub работает как модульный монолит. Маршруты FastAPI разбирают запросы, домен проверяет правила, сервисы связывают шаги публикации, а репозитории выполняют SQL. Все части используют одну базу и выходят вместе.

## Решения

- [ADR 0001. Модульный монолит для серверного API](adr/0001-modular-monolith.md)
- [ADR 0002. Типизированные ответы на критерии](adr/0002-typed-criterion-values.md)
