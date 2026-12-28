# Edge Finder

The project has a Python data backend and a standalone Blazor WebAssembly dashboard. The dashboard reads stored economic calendar events, central-bank news, and US Treasury-yield observations from the backend API.

## Run the backend

The backend uses `DATABASE_URL` from `backend/.env` for its primary SQLModel database. Set `DATABASE_URL_SECONDARY` in the ignored `backend/.env.secondary` file (or in the process environment) to also write fetched economic events, central-bank news, and Treasury yields to a second database. API reads continue to use the primary database. Keep both connection strings private. From PowerShell:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn api.app:app --reload
```

The API listens at `http://localhost:8000`. Interactive API documentation is at `http://localhost:8000/docs`.

The read-only endpoints are:

- `GET /api/health`
- `GET /api/events?limit=100&currency=USD&category=Inflation`
- `GET /api/event-revisions/{indicator_id}?limit=100`
- `GET /api/news?limit=100&currency=USD`
- `GET /api/yields?before=2026-12-21&series_id=DGS2&limit=2000`
- `GET /api/yield-revisions/{series_id}/{observation_date}?limit=100`

Event queries accept `limit` values from 1 to 5000; news queries accept 1 to 500; yield queries accept 1 to 2000. Yield `before` dates are exclusive, and `series_id` may be `DGS2`, `DGS10`, or `DFII10`. The frontend origin defaults include `http://localhost:5173`; set `FRONTEND_ORIGINS` to a comma-separated origin list if you use another frontend address.

## Run the Blazor frontend

In another PowerShell terminal, from the project root:

```powershell
cd fontend
dotnet run --launch-profile http
```

Open `http://localhost:5173`. The API address is configured in `fontend/wwwroot/appsettings.json`.

The ingestion worker refreshes the economic calendar, central-bank news, and daily FRED Treasury-yield series every 15 minutes. Start it from `backend` and keep it running:

```powershell
.\.venv\Scripts\python.exe main.py
```

Each job runs immediately at startup and then repeats after the 15-minute interval. Configure Windows Task Scheduler to start this worker at system startup for unattended updates; avoid starting multiple copies. The signal page reads stored results when it loads or when you click **Refresh data**.

Economic-calendar ingestion is scoped to USD, EUR, GBP, JPY, CHF, CAD, AUD, and NZD. It uses the original 14 approved indicator groups per currency, classified in `backend/data/indicator_config.py`; all other calendar events are excluded from collection, storage, and the API. Frequency variants of an approved indicator (such as month-over-month and year-over-year releases) remain distinguishable. The current BiQuote integration queries by country and date, then filters the returned calendar rows locally before database writes.

The `indicator` records include release/source metadata and approval status. Changed actual/forecast/previous values are copied to `indicatorrevision` before the current row is updated. Treasury yields and their revisions are stored separately from economic releases; central-bank articles remain separate policy evidence. Missing measurement periods, frequency, seasonal adjustment, and annualization metadata remain null rather than being inferred. Available economic-release data currently comes from the BiQuote calendar, Treasury series DGS2/DGS10/DFII10 from FRED, and central-bank articles from the configured bank feeds. Official feeds for CHF and NZD are not configured, and the calendar integration does not provide complete economy-specific official time series or structured policy-decision values. Inflation surprises and policy-rate releases are retained as evidence but do not receive a direct positive/negative currency score; release outcomes are shown with a policy-context warning.

## Central-bank stance and publication dates

Back up the configured database before running the one-time date normalization:

```powershell
.\.venv\Scripts\python.exe backfill_dates.py
```

The `stance` column is nullable and is migrated on the configured PostgreSQL database with:

```sql
ALTER TABLE centralbanknews ADD COLUMN IF NOT EXISTS stance INTEGER;
```

Rate statements manually; the worker does not infer a stance. From `backend`, use an article ID and an integer from -2 to 2:

```powershell
.\.venv\Scripts\python.exe set_stance.py 123 1
```

The pair score uses the newest rated statement from the past six months. Unrated statements remain missing data.
