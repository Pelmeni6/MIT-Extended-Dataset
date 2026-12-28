# ARCHITECTURE.md — архитектура MIT Extended Dataset

| Поле | Значение |
|---|---|
| Статус | Phase 3 (Data Infrastructure, P3-T1): схема БД и защищённый admin-контур источников/снимков/аудита реализованы; обновляется по фазам |
| Дата | 2026-12-28 |
| Источник требований | [`Spec.MD`](Spec.MD), разделы 5, 6, 7, 9, 11, 12 |
| План и прогресс | [`Plan.MD`](Plan.MD), [`Progress.MD`](Progress.MD) |

> Документ описывает как уже созданный каркас, так и целевое развитие по `Spec.MD`. Не реализованные возможности явно помечены как планируемые.

## 1. Принципы

- **Модульный монолит Backend** с направленными зависимостями: API → сервисы → модели/БД; внешние интеграции не вызывают API.
- **Frontend только отображает и запрашивает** данные через REST API; аналитика и доменные расчёты выполняются в Backend.
- **Доказуемость данных**: индивидуальные утверждения хранятся как claims с evidence и source; официальная статистика, индивидуальные профили и синтетические данные разделены.
- **Только публичные данные**: никаких обходов авторизации, paywall и приватных источников; неизвестные значения — `NULL`, а не догадки.
- **Воспроизводимость**: зафиксированные версии зависимостей, миграции Alembic, Docker Compose, healthchecks и CI.

Подробные правила предметной области — в `Spec.MD`, разделы 3–5 и 8–11.

