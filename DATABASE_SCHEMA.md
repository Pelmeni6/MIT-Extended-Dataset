# DATABASE_SCHEMA.md — схема базы данных MIT Extended Dataset

| Поле | Значение |
|---|---|
| Дата обновления | 2026-12-28 |
| Статус | Phase 2 — Database: схема реализована в SQLAlchemy и Alembic |
| СУБД | PostgreSQL 17 |
| Миграции | Alembic: `0001_baseline` → `0002_initial_schema` |
| Источник требований | [`Spec.MD`](Spec.MD), разделы 3, 5, 11, 12 |
| Фактический прогресс | [`Progress.MD`](Progress.MD) |

> Документ описывает фактическую схему, создаваемую ревизией `0002_initial_schema`. Синтетические данные в production-таблицы не добавляются; интеграционные тесты Phase 2 работают только с отдельной тестовой БД и откатывают транзакции.

## 1. Общие принципы

- Все первичные ключи — `UUID` (`sa.Uuid`), генерируются приложением (`uuid.uuid4`).
- Таблицы с `TimestampMixin` содержат `created_at` и `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT now()`); `audit_logs` имеет только `created_at`, так как журнал неизменяемый.
- Статусы и категории, перечисленные в `Spec.MD` (статусы верификации, исходы поступления, категории активностей, статусы импорта/очереди/дубликатов), реализованы нативными PostgreSQL enum-типами; значения контролируются типом, а не только приложением.
- Неизвестные значения хранятся как `NULL`. Отсутствие значения не подменяется нулём, пустой строкой или «правдоподобным» значением. Все метрики академических записей nullable.
- Для текстовых полей, обязательных по смыслу, добавлены `CHECK`-ограничения на непустую строку после `btrim`.
- `JSONB` применяется только для вариативных структур: `academic_records.ap_results`, `academic_records.ib_results`, `academic_records.context`, `projects.technologies`, `duplicate_candidates.reasons`, параметров/результатов импорта (`import_runs`, `import_items`), `data_provenance` не использует JSONB для связей, а `audit_logs.before/after` — для снимков изменений.
- Публичные DTO будущих фаз не должны включать `evidence.reviewer_notes`, `review_queue_items.reviewer_notes`, `raw_documents.storage_path`, `audit_logs` и служебные поля. Схема хранит их отдельно от публичных описаний.
- Официальные агрегаты (`cohorts`, `admission_statistics`, `academic_distributions`) не имеют `claim_id` и ссылаются на `source_id`; индивидуальные фактические таблицы не имеют `source_id`, а ссылаются на `claim_id` и получают доказательства через `claims` → `evidence` → `sources`.

## 2. ER-диаграмма

```mermaid
erDiagram
    people ||--o{ claims : "person_id"
    people ||--o{ admission_outcomes : "person_id"
    people ||--o{ academic_records : "person_id"
    people ||--o{ person_activities : "person_id"
    people ||--o{ achievements : "person_id"
    people ||--o{ projects : "person_id"
    people ||--o{ research_experience : "person_id"

    claims ||--o{ evidence : "claim_id 1:N"
    sources ||--o{ evidence : "source_id 1:N"
    claims ||--o| admission_outcomes : "claim_id 1:1"
    claims ||--o| academic_records : "claim_id 1:1"
    claims ||--o| person_activities : "claim_id 1:1"
    claims ||--o| achievements : "claim_id 1:1"
    claims ||--o| projects : "claim_id 1:1"
    claims ||--o| research_experience : "claim_id 1:1"

    activities ||--o{ person_activities : "activity_id"

    sources ||--o{ cohorts : "source_id"
    sources ||--o{ admission_statistics : "source_id"
    sources ||--o{ academic_distributions : "source_id"
    cohorts ||--o{ admission_statistics : "cohort_id"
    cohorts ||--o{ academic_distributions : "cohort_id"

    sources ||--o{ raw_documents : "source_id"
    sources ||--o{ source_revisions : "source_id"
    raw_documents ||--o{ source_revisions : "raw_document_id"
    import_runs ||--o{ import_items : "import_run_id"
    duplicate_candidates ||--o{ review_queue_items : "duplicate_candidate_id"
    claims ||--o{ review_queue_items : "claim_id"
    evidence ||--o{ review_queue_items : "evidence_id"

    import_runs ||--o{ data_provenance : "import_run_id"
    import_items ||--o{ data_provenance : "import_item_id"
    raw_documents ||--o{ data_provenance : "raw_document_id"
    sources ||--o{ data_provenance : "source_id"
    claims ||--o{ data_provenance : "claim_id"
    evidence ||--o{ data_provenance : "evidence_id"
    cohorts ||--o{ data_provenance : "cohort_id"
    admission_statistics ||--o{ data_provenance : "admission_statistic_id"
    academic_distributions ||--o{ data_provenance : "academic_distribution_id"
```

