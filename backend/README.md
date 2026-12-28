# Backend

FastAPI + SQLAlchemy 2.x + Alembic backend MIT Extended Dataset (Phase 1–2).

## Установка

Из каталога `backend/`:

Для воспроизводимой установки зафиксированного набора пакетов используйте `requirements.lock`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
```

`requirements.lock` — полный актуальный lock-файл (все прямые и транзитивные зависимости с точными версиями, включая dev-инструменты). `requirements.txt` содержит прямые runtime-зависимости, `requirements-dev.txt` — прямые зависимости для проверок (подключает `requirements.txt`); после изменения прямых зависимостей lock обновляется командой `pip freeze > requirements.lock`.

## Запуск

Настройки читаются из переменных окружения, а при локальном запуске — также из корневого `.env` (наличие файла необязательно; имена переменных см. в корневом `.env.example`).

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Health endpoints:

- `GET /health/live` → `200 {"status":"ok"}`
- `GET /health/ready` → проверяет PostgreSQL через `SELECT 1`; `200 {"status":"ok","database":"ok"}` или `503 {"status":"unavailable","database":"unavailable"}`

## Миграции

Alembic настроен на `DATABASE_URL` из окружения или корневого `.env`, а модели SQLAlchemy импортируются из `app.models`. В каталоге `backend/`:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic heads
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
```

- `0001_baseline` — пустая базовая ревизия Phase 1.
- `0002_initial_schema` — полная предметная и служебная схема Phase 2: 22 таблицы, нативные enum-типы, UUID, FK, уникальные/check-ограничения, индексы и JSONB только для вариативных данных. Описание — в корневом [`DATABASE_SCHEMA.md`](../DATABASE_SCHEMA.md).

При запуске Backend в Docker Compose миграции применяются перед стартом Uvicorn.

## Проверки

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -c "from app.main import app; print(app.title, app.version)"
```

Интеграционные тесты схемы требуют отдельную реальную PostgreSQL-базу и переменную `TEST_DATABASE_URL` (пример — в корневом `.env.example`). Без `TEST_DATABASE_URL` эти тесты явно пропускаются (`skipped`), а модульные проверки выполняются. В CI job `backend` поднимает сервис `postgres:17-alpine` и задаёт `TEST_DATABASE_URL`; тесты проверяют миграцию `upgrade`/`downgrade`/повторный `upgrade`, соответствие моделей миграции, CRUD, каскады, ограничения и `NULL`-семантику на реальном PostgreSQL.