## 2. Текущая структура репозитория (Phase 1–3)

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # create_app(): CORS, health router, /api/v1 router
│   │   ├── api/
│   │   │   ├── deps.py          # get_db, bearer-аутентификация/авторизация admin
│   │   │   ├── health.py        # GET /health/live, GET /health/ready
│   │   │   └── v1/
│   │   │       ├── router.py    # префикс /api/v1
│   │   │       └── admin.py     # /api/v1/admin: auth, sources, snapshots, revisions, audit-logs
│   │   ├── core/
│   │   │   ├── config.py        # Pydantic Settings: env + корневой .env, admin/storage
│   │   │   └── security.py      # scrypt-хэши паролей, HMAC-SHA256 bearer-токены
│   │   ├── database/health.py   # SQLAlchemy engine, SELECT 1, dispose
│   │   ├── models/              # SQLAlchemy 2.x модели Phase 2, enum-типы, metadata
│   │   ├── schemas/admin.py     # DTO admin API (без storage_path)
│   │   ├── services/            # auth.py, audit.py, sources.py (P3-T1)
│   │   ├── ingestion/storage.py # RawSnapshotStorage: локальные сырые снимки с SHA-256
│   │   └── {analytics,verification,search}/  # пока заглушки
│   ├── migrations/              # Alembic: 0001_baseline → 0002_initial_schema
│   ├── tests/                   # Pytest: unit + PostgreSQL integration (TEST_DATABASE_URL)
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pyproject.toml           # Ruff, mypy strict, Pytest
│   ├── requirements.txt / requirements-dev.txt / requirements.lock
│   └── README.md
├── frontend/
│   ├── src/app/                 # App Router: layout, page, globals.css
│   ├── src/components/          # page-shell, site-header/footer, ui/button, ui/card
│   ├── src/lib/utils.ts         # cn()
│   ├── e2e/home.spec.ts         # Playwright-сценарий-заготовка
│   └── Dockerfile
├── docker-compose.yml           # db, backend, frontend, volume, healthchecks
├── .github/workflows/ci.yml     # backend, frontend, compose-smoke
├── .env.example
└── Spec.MD / Plan.MD / Progress.MD / README.md / ROADMAP.md / AGENTS.md
```

Пакет `models` содержит реализованную схему Phase 2; `schemas`, `services` и `ingestion` содержат admin-контур P3-T1 (источники, снимки, ревизии, аудит, auth). Пакеты `analytics`, `verification`, `search` и остальные модули Phase 3+ пока остаются заглушками; публичных предметных эндпоинтов нет.

## 3. Backend

### 3.1. Реализованный каркас

- **Точка входа:** `app.main:create_app()` создаёт FastAPI-приложение, подключает CORS, health-роутер и роутер `/api/v1`. Экземпляр `app` используется Uvicorn.
- **Настройки:** `app.core.config.Settings` (Pydantic Settings) читает переменные окружения и корневой `.env`; лишние переменные игнорируются. `CORS_ORIGINS` разбирается в список явных origin; wildcard `*` отклоняется, поскольку credentials включены.
- **Health endpoints:**
  - `GET /health/live` — процесс жив, возвращает `{"status":"ok"}`.
  - `GET /health/ready` — вызывает проверку БД (`SELECT 1` через SQLAlchemy/psycopg с таймаутом подключения). При успехе — `200 {"status":"ok","database":"ok"}`; при ошибке — безопасный `503 {"status":"unavailable","database":"unavailable"}` без текста исключения, URL и секретов. В лог пишется только тип ошибки.
- **База данных:** `app.database.health.check_database_connection` создаёт SQLAlchemy engine из `DATABASE_URL`, выполняет `SELECT 1` и освобождает ресурсы через `dispose()`.
- **Alembic:** `migrations/env.py` берёт URL из `Settings().database_url` и `Base.metadata` из `app.models`; ревизия `0001_baseline` пустая, `0002_initial_schema` создаёт 22 таблицы, enum-типы, ограничения и индексы. В Docker миграции выполняются перед запуском Uvicorn.
- **Обработка ошибок:** ответы readiness не раскрывают детали подключения; тесты проверяют отсутствие `DATABASE_URL` и пароля в ответе и логах.
- **Admin-контур P3-T1:** `app.core.security` реализует `scrypt`-хэши паролей и подписанные HMAC-SHA256 bearer-токены с `sub`/`role`/`iat`/`exp`; секреты и параметры задаются только через окружение/`.env`. `app.api.deps.require_admin` проверяет bearer-токен и роль `admin`. `app.services.sources` отвечает за источники, снимки и ревизии; `app.ingestion.storage.RawSnapshotStorage` сохраняет снимки как `<base>/sources/<source_id>/<sha256>.<ext>` и не отдаёт `storage_path` в DTO; `app.services.audit` пишет `audit_logs` с актором и `before`/`after`. Публичной регистрации и учётных данных по умолчанию нет.

### 3.2. Целевые модули (Spec.MD, 6.2)

| Модуль | Ответственность | Статус |
|---|---|---|
| `api` | Версионированные роутеры `/api/v1`, DTO, валидация входа; без бизнес-логики и SQL | Health + admin API P3-T1 |
| `core` | Конфигурация, безопасность, ошибки | Конфигурация, scrypt/HMAC admin-безопасность (P3-T1) |
| `database` | Сессии, подключение, миграции | Проверка готовности БД; модели и миграция Phase 2 готовы; сессии admin API |
| `models` | SQLAlchemy-модели домена | Реализованы в Phase 2 (`DATABASE_SCHEMA.md`) |
| `schemas` | Pydantic-схемы запросов/ответов | Admin DTO P3-T1 (`schemas/admin.py`) |
| `services` | Доменные операции и транзакции | Auth, audit, sources/snapshots (P3-T1); остальное — Phase 3+ |
| `ingestion` | Получение источников, снимки, извлечение, нормализация, импорт | Локальное хранилище снимков (P3-T1); извлечение/импорт — Phase 3 |
| `verification` | Claims, evidence, review queue, правила статусов, аудит | Phase 3 (P3-T2+) |
| `analytics` | Описательная аналитика, `N`, пропуски, методология, экспорт | Phase 5 |
| `search` | Поиск, фильтры, сортировка, пагинация Explorer | Phase 4 |

### 3.3. Целевой поток данных (Spec.MD, 6.4)

```text
Public Data Sources
  → Data Collection
  → Raw Document Storage
  → Information Extraction
  → Data Normalization
  → Data Validation
  → Duplicate Detection
  → Claims / Evidence / Review Queue
  → PostgreSQL
  → Analytics Engine
  → REST API /api/v1
  → Next.js Dashboard
