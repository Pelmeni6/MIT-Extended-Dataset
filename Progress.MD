# Progress.MD — фактический прогресс MIT Extended Dataset

| Поле | Значение |
|---|---|
| Дата обновления | 2026-12-28 |
| Текущий этап | Phase 3 — Data Infrastructure в работе (P3-T1, P3-T2, P3-T3 выполнены; следующая задача P3-T4) |
| Общий статус | MVP не готов; схема БД, миграции и PostgreSQL-интеграционные тесты работают; есть защищённый admin-контур источников/снимков/ревизий/аудита, Verification Engine для claims/evidence, структурированный CSV/JSON-импорт и ручные профили/связанные записи; сбора реальных данных, HTML/PDF-извлечения, Review Queue и публичных API нет |
| Выполнено задач | **20 из 53** (Phase 0: 2; Phase 1: 8 — P1-T1…P1-T8; Phase 2: 7 — P2-T1…P2-T7; Phase 3: 3 — P3-T1, P3-T2, P3-T3) |
| Удалённый CI | Подтверждён после публикации репозитория: run `52320270124` (`21513aa`) — **success** (`Backend checks`, `Frontend checks`, `Compose smoke check`); run `52321797681` (`0213595`) — **success** по всем трём job; run `52322744387` (`d84cb77`) — **success** по всем трём job; run `52325266224` (`b7cf8a7`) — **success** по всем трём job. Промежуточный run `52318534030` (`2af4907`) — **failure** на `Backend checks / Tests` (исправления тестов вошли в `21513aa`). P3-T3 run `78b1d8c` — ожидает проверки после push |
| Критерии MVP (AC-01…AC-15) | **2 из 15 подтверждены** (AC-01, AC-02) |
| Следующая задача | **P3-T4 — HTML/PDF-извлечение и безопасность сети** (Phase 3, Data Infrastructure) |

> `Progress.MD` — единственный источник истины о фактическом статусе. `Plan.MD` описывает задачи, `Spec.MD` — целевой результат. Статус «выполнено» ставится только при наличии результата и проведённых проверок.

## 1. Сводка по фазам

| Фаза | Статус | Задачи | Выполнено | Комментарий |
|---|---|---|---|---|
| Phase 0 — Planning & Audit | Завершена | P0-T1…T2 | 2/2 | Репозиторий изучен, `Spec.MD`, `Plan.MD`, `Progress.MD` созданы |
| Phase 1 — Foundation | Завершена | P1-T1…T8 | 8/8 | Каркасы Backend/Frontend, Alembic, Compose/Dockerfiles, инструменты качества, CI и документация; Compose/PostgreSQL проверены в CI run `52111903446` |
| Phase 2 — Database | Завершена | P2-T1…T7 | 7/7 | 22 таблицы, 9 нативных enum, миграция `0002_initial_schema`, ограничения/индексы, `DATABASE_SCHEMA.md`; 57 Pytest (включая 28 PostgreSQL-интеграционных) пройдены локально на PostgreSQL 17.9 |
| Phase 3 — Data Infrastructure | В работе | P3-T1…T8 | 3/8 | P3-T1: admin-аутентификация, реестр источников, сырые снимки, `source_revisions`, `audit_logs`; удалённый CI run `52321797681` — success. P3-T2: Verification Engine (claims/evidence, решения ревьюера, агрегация статусов, независимость источников, аудит), 106 Pytest на PostgreSQL 17.9; удалённый CI run `52325266224` — success. P3-T3: структурированный CSV/JSON-импорт с маппингом, идемпотентностью и отчётом ошибок по строкам, ручные профили/связанные записи с claim/evidence/provenance, 136 Pytest на PostgreSQL 17.9; следующая задача — P3-T4; реальные внешние источники ещё не проверялись |
| Phase 4 — Applicant Explorer | Не начата | P4-T1…P4-T6 | 0/6 | Ожидает Phase 3 |
| Phase 5 — Analytics | Не начата | P5-T1…P5-T7 | 0/7 | Ожидает Phase 4 |
| Phase 6 — Frontend Dashboard | Не начата | P6-T1…P6-T8 | 0/8 | Ожидает Phase 5 |
| Phase 7 — Production Readiness | Не начата | P7-T1…P7-T7 | 0/7 | Ожидает Phase 6 |

## 2. Состояние репозитория

