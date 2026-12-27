# Backend

FastAPI-каркас MIT Extended Dataset (Phase 1, P1-T2 и backend-часть P1-T6).

## Установка

Из каталога `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

`requirements.txt` фиксирует runtime-зависимости, `requirements-dev.txt` — зависимости для проверок, `requirements.lock` — полный набор установленных версий.

## Запуск

Настройки читаются из переменных окружения, а при локальном запуске — также из корневого `.env` (наличие файла необязательно; имена переменных см. в корневом `.env.example`).

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Health endpoints:

- `GET /health/live` → `200 {"status":"ok"}`
- `GET /health/ready` → проверяет PostgreSQL через `SELECT 1`; `200 {"status":"ok","database":"ok"}` или `503 {"status":"unavailable","database":"unavailable"}`

## Проверки

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -c "from app.main import app; print(app.title, app.version)"
```
