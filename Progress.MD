# Progress.MD — фактический прогресс MIT Extended Dataset

| Поле | Значение |
|---|---|
| Дата обновления | 2026-12-27 |
| Текущий этап | Phase 1 — Foundation: артефакты созданы; выходные проверки в Docker/PostgreSQL и удалённом CI ожидают подтверждения |
| Общий статус | MVP не готов; создан каркас Phase 1, бизнес-логики и реальных данных нет |
| Выполнено задач | **7 из 53** (Phase 0: 2; Phase 1: 5 — P1-T1, P1-T2, P1-T3, P1-T6, P1-T8) |
| Ожидают подтверждения окружением | 3 задачи Phase 1: P1-T4, P1-T5 (live PostgreSQL), P1-T7 (удалённый CI) |
| Критерии MVP (AC-01…AC-15) | **0 из 15 подтверждены** |
| Следующая задача | Подтвердить выход Phase 1 в окружении с Docker/PostgreSQL и удалённым CI; затем **P2-T1** |

> `Progress.MD` — единственный источник истины о фактическом статусе. `Plan.MD` описывает задачи, `Spec.MD` — целевой результат. Статус «выполнено» ставится только при наличии результата и проведённых проверок.

## 1. Сводка по фазам

| Фаза | Статус | Задачи | Выполнено | Комментарий |
|---|---|---|---|---|
| Phase 0 — Planning & Audit | Завершена | P0-T1…T2 | 2/2 | Репозиторий изучен, `Spec.MD`, `Plan.MD`, `Progress.MD` созданы |
| Phase 1 — Foundation | В работе: артефакты готовы, проверка окружением ожидает | P1-T1…T8 | 5/8 | Готовы каркасы Backend/Frontend, Alembic, Compose/Dockerfiles, инструменты качества, CI-workflow и документация. Не подтверждены: запуск Compose (P1-T4), `alembic upgrade head` на реальном PostgreSQL (P1-T5), удалённый запуск CI (P1-T7) |
| Phase 2 — Database | Не начата | P2-T1…T7 | 0/7 | Ожидает подтверждения выхода Phase 1 |
| Phase 3 — Data Infrastructure | Не начата | P3-T1…T8 | 0/8 | Ожидает Phase 2; реальные источники ещё не проверялись |
| Phase 4 — Applicant Explorer | Не начата | P4-T1…T6 | 0/6 | Ожидает Phase 3 |
| Phase 5 — Analytics | Не начата | P5-T1…T7 | 0/7 | Ожидает Phase 4 |
| Phase 6 — Frontend Dashboard | Не начата | P6-T1…T8 | 0/8 | Ожидает Phase 5 |
| Phase 7 — Production Readiness | Не начата | P7-T1…T7 | 0/7 | Ожидает Phase 6 |

## 2. Состояние репозитория

- Ветка `main`; локальная история опережает `origin/main`, push не выполнялся.
- Коммиты Phase 0 и Phase 1: `ac559a4` (Initial commit), `8e13a1e` (документы планирования), `0a49086` (P1-T1), `7d4200d` и `f9dc9c4` (Backend, влиты в `e00468c`), `2853649` и `0eba8e2` (Frontend, влиты в `3b99ab9`), `098d954` (LF-нормализация), `7e5af7c` (Docker/Compose), `590afc9` (Alembic).
- Созданы: `backend/`, `frontend/`, `.github/workflows/ci.yml`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.editorconfig`, `.gitattributes`, `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `ROADMAP.md`.
- Worktree `C:\Projects\MIT-Extended-Dataset-worktrees\backend-foundation` (ветка `divide/backend-foundation`, `f9dc9c4`) и `C:\Projects\MIT-Extended-Dataset-worktrees\frontend-foundation` (ветка `divide/frontend-foundation`, `0eba8e2`) оставлены на месте: их ветки уже влиты в `main`, удаление не выполнялось.
- Предметных таблиц БД, ресурсных `/api/v1` endpoints, бизнес-логики, импорта, аналитики, ECharts-графиков, реальных или синтетических данных нет.
- `.env` в репозитории отсутствует; `.env.example` содержит только локальные заглушки.