- Ветка `main`; P3-T1 закоммичена как `884ae0d` (`feat(backend): add admin source registry and raw snapshots (P3-T1)`), документация — `0213595`; P3-T2 закоммичена как `85fbe8a` (`feat(backend): add verification engine for claims and evidence (P3-T2)`), документация — `b7cf8a7`; P3-T3 закоммичена как `78b1d8c` (`feat(backend): add structured import and manual profile APIs (P3-T3)`); удалённый CI run `52321797681` (на `0213595`), run `52322744387` (на `d84cb77`) и run `52325266224` (на `b7cf8a7`) — success по всем трём job.
- Коммиты Phase 0–1: `ac559a4` (Initial commit), `8e13a1e` (документы планирования), `0a49086` (P1-T1), `7d4200d` и `f9dc9c4` (Backend, слияние `e00468c`), `2853649` и `0eba8e2` (Frontend, слияние `3b99ab9`), `098d954` (LF), `7e5af7c` (Docker/Compose), `590afc9` (Alembic), `08b1081` (CI + lock в образе Backend), `efced3e` (документация Phase 1), `cd9ee3a` (закрытие Phase 1).
- Коммиты Phase 2: `2af4907` (модели, миграция `0002_initial_schema`, PostgreSQL-тесты, PostgreSQL в CI, compose-smoke на `0002_initial_schema`), `21513aa` (документация Phase 2: `DATABASE_SCHEMA.md`, README/ARCHITECTURE/Progress/ROADMAP).
- Коммит P3-T1: `884ae0d` (admin API `/api/v1/admin/*`: scrypt/HMAC-аутентификация без публичной регистрации, реестр источников, локальное хранилище сырых снимков, `source_revisions`, `audit_logs`, модульные и PostgreSQL-интеграционные тесты).
- Созданы: `backend/`, `frontend/`, `.github/workflows/ci.yml`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.editorconfig`, `.gitattributes`, `README.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `AGENTS.md`, `ROADMAP.md`, `backend/app/models/*`, `backend/migrations/versions/0002_initial_schema.py`, `backend/app/api/deps.py`, `backend/app/api/v1/{admin,admin_verification,admin_people,admin_imports}.py`, `backend/app/core/security.py`, `backend/app/ingestion/{storage,structured}.py`, `backend/app/schemas/{admin,verification,people,imports}.py`, `backend/app/services/{auth,audit,sources,verification,people,imports}.py`, `backend/app/verification/policy.py`.
- Worktree `C:\Projects\MIT-Extended-Dataset-worktrees\backend-foundation` (`divide/backend-foundation`, `f9dc9c4`) и `C:\Projects\MIT-Extended-Dataset-worktrees\frontend-foundation` (`divide/frontend-foundation`, `0eba8e2`) оставлены на месте; их ветки влиты в `main`, удаление не выполнялось.
- Схема БД Phase 2 реализована (22 таблицы, без изменений в P3-T1/P3-T2/P3-T3); в P3-T1 добавлен защищённый admin API источников/снимков/ревизий/аудита, в P3-T2 — admin API claims/evidence/решений и Verification Engine, в P3-T3 — admin API структурированного CSV/JSON-импорта и ручных профилей/связанных записей. Публичных `/api/v1` endpoints, автоматического сбора данных, HTML/PDF-извлечения, Review Queue, аналитики, ECharts-графиков и реальных данных пока нет.
- `.env` в репозитории отсутствует; `.env.example` содержит только локальные заглушки и имя `TEST_DATABASE_URL`.

## 3. Что сделано

### 2026-12-27 — сессия планирования (S0)

1. **P0-T1 — аудит репозитория.** Проверены содержимое рабочей директории, история Git и `LICENSE`. Подтверждено: репозиторий пуст за исключением лицензии; приложение и тесты отсутствуют.
2. **P0-T2 — планировочные документы.** Созданы `Spec.MD`, `Plan.MD`, `Progress.MD`; зафиксированы ключевые решения: `claims` + `evidence` (1:N), разделение `admitted`/`enrolled`/`admitted_and_enrolled`, разделение official/individual/synthetic, статусы на уровне claim (LLM не выставляет `VERIFIED`), английский публичный UI/API и русская документация (A2), порог `N >= 10` для карт/сетей (A8).

### 2026-12-27…2026-12-28 — сессия Phase 1 (S1)