## 3. Базовые и provenance-сущности (P2-T1)

### `sources`

Реестр публичных источников.

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `url` | VARCHAR(2048) | NOT NULL, UNIQUE (`uq_sources_url`), `CHECK (url ~ '^https?://')` |
| `title`, `publisher`, `source_type`, `reliability_level` | VARCHAR | NULL допустим |
| `published_at`, `accessed_at` | TIMESTAMPTZ | NULL допустим |
| `content_hash` | VARCHAR(64) | NULL или `^[0-9a-f]{64}$`; индекс `ix_sources_content_hash` |
| `notes` | TEXT | NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL, default `now()` |

Индексы: `ix_sources_content_hash`, `ix_sources_publisher`, `ix_sources_source_type`.

### `claims`

Индивидуальные утверждения; статус верификации выставляется только здесь.

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `person_id` | UUID | FK → `people.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `claim_type` | enum `claim_type` | NOT NULL; значения: `admission_outcome`, `academic_record`, `activity`, `achievement`, `project`, `research_experience` |
| `verification_status` | enum `verification_status` | NOT NULL, default `UNCONFIRMED`; значения: `VERIFIED`, `SELF_REPORTED`, `UNCONFIRMED` |
| `statement` | TEXT | NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

Индексы: `ix_claims_person_id`, `ix_claims_verification_status`, `ix_claims_claim_type`.

### `evidence`

Доказательства; одно утверждение может иметь несколько доказательств и несколько источников.

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `claim_id` | UUID | FK → `claims.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `source_id` | UUID | FK → `sources.id`, `ON DELETE RESTRICT`, NOT NULL; индекс |
| `evidence_class` | VARCHAR(100) | NULL |
| `locator` | VARCHAR(500) | NULL |
| `excerpt` | TEXT | NULL |
| `status` | enum `evidence_status` | NOT NULL, default `pending`; значения: `pending`, `accepted`, `rejected` |
| `verified_at` | TIMESTAMPTZ | обязателен при `status = 'accepted'` (`ck_evidence_accepted_requires_verified_at`) |
| `reviewer_notes` | TEXT | NULL; внутреннее поле, не для публичных DTO |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

Индексы: `ix_evidence_claim_id`, `ix_evidence_source_id`, `ix_evidence_status`.

## 4. Профили и активности (P2-T2)

### `people`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `public_identifier` | VARCHAR(200) | NOT NULL, UNIQUE (`uq_people_public_identifier`), непустой |
| `display_name` | VARCHAR(300) | NOT NULL, непустой |
| `normalized_name` | VARCHAR(300) | NULL; индекс `ix_people_normalized_name` |
| `public_bio` | TEXT | NULL |
| `country`, `region`, `school_type` | VARCHAR | NULL; индексы по `country`, `region` |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

### `admission_outcomes`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `person_id` | UUID | FK → `people.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `claim_id` | UUID | FK → `claims.id`, `ON DELETE CASCADE`, NOT NULL, UNIQUE (`uq_admission_outcomes_claim_id`) |
| `institution` | VARCHAR(300) | NOT NULL |
| `entry_year` | INTEGER | NULL или 1900…2200; индекс |
| `application_round` | VARCHAR(100) | NULL |
| `admission_status` | enum `admission_status` | NULL; `admitted`, `enrolled`, `admitted_and_enrolled`; индекс |