## 3. Что сделано

### 2026-12-27 — сессия планирования (S0)

1. **P0-T1 — аудит репозитория.** Проверены содержимое рабочей директории, история Git и `LICENSE`. Подтверждено: репозиторий пуст за исключением лицензии; приложение и тесты отсутствуют.
2. **P0-T2 — планировочные документы.** Созданы:
   - `Spec.MD` — целевой результат, рамки MVP, принципы данных, функциональные требования, логическая модель данных, архитектура, API, аналитика, UI/визуализация, безопасность, тестирование, документация, критерии AC-01…AC-15, риски и ограничения.
   - `Plan.MD` — 8 фаз (Phase 0 + Phase 1…7), 53 задачи с ID, рекомендуемые рабочие срезы, матрица проверок, Definition of Done и формат отчёта.
   - `Progress.MD` — этот журнал.
3. Зафиксированы ключевые проектные решения:
   - для поддержки нескольких источников на одно утверждение вводится `claims` + `evidence` (1:N) вместо единственного `evidence_id` у фактических записей;
   - `admitted`, `enrolled` и `admitted_and_enrolled` разделены; `enrolled` не учитывается как `admitted`;
   - официальная статистика, индивидуальные профили и синтетические данные разделены;
   - статусы верификации выставляются на уровне claim; LLM не подтверждает достоверность;
   - публичный UI/API — на английском, документация — на русском (допущение A2, проверяется до Phase 4/6);
   - для карт и сетевых графов действует настраиваемый порог `N >= 10` по умолчанию (A8).

### 2026-12-27 — сессия Phase 1 (S1)

1. **P1-T1 — структура репозитория и гигиена (выполнена).** Коммит `0a49086`: каталоги `backend/` и `frontend/`, корневые `.gitignore` и `.editorconfig`, `.env.example` с именами переменных без секретов. Коммит `098d954`: `.gitattributes` с LF для текстовых файлов и нормализацией переводов строк.
2. **P1-T2 — Backend-каркас (выполнена).** Коммиты `7d4200d` и `f9dc9c4`, слияние `e00468c` (ветка `divide/backend-foundation`):
   - FastAPI-приложение `app.main:create_app`, CORS с явными origin, пустой роутер `/api/v1`;
   - `Settings` на Pydantic Settings (env + корневой `.env`), `BACKEND_PORT` с валидацией, запрет wildcard `*` в `CORS_ORIGINS`;
   - `GET /health/live` и `GET /health/ready` с проверкой PostgreSQL через SQLAlchemy/psycopg (`SELECT 1`, таймаут, `dispose`), безопасным `503` и логированием только типа ошибки;
   - пакеты-заглушки модулей `models`, `schemas`, `services`, `analytics`, `ingestion`, `verification`, `search` без предметной логики;
   - тесты конфигурации, health, CORS, логов и пути проверки БД; зависимости закреплены в `requirements.txt`, `requirements-dev.txt`, `requirements.lock` (Python 3.14).
   - Reviewer не нашёл блокеров; замечания по wildcard CORS, логированию, тестам БД и использованию lock-файла исправлены до слияния.
3. **P1-T3 — Frontend-каркас (выполнена).** Коммиты `2853649` и `0eba8e2`, слияние `3b99ab9` (ветка `divide/frontend-foundation`):
   - Next.js 16.5.3 (App Router), React 19.3.1, TypeScript strict (`noUncheckedIndexedAccess`), Tailwind CSS 4.3.5, shadcn/ui (`Button`, `Card`), `cn()`;
   - тёмная тема с нейтральными фонами и сдержанным красным акцентом, skip-link, семантика, фокус-состояния, `prefers-reduced-motion`, адаптивность;
   - название `MIT EXTENDED DATASET`, подзаголовок `MIT ADMISSIONS RESEARCH PLATFORM`, дисклеймер `Independent research project. Not affiliated with MIT.` в шапке и подвале;
   - честная страница-каркас с пометками `Planned` и «not available yet», без цифр и выдуманных метрик;
   - ECharts 6.1.0 закреплён в зависимостях, но не используется; бизнес-страниц и аналитики нет;
   - исправлены замечания reviewer по Playwright `webServer` (сборка перед стартом), размеру шрифта, `bg-linear-to-b`, контрасту `destructive` и хрупкости теста метрик.