1. **P1-T1 — структура репозитория и гигиена (выполнена).** `0a49086`: каталоги, `.gitignore`, `.editorconfig`, `.env.example`; `098d954`: `.gitattributes` (LF для текста).
2. **P1-T2 — Backend-каркас (выполнена).** `7d4200d`, `f9dc9c4`, слияние `e00468c`: FastAPI-приложение, Pydantic Settings, CORS с явными origin (wildcard запрещён), `/health/live`, `/health/ready` с проверкой PostgreSQL и безопасным `503`, пустой `/api/v1`, пакеты-заглушки модулей, тесты, зафиксированные зависимости.
3. **P1-T3 — Frontend-каркас (выполнена).** `2853649`, `0eba8e2`, слияние `3b99ab9`: Next.js 16.5.3 (App Router), React 19.3.1, TypeScript strict, Tailwind CSS 4.3.5, shadcn/ui, тёмная тема с красным акцентом, брендинг и дисклеймер, честная страница-каркас без метрик, ECharts 6.1.0 в зависимостях без использования, тесты и Playwright-конфигурация.
4. **P1-T4 — PostgreSQL и Docker Compose (выполнена).** `7e5af7c`, `08b1081`: Dockerfile Backend/Frontend (non-root, установка Backend по `requirements.lock`, миграции перед Uvicorn), `docker-compose.yml` с PostgreSQL 17, healthchecks, volume, конфигурацией из env. Подтверждено job `compose-smoke` run `52111903446`: config, запуск стека, healthchecks, заголовок Frontend, `alembic current` и остановка.
5. **P1-T5 — Alembic bootstrap (выполнена).** `590afc9`: `alembic.ini`, `migrations/env.py` на `Settings().database_url`, пустая ревизия `0001_baseline`, тесты heads/offline SQL; в CI backend-контейнер применил `alembic upgrade head` к PostgreSQL, `alembic current` содержит `0001_baseline`.
6. **P1-T6 — инструменты качества (выполнена).** Backend: Ruff, mypy strict, Pytest; Frontend: ESLint, Prettier, `next typegen && tsc --noEmit`, Vitest + Testing Library, Playwright-конфигурация; команды описаны в `README.md` и `backend/README.md`.
7. **P1-T7 — CI-заготовка (выполнена).** `08b1081`: `.github/workflows/ci.yml` (job `backend`, `frontend`, `compose-smoke`, без секретов). Push `efced3e`; run `52111903446` завершён **success** по всем трём job.
8. **P1-T8 — первичная документация (выполнена).** `efced3e`: `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `ROADMAP.md`, обновлён `Progress.MD`; `.env.example` актуален.

### 2026-12-28 — закрытие Phase 1 (S2)

1. Подтверждён удалённый CI: run `52111903446` (`backend`, `frontend`, `compose-smoke` — success).
2. Закрыты P1-T4, P1-T5, P1-T7; AC-01 подтверждён.
3. Обновлены `Progress.MD` и `ROADMAP.md`; Phase 1 завершена (8/8), следующая фаза — Phase 2.

### 2026-12-28 — сессия Phase 3, P3-T1 (S4)

1. **P3-T1 — реестр источников, сырые документы, admin-доступ (выполнена).** `884ae0d`: настройки `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, `ADMIN_SESSION_SECRET`, `ADMIN_SESSION_TTL_SECONDS`, `RAW_STORAGE_DIR` (пустая конфигурация отключает admin-доступ, логин → `503`); `app/core/security.py` (scrypt-хэш пароля, HMAC-SHA256 bearer-токен с `sub`/`role`/`iat`/`exp`, проверка подписи и срока); `app/api/deps.py` (`get_db`, `require_admin`, коды `401`/`403`/`404`/`409`/`503`); `app/api/v1/admin.py` (`/auth/login`, `/auth/me`, `/sources`, `/sources/{id}`, `/sources/{id}/snapshots`, `/sources/{id}/revisions`, `/audit-logs`); `app/services/sources.py` (создание/чтение/обновление источников, запись снимка с `raw_documents` + `source_revisions` + обновлением `content_hash`/`accessed_at`, список ревизий); `app/ingestion/storage.py` (локальные снимки `<base>/sources/<source_id>/<sha256>.<ext>`, защита от path traversal); `app/services/audit.py` (запись `audit_logs` с actor, before/after, без `storage_path`); `app/schemas/admin.py` (DTO без `storage_path`). Добавлены модульные и PostgreSQL-интеграционные тесты; в `.env.example` и `.gitignore` (`backend/var/`) отражены новые настройки/каталог.
2. Схема БД не менялась; Alembic-миграции не добавлялись.

### 2026-12-28 — сессия Phase 2 (S3)

1. **P2-T1 — базовые и provenance-сущности (выполнена).** `2af4907`: `UUIDPrimaryKeyMixin`/`TimestampMixin`, нативные enum-типы (`verification_status`, `claim_type`, `admission_status`, `evidence_status`, `activity_category`, `import_*_status`, `review_queue_status`, `duplicate_candidate_status`), `sources` (URL/hash check, unique URL), `claims` (статус верификации только на claim, default `UNCONFIRMED`), `evidence` (claim 1:N, source N:1, `accepted` требует `verified_at`, `reviewer_notes` хранится отдельно).
2. **P2-T2 — профили и активности (выполнена).** `2af4907`: `people`, `admission_outcomes` (`admitted`/`enrolled`/`admitted_and_enrolled` как отдельные enum-значения, nullable), `academic_records` (все метрики nullable, `gpa_scale`, `sat_version`, диапазоны SAT/ACT/GPA/года), `activities` (каталог с enum-категориями), `person_activities` (даты, длительность, часы, unique claim).
3. **P2-T3 — достижения, проекты, research (выполнена).** `2af4907`: `achievements`, `projects`, `research_experience` с FK на `claim_id` (unique), `person_id` (cascade), nullable-полями, проверками диапазонов/дат/URL.
4. **P2-T4 — официальные когорты и статистика (выполнена).** `2af4907`: `cohorts` (unique NULLS NOT DISTINCT по institution/year/round), `admission_statistics` (`population_definition`, `methodology_notes`, `source_id`), `academic_distributions` (диапазоны, count/percentage, `metric_version`, unique NULLS NOT DISTINCT); официальные таблицы не содержат `claim_id` и отделены от индивидуальных.
5. **P2-T5 — служебные таблицы (выполнена).** `2af4907`: `raw_documents`, `source_revisions`, `import_runs`, `import_items`, `review_queue_items`, `duplicate_candidates`, `data_provenance`, `audit_logs` (только `created_at`, непустые actor/action); JSONB только для вариативных данных.
6. **P2-T6 — ограничения, индексы, миграция (выполнена).** `2af4907`: миграция `0002_initial_schema` создаёт 9 enum-типов, 22 таблицы, PK/FK/unique/check-ограничения и индексы; `downgrade()` удаляет таблицы и enum-типы; `migrations/env.py` привязан к `Base.metadata`; `compare_metadata` подтверждает отсутствие расхождений.
7. **P2-T7 — тесты БД и документация (выполнена).** `2af4907`: 28 PostgreSQL-интеграционных тестов (`TEST_DATABASE_URL`) на реальном PostgreSQL 17.9, синтетические данные только в тестовой транзакции; обновлены `DATABASE_SCHEMA.md` (ER-диаграмма Mermaid, описание всех таблиц/ограничений), `README.md`, `ARCHITECTURE.md`, `backend/README.md`, `.env.example`; в CI job `backend` добавлен сервис `postgres:17-alpine` и `TEST_DATABASE_URL`, `compose-smoke` проверяет `0002_initial_schema`.

