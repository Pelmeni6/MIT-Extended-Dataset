# MIT Extended Dataset

Независимая исследовательская веб-платформа для сбора, структурирования, проверки, анализа и визуализации публично доступной информации о поступивших в Massachusetts Institute of Technology (MIT).

> **Independent research project. Not affiliated with MIT.** Проект не является официальным ресурсом MIT, не аффилирован с MIT и не использует его символику. Подробные цели, ограничения и критерии приёмки — в [`Spec.MD`](Spec.MD).

## Текущий статус

Репозиторий находится на этапе **Phase 1 — Foundation**: создан запускаемый каркас Backend, Frontend, PostgreSQL/Alembic и инфраструктуры. Предметных таблиц БД, бизнес-логики, сбора данных, аналитики и реальных профилей пока нет; MVP не готов. Фактический статус задач и проверок ведётся в [`Progress.MD`](Progress.MD).

- Целевой результат и критерии MVP: [`Spec.MD`](Spec.MD)
- План по фазам и задачам: [`Plan.MD`](Plan.MD)
- Архитектура (черновик): [`ARCHITECTURE.md`](ARCHITECTURE.md)
- Дорожная карта: [`ROADMAP.md`](ROADMAP.md)
- Правила разработки: [`AGENTS.md`](AGENTS.md)
- Backend-детали: [`backend/README.md`](backend/README.md)

## Стек и структура

| Компонент | Технологии |
|---|---|
| Backend | Python 3.14, FastAPI, Pydantic Settings, SQLAlchemy 2.x, psycopg 3, Alembic, Uvicorn |
| Frontend | Next.js 16 (App Router), React 19, TypeScript strict, Tailwind CSS 4, shadcn/ui, Apache ECharts (закреплён как зависимость) |
| БД | PostgreSQL 17 |
| Инфраструктура | Docker, Docker Compose, GitHub Actions |

```text
.
├── backend/                 # FastAPI-каркас, Alembic, тесты, Dockerfile
├── frontend/                # Next.js-каркас, компонентные и E2E-тесты, Dockerfile
├── .github/workflows/ci.yml # CI: Backend, Frontend, Compose smoke
├── docker-compose.yml       # PostgreSQL + Backend + Frontend, healthchecks, volume
├── .env.example             # Шаблон переменных окружения без секретов
├── Spec.MD / Plan.MD / Progress.MD
├── ARCHITECTURE.md / ROADMAP.md / AGENTS.md
└── README.md
```

## Требования

- Для локальной разработки Backend: Python 3.14+.
- Для локальной разработки Frontend: Node.js 24+ и npm (используется `package-lock.json`).
- Для полного стека: Docker Engine с Docker Compose v2. Образы: `postgres:17-alpine`, `python:3.14-slim`, `node:24-bookworm-slim`.

## Быстрый запуск через Docker Compose

1. Создайте локальный `.env` из шаблона и замените значения-заглушки:

   ```powershell
   Copy-Item .env.example .env
   ```

   Файл `.env` игнорируется Git; не коммитьте его и реальные пароли.

2. Соберите и запустите стек:

   ```powershell
   docker compose up --build
   ```

   Для фонового запуска с ожиданием healthchecks:

   ```powershell
   docker compose up -d --build --wait
   ```

3. Проверьте сервисы:

   - Frontend: <http://localhost:3000> — оболочка с названием `MIT EXTENDED DATASET`, подзаголовком `MIT ADMISSIONS RESEARCH PLATFORM` и дисклеймером независимости.
   - Backend: <http://localhost:8000/health/live>, <http://localhost:8000/health/ready>, документация OpenAPI — <http://localhost:8000/docs>.
   - PostgreSQL доступен на `localhost:${POSTGRES_PORT}` (по умолчанию `5432`).

4. Остановка:

   ```powershell
   docker compose down
   ```

   Команда `docker compose down -v` также удаляет volume с данными PostgreSQL — используйте её только осознанно.

При старте контейнера Backend сначала выполняется `alembic upgrade head` (пока это пустая базовая ревизия `0001_baseline`), затем запускается Uvicorn. Compose ждёт готовности PostgreSQL (`pg_isready`), затем Backend (`/health/ready`), затем Frontend (HTTP 200 на `/`).

## Локальный запуск Backend

Из каталога `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- `requirements.lock` — полный зафиксированный набор зависимостей (runtime и dev) для воспроизводимой установки. Его же устанавливают CI и Docker-образ Backend, чтобы окружения совпадали; dev-инструменты пока остаются в образе (разделение runtime/dev-lock — возможная оптимизация следующих фаз).
- `requirements.txt` и `requirements-dev.txt` — списки прямых зависимостей; после их изменения lock обновляется через `pip freeze > requirements.lock`.

Backend читает переменные окружения, а при локальном запуске также корневой `.env` (если файла нет, используются значения по умолчанию). Для `/health/ready` нужен доступный PostgreSQL по `DATABASE_URL`. Альтернативно PostgreSQL можно поднять только через Compose:

```powershell
docker compose up -d db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