4. **P1-T4 — PostgreSQL и Docker Compose (артефакты готовы, запуск не подтверждён).** Коммит `7e5af7c`:
   - `backend/Dockerfile` (python:3.14-slim, non-root, установка по `requirements.lock`, миграции перед Uvicorn), `frontend/Dockerfile` (multi-stage node:24-bookworm-slim, non-root);
   - `docker-compose.yml`: `postgres:17-alpine` с `pg_isready`, Backend с healthcheck `/health/ready` и запуском `alembic upgrade head && uvicorn`, Frontend с healthcheck `/`, volume `postgres_data`, конфигурация из `.env`;
   - локально проверена только структура YAML (`name`, сервисы `backend`/`db`/`frontend`, volume `postgres_data`): в окружении отсутствуют Docker и Compose, поэтому `docker compose config` и `docker compose up --build` не выполнялись.
5. **P1-T5 — Alembic bootstrap (артефакты готовы, live PostgreSQL не подтверждён).** Коммит `590afc9`:
   - `alembic.ini`, `migrations/env.py` (URL из `Settings().database_url`, offline/online-режимы), `script.py.mako`, пустая ревизия `0001_baseline`;
   - Alembic добавлен в `requirements.txt`, `pyproject.toml`, `requirements.lock`; Backend-контейнер применяет миграции перед стартом;
   - тесты `test_alembic.py` проверяют единственную головную ревизию и offline-генерацию SQL;
   - `alembic heads` и `alembic upgrade head --sql` (offline) прошли; реальный PostgreSQL и online `alembic upgrade head` недоступны.
6. **P1-T6 — инструменты качества (выполнена).** Backend: Ruff (lint/format), mypy strict, Pytest; Frontend: ESLint, Prettier, `next typegen && tsc --noEmit`, Vitest + Testing Library, Playwright-конфигурация; скрипты и команды описаны в `README.md` и `backend/README.md`.
7. **P1-T7 — CI-заготовка (артефакты готовы, удалённый запуск не подтверждён).** Создан `.github/workflows/ci.yml` с job `backend`, `frontend` и `compose-smoke` (сборка/запуск Compose, healthchecks, заголовок Frontend, проверка `alembic current` на `0001_baseline`, остановка); в job `frontend` также проверяется конфигурация Playwright через `npx playwright test --list`. Секреты не используются. YAML разобран локально; push в `origin` не выполнялся, удалённый запуск не подтверждён.
8. **P1-T8 — первичная документация (выполнена).** Созданы `README.md` (описание, установка, запуск, конфигурация, команды, ограничения), `ARCHITECTURE.md` (черновик), `AGENTS.md` (черновик), `ROADMAP.md`; `.env.example` актуален; этот `Progress.MD` обновлён. `PRD.md`, `DATABASE_SCHEMA.md`, `DATA_SOURCES.md` по плану создаются в последующих фазах / P7-T6.

## 4. Проверки и результаты

Все команды выполнялись 2026-12-27 на объединённой ветке `main` после слияния Backend и Frontend и создания документации.

