# Backend

FastAPI + SQLAlchemy 2.x + Alembic backend MIT Extended Dataset (Phase 1–3).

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

## Admin API и источники (P3-T1)

Административный контур находится под `/api/v1/admin/*`. Публичной регистрации нет; без настроенных `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH` и `ADMIN_SESSION_SECRET` admin-вход отвечает `503`, а анонимные запросы — `401`. Логин выдаёт подписанный HMAC-SHA256 bearer-токен со сроком действия `ADMIN_SESSION_TTL_SECONDS` (60–86400 секунд, по умолчанию 3600); пароль хранится только как `scrypt$<salt_hex>$<hash_hex>`.

Безопасные команды для генерации значений (выполнять из `backend/`):

```powershell
.\.venv\Scripts\python.exe -c "from app.core.security import hash_password; print(hash_password('replace-me'))"
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Значения задаются только в локальном `.env` или окружении; не коммитьте пароли, хэши и секреты. `RAW_STORAGE_DIR` задаёт внутренний каталог для сырых снимков (по умолчанию `backend/var/raw_documents`, каталог игнорируется Git). Файлы сохраняются как `<base>/sources/<source_id>/<sha256>.<ext>`; `storage_path` относительный, в API-ответах не возвращается.

Endpoints (кроме `login`, требуют `Authorization: Bearer <token>`):

| Метод и путь | Назначение |
|---|---|
| `POST /api/v1/admin/auth/login` | Вход оператора; возвращает `access_token`, `token_type`, `expires_at` |
| `GET /api/v1/admin/auth/me` | Текущий субъект и роль |
| `GET /api/v1/admin/sources` | Список источников (`limit` 1–100, `offset`) |
| `POST /api/v1/admin/sources` | Регистрация источника (URL http/https, unique URL) |
| `GET /api/v1/admin/sources/{id}` | Источник по UUID |
| `PATCH /api/v1/admin/sources/{id}` | Частичное обновление; пустой payload отклоняется `422` |
| `POST /api/v1/admin/sources/{id}/snapshots` | Сохранение снимка: файл, SHA-256, `raw_documents`, `source_revisions`, обновление `sources.content_hash`/`accessed_at` |
| `GET /api/v1/admin/sources/{id}/revisions` | История ревизий источника с пагинацией |
| `GET /api/v1/admin/audit-logs` | Журнал `audit_logs` с пагинацией |

Создание/обновление источника и запись снимка фиксируются в `audit_logs` (актор — субъект токена, `before`/`after` без `storage_path`). Дубликат URL возвращает `409`, отсутствующий источник — `404`. Для снимка с новым содержимым `change_type = content_updated`, иначе `snapshot_added`.

## Verification Engine (P3-T2)

Доменные правила статусов и независимости источников вынесены в `app/verification/policy.py`; сервис `app/services/verification.py` работает с `claims`/`evidence`, Pydantic-схемы — в `app/schemas/verification.py`, защищённые endpoints — в `app/api/v1/admin_verification.py`.

- Claim создаётся только со статусом `UNCONFIRMED`; новый evidence создаётся только со статусом `pending` и `verified_at = NULL`. Создание и решение принимают только явные поля (`extra="forbid"`): подменить статус claim/evidence или `verified_at` в запросе нельзя.
- Классы доказательств (`evidence_class`): `official`, `independent`, `self_reported`, `derivative`. Парсер/LLM не создают автоматически `VERIFIED`: статус claim пересчитывается только после решения ревьюера (`accept`/`reject`) по каждому evidence.
- Агрегация статуса claim по `accepted` evidence (отклонённые и ожидающие не учитываются): принятое `official` → `VERIFIED`; иначе минимум два `independent` из независимых между собой источников → `VERIFIED`; иначе принятое `self_reported` → `SELF_REPORTED`; иначе `UNCONFIRMED`. `derivative`, нераспознанные и неклассифицированные доказательства статус не подтверждают.
- Независимость источников: источники считаются независимыми, только если у них разные `id`, разные непустые `content_hash`, разные канонические URL (без учёта завершающего `/` и фрагмента) и разная идентичность издателя (`publisher`, приведённый к нижнему регистру, либо hostname URL, если `publisher` не задан). Копии, перепечатки и производные одного материала не дают `VERIFIED` по паре.
- `reviewer_notes` сохраняются в БД, но не входят ни в один ответ API и ни в `audit_logs`.
- Решения и изменения статуса пишутся в `audit_logs`: `claim.created`, `evidence.created`, `evidence.accepted`/`evidence.rejected`, `claim.verification_status_changed` (только при фактическом изменении статуса). Решение блокирует строку claim через `SELECT ... FOR UPDATE`.

Endpoints (требуют `Authorization: Bearer <token>` с ролью `admin`):

| Метод и путь | Назначение |
|---|---|
| `POST /api/v1/admin/claims` | Создание claim (`person_id`, `claim_type`, необязательный `statement`); `404`, если person не найден |
| `GET /api/v1/admin/claims` | Список claim с фильтрами `person_id`, `verification_status`, `claim_type` и пагинацией |
| `GET /api/v1/admin/claims/{id}` | Claim с evidence и метаданными источников (`source_url`, `source_title`, `source_publisher`, `source_type`, `source_reliability_level`) |
| `POST /api/v1/admin/claims/{id}/evidence` | Добавление evidence (`source_id`, `evidence_class`, `locator`, `excerpt`); всегда `pending` |
| `POST /api/v1/admin/evidence/{id}/decision` | Решение ревьюера `accept`/`reject` с необязательными `reviewer_notes`; возвращает evidence и claim, пересчитывает статус claim |

Схема БД в P3-T2 не менялась, Alembic-миграции не добавлялись.

## Структурированный импорт и ручные профили (P3-T3)

Сервисы `app/services/imports.py` и `app/services/people.py`, парсинг/маппинг `app/ingestion/structured.py`, схемы `app/schemas/imports.py` и `app/schemas/people.py`, endpoints `app/api/v1/admin_imports.py` и `app/api/v1/admin_people.py`.

- Поддерживаемые `entity_type`: `person`, `admission_outcome`, `academic_record`, `person_activity`, `achievement`, `project`, `research_experience`. `mapping` задаёт соответствие canonical field → колонке/ключу источника; неизвестные поля, пустые или неуникальные колонки и отсутствие обязательных полей отклоняются `422` до создания прогона.
- JSON (`records`) и CSV (`csv_text`, `delimiter`) импортируются через `import_runs`/`import_items`. Ошибки парсинга/заголовка создают `failed`-прогон с `error_summary`; ошибки отдельных строк не откатывают успешные строки, каждая строка обрабатывается в savepoint. Статусы `import_items`: `pending`/`imported`/`skipped`/`failed`, итог `import_runs`: `completed`/`partial`/`failed`.
- `idempotency_key` детерминированно преобразуется в UUID прогона и sha256 payload: повтор того же payload возвращает существующий прогон (`200`, `replayed=true`), другой payload — `409`. Дубликаты строк определяются по fingerprint ранее импортированных/пропущенных строк; при `on_existing=error` дубликат становится ошибкой, иначе пропускается. Для `person` также учитывается существующий `public_identifier` с политикой `skip`/`update`/`error`.
- Для связанных сущностей обязательны `source_id` и `evidence_class`: каждая импортированная строка создаёт claim в `UNCONFIRMED`, evidence в `pending` и `data_provenance` с `import_run_id`, `import_item_id`, `source_id`, `claim_id`, `evidence_id`, `extraction_method="structured_import"`. Импорт `person_activity` создаёт/переиспользует `activity` и отклоняет несовпадение категории.
- Ручные endpoints создают/обновляют `person`, `activity` и связанные записи; связанные записи требуют `source_id`/`evidence_class`, создают `UNCONFIRMED` claim, `pending` evidence и `data_provenance` с `extraction_method="manual_entry"`. PATCH принимает только явные поля; пустой PATCH и подмена статусов/`verified_at` отклоняются `422`.
- Действия пишутся в `audit_logs`: `import_run.started`/`import_run.finished`, `person.created`/`person.updated`, `activity.created`, `*.created`/`*.updated` связанных записей, `claim.created`, `evidence.created`. `reviewer_notes` и `storage_path` в ответы не попадают.

Endpoints импорта (требуют `Authorization: Bearer <token>` с ролью `admin`):

| Метод и путь | Назначение |
|---|---|
| `POST /api/v1/admin/imports/json` | JSON-импорт с `entity_type`, `mapping`, `records`; `replayed=true` при повторе idempotency key |
| `POST /api/v1/admin/imports/csv` | CSV-импорт с `entity_type`, `mapping`, `csv_text`, необязательным `delimiter` |
| `GET /api/v1/admin/imports` | Список прогонов с фильтрами `status`, `import_type` и пагинацией |
| `GET /api/v1/admin/imports/{run_id}` | Прогон импорта со статусом, summary и error_summary |
| `GET /api/v1/admin/imports/{run_id}/items` | Строки прогона с фильтром `status` и пагинацией |

Endpoints ручного ввода (требуют admin-токен):

| Метод и путь | Назначение |
|---|---|
| `POST /api/v1/admin/people`, `GET /api/v1/admin/people` | Создание и список профилей (`q` ищет по `public_identifier`/`display_name`) |
| `GET /api/v1/admin/people/{person_id}` | Профиль со связанными записями |
| `PATCH /api/v1/admin/people/{person_id}` | Частичное обновление профиля |
| `POST /api/v1/admin/activities`, `GET /api/v1/admin/activities` | Создание и список справочника активностей |
| `POST /api/v1/admin/people/{person_id}/{admission-outcomes,academic-records,person-activities,achievements,projects,research-experiences}` | Создание связанной записи с claim/evidence/provenance |
| `PATCH /api/v1/admin/{admission-outcomes,academic-records,person-activities,achievements,projects,research-experiences}/{record_id}` | Частичное обновление связанной записи |

Схема БД в P3-T3 не менялась, Alembic-миграции не добавлялись.

## Проверки

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -c "from app.main import app; print(app.title, app.version)"
```

