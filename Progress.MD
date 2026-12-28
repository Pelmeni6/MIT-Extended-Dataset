# Progress.MD — фактический прогресс MIT Extended Dataset

| Поле | Значение |
|---|---|
| Дата обновления | 2026-12-28 |
| Текущий этап | Phase 1 — Foundation завершена; Phase 2 — Database в работе (следующая задача P2-T1) |
| Общий статус | MVP не готов; каркас Phase 1 работает и подтверждён CI; бизнес-логики и реальных данных нет |
| Выполнено задач | **10 из 53** (Phase 0: 2; Phase 1: 8 — P1-T1…P1-T8) |
| Удалённый CI | GitHub Actions run `52111903446` (push `efced3e`): `backend`, `frontend`, `compose-smoke` — **success** |
| Критерии MVP (AC-01…AC-15) | **1 из 15 подтверждён** (AC-01) |
| Следующая задача | **P2-T1 — базовые и provenance-сущности** (Phase 2, Database) |

> `Progress.MD` — единственный источник истины о фактическом статусе. `Plan.MD` описывает задачи, `Spec.MD` — целевой результат. Статус «выполнено» ставится только при наличии результата и проведённых проверок.

## 1. Сводка по фазам

| Фаза | Статус | Задачи | Выполнено | Комментарий |
|---|---|---|---|---|
| Phase 0 — Planning & Audit | Завершена | P0-T1…T2 | 2/2 | Репозиторий изучен, `Spec.MD`, `Plan.MD`, `Progress.MD` созданы |
| Phase 1 — Foundation | Завершена | P1-T1…T8 | 8/8 | Каркасы Backend/Frontend, Alembic, Compose/Dockerfiles, инструменты качества, CI и документация; Compose/PostgreSQL проверены в CI run `52111903446` |
| Phase 2 — Database | В работе | P2-T1…T7 | 0/7 | Следующая задача — P2-T1; требуется PostgreSQL для интеграционных тестов (добавить сервис в CI) |
| Phase 3 — Data Infrastructure | Не начата | P3-T1…T8 | 0/8 | Ожидает Phase 2; реальные источники ещё не проверялись |
| Phase 4 — Applicant Explorer | Не начата | P4-T1…T6 | 0/6 | Ожидает Phase 3 |
| Phase 5 — Analytics | Не начата | P5-T1…T7 | 0/7 | Ожидает Phase 4 |
| Phase 6 — Frontend Dashboard | Не начата | P6-T1…T8 | 0/8 | Ожидает Phase 5 |
| Phase 7 — Production Readiness | Не начата | P7-T1…T7 | 0/7 | Ожидает Phase 6 |

## 2. Состояние репозитория