### 2026-12-28 — сессия Phase 3, P3-T2 (S6)

1. **P3-T2 — Verification Engine (выполнена).** `85fbe8a`: `app/verification/policy.py` (классы доказательств `official`, `independent`, `self_reported`, `derivative`; независимость источников по `id`, непустому `content_hash`, каноническому URL и издателю; агрегация статуса claim только по `accepted` evidence: `official` → `VERIFIED`, ≥2 независимых `independent` → `VERIFIED`, иначе `self_reported` → `SELF_REPORTED`, иначе `UNCONFIRMED`); `app/services/verification.py` (создание claim в `UNCONFIRMED`, evidence только в `pending`, решения ревьюера `accept`/`reject` с блокировкой claim `FOR UPDATE`, пересчёт статуса, `audit_logs` без `reviewer_notes`); `app/schemas/verification.py` (`extra="forbid"`, запрет подмены статусов/`verified_at`, DTO без `reviewer_notes`/`storage_path`); `app/api/v1/admin_verification.py` (`POST/GET /api/v1/admin/claims`, `GET /claims/{id}`, `POST /claims/{id}/evidence`, `POST /evidence/{id}/decision`); `app/api/v1/router.py` подключает роутер. Добавлены 12 модульных тестов политики и 6 PostgreSQL-интеграционных тестов; схема БД и Alembic-миграции не менялись.
2. Локальные проверки: Ruff, format, mypy strict и Pytest на реальном PostgreSQL 17.9 (`106 passed`), без `TEST_DATABASE_URL` — `65 passed, 41 skipped`.

### 2026-12-28 — сессия Phase 3, P3-T3 (S7)

1. **P3-T3 — структурированный импорт и ручные профили (выполнена).** `78b1d8c`: `app/ingestion/structured.py` (canonical-поля для `person`, `admission_outcome`, `academic_record`, `person_activity`, `achievement`, `project`, `research_experience`; валидация маппинга; разбор JSON/CSV с BOM и delimiter; fingerprint строк; sha256 payload); `app/schemas/imports.py` и `app/schemas/people.py` (`extra="forbid"`, запрет подмены статусов/`verified_at`, фильтры и пагинация); `app/services/imports.py` (прогоны `import_runs`/`import_items`, savepoint на строку, статусы `completed`/`partial`/`failed` и `pending`/`imported`/`skipped`/`failed`, идемпотентность по `idempotency_key` — повтор того же payload `200`/`replayed=true`, другой payload — `409`, дубликаты по fingerprint и `on_existing` `skip`/`update`/`error` для `person`, создание `UNCONFIRMED` claim, `pending` evidence и `data_provenance` с `extraction_method=\"structured_import\"`, `audit_logs`); `app/services/people.py` (ручное создание/обновление `person`, `activity` и связанных записей с claim/evidence/provenance `extraction_method=\"manual_entry\"` и аудитом); `app/api/v1/admin_imports.py` и `app/api/v1/admin_people.py` (23 endpoints), подключены в `app/api/v1/router.py`; коды `422` используют `HTTP_422_UNPROCESSABLE_CONTENT`. Добавлены 30 новых тестов: 20 модульных (`test_structured_import_unit.py`), 4 PostgreSQL-интеграционных (`test_people_integration.py`) и 6 PostgreSQL-интеграционных (`test_imports_integration.py`). Схема БД и Alembic-миграции не менялись.
2. Локальные проверки: Ruff, format, mypy strict и Pytest на реальном PostgreSQL 17.9 (`136 passed`, 0 skipped, 0 warnings), без `TEST_DATABASE_URL` — `85 passed, 51 skipped`.

## 4. Проверки и результаты

### Phase 3 / P3-T3 (актуальные, 2026-12-28)

