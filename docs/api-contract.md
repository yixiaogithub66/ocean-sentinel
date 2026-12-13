# API contract v1

Base `/api/v1`. Dates ISO strings. Auth `Authorization: Bearer <token>`. Failure JSON `{"detail":"human-readable error"}` (validation may use structured details). Paginated collections `{"items":[],"total":0,"page":1,"page_size":50}`. Read pages can use authenticated GET after login.

## Identity
- `POST /auth/login` JSON `{username,password}` -> `{access_token,token_type:"bearer",user:{id,username,display_name,role}}`.
- `GET /auth/me` -> user.
- `GET /health` -> `{status,database,version,deepseek_configured,worker_jobs:true}` (no credentials). The `worker_jobs` field remains for v1 client compatibility; persistent worker jobs are now the only execution mode.

## Science reading
- `GET /dashboard?area_id=&center_lat=&center_lon=&radius_km=` -> `{latest_date,observation_count,point_count,active_alert_count,mean_sst,mean_anomaly,source_name,coverage_start,coverage_end,areas:[{id,name,point_count,mean_sst,mean_anomaly}],trend:[{date,sst,anomaly}],points:[{id,name,latitude,longitude,area_id,sst,anomaly,observed_on}],recent_alerts:[],dataset_kind,stale_days,spatial_filter}`. `mean_sst` and `mean_anomaly` are unweighted arithmetic means over selected cells, not area-weighted ocean means. The three spatial parameters are all absent or all present; `spatial_filter` records the center/radius and spherical method.
- `GET /areas` -> array `{id,name,code,description}`.
- `GET /points?area_id=&search=&center_lat=&center_lon=&radius_km=&page=&page_size=` -> paginated `{id,name,code,latitude,longitude,area_id,is_active,latest_sst,latest_anomaly,latest_date}`.
- `GET /observations?point_id=&area_id=&start_date=&end_date=&center_lat=&center_lon=&radius_km=&page=&page_size=` -> paginated `{id,point_id,point_name,area_name,observed_on,sst,anomaly,source_id,quality_flag}`.
- `GET /observations/export` same filters -> bounded CSV download.
- Spatial filters use `public.ocean_haversine_km` (spherical WGS84 mean radius, not PostGIS), require all three parameters, prefilter with a latitude/longitude bounding box, then enforce the exact radius. Missing one of the three returns 422.
- `GET /points/{id}/series?start_date=&end_date=` -> `{point:{...},items:[{observed_on,sst,anomaly}]}`.

## Anomalies
- `GET /alerts?status=&severity=&page=&page_size=` paginated `{id,point_id,point_name,rule_id,observed_on,severity,status,message,actual_value,threshold,acknowledged_at}`.
- `POST /alerts/{id}/acknowledge` analyst/admin -> updated alert.
- `GET /alert-rules` -> array `{id,name,metric,operator,threshold,severity,is_active}`. `POST /alert-rules` admin; `PATCH /alert-rules/{id}` admin.
- `POST /alerts/evaluate` analyst/admin -> `{created,evaluated}`.
- `GET /alerts/mhw/status` -> `{climatology_status:"baseline_unavailable"|"short_sample_degraded"|"standard_30y",detection_ready,baseline,method,reason,event_count,last_evaluated_at,last_events_created,coverage_start,coverage_end,observation_count,data_cutoff,stale_days}`. `last_evaluated_at=null` with zero events means detection has not run, not that heatwaves were absent. Coverage fields describe the NOAA analysis-cell observation window, not the 366-day baseline grid. Only `standard_30y` permits event labels.
- `GET /alerts/mhw?point_id=&area_id=&baseline_id=&start_date=&end_date=&page=&page_size=` -> `{climatology_status,detection_ready,baseline,method,reason,items,total,page,page_size}`. Each item contains `{event_id,point_id,point_name,point_code,latitude,longitude,area_id,area_name,start_date,end_date,duration_days,exceedance_days,mean_intensity,max_intensity,cumulative_intensity,peak_date,baseline_id,baseline_years,climatology_status,method,dataset_kind}`. Unavailable/degraded status returns zero items rather than a "no heatwave" claim.
- `POST /alerts/mhw/evaluate` analyst/admin optional `{baseline_id}` -> detection result with `{climatology_status,detection_ready,baseline,method,evaluated_points,no_observation_points,degraded_points,events_created,coverage_start,coverage_end,observation_count,data_cutoff,stale_days}`. A baseline under 30 years is not evaluated and returns no events. A point with an internal observation gap is fail-closed as degraded rather than emitting a standard event truncated at the gap.