Семантика: `enrolled` не считается `admitted`; `admitted` не означает обучение; неизвестный исход — `NULL` или отсутствие записи. Официальные агрегаты в этой таблице не хранятся.

### `academic_records`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `person_id` | UUID | FK → `people.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `claim_id` | UUID | FK → `claims.id`, `ON DELETE CASCADE`, NOT NULL, UNIQUE (`uq_academic_records_claim_id`) |
| `record_year` | INTEGER | NULL или 1900…2200; индекс |
| `gpa` | NUMERIC(5,3) | NULL или `>= 0` |
| `gpa_scale` | NUMERIC(6,3) | NULL или `> 0`; шкала хранится явно |
| `sat_math` | INTEGER | NULL или 200…800 |
| `sat_ebrw` | INTEGER | NULL или 200…800 |
| `sat_version` | VARCHAR(50) | NULL; версия/шкала SAT |
| `act_composite` | INTEGER | NULL или 1…36 |
| `ap_results` | JSONB | NULL; вариативные результаты AP |
| `ib_results` | JSONB | NULL; вариативные результаты IB |
| `context` | JSONB | NULL; контекст записи |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

Шкалы не смешиваются: аналитика обязана учитывать `gpa_scale`, `sat_version` и явные версии метрик.

### `activities`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `name` | VARCHAR(300) | NOT NULL, UNIQUE (`uq_activities_name`), непустой |
| `category` | enum `activity_category` | NOT NULL; `Research`, `STEM`, `Programming`, `Olympiads`, `Entrepreneurship`, `Leadership`, `Community Impact`, `Arts`, `Sports`, `Work Experience`, `Other`; индекс |
| `description` | TEXT | NULL |
| `domain` | VARCHAR(150) | NULL; индекс |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

### `person_activities`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `person_id` | UUID | FK → `people.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `activity_id` | UUID | FK → `activities.id`, `ON DELETE RESTRICT`, NOT NULL; индекс |
| `claim_id` | UUID | FK → `claims.id`, `ON DELETE CASCADE`, NOT NULL, UNIQUE (`uq_person_activities_claim_id`) |
| `role` | VARCHAR(200) | NULL |
| `start_date`, `end_date` | DATE | NULL; `end_date >= start_date` при наличии обеих дат |
| `duration_months` | INTEGER | NULL или `>= 0` |
| `hours_per_week` | NUMERIC(5,2) | NULL или 0…168 |
| `contribution` | TEXT | NULL |
| `leadership_level` | VARCHAR(100) | NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

## 5. Достижения, проекты, research (P2-T3)

Все три таблицы имеют `person_id` (FK → `people.id`, `ON DELETE CASCADE`, NOT NULL, индекс) и `claim_id` (FK → `claims.id`, `ON DELETE CASCADE`, NOT NULL, уникальный `uq_<table>_claim_id`).

### `achievements`

| Поле | Тип | Ограничения |
|---|---|---|
| `title` | VARCHAR(500) | NOT NULL, непустой |
| `category`, `competition`, `level`, `award` | VARCHAR | NULL |
| `year` | INTEGER | NULL или 1900…2200 |
| `description` | TEXT | NULL |

Индексы: `person_id`, `year`, `category`, `level`.

### `projects`

| Поле | Тип | Ограничения |
|---|---|---|
| `title` | VARCHAR(500) | NOT NULL, непустой |
| `description`, `impact` | TEXT | NULL |
| `technical_area` | VARCHAR(200) | NULL; индекс |
| `technologies` | JSONB | NULL; список технологий |
| `public_url` | VARCHAR(2048) | NULL или `^https?://` |
| `start_date`, `end_date` | DATE | NULL; `end_date >= start_date` при наличии обеих дат |

### `research_experience`

| Поле | Тип | Ограничения |
|---|---|---|
| `field` | VARCHAR(300) | NOT NULL, непустой; индекс |
| `role` | VARCHAR(200) | NULL |
| `publication` | VARCHAR(500) | NULL |
| `organization` | VARCHAR(500) | NULL |
| `description` | TEXT | NULL |
| `start_date`, `end_date` | DATE | NULL; `end_date >= start_date` при наличии обеих дат |