```

На Phase 2 реализован слой хранения (`models`/миграция), а P3-T1 добавляет ручную регистрацию источников и сохранение сырых снимков с ревизиями и аудитом через защищённый admin API. Автоматический сбор, извлечение, импорт, Verification Engine, Review Queue, публичные API и аналитика ещё не реализованы и относятся к следующим задачам Phase 3+.

## 4. Frontend

### 4.1. Реализованный каркас

- Next.js App Router, React 19, TypeScript strict (`noUncheckedIndexedAccess`), Tailwind CSS 4, shadcn/ui-компоненты (`Button`, `Card`), `cn()`.
- Тёмная тема с нейтральной палитрой и сдержанным красным акцентом; токены темы заданы в `src/app/globals.css`.
- Каркас страницы: skip-link, семантические `header`/`nav`/`main`/`footer`, адаптивные секции, состояния фокуса, поддержка `prefers-reduced-motion`.
- Брендинг: `MIT EXTENDED DATASET`, `MIT ADMISSIONS RESEARCH PLATFORM`, дисклеймер `Independent research project. Not affiliated with MIT.` в шапке и подвале.
- Главная страница честно сообщает статус каркаса и помечает направления `Admissions Research` и `Applicant Profiles` как `Planned`; числовых метрик и выдуманных данных нет.
- Apache ECharts закреплён в зависимостях, но обёртка и графики появятся в Phase 6.

### 4.2. Целевые модули (Spec.MD, 6.3)

Планируемые функциональные области: `overview`, `explorer`, `profile`, `analytics`, `activities`, `achievements`, `geography`, `data-explorer`, `sources`, `compare`, защищённый `admin`. Общие UI-примитивы и ECharts-обёртка не должны содержать доменных расчётов; каждый график обязан отображать метаданные (`scope`, `N`, пропуски, источник, методологию).

## 5. API-контракт

Базовый путь — `/api/v1`. В P3-T1 подключён только защищённый admin-роутер `/api/v1/admin/*`: вход по паролю (`/auth/login`), текущий субъект (`/auth/me`), источники (`/sources`, `/sources/{id}`), снимки (`/sources/{id}/snapshots`), ревизии (`/sources/{id}/revisions`) и журнал аудита (`/audit-logs`). Публичных ресурсных endpoints ещё нет. OpenAPI генерируется FastAPI и доступен на `/docs` и `/openapi.json`.

Целевые правила (Spec.MD, раздел 7):

- публичные endpoints: профили, сравнение, аналитика, когорты, источники, evidence, экспорт CSV;
- административные endpoints `/api/v1/admin/*` защищены и недоступны анонимно; в P3-T1 используется bearer-токен с ролью `admin`, без публичной регистрации;
- неизвестные/некорректные параметры — `422` с безопасным описанием;
- пагинация с жёстким лимитом, сортировка только по белому списку;
- публичные DTO не содержат `reviewer_notes`, сырые документы, внутренние пути и служебные поля;
- аналитические ответы содержат `scope` (`official`/`individual`), `sample_size`, `missing_count`, `missing_percentage`, `filters`, `methodology`, `generated_at` и метаданные графиков.

## 6. Данные и БД (целевое состояние)

- PostgreSQL 17, SQLAlchemy 2.x, Alembic.
- Основные группы сущностей по `Spec.MD`, раздел 5: `sources`, `claims`, `evidence` (claim 1:N evidence, evidence N:1 source), профили и исходы поступления, академические записи, активности, достижения/проекты/research, официальные когорты/статистика, а также служебные таблицы провенанса, импорта, ревью и аудита.
- `admitted`, `enrolled`, `admitted_and_enrolled` разделены; `enrolled` не считается `admitted`.
- Статус верификации выставляется на уровне claim (`VERIFIED`, `SELF_REPORTED`, `UNCONFIRMED`); LLM не может устанавливать `VERIFIED`.
- Синтетические данные маркируются и физически/логически отделены от production-выборок.
- Детальная схема, ограничения и ER-диаграмма — в [`DATABASE_SCHEMA.md`](DATABASE_SCHEMA.md); миграция `0002_initial_schema` проверяется на реальном PostgreSQL в Pytest (`TEST_DATABASE_URL`).

## 7. Развёртывание и эксплуатация

### 7.1. Docker Compose

`docker-compose.yml` описывает три сервиса и volume `postgres_data`:

| Сервис | Образ/сборка | Healthcheck | Зависимость |
|---|---|---|---|
| `db` | `postgres:17-alpine` | `pg_isready` | — |
| `backend` | `backend/Dockerfile` (`python:3.14-slim`) | HTTP `/health/ready` | `db` healthy |
| `frontend` | `frontend/Dockerfile` (multi-stage `node:24-bookworm-slim`) | HTTP 200 на `/` | `backend` healthy |

- Backend-контейнер при старте выполняет `alembic upgrade head`, затем `uvicorn`.
- Конфигурация передаётся через переменные окружения из `.env`; в Compose Backend подключается к хосту `db`, наружу публикуются порты `BACKEND_PORT` и `POSTGRES_PORT`.
- `docker compose down -v` удаляет volume с данными.

### 7.2. CI

`.github/workflows/ci.yml` содержит job `backend` (сервис PostgreSQL 17, Ruff, mypy, Pytest с интеграционными тестами схемы), `frontend` (ESLint, Prettier, typecheck, Vitest, build) и `compose-smoke` (сборка и запуск стека, проверка health, заголовка и `alembic current` на `0002_initial_schema`, остановка). Секреты в workflow не используются.

## 8. Безопасность и качество (текущее и планируемое)

- Секреты только в локальном окружении; `.env` игнорируется Git. Ответы health не раскрывают `DATABASE_URL` и пароли.
- CORS допускает только явные origin; wildcard запрещён.
- Административный контур P3-T1: пароль хранится как `scrypt`-хэш, bearer-токены подписаны HMAC-SHA256 и истекают; без конфигурации admin-доступ отключён; действия с источниками и снимками пишутся в `audit_logs`; `storage_path` не попадает в API-ответы. Rate limiting логина, CSRF, SSRF-защита импорта и security headers для будущих endpoints должны быть реализованы и проверены до соответствующих фаз (Phase 3 и Phase 7).
- Зависимости закреплены точными версиями; Backend локально, в CI и в Docker-образе устанавливает полный `requirements.lock` для воспроизводимой установки (включая dev-инструменты), Frontend использует `package-lock.json`.
- Проверки: Ruff, mypy strict, Pytest; ESLint, Prettier, TypeScript, Vitest/Testing Library, Playwright-конфигурация и сборка Next.js.

## 9. Известные ограничения и решения, ожидающие фиксации

- Docker Compose в локальном окружении недоступен; Compose smoke проверяется в CI, PostgreSQL-миграция и интеграционные тесты — на реальной PostgreSQL в CI/отдельной тестовой БД. Актуальный статус проверок — в `Progress.MD`.
- В P3-T1 реализованы базовая аутентификация оператора и роль `admin`; расширенные роли/Review Queue и rate limiting — в следующих задачах Phase 3/7.
- Библиотека извлечения PDF фиксируется в Phase 3.
- Сырые снимки в P3-T1 хранятся на локальной файловой системе (`RAW_STORAGE_DIR`); объектное хранилище и резервное копирование не реализованы.
- Playwright E2E требует установленных браузеров; в Phase 1 проверена только конфигурация.
- Публичный интерфейс и API — на английском, документация — на русском (допущение A2 из `Spec.MD`).
