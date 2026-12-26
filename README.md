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
- `GET /api/news?limit=100&currency=USD`
- `GET /api/yields?before=2026-12-21&series_id=DGS2&limit=2000`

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