## 6. Официальные когорты и статистика (P2-T4)

### `cohorts`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `source_id` | UUID | FK → `sources.id`, `ON DELETE RESTRICT`, NOT NULL; индекс |
| `institution` | VARCHAR(300) | NOT NULL |
| `entry_year` | INTEGER | NOT NULL, 1900…2200; индекс |
| `application_round` | VARCHAR(100) | NULL |
| `label` | VARCHAR(300) | NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

`UNIQUE NULLS NOT DISTINCT (institution, entry_year, application_round)` — когорта уникальна, включая `NULL` в раунде.

### `admission_statistics`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `cohort_id` | UUID | FK → `cohorts.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `source_id` | UUID | FK → `sources.id`, `ON DELETE RESTRICT`, NOT NULL; индекс |
| `metric_name` | VARCHAR(200) | NOT NULL, непустой; индекс |
| `value` | NUMERIC(14,4) | NOT NULL |
| `unit` | VARCHAR(100) | NULL |
| `population_definition` | TEXT | NOT NULL, непустой |
| `methodology_notes` | TEXT | NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

### `academic_distributions`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `cohort_id` | UUID | FK → `cohorts.id`, `ON DELETE CASCADE`, NOT NULL; индекс |
| `source_id` | UUID | FK → `sources.id`, `ON DELETE RESTRICT`, NOT NULL; индекс |
| `metric_name` | VARCHAR(200) | NOT NULL, непустой; индекс |
| `metric_version` | VARCHAR(100) | NULL; версия/шкала метрики |
| `range_label` | VARCHAR(200) | NOT NULL, непустой |
| `range_min`, `range_max` | NUMERIC(12,4) | NULL; `range_min <= range_max` при наличии обеих границ |
| `count` | INTEGER | NULL или `>= 0` |
| `percentage` | NUMERIC(7,4) | NULL или 0…100 |
| `population_definition` | TEXT | NOT NULL, непустой |
| `methodology_notes` | TEXT | NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

Ограничения: `count IS NOT NULL OR percentage IS NOT NULL`; `UNIQUE NULLS NOT DISTINCT (cohort_id, source_id, metric_name, range_label, metric_version)`.

## 7. Служебные таблицы (P2-T5)

### `raw_documents`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `source_id` | UUID | FK → `sources.id`, `ON DELETE RESTRICT`, NOT NULL; индекс |
| `url` | VARCHAR(2048) | NOT NULL, `^https?://` |
| `content_type` | VARCHAR(150) | NULL |
| `content_hash` | VARCHAR(64) | NOT NULL, `^[0-9a-f]{64}$`; индекс |
| `storage_path` | VARCHAR(1024) | NOT NULL; внутренний путь, не для публичного API |
| `byte_size` | INTEGER | NULL или `>= 0` |
| `fetched_at` | TIMESTAMPTZ | NOT NULL |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

### `source_revisions`

`source_id` (FK → `sources.id`, `ON DELETE CASCADE`, NOT NULL; индекс), `raw_document_id` (FK → `raw_documents.id`, `ON DELETE SET NULL`, NULL), `content_hash` (NULL или 64 hex), `change_type` (NOT NULL), `changed_at` (NOT NULL, default `now()`; индекс), `notes`, timestamps.

### `import_runs`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `import_type` | VARCHAR(100) | NOT NULL; индекс |
| `status` | enum `import_run_status` | NOT NULL, default `pending`; `pending`, `running`, `completed`, `partial`, `failed`; индекс |
| `triggered_by` | VARCHAR(200) | NULL |
| `parameters`, `summary` | JSONB | NULL |
| `error_summary` | TEXT | NULL |
| `started_at`, `finished_at` | TIMESTAMPTZ | NULL; `finished_at >= started_at` при наличии обеих дат |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

### `import_items`

`import_run_id` (FK → `import_runs.id`, `ON DELETE CASCADE`, NOT NULL; индекс), `row_number` (NULL или `>= 0`), `item_reference` (NULL), `status` (enum `import_item_status`, default `pending`; индекс), `raw_payload`, `result` (JSONB, NULL), `error_message` (NULL), timestamps.

### `duplicate_candidates`