Интеграционные тесты схемы, admin API источников, Verification Engine, структурированного импорта и ручных профилей требуют отдельную реальную PostgreSQL-базу и переменную `TEST_DATABASE_URL` (пример — в корневом `.env.example`). Без `TEST_DATABASE_URL` эти тесты явно пропускаются (`skipped`), а модульные проверки выполняются. В CI job `backend` поднимает сервис `postgres:17-alpine` и задаёт `TEST_DATABASE_URL`; тесты проверяют миграцию `upgrade`/`downgrade`/повторный `upgrade`, соответствие моделей миграции, CRUD, каскады, ограничения, `NULL`-семантику, admin-аутентификацию, источники, снимки, ревизии, audit log, claims/evidence, решения ревьюера, независимость источников, агрегацию статусов, отсутствие `reviewer_notes` в ответах, JSON/CSV-импорт с ошибками по строкам, идемпотентность, дубликаты, ручные профили/связанные записи и provenance на реальном PostgreSQL. Интеграционные admin-тесты очищают используемые тестовые таблицы до и после сценария и используют временный каталог снимков `tmp_path`; production-данные не затрагиваются. Модульные тесты политики статусов (`tests/test_verification_policy.py`) и парсинга/валидации импорта (`tests/test_structured_import_unit.py`) выполняются без БД.