| Проверка | Команда / способ | Результат |
|---|---|---|
| Backend lint | `.\.venv\Scripts\python.exe -m ruff check .` (из `backend/`) | `All checks passed!` |
| Backend format | `.\.venv\Scripts\python.exe -m ruff format --check .` | `65 files already formatted` |
| Backend types | `.\.venv\Scripts\python.exe -m mypy` | `Success: no issues found in 61 source files` |
| Backend tests (без БД) | `.\.venv\Scripts\python.exe -m pytest -q` | `85 passed, 51 skipped` (интеграционные пропущены без `TEST_DATABASE_URL`) |
| Backend tests (реальный PostgreSQL) | `TEST_DATABASE_URL=postgresql+psycopg://mit_extended_test:...@127.0.0.1:55432/mit_extended_test .\.venv\Scripts\python.exe -m pytest -q` | `136 passed` (0 skipped, 0 warnings): Phase 2 (57) + P3-T1 (31) + P3-T2 (18) + P3-T3 (30: 20 модульных валидации маппинга/JSON/CSV/fingerprint, 4 интеграционных ручных профилей и связанных записей, 6 интеграционных импорта JSON/CSV, ошибок по строкам, идемпотентности, дубликатов, provenance и аудита) |
| Локальный PostgreSQL | Временный переносной PostgreSQL 17.9 в `%TEMP%\opencode\pg17`, порт `55432`, отдельная тестовая БД `mit_extended_test` | Поднят и использован только для тестовой БД; интеграционные тесты P3-T3 очищают используемые тестовые таблицы до/после сценария и не затрагивают production-данные; в репозиторий ничего не добавлялось |
| Alembic | Схема не менялась | `0002_initial_schema (head)`; новых миграций нет |
| Frontend | — | Код Frontend в P3-T3 не изменялся; последние подтверждённые результаты — run `52325266224` |

### Phase 3 / P3-T2 (исторические, 2026-12-28)

| Проверка | Команда / способ | Результат |
|---|---|---|
| Backend lint | `.\.venv\Scripts\python.exe -m ruff check .` (из `backend/`) | `All checks passed!` |
| Backend format | `.\.venv\Scripts\python.exe -m ruff format --check .` | `55 files already formatted` |
| Backend types | `.\.venv\Scripts\python.exe -m mypy` | `Success: no issues found in 51 source files` |
| Backend tests (без БД) | `.\.venv\Scripts\python.exe -m pytest -q` | `65 passed, 41 skipped` (интеграционные пропущены без `TEST_DATABASE_URL`) |
| Backend tests (реальный PostgreSQL) | `TEST_DATABASE_URL=postgresql+psycopg://mit_extended_test:...@127.0.0.1:55432/mit_extended_test .\.venv\Scripts\python.exe -m pytest -q` | `106 passed` (0 skipped): Phase 2 (57) + P3-T1 (31) + P3-T2 (18: 12 модульных политики, 6 интеграционных) — auth/claims/evidence/решения, агрегация статусов, независимость и не-независимость источников, запрет автоматического `VERIFIED`, отсутствие `reviewer_notes` в ответах и аудите, audit log переходов, валидация `422`, `404` |
| Локальный PostgreSQL | Временный переносной PostgreSQL 17.9 в `%TEMP%\opencode\pg17`, порт `55432`, отдельная тестовая БД `mit_extended_test` | Поднят и использован только для тестовой БД; интеграционные тесты очищают `audit_logs`, `evidence`, `claims`, `people`, `sources`, `source_revisions`, `raw_documents` до/после сценария; в репозиторий и production-данные ничего не добавлялось |
| Alembic | Схема не менялась | `0002_initial_schema (head)`; новых миграций нет |
| Удалённый CI P3-T2 | GitHub Actions run `52325266224` (push `b7cf8a7`) | **success** по всем трём job: `Backend checks`, `Frontend checks`, `Compose smoke check` |
| Frontend | — | Код Frontend в P3-T2 не изменялся; последние подтверждённые результаты — run `52111903446` |

### Phase 3 / P3-T1 (исторические, 2026-12-28)

