# Architecture baseline — Ocean Sentinel 海温智测

Status: implementation baseline, 2026-10-26. Owner: project lead.

## Confirmed requirements
The user requests a complete, technically substantial local system using Python and PostgreSQL, real publicly available data and DeepSeek API integration. Deliver application, database scripts/migrations, startup instructions, requirements, ER diagram, data dictionary and a 10,000–15,000 Chinese-character course report. Do not produce a slide deck or video as part of this scope. Course individual-development requirement and AI assistance are documented honestly; engineering roles are AI work assignments, not human collaborators.

## Architecture decisions
- Modular monolith: FastAPI API + React/TypeScript/Vite browser client + PostgreSQL 17. Local native bootstrap supported; Docker Compose supplied for reproducibility.
- Use SQLAlchemy synchronous sessions (psycopg), Alembic schema migrations, Pydantic settings, password hashing and bearer-token authentication. Roles: admin, analyst, viewer. Viewer reads dashboards; analyst also runs natural-language SQL and forecast analysis; admin manages users, rules, imports and monitored cells.
- NOAA OISST v2.1 is a daily 0.25-degree **gridded analysis**, not physical station measurements. Import a documented spatial subset of Chinese marginal seas and sufficient historical daily data. Preserve provider URL, fetched timestamp, file checksum, coverage and import-run counts. Never substitute generated observations when remote access fails.
- Model output remains distinct from observed temperature. Forecast horizons 1–3 days; chronological holdout / rolling-origin evaluation, persistence baseline, MAE/RMSE, transparent model selection and empirical interval coverage. No claim of physical ocean forecasting skill without evidence.
- Anomaly rules based on provider anomaly when available and explicit user thresholds; no claim of climatological marine heatwave detection without adequate long-term climatology.
- Main relational entities: users, sea_areas, monitoring_points, data_sources, import_runs, observations, alert_rules, alerts, forecast_runs, forecasts, query_logs, audit_logs. Points use numeric WGS84 lat/lon with composite/spatial indexing where available. Observations unique per point/date/source; retain provenance.
- AI operates on semantic views `v_observations`, `v_latest_observations`, `v_alerts`, `v_forecasts`, `v_area_daily`. Views expose only safe science data. Dedicated read-only role and local transaction limits defend beyond AST checks. No admin SQL console that bypasses these safeguards.
- API timestamps ISO8601 UTC; observation dates YYYY-MM-DD. API snake_case; JSON arrays and objects documented in `api-contract.md`. Routes under `/api/v1`. Use explicit pagination for large data.
- Default dashboard uses latest **available dataset date**, never pretends historical data are live. A dataset freshness label is always visible. Charts respect missing data and source units.

## Code ownership for initial parallel implementation
- Backend/database: `backend/app/{models.py,db.py,config.py,security.py,dependencies.py,main.py,schemas.py}`, `backend/app/api/`, `backend/alembic/`, `backend/tests/test_api.py`, `backend/tests/test_database.py`.
- Data/science: `backend/app/services/ocean_data.py`, `backend/app/services/forecasting.py`, `backend/app/services/alerts.py`, `backend/tests/test_science.py`, `backend/scripts/fetch_noaa.py`, `data/README.md`.
- Frontend: all `frontend/` files and `design-system/`.
- Lead: package/build configuration, AI service/routes/tests, scripts, CI, root docs and report. Other owners can propose dependencies to lead.

## Core service contracts
Science services are pure or session-explicit Python functions. `ocean_data.import_noaa(session, *, start_date, end_date, bounds, stride=8) -> dict`; `forecasting.run_forecast(session, *, point_id:int, horizon:int=3) -> dict`; `alerts.evaluate_alerts(session) -> dict`. Long work can be launched by an API background job backed by an import/forecast run row and terminal status. CPU work must not block the async event loop. Imports use HTTP limits/retries and transaction-safe upserts. Science agent coordinates exact ORM field names with backend agent.

## Acceptance
Fresh setup, migration, credential bootstrap, real NOAA import, dashboard/query/filter/export, rule lifecycle, forecast/evaluation persistence, safe NL-SQL behavior, RBAC, negative security tests, PostgreSQL integration tests, frontend typecheck/build and browser workflow verification. Record actual results and known limitations in docs/verification.md.