| Поле | Тип | Ограничения |
|---|---|---|
| `id` | UUID | PK |
| `entity_type` | VARCHAR(50) | NOT NULL, default `person` |
| `primary_entity_id`, `candidate_entity_id` | UUID | NOT NULL; `primary_entity_id <> candidate_entity_id`; индексы |
| `score` | NUMERIC(5,4) | NULL или 0…1 |
| `reasons` | JSONB | NULL |
| `status` | enum `duplicate_candidate_status` | NOT NULL, default `open`; `open`, `merged`, `rejected`; индекс |
| `decision` | TEXT | NULL |
| `decided_by` | VARCHAR(200) | NULL |
| `decided_at` | TIMESTAMPTZ | обязателен при `merged`/`rejected` |
| `created_at`, `updated_at` | TIMESTAMPTZ | NOT NULL |

`UNIQUE (entity_type, primary_entity_id, candidate_entity_id)`.

### `review_queue_items`

`item_type` (`claim`/`evidence`/`duplicate`), `claim_id` (FK → `claims.id`, `ON DELETE SET NULL`), `evidence_id` (FK → `evidence.id`, `ON DELETE SET NULL`), `duplicate_candidate_id` (FK → `duplicate_candidates.id`, `ON DELETE SET NULL`), `status` (enum `review_queue_status`, default `pending`; индекс), `priority` (INTEGER 1…5, default 3; индекс), `assignee` (NULL; индекс), `decision`, `reviewer_notes`, `resolved_at` (обязателен при `approved`/`rejected`), timestamps. Индексы также по `claim_id`, `evidence_id`.

### `data_provenance`

Связи происхождения с nullable FK (`ON DELETE SET NULL`): `import_run_id`, `import_item_id`, `raw_document_id`, `source_id`, `claim_id`, `evidence_id`, `cohort_id`, `admission_statistic_id`, `academic_distribution_id`; `extraction_method`; timestamps. На все FK-поля созданы индексы. Позволяет проследить цепочку «импорт → документ → извлечение → claim/статистика → evidence/source».

### `audit_logs`

`actor` (NOT NULL, непустой), `action` (NOT NULL, непустой), `entity_type` (NOT NULL), `entity_id` (UUID, NULL), `before`, `after` (JSONB, NULL), `created_at` (NOT NULL, default `now()`). Индексы: `(entity_type, entity_id)`, `actor`, `created_at`. Таблица не имеет `updated_at` и предназначена только для добавления записей.

## 8. Правила целостности

1. `claim` 1:N `evidence`; `evidence` N:1 `source`. Фактические таблицы имеют единственный `claim_id` (1:1 с `claims`), а не `evidence_id`.
2. Удаление `people` каскадно удаляет `claims` и связанные фактические записи; удаление `claims` каскадно удаляет `evidence`; удаление `sources` с evidence/официальными записями запрещено (`RESTRICT`).
3. `evidence.status = 'accepted'` невозможен без `verified_at`.
4. `review_queue_items` со статусом `approved`/`rejected` требует `resolved_at`; `duplicate_candidates` со статусом `merged`/`rejected` требует `decided_at`.
5. Диапазоны годов, SAT/ACT, GPA, длительности, часов, процентов и URL/хешей проверяются `CHECK`-ограничениями.
6. Официальные таблицы ссылаются на `sources` и не ссылаются на `claims`; индивидуальные фактические таблицы ссылаются на `claims` и не ссылаются на `sources`/`official`-таблицы.
7. Все изменения схемы выполняются только через Alembic-миграции; предыдущие ревизии не редактируются.

## 9. Миграции и проверка

- `0001_baseline` — пустая базовая ревизия Phase 1.
- `0002_initial_schema` — создаёт 9 нативных enum-типов, 22 таблицы, уникальные/check/FK-ограничения и индексы; `downgrade()` удаляет таблицы и enum-типы.
- Интеграционные тесты на реальном PostgreSQL проверяют миграцию вверх/вниз/повторно вверх, соответствие моделей схеме, CRUD, каскады, запреты, уникальность, `NULL`-семантику, статусы, шкалы и разделение официальных/индивидуальных таблиц.