## Forecasting
- `GET /forecasts?point_id=&include_eval=false` -> `{runs:[{id,point_id,point_name,model_name,status,trained_until,metrics,created_at,job_id?,job_status?,job_attempt_count?,job_max_attempts?,job_heartbeat_at?,job_lease_expires_at?,eval_run_id?}],items:[{run_id,point_id,target_date,horizon,predicted_sst,lower_bound,upper_bound}]}`. By default full-grid evaluation outputs are excluded; `include_eval=true` includes them. `trained_until` may be null while a run is pending/failed. Metrics object includes real baseline/model backtest data and split description.
- `POST /forecasts/run` analyst/admin `{point_id,horizon:3}` -> HTTP 202 `{run_id,status:"pending",point_id,job_id,metrics:{},forecasts:[]}`. Poll `GET /forecasts?point_id=` for the persisted result and `GET /data/jobs/{job_id}` for lease/retry metadata. A worker owns computation; API processes never execute the forecast inline.
- `GET /forecasts/evaluations` -> up to 30 newest full-grid evaluation runs. Each run is `{id,job_id,status,horizon,requested_points,completed_points,failed_points,summary,parameters,error_message,created_at,finished_at,job_status,job_attempt_count,job_max_attempts,job_heartbeat_at,job_lease_expires_at}`. `status` is pending/running/completed/failed; counts and summary are observed database values, not estimates.
- `GET /forecasts/evaluations/{eval_run_id}` -> `{run,cells}` for one evaluation run. `cells` comes from `v_forecast_grid_summary` and contains `{eval_run_id,point_id,point_name,point_code,latitude,longitude,area_id,area_name,run_status,horizon,run_created_at,run_finished_at,cell_status,selected_model,trained_until,test_origin_count,selected_mae,baseline_mae,model_mae,skill,metrics,error_message}`. A missing run returns 404.
- `GET /forecasts/grid-summary` -> `{run,cells}` for the newest evaluation run, or `{run:null,cells:[]}` when none exists. This read endpoint polls safely while a worker owns execution.
- `POST /forecasts/evaluate` analyst/admin `{horizon:3}` -> HTTP 202 `{eval_run_id,run_id,status:"pending",horizon,job_id}`. An identical active request returns the same run/job. The worker evaluates every active `analysis_cell`; each completed cell is committed atomically with its `forecast_runs`/`forecasts` output and `forecast_cell_metrics`. Failed cells are retained with an error and excluded from aggregate means. `summary` includes `selected_mae_mean`, `selected_mae_median`, `baseline_mae_mean`, `model_mae_mean`, `skill_mean`, `beats_baseline_rate`, min/max, counts, elapsed seconds and worker process count. Each cell's selected MAE is the unweighted mean across horizons 1–H; cross-cell means are also unweighted across completed cells, never area-weighted ocean means.

## AI SQL (lead-owned routes/service)
- `GET /ai/status` -> `{configured,provider,model,allowed_views,max_rows}`.
- `POST /ai/query` analyst/admin `{question:string,sql?:string}` -> `{id,question,sql,columns,rows,row_count,elapsed_ms,explanation,provider,model:string|null,truncated}`. When sql supplied, run through identical safety checks; label provider `manual` and return `model:null`. With no API key, natural-language mode returns honest 503 and manual safe SQL remains available.
- `GET /ai/history` -> paginated query logs (own records, admin all), excluding secrets.
- `GET /ai/schema` -> documented safe view schemas and example questions.

## Administration
- `GET /data/sources` -> array provenance sources.
- `GET /data/imports` -> paginated import run records. Each record carries `data_maturity` and nullable `job_id`, `job_type`, `job_status`, `job_attempt_count`, `job_max_attempts`, `job_heartbeat_at` and `job_lease_expires_at`. Historical runs may have `job_id=null`.
- `POST /data/import` admin `{start_date,end_date,stride:8,bounds:{west:105,east:135,south:5,north:40}}` -> HTTP 202 `{id,status:"pending",job_id}`. The transaction creates a `worker_jobs` row and an `import_runs` row; an identical active request returns the same job/run. Default immutable historical sample date range is documented at setup, not silently downloaded at every startup.
- `POST /data/climatology/import` admin multipart `file,name,source_url,expected_sha256?` -> HTTP 201 baseline `{id,name,source_url,sha256,baseline_years,point_count,day_count,row_count,is_standard_30y,imported_at}`. The complete file must contain exactly the active analysis grid × 366 rows and matching SHA; any failure rolls back every baseline/stat row. A duplicate SHA returns 409. A short baseline may be retained for honest degradation but cannot generate MHW events.
- `GET /data/watermarks` authenticated -> array `{id,source_id,latest_complete_date,last_attempted_date,last_success_at,last_error,revision_count,updated_at}`. A `latest_complete_date=null` means no baseline has been established.
- `GET /data/incremental/status?through_date=YYYY-MM-DD` authenticated -> `{source_id,source_code,source_name,initialized,expected_points,latest_observation_date,target_through,watermark,missing_dates,missing_count,status}`. Default target is UTC yesterday; this endpoint does not contact NOAA.
- `POST /data/incremental/sync` admin optional `{through_date,stride:8,bounds}` -> HTTP 202 `{status:"pending",run_id,job_id,through_date,missing_dates}` when work exists, or HTTP 200 `{status:"up_to_date",...}`. It creates one idempotent incremental worker task for missing dates after the source watermark; no watermark advances before every date is complete. Incremental sync only accepts the default global bounds and `stride=8`; a subrange or other stride returns 422 because completeness is checked against all active analysis cells.
- `POST /data/incremental/refetch` admin `{target_date,stride:8,bounds}` -> HTTP 202 `{status:"pending",run_id,job_id,target_date}`. Refetching neither advances nor lowers the watermark, so it cannot skip an earlier gap; a final-source revision writes observation values and audit evidence only when the source SHA-256 changes. It has the same default-global-bounds and `stride=8` restriction as sync.
- `GET /data/jobs/{job_id}` authenticated -> `{id,job_type,status,attempt_count,max_attempts,heartbeat_at,lease_expires_at,error_message,created_at,finished_at}` for task observability; payload and credentials are not exposed.
- `POST /points` and `PATCH /points/{id}` admin; cannot change historical coordinates without new point.
- `GET /admin/users` -> array users; `POST /admin/users` admin `{username,password,display_name,role}`; `PATCH /admin/users/{id}` admin.
- `GET /admin/audit?page=&page_size=` -> paginated audit rows.
- `GET /admin/database` admin -> counts, database size and safe index metadata; no credentials.

Owners coordinate any implementation-driven changes with frontend and lead. Backend should return stable empty structures when no observations exist, never hardcoded metrics.