- Ветка `main`; `origin/main` синхронизирован с `efced3e` после push.
- Коммиты Phase 0–1: `ac559a4` (Initial commit), `8e13a1e` (документы планирования), `0a49086` (P1-T1), `7d4200d` и `f9dc9c4` (Backend, слияние `e00468c`), `2853649` и `0eba8e2` (Frontend, слияние `3b99ab9`), `098d954` (LF), `7e5af7c` (Docker/Compose), `590afc9` (Alembic), `08b1081` (CI + lock в образе Backend), `efced3e` (документация).
- Созданы: `backend/`, `frontend/`, `.github/workflows/ci.yml`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.editorconfig`, `.gitattributes`, `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `ROADMAP.md`.
- Worktree `C:\Projects\MIT-Extended-Dataset-worktrees\backend-foundation` (`divide/backend-foundation`, `f9dc9c4`) и `C:\Projects\MIT-Extended-Dataset-worktrees\frontend-foundation` (`divide/frontend-foundation`, `0eba8e2`) оставлены на месте; их ветки влиты в `main`, удаление не выполнялось.
- Предметных таблиц БД, ресурсных `/api/v1` endpoints, бизнес-логики, импорта, аналитики, ECharts-графиков, реальных или синтетических данных пока нет (появятся в Phase 2+).
- `.env` в репозитории отсутствует; `.env.example` содержит только локальные заглушки.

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
8. **P1-T8 — первичная документация (выполнена).** `efced3e`: `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `ROADMAP.md`, обновлён `Progress.MD`; `.env.example` актуален. `PRD.md`, `DATABASE_SCHEMA.md`, `DATA_SOURCES.md` создаются в последующих фазах / P7-T6.

### 2026-12-28 — закрытие Phase 1 (S2)

1. Подтверждён удалённый CI: run `52111903446` (`backend`, `frontend`, `compose-smoke` — success).
2. Закрыты P1-T4, P1-T5, P1-T7; AC-01 подтверждён.
3. Обновлены `Progress.MD` и `ROADMAP.md`; Phase 1 завершена (8/8), следующая фаза — Phase 2.

## 4. Проверки и результаты

| Проверка | Команда / способ | Результат |
|---|---|---|
| Backend lint | `.\.venv\Scripts\python.exe -m ruff check .` (из `backend/`) | `All checks passed!` |
| Backend format | `.\.venv\Scripts\python.exe -m ruff format --check .` | `25 files already formatted` (24 `.py` + `README.md`) |
| Backend types | `.\.venv\Scripts\python.exe -m mypy` | `Success: no issues found in 22 source files` |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest -q` | `24 passed` |
| Alembic heads | `.\.venv\Scripts\python.exe -m alembic heads` | `0001_baseline (head)` |
| Alembic offline SQL | `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` | Сгенерирован SQL с `CREATE TABLE alembic_version` и `0001_baseline` |
| Frontend lint/format/types | `npm run lint`, `npm run format:check`, `npm run typecheck` | Успешно |
| Frontend tests | `npm test` (Vitest) | `1 passed (1)`, `5 passed (5)` |
| Frontend build | `npm run build` | Успешно; статические `/` и `/_not-found` |
| Playwright config | `npx playwright test --list` | 2 теста в `e2e/home.spec.ts`; реальный E2E с браузерами не запускался |
| Compose/PostgreSQL и Alembic live | GitHub Actions run `52111903446`, job `compose-smoke` | **Success**: `docker compose config`, `up -d --build --wait`, `/health/live`, `/health/ready`, брендинг Frontend, `alembic current` содержит `0001_baseline`, остановка |
| CI remote | GitHub Actions run `52111903446` (push `efced3e`) | **Success**: `Backend checks`, `Frontend checks`, `Compose smoke check` |
| Локальный Docker/PostgreSQL | — | Недоступны в локальном окружении; проверка выполнена в GitHub Actions |
| Данные / импорт | — | Не проверялись: импорта, источников и данных в Phase 1 нет |

## 5. Оставшиеся задачи и следующий шаг

### Ближайший шаг

**Phase 2 — Database (P2-T1…P2-T7), последовательно:**

1. **P2-T1** — UUID/timestamp mixins, enum-статусы, `sources`, `claims`, `evidence` (claim 1:N evidence, evidence N:1 source), отделение `reviewer_notes` от публичных полей.
2. **P2-T2** — `people`, `admission_outcomes`, `academic_records`, `activities`, `person_activities`.
3. **P2-T3** — `achievements`, `projects`, `research_experience`, FK на claims, nullable-поля и диапазоны.
4. **P2-T4** — официальные `cohorts`, `admission_statistics`, `academic_distributions`.
5. **P2-T5** — служебные таблицы провенанса, импорта, ревью, дубликатов и аудита.
6. **P2-T6** — уникальность/check/FK-ограничения, индексы, первая полноценная Alembic-миграция.
7. **P2-T7** — Pytest на реальном PostgreSQL, синтетические фабрики только для тестовой БД, `DATABASE_SCHEMA.md` с Mermaid ER-диаграммой, обновление `Progress.MD`.

Задачи Phase 2 зависимые (общие `models`, metadata, миграции, тесты) — выполняются последовательно в `main` без новых Worktree. До P2-T7 необходимо добавить PostgreSQL в CI job `backend` (или отдельный job) и передавать `DATABASE_URL` для интеграционных тестов, так как локально PostgreSQL отсутствует.