`GET /health/ready` возвращает `200 {"status":"ok","database":"ok"}` при успешном `SELECT 1` и безопасный `503 {"status":"unavailable","database":"unavailable"}` при недоступной БД; подробности ошибки и строка подключения в ответ не попадают.

## Локальный запуск Frontend

Из каталога `frontend/`:

```powershell
npm ci --no-audit --no-fund
npm run dev
```

Приложение будет доступно на <http://localhost:3000>. Переменная `NEXT_PUBLIC_API_BASE_URL` зарезервирована под browser-facing адрес Backend и передаётся как build arg в Docker Compose из корневого `.env`; текущая страница-каркас её ещё не читает и к API не обращается.

## Конфигурация

Все настройки задаются через переменные окружения. Имена и безопасные примеры — в [`.env.example`](.env.example):

| Переменная | Назначение |
|---|---|
| `POSTGRES_USER` | Пользователь PostgreSQL (Compose) |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL; обязателен для Compose, замените заглушку |
| `POSTGRES_DB` | Имя базы данных |
| `POSTGRES_PORT` | Публикуемый порт PostgreSQL на хосте |
| `DATABASE_URL` | Строка подключения SQLAlchemy/psycopg для локального Backend и Alembic; в Compose Backend использует хост `db` |
| `APP_ENV` | Окружение приложения (по умолчанию `development`) |
| `BACKEND_PORT` | Публикуемый порт Backend в Compose |
| `CORS_ORIGINS` | Список явных origin через запятую; wildcard `*` запрещён |
| `NEXT_PUBLIC_API_BASE_URL` | Адрес Backend для браузера |

Секреты и `.env` не коммитятся. `.env.example` содержит только заглушки.

## Команды проверки

Backend (из `backend/`):

| Команда | Назначение |
|---|---|
| `.\.venv\Scripts\python.exe -m ruff check .` | Линтер Ruff |
| `.\.venv\Scripts\python.exe -m ruff format --check .` | Проверка форматирования Ruff |
| `.\.venv\Scripts\python.exe -m mypy` | Проверка типов mypy (strict) |
| `.\.venv\Scripts\python.exe -m pytest` | Модульные тесты Pytest (health, конфигурация, БД-проверка, Alembic) |
| `.\.venv\Scripts\python.exe -m alembic heads` | Проверка ревизий Alembic |
| `.\.venv\Scripts\python.exe -m alembic upgrade head` | Применение миграций к PostgreSQL из `DATABASE_URL` |
| `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` | Генерация SQL offline-режима |

Frontend (из `frontend/`):

| Команда | Назначение |
|---|---|
| `npm run lint` | ESLint |
| `npm run format:check` | Проверка форматирования Prettier |
| `npm run typecheck` | `next typegen` и `tsc --noEmit` |
| `npm test` | Компонентные тесты Vitest + Testing Library |
| `npm run build` | Production-сборка Next.js |
| `npm run test:e2e` | Playwright E2E (перед первым запуском нужен `npx playwright install` и собранный стек/приложение; конфиг сам запускает `build` и `start`) |

## CI

В [`.github/workflows/ci.yml`](.github/workflows/ci.yml) описаны три job:

- `backend` — установка по `requirements.lock`, Ruff, mypy, Pytest.
- `frontend` — `npm ci`, ESLint, Prettier, typecheck, Vitest, production-сборка.
- `compose-smoke` — `docker compose up -d --build --wait`, проверка `/health/live`, `/health/ready`, заголовка Frontend и `alembic current`, затем остановка стека.

Workflow не использует секреты: для smoke-проверки берётся `.env.example` с локальной заглушкой. Фактический статус удалённого запуска и всех проверок фиксируется в [`Progress.MD`](Progress.MD).

## Ограничения текущего этапа

- Phase 1 — только каркас: нет предметных таблиц, API-ресурсов `/api/v1`, импорта, аналитики, Explorer/Profile/Compare и Admin Console.
- ECharts закреплён в зависимостях, но графиков ещё нет; Frontend не содержит выдуманных метрик.
- E2E Playwright требует установленных браузеров; в окружении подготовки каркаса они не устанавливались.
- В окружении подготовки каркаса отсутствовали Docker и PostgreSQL, поэтому запуск Compose и применение миграций к реальному PostgreSQL не подтверждены локально; см. `Progress.MD` и CI.
- Реальные данные не собирались и не импортировались; синтетические данные в репозиторий не добавлялись.
- Английский язык публичного интерфейса — принятое допущение A2 из `Spec.MD`; документация ведётся на русском.
