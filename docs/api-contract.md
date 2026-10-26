# API contract v1

Base `/api/v1`. Dates ISO strings. Auth `Authorization: Bearer <token>`. Failure JSON `{"detail":"human-readable error"}` (validation may use structured details). Paginated collections `{"items":[],"total":0,"page":1,"page_size":50}`. Read pages can use authenticated GET after login.

## Identity
- `POST /auth/login` JSON `{username,password}` -> `{access_token,token_type:"bearer",user:{id,username,display_name,role}}`.
- `GET /auth/me` -> user.
- `GET /health` -> `{status,database,version,deepseek_configured}` (no credentials).

## Science reading
- `GET /dashboard?area_id=` -> `{latest_date,observation_count,point_count,active_alert_count,mean_sst,mean_anomaly,source_name,coverage_start,coverage_end,areas:[{id,name,point_count,mean_sst,mean_anomaly}],trend:[{date,sst,anomaly}],points:[{id,name,latitude,longitude,area_id,sst,anomaly,observed_on}],recent_alerts:[]}`.
- `GET /areas` -> array `{id,name,code,description}`.
- `GET /points?area_id=&search=&page=&page_size=` -> paginated `{id,name,code,latitude,longitude,area_id,is_active,latest_sst,latest_anomaly,latest_date}`.
- `GET /observations?point_id=&area_id=&start_date=&end_date=&page=&page_size=` -> paginated `{id,point_id,point_name,area_name,observed_on,sst,anomaly,source_id,quality_flag}`.
- `GET /observations/export` same filters -> bounded CSV download.
- `GET /points/{id}/series?start_date=&end_date=` -> `{point:{...},items:[{observed_on,sst,anomaly}]}`.

## Anomalies
- `GET /alerts?status=&severity=&page=&page_size=` paginated `{id,point_id,point_name,rule_id,observed_on,severity,status,message,actual_value,threshold,acknowledged_at}`.
- `POST /alerts/{id}/acknowledge` analyst/admin -> updated alert.
- `GET /alert-rules` -> array `{id,name,metric,operator,threshold,severity,is_active}`. `POST /alert-rules` admin; `PATCH /alert-rules/{id}` admin.
- `POST /alerts/evaluate` analyst/admin -> `{created,evaluated}`.

## Forecasting
- `GET /forecasts?point_id=` -> `{runs:[{id,point_id,point_name,model_name,status,trained_until,metrics,created_at}],items:[{run_id,point_id,target_date,horizon,predicted_sst,lower_bound,upper_bound}]}`. Metrics object includes real baseline/model backtest data and split description.
- `POST /forecasts/run` analyst/admin `{point_id,horizon:3}` -> science service result (include `run_id`, `status`, `metrics`, `forecasts`).

## AI SQL (lead-owned routes/service)
- `GET /ai/status` -> `{configured,provider,model,allowed_views,max_rows}`.
- `POST /ai/query` analyst/admin `{question:string,sql?:string}` -> `{id,question,sql,columns,rows,row_count,elapsed_ms,explanation,provider,model,truncated}`. When sql supplied, run through identical safety checks; label provider `manual`. With no API key, natural-language mode returns honest 503 and manual safe SQL remains available.
- `GET /ai/history` -> paginated query logs (own records, admin all), excluding secrets.
- `GET /ai/schema` -> documented safe view schemas and example questions.

## Administration
- `GET /data/sources` -> array provenance sources.
- `GET /data/imports` -> paginated import run records.
- `POST /data/import` admin `{start_date,end_date,stride:8,bounds:{west:105,east:135,south:5,north:40}}` -> `{id,status}`; may use background worker. Default immutable historical sample date range is documented at setup, not silently downloaded at every startup.
- `POST /points` and `PATCH /points/{id}` admin; cannot change historical coordinates without new point.
- `GET /admin/users` -> array users; `POST /admin/users` admin `{username,password,display_name,role}`; `PATCH /admin/users/{id}` admin.
- `GET /admin/audit?page=&page_size=` -> paginated audit rows.
- `GET /admin/database` admin -> counts, database size and safe index metadata; no credentials.

Owners coordinate any implementation-driven changes with frontend and lead. Backend should return stable empty structures when no observations exist, never hardcoded metrics.