| Проверка | Команда / способ | Результат |
|---|---|---|
| Backend lint | `.\.venv\Scripts\python.exe -m ruff check .` (из `backend/`) | `All checks passed!` |
| Backend format | `.\.venv\Scripts\python.exe -m ruff format --check .` | `49 files already formatted` |
| Backend types | `.\.venv\Scripts\python.exe -m mypy` | `Success: no issues found in 45 source files` |
| Backend tests (без БД) | `.\.venv\Scripts\python.exe -m pytest -q` | `54 passed, 34 skipped` (интеграционные пропущены без `TEST_DATABASE_URL`) |
| Backend tests (реальный PostgreSQL) | `TEST_DATABASE_URL=postgresql+psycopg://mit_extended_test:...@127.0.0.1:55432/mit_extended_test .\.venv\Scripts\python.exe -m pytest -q` | `88 passed` (0 skipped): Phase 2 (57) + P3-T1 (31): scrypt/HMAC-токены и срок действия, отсутствие admin-конфигурации → `401`/`503`, отсутствие публичной регистрации, OpenAPI `HTTPBearer`, CRUD источников, duplicate `409`, `404`, валидация, снимки с SHA-256/файлом/`source_revisions`, отсутствие `storage_path` в ответах, обновление `content_hash`/`accessed_at`, `audit_logs` с actor/before/after и пагинацией |
| Локальный PostgreSQL | Временный переносной PostgreSQL 17.9 в `%TEMP%\opencode\pg17`, порт `55432`, отдельная тестовая БД `mit_extended_test` | Поднят и использован только для тестовой БД; admin-интеграционные тесты очищают `audit_logs`, `source_revisions`, `raw_documents`, `sources` до/после сценария и пишут снимки в `tmp_path`; в репозиторий и production-данные ничего не добавлялось |
| Удалённый CI P3-T1 | GitHub Actions run `52321797681` (push `0213595`) | **success**: `Backend checks` (Lint, Format check, Type check, Tests на PostgreSQL-сервисе), `Frontend checks` (Lint, Format check, Type check, Unit tests, Build, Playwright config), `Compose smoke check` — все шаги успешны |
| Compose smoke | job `Compose smoke check` в CI run `52321797681` | **success**: config, запуск стека, healthchecks, брендинг, `alembic current` на `0002_initial_schema`, остановка; локально Docker по-прежнему недоступен |
| Frontend | — | Код Frontend в P3-T1 не изменялся; последние подтверждённые результаты — run `52111903446` |

### Phase 2 (исторические, 2026-12-28)

| Проверка | Команда / способ | Результат |
|---|---|---|
| Backend lint/format/types | Ruff, format, mypy (из `backend/`) | `All checks passed!`, `37 files already formatted`, `Success: no issues found in 33 source files` |
| Backend tests (без БД) | `.\.venv\Scripts\python.exe -m pytest -q` | `29 passed, 28 skipped` |
| Backend tests (реальный PostgreSQL) | `TEST_DATABASE_URL=...` | `57 passed` (0 skipped), включая `upgrade`/`downgrade`/повторный `upgrade`, `compare_metadata == []`, CRUD, каскады, `RESTRICT`, unique/check, enum-статусы, NULL-семантику, разделение official/individual |
| Alembic heads | `.\.venv\Scripts\python.exe -m alembic heads` | `0002_initial_schema (head)` |
| Alembic offline SQL | `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` | Сгенерированы `CREATE TYPE` для enum-типов и `CREATE TABLE` всех 22 таблиц |
| Удалённый CI Phase 2 | GitHub Actions run `52318534030` (`2af4907`), run `52320270124` (`21513aa`) | `2af4907`: **failure** на `Backend checks / Tests` (исправления тестов вошли в `21513aa`), `Frontend checks` success, `Compose smoke check` skipped. `21513aa`: **success** по всем трём job (`Backend checks`, `Frontend checks`, `Compose smoke check`) |
| Compose smoke | job `Compose smoke check` в CI для `21513aa`/`0213595` | **success**: config, запуск стека, healthchecks, брендинг, `alembic current` на `0002_initial_schema`, остановка |
| Frontend | — | Код Frontend в Phase 2 не изменялся |

### Phase 1 (исторические, подтверждены run `52111903446`)

| Проверка | Результат |
|---|---|
| Backend lint/format/types/tests | Ruff, format, mypy, `24 passed` |
| Frontend lint/format/types/tests/build | ESLint, Prettier, typecheck, `5 passed`, `npm run build` успешно |
| Playwright config | 2 теста в `e2e/home.spec.ts`; реальный E2E с браузерами не запускался |
| Compose/PostgreSQL и Alembic live | `compose-smoke` success: config, `up -d --build --wait`, `/health/live`, `/health/ready`, брендинг, `alembic current` = `0001_baseline`, остановка |
| CI remote | `backend`, `frontend`, `compose-smoke` — success |

## 5. Оставшиеся задачи и следующий шаг

### Ближайший шаг

**Phase 3 — Data Infrastructure (P3-T1, P3-T2, P3-T3 выполнены; далее P3-T4…P3-T8), последовательно:**

1. **P3-T1 — выполнена.** Реестр источников, сырые снимки с SHA-256/датой/относительным путём в локальном внутреннем хранилище, `source_revisions`, `audit_logs`; admin-аутентификация по scrypt-паролю и HMAC-SHA256 bearer-токену с ограниченным сроком действия, роль `admin`, без публичной регистрации и без учётных данных по умолчанию.
2. **P3-T2 — выполнена.** Verification Engine: claims/evidence, принятие/отклонение доказательств ревьюером, агрегация статусов по `accepted` evidence, независимость источников, запрет автоматического `VERIFIED`, audit log решений; `reviewer_notes` не отдаются в API и аудит.
3. **P3-T3 — выполнена.** Структурированный импорт JSON/CSV с маппингом canonical-полей, валидацией, отчётом ошибок по строкам и savepoint на строку; `import_runs`/`import_items`; идемпотентность по `idempotency_key` и sha256 payload (`200` повтор / `409` конфликт); защита от дубликатов с `on_existing`; ручное создание/редактирование `person`, `activity` и связанных записей; создание `UNCONFIRMED` claim, `pending` evidence и `data_provenance` для импортированных/ручных связанных записей; аудит.
4. **P3-T4** — HTML/PDF-извлечение и SSRF/robots/ToS-безопасность; фикстуры; опциональный LLM-интерфейс выключен по умолчанию.
5. **P3-T5** — дедупликация и объединение с аудитом.
6. **P3-T6** — Review Queue и защищённый admin API/минимальный UI.
7. **P3-T7** — официальные коннекторы MIT (минимум один воспроизводимый импорт с провенансом либо интерфейс/снимок и честное ограничение).
8. **P3-T8** — интеграционные тесты пайплайна, `DATA_SOURCES.md`, обновления ARCHITECTURE/AGENTS/Progress.