| Проверка | Команда / способ | Результат |
|---|---|---|
| Backend lint | `.\.venv\Scripts\python.exe -m ruff check .` (из `backend/`) | `All checks passed!` |
| Backend format | `.\.venv\Scripts\python.exe -m ruff format --check .` | `25 files already formatted` (24 `.py`-файла и `README.md`) |
| Backend types | `.\.venv\Scripts\python.exe -m mypy` | `Success: no issues found in 22 source files` |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest -q` | `24 passed` |
| Alembic heads | `.\.venv\Scripts\python.exe -m alembic heads` | `0001_baseline (head)` |
| Alembic offline SQL | `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` с тестовым `DATABASE_URL` | Сгенерирован SQL с `CREATE TABLE alembic_version` и пустой ревизией `0001_baseline`; реальный PostgreSQL не использовался |
| Backend import | `.\.venv\Scripts\python.exe -c "from app.main import app; print(app.title, app.version)"` | `MIT Extended Dataset API 0.1.0` |
| Backend lock | Сверка `pip freeze` с `requirements.lock`, `pip check` (выполнялась при доработке Backend) | Совпадение с lock; `No broken requirements found`; этот же lock устанавливают CI и `backend/Dockerfile` |
| Frontend dependencies | `npm ci --no-audit --no-fund` (из `frontend/`) | Установка успешна; 459 пакетов |
| Frontend lint | `npm run lint` | Успешно, ошибок нет |
| Frontend format | `npm run format:check` | `All matched files use Prettier code style!` |
| Frontend types | `npm run typecheck` (`next typegen && tsc --noEmit`) | Успешно |
| Frontend unit tests | `npm test` (Vitest) | `1 passed (1)`, `5 passed (5)` |
| Frontend build | `npm run build` | Успешно, Next.js 16.5.3; статические маршруты `/` и `/_not-found` |
| Playwright config | `npx playwright test --list` | 2 теста (desktop/mobile Chromium) в `e2e/home.spec.ts`; сам E2E с браузерами не запускался |
| Compose YAML | Разбор `docker-compose.yml` через PyYAML | Валидный YAML: `name=mit-extended-dataset`, сервисы `backend`, `db`, `frontend`, volume `postgres_data` |
| Compose runtime | `docker compose config -q`, `docker compose up -d --build --wait`, healthchecks, `alembic upgrade head` на PostgreSQL | **Не выполнялись**: Docker/Compose и PostgreSQL/`psql` отсутствуют в окружении |
| CI workflow YAML | Разбор `.github/workflows/ci.yml` через PyYAML | Валидный YAML: триггеры `push`/`pull_request`/`workflow_dispatch`, job `backend`, `frontend`, `compose-smoke` |
| CI remote | GitHub Actions после push | **Не выполнялся**: изменения не отправлены в `origin` |
| Данные / импорт | — | Не проверялись: импорта, источников и данных в Phase 1 нет |

## 5. Оставшиеся задачи и следующий шаг

### Ближайший шаг

**Подтвердить выход Phase 1** перед началом Phase 2:

1. В окружении с Docker и PostgreSQL: скопировать `.env.example` в `.env`, выполнить `docker compose config -q` и `docker compose up -d --build --wait`; проверить `/health/live`, `/health/ready`, Frontend и `docker compose exec backend alembic current` (ожидается `0001_baseline`). После подтверждения закрыть P1-T4 и P1-T5.
2. По согласованию отправить `main` в `origin` и подтвердить зелёный запуск `.github/workflows/ci.yml` (включая `compose-smoke`); при ошибках — исправить и повторить. После этого закрыть P1-T7.
3. При необходимости установить браузеры (`npx playwright install chromium`) и выполнить `npm run test:e2e`.
4. После подтверждения всех критериев выхода Phase 1 обновить `Progress.MD` и перейти к **P2-T1 — базовые и provenance-сущности** (Phase 2, Database).

### Ближайшие фазы (кратко)

- **Phase 1:** осталось подтвердить Compose/PostgreSQL и удалённый CI.
- **Phase 2:** модель БД, claims/evidence, миграции, ограничения, ER-документ.
- **Phase 3:** реестр источников, импорт, извлечение, дедупликация, Review Queue, официальный импорт MIT.
- Далее — Phase 4…7 согласно `Plan.MD`.

Из 53 задач выполнены 7; 3 задачи Phase 1 ожидают проверки окружением; остальные задачи реализации не начаты.

## 6. Критерии готовности MVP

Статус: **0 из 15 подтверждены**. Ни один критерий AC-01…AC-15 из `Spec.MD` пока не может считаться выполненным:

- AC-01 требует подтверждённого запуска Compose, который в текущем окружении не выполнялся;
- AC-02 требует предметных таблиц и ER-документа (Phase 2);
- AC-03…AC-11 относятся к данным, импорту, API, аналитике и Frontend-страницам (Phase 2–6);
- AC-12/AC-13 требуют административной безопасности, интеграционных/E2E-тестов, PostgreSQL и зелёного CI;
- AC-14/AC-15 требуют полной итоговой документации и аудиторской проверки.

Созданные документы `Spec.MD`, `Plan.MD`, `ARCHITECTURE.md`, `AGENTS.md`, `ROADMAP.md`, `README.md` и `Progress.MD` не заменяют итоговые `PRD.md`, `DATABASE_SCHEMA.md`, `DATA_SOURCES.md` и не доказывают работоспособность данных или аналитики.

## 7. Известные ограничения и риски на текущем этапе

- В окружении подготовки Phase 1 отсутствуют Docker/Compose и PostgreSQL, поэтому Compose-стек, healthchecks контейнеров и online-миграция Alembic не подтверждены; локально проверены только YAML, offline SQL и тесты Backend.
- Playwright E2E не запускался с браузерами: установленной версии браузеров нет; проверена только конфигурация (`--list`).
- CI-workflow создан, но не запускался удалённо; push в `origin` не выполнялся.
- Реальные данные не собирались и не импортировались; синтетические данные в репозиторий не добавлялись; доступность и условия использования внешних источников MIT не проверялись.
- Предметных таблиц, API-ресурсов, бизнес-логики, аналитики и ECharts-графиков нет.
- Публичный интерфейс и API-тексты — на английском (допущение A2); при смене языка потребуется скорректировать `Spec.MD` до Phase 4/6.
- Для карт и сетевых графов в будущем нужен настраиваемый порог `N >= 10` (A8); сейчас визуализаций нет.
- ESLint закреплён на 9.39.5 из-за peer-диапазонов плагинов `eslint-config-next`; npm выводит предупреждение о прекращении поддержки ветки 9 — учитывать при обновлении зависимостей.

## 8. Журнал сессий

| Дата | Сессия | Что сделано | Проверки | Следующий шаг |
|---|---|---|---|---|
| 2026-12-27 | S0 — Planning & Audit | P0-T1, P0-T2: аудит репозитория; созданы `Spec.MD`, `Plan.MD`, `Progress.MD` | Просмотр файлов и Git-истории; тесты не применимы | **P1-T1** — структура репозитория и гигиена |
| 2026-12-27 | S1 — Phase 1 Foundation | P1-T1…P1-T8: созданы каркасы Backend/Frontend, Docker/Compose, Alembic, инструменты качества, CI-workflow, документация; P1-T4/T5/T7 ожидают проверки окружением | Ruff, mypy, 24 Pytest, offline SQL Alembic, ESLint, Prettier, typecheck, 5 Vitest, Next build, Playwright `--list`, разбор YAML. Docker/PostgreSQL и удалённый CI не проверялись | Подтвердить Compose/PostgreSQL и удалённый CI; затем **P2-T1** |

## 9. Правила обновления `Progress.MD`

- Обновлять в конце каждой рабочей сессии и после завершения каждой фазы.
- Отмечать только реально выполненные задачи; для каждой завершённой фазы фиксировать команды проверок и их результаты.
- При изменении объёма/архитектуры сначала обновлять `Spec.MD`/`Plan.MD`, затем статус здесь.
- Всегда сохранять точную следующую задачу и известные ограничения, чтобы работу можно было продолжить в новой сессии.
- Не объявлять MVP готовым до выполнения всех AC-01…AC-15 и финального аудита (P7-T7).