### Ближайшие фазы (кратко)

- **Phase 2:** модель БД, claims/evidence, миграции, ограничения, ER-документ (в работе).
- **Phase 3:** реестр источников, импорт, извлечение, дедупликация, Review Queue, официальный импорт MIT.
- Далее — Phase 4…7 согласно `Plan.MD`.

## 6. Критерии готовности MVP

Статус: **1 из 15 подтверждён**.

- **AC-01 — подтверждён:** Backend, Frontend и PostgreSQL запускаются через Docker Compose; healthchecks проходят; окружение воспроизводится из чистого checkout с `.env.example` — доказательство: успешный job `compose-smoke` в GitHub Actions run `52111903446`.
- **AC-02…AC-15 — не подтверждены:** требуют предметной схемы БД и ER-документа (Phase 2), импорта/данных (Phase 3), API/аналитики/страниц (Phase 4–6), полного E2E/security/CI и итоговой документации (Phase 7).

## 7. Известные ограничения и риски на текущем этапе

- Локальное окружение по-прежнему без Docker/PostgreSQL; Compose и PostgreSQL проверяются через GitHub Actions. Для Phase 2 нужны интеграционные тесты на PostgreSQL в CI.
- Playwright E2E с реальными браузерами не запускался: проверена только конфигурация (`--list`); браузеры и E2E-сценарии — в Phase 7.
- Реальные данные не собирались и не импортировались; синтетические данные в production-таблицы не добавлялись; доступность и условия использования внешних источников MIT не проверялись.
- Предметных таблиц, API-ресурсов, бизнес-логики, аналитики и ECharts-графиков пока нет.
- Публичный интерфейс и API-тексты — на английском (допущение A2); при смене языка потребуется скорректировать `Spec.MD` до Phase 4/6.
- Для карт и сетевых графов в будущем нужен настраиваемый порог `N >= 10` (A8); сейчас визуализаций нет.
- ESLint закреплён на 9.39.5 из-за peer-диапазонов плагинов `eslint-config-next`; npm предупреждает о прекращении поддержки ветки 9 — учитывать при обновлении зависимостей.
- Worktree Phase 1 не удалялись (нет явного согласия); при необходимости очистки — отдельное решение.

## 8. Журнал сессий

| Дата | Сессия | Что сделано | Проверки | Следующий шаг |
|---|---|---|---|---|
| 2026-12-27 | S0 — Planning & Audit | P0-T1, P0-T2: аудит репозитория; созданы `Spec.MD`, `Plan.MD`, `Progress.MD` | Просмотр файлов и Git-истории; тесты не применимы | **P1-T1** — структура репозитория и гигиена |
| 2026-12-27 | S1 — Phase 1 Foundation | P1-T1…P1-T8: каркасы Backend/Frontend, Docker/Compose, Alembic, инструменты качества, CI-workflow, документация | Ruff, mypy, 24 Pytest, offline SQL Alembic, ESLint, Prettier, typecheck, 5 Vitest, Next build, Playwright `--list`, разбор YAML | Подтвердить Compose/PostgreSQL и удалённый CI |
| 2026-12-28 | S2 — Phase 1 closure | Подтверждён CI run `52111903446`; закрыты P1-T4/T5/T7 и AC-01; обновлены `Progress.MD` и `ROADMAP.md` | GitHub Actions: `backend`, `frontend`, `compose-smoke` — success | **P2-T1** — базовые и provenance-сущности |

## 9. Правила обновления `Progress.MD`

- Обновлять в конце каждой рабочей сессии и после завершения каждой фазы.
- Отмечать только реально выполненные задачи; для каждой завершённой фазы фиксировать команды проверок и их результаты.
- При изменении объёма/архитектуры сначала обновлять `Spec.MD`/`Plan.MD`, затем статус здесь.
- Всегда сохранять точную следующую задачу и известные ограничения, чтобы работу можно было продолжить в новой сессии.
- Не объявлять MVP готовым до выполнения всех AC-01…AC-15 и финального аудита (P7-T7).