### Ближайшие фазы (кратко)

- **Phase 3:** реестр источников, импорт, извлечение, дедупликация, Review Queue, официальный импорт MIT (в работе).
- **Phase 4:** Explorer/Profile/Compare API и страницы.
- Далее — Phase 5…7 согласно `Plan.MD`.

## 6. Критерии готовности MVP

Статус: **2 из 15 подтверждены**.

- **AC-01 — подтверждён:** Backend, Frontend и PostgreSQL запускаются через Docker Compose; healthchecks проходят; окружение воспроизводится по README с `.env.example` — доказательство: успешный job `compose-smoke` в GitHub Actions run `52111903446`.
- **AC-02 — подтверждён:** `alembic upgrade head` на пустой PostgreSQL создаёт 22 таблицы, 9 нативных enum-типов, UUID PK, FK, индексы, unique/check-ограничения и timestamps; downgrade/re-upgrade проходит; `compare_metadata` не находит расхождений; `DATABASE_SCHEMA.md` с Mermaid ER-диаграммой соответствует миграции — доказательство: `57 passed` на реальном PostgreSQL 17.9 (локально, `TEST_DATABASE_URL`), `alembic heads` и offline SQL, а также успешные `Backend checks` и `Compose smoke check` в удалённых run `52320270124` (`21513aa`) и `52321797681` (`0213595`). Промежуточный `2af4907` падал на `Tests`; исправления тестов вошли в `21513aa`.
- **AC-03…AC-15 — не подтверждены:** требуют импорта/данных и admin-контура (Phase 3), API/аналитики/страниц (Phase 4–6), полного E2E/security/CI и итоговой документации (Phase 7).

## 7. Известные ограничения и риски на текущем этапе

- Удалённый CI подтверждён после публикации репозитория: `21513aa` (run `52320270124`) и `0213595` (run `52321797681`) — success по всем трём job. Промежуточный `2af4907` (run `52318534030`) завершился failure на `Backend checks / Tests`; это исправлено в `21513aa`, но сам промежуточный коммит остаётся «красным» в истории.
- Локальный Docker/Compose недоступен; PostgreSQL-интеграционные тесты выполнены на временном переносном PostgreSQL 17.9 в `%TEMP%`. `Compose smoke check` для `0002_initial_schema` подтверждён удалённо в run `52320270124` и `52321797681`.
- Playwright E2E с реальными браузерами не запускался: проверена только конфигурация (`--list`); браузеры и E2E-сценарии — в Phase 7 (частично Phase 3 UI).
- Реальные данные не собирались и не импортировались; синтетические данные в production-таблицы не добавлялись; внешние источники MIT не проверялись.
- Реализованы admin-контуры P3-T1 (источники/снимки/аудит), P3-T2 (claims/evidence/решения) и P3-T3 (структурированный CSV/JSON-импорт, ручные профили/связанные записи) под `/api/v1/admin/*`; публичных API-ресурсов, автоматического сбора данных, HTML/PDF-извлечения, Review Queue, аналитики и ECharts-графиков пока нет; Frontend остаётся каркасом Phase 1. Схема БД в P3-T1/P3-T2/P3-T3 не менялась.
- Admin-аутентификация в P3-T1 stateless (HMAC-токен без серверного списка отзыва), одна роль `admin`, без rate limiting логина; сырые снимки хранятся на локальной файловой системе (`RAW_STORAGE_DIR`) без объектного хранилища/резервного копирования; импорт и ручные профили P3-T3 работают только через admin API и не содержат сетевого извлечения/SSRF-защиты (P3-T4). Расширение ролей/отзыва/rate limiting — в следующих задачах Phase 3/7.
- Публичный интерфейс и API-тексты — на английском (допущение A2); при смене языка потребуется скорректировать `Spec.MD` до Phase 4/6.
- Для карт и сетевых графов в будущем нужен настраиваемый порог `N >= 10` (A8); сейчас визуализаций нет.
- ESLint закреплён на 9.39.5 из-за peer-диапазонов плагинов `eslint-config-next`; npm предупреждает о прекращении поддержки ветки 9 — учитывать при обновлении зависимостей.
- Worktree Phase 1 не удалялись (нет явного согласия); при необходимости очистки — отдельное решение.
- Временные файлы PostgreSQL (`%TEMP%\opencode\pg17*`, `pgdata`) находятся вне репозитория; их можно удалить после остановки сервера.

## 8. Журнал сессий

| Дата | Сессия | Что сделано | Проверки | Следующий шаг |
|---|---|---|---|---|
| 2026-12-27 | S0 — Planning & Audit | P0-T1, P0-T2: аудит репозитория; созданы `Spec.MD`, `Plan.MD`, `Progress.MD` | Просмотр файлов и Git-истории; тесты не применимы | **P1-T1** — структура репозитория и гигиена |
| 2026-12-27 | S1 — Phase 1 Foundation | P1-T1…P1-T8: каркасы Backend/Frontend, Docker/Compose, Alembic, инструменты качества, CI-workflow, документация | Ruff, mypy, 24 Pytest, offline SQL Alembic, ESLint, Prettier, typecheck, 5 Vitest, Next build, Playwright `--list`, разбор YAML | Подтвердить Compose/PostgreSQL и удалённый CI |
| 2026-12-28 | S2 — Phase 1 closure | Подтверждён CI run `52111903446`; закрыты P1-T4/T5/T7 и AC-01; обновлены `Progress.MD` и `ROADMAP.md` | GitHub Actions: `backend`, `frontend`, `compose-smoke` — success | **P2-T1** — базовые и provenance-сущности |
| 2026-12-28 | S3 — Phase 2 Database | P2-T1…P2-T7: модели 22 таблиц, enum-типы, миграция `0002_initial_schema`, ограничения/индексы, PostgreSQL в CI, 28 интеграционных тестов, `DATABASE_SCHEMA.md` и обновление документации | Ruff, format, mypy; `57 passed` на реальном PostgreSQL 17.9 (`TEST_DATABASE_URL`); без БД `29 passed, 28 skipped`; `alembic heads` = `0002_initial_schema`; offline SQL; удалённый CI Phase 2 не подтверждён (API `404`) | **P3-T1** — реестр источников, сырые документы, admin-доступ |
| 2026-12-28 | S4 — Phase 3, P3-T1 | Реестр источников, сырые снимки с SHA-256, `source_revisions`, `audit_logs`; scrypt-пароль и HMAC bearer-токены, admin API без публичной регистрации; модульные и PostgreSQL-интеграционные тесты; docs/env обновления | Ruff, format, mypy; `88 passed` на реальном PostgreSQL 17.9 (`TEST_DATABASE_URL`); без БД `54 passed, 34 skipped`; первичная проверка удалённого CI была недоступна (API `404`) | **P3-T2** — Verification Engine |
| 2026-12-28 | S5 — подтверждение удалённого CI | Репозиторий опубликован; проверены GitHub Actions runs `52318534030`, `52320270124`, `52321797681`; обновлены `Progress.MD` и `ROADMAP.md` | `21513aa` run `52320270124`: `Backend checks`, `Frontend checks`, `Compose smoke check` — success; `0213595` run `52321797681`: все три job — success; `2af4907` run `52318534030`: failure на `Tests`, исправлено в `21513aa` | **P3-T2** — Verification Engine |
| 2026-12-28 | S6 — Phase 3, P3-T2 | Verification Engine: политика классов/независимости/агрегации статусов, сервис claims/evidence и решений ревьюера, admin endpoints, модульные и PostgreSQL-интеграционные тесты; схема БД не менялась | Ruff, format (`55 files`), mypy (`51 source files`), Pytest `106 passed` на PostgreSQL 17.9 (`TEST_DATABASE_URL`), без БД `65 passed, 41 skipped`; удалённый CI run `52325266224` (`b7cf8a7`) — success по всем трём job | **P3-T3** — Структурированный импорт |
| 2026-12-28 | S7 — Phase 3, P3-T3 | Структурированный CSV/JSON-импорт с маппингом, savepoint-ошибками по строкам, идемпотентностью, дубликатами и provenance; ручные профили и связанные записи с claim/evidence/provenance; 23 admin endpoints, 30 новых тестов; обновлены README/ARCHITECTURE/backend README/Progress/ROADMAP; схема БД не менялась | Ruff, format (`65 files`), mypy (`61 source files`), Pytest `136 passed` (0 skipped, 0 warnings) на PostgreSQL 17.9 (`TEST_DATABASE_URL`), без БД `85 passed, 51 skipped`; удалённый CI run P3-T3 ожидает проверки после push | **P3-T4** — HTML/PDF-извлечение и безопасность сети |

## 9. Правила обновления `Progress.MD`

- Обновлять в конце каждой рабочей сессии и после завершения каждой фазы.
- Отмечать только реально выполненные задачи; для каждой завершённой фазы фиксировать команды проверок и их результаты.
- При изменении объёма/архитектуры сначала обновлять `Spec.MD`/`Plan.MD`, затем статус здесь.
- Всегда сохранять точную следующую задачу и известные ограничения, чтобы работу можно было продолжить в новой сессии.
- Не объявлять MVP готовым до выполнения всех AC-01…AC-15 и финального аудита (P7-T7).
