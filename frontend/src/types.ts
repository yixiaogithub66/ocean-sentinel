export type Role = "admin" | "analyst" | "viewer";
export interface User {
  id: number;
  username: string;
  display_name: string;
  role: Role;
  is_active?: boolean;
}
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
export interface IngestionWatermark {
  id: number;
  source_id: number;
  latest_complete_date: string | null;
  last_attempted_date: string | null;
  last_success_at: string | null;
  last_error: string | null;
  revision_count: number;
  updated_at: string;
}
export interface IncrementalStatus {
  source_id: number;
  source_code: string;
  source_name: string;
  initialized: boolean;
  expected_points: number;
  latest_observation_date: string | null;
  target_through: string;
  watermark: IngestionWatermark | null;
  missing_dates: string[];
  missing_count: number;
  status: "uninitialized" | "up_to_date" | "update_available" | string;
}
export interface Area {
  id: number;
  name: string;
  code: string;
  description: string;
}
export interface SpatialFilterRequest {
  center_lat: number;
  center_lon: number;
  radius_km: number;
}
export interface SpatialFilter extends SpatialFilterRequest {
  distance_method?: string | null;
}
export interface Point {
  id: number;
  name: string;
  code: string;
  latitude: number;
  longitude: number;
  area_id: number;
  is_active: boolean;
  latest_sst: number | null;
  latest_anomaly: number | null;
  latest_date: string | null;
}
export interface Observation {
  id: number;
  point_id: number;
  point_name: string;
  area_name: string;
  observed_on: string;
  sst: number;
  anomaly: number | null;
  source_id: number;
  quality_flag: string | null;
}
export interface Alert {
  id: number;
  point_id: number;
  point_name: string;
  rule_id: number;
  observed_on: string;
  severity: string;
  status: string;
  message: string;
  actual_value: number;
  threshold: number;
  acknowledged_at: string | null;
}
export interface Rule {
  id: number;
  name: string;
  metric: string;
  operator: string;
  threshold: number;
  severity: string;
  is_active: boolean;
}
export type MarineHeatwaveStatus =
  "baseline_unavailable" | "short_sample_degraded" | "standard_30y";
export interface ClimatologyBaseline {
  id: number;
  name: string;
  source_url: string;
  sha256: string;
  baseline_years: number;
  point_count: number;
  day_count: number;
  row_count: number;
  is_standard_30y: boolean;
  imported_at?: string | null;
}
export interface MarineHeatwaveStatusResponse {
  climatology_status: MarineHeatwaveStatus | string;
  detection_ready: boolean;
  baseline: ClimatologyBaseline | null;
  method?: string | null;
  reason?: string | null;
  event_count?: number | null;
  last_evaluated_at?: string | null;
  last_events_created?: number | null;
  coverage_start?: string | null;
  coverage_end?: string | null;
  observation_count?: number | null;
  data_cutoff?: string | null;
  stale_days?: number | null;
}
export interface MarineHeatwaveIntensities {
  mean?: number | null;
  max?: number | null;
  cumulative?: number | null;
}
export interface MarineHeatwaveEvent {
  id?: number;
  event_id: number;
  point_id: number;
  point_name?: string | null;
  point_code?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  coordinates?: {
    latitude?: number | null;
    longitude?: number | null;
  } | null;
  area_id?: number | null;
  area_name?: string | null;
  start_date: string;
  end_date: string;
  duration_days: number;
  exceedance_days: number;
  mean_intensity?: number | null;
  max_intensity?: number | null;
  cumulative_intensity?: number | null;
  intensities?: MarineHeatwaveIntensities | null;
  peak_date: string;
  baseline_years?: number | null;
  climatology_status?: MarineHeatwaveStatus | string;
  method?: string | null;
  dataset_kind?: string | null;
}
export interface MarineHeatwaveEventPage extends MarineHeatwaveStatusResponse {
  items: MarineHeatwaveEvent[];
  total: number;
  page: number;
  page_size: number;
}
export interface MarineHeatwaveEvaluation extends MarineHeatwaveStatusResponse {
  evaluated_points?: number | null;
  no_observation_points?: number | null;
  degraded_points?: number | null;
  events_created: number;
  data_cutoff?: string | null;
}
export interface SeriesRow {
  observed_on: string;
  sst: number;
  anomaly: number | null;
}
export interface Dashboard {
  latest_date: string | null;
  observation_count: number;
  point_count: number;
  active_alert_count: number;
  mean_sst: number | null;
  mean_anomaly: number | null;
  source_name: string | null;
  coverage_start: string | null;
  coverage_end: string | null;
  areas: {
    id: number;
    name: string;
    point_count: number;
    mean_sst: number | null;
    mean_anomaly: number | null;
  }[];
  trend: { date: string; sst: number; anomaly: number | null }[];
  points: {
    id: number;
    name: string;
    latitude: number;
    longitude: number;
    area_id: number;
    sst: number | null;
    anomaly: number | null;
    observed_on: string;
  }[];
  recent_alerts: Alert[];
  spatial_filter?: SpatialFilter | null;
  dataset_kind?: string | null;
  stale_days?: number | null;
}
export interface Forecast {
  run_id: number;
  point_id: number;
  target_date: string;
  horizon: number;
  predicted_sst: number;
  lower_bound: number | null;
  upper_bound: number | null;
}
export interface ForecastRun {
  id: number;
  point_id: number;
  point_name: string;
  model_name: string;
  status: string;
  trained_until: string | null;
  job_id?: number | null;
  job_status?: string | null;
  job_attempt_count?: number | null;
  job_max_attempts?: number | null;
  job_heartbeat_at?: string | null;
  job_lease_expires_at?: string | null;
  error_message?: string | null;
  metrics: Record<string, unknown>;
  created_at: string;
}
export interface ForecastData {
  runs: ForecastRun[];
  items: Forecast[];
}
export type ForecastEvaluationStatus =
  "pending" | "running" | "completed" | "failed";
export interface ForecastEvaluationSummary {
  horizon?: number;
  unit?: string;
  requested_points?: number | null;
  completed_points?: number | null;
  failed_points?: number | null;
  pending_points?: number | null;
  selected_mae_mean?: number | null;
  selected_mae_median?: number | null;
  baseline_mae_mean?: number | null;
  model_mae_mean?: number | null;
  skill_mean?: number | null;
  beats_baseline_rate?: number | null;
  selected_mae_min?: number | null;
  selected_mae_max?: number | null;
  aggregation?: string;
  origin_step_days?: number;
  elapsed_seconds?: number | null;
  worker_processes?: number | null;
  protocol?: string;
}
export interface ForecastEvaluationRun {
  id: number;
  job_id?: number | null;
  status: ForecastEvaluationStatus | string;
  horizon?: number | null;
  requested_points?: number | null;
  completed_points?: number | null;
  failed_points?: number | null;
  summary?: ForecastEvaluationSummary | null;
  parameters?: Record<string, unknown> | null;
  error_message?: string | null;
  created_at?: string | null;
  finished_at?: string | null;
  job_status?: string | null;
  job_attempt_count?: number | null;
  job_max_attempts?: number | null;
  job_heartbeat_at?: string | null;
  job_lease_expires_at?: string | null;
}
export interface ForecastGridCell {
  eval_run_id: number;
  point_id: number;
  point_name: string;
  point_code: string;
  latitude: number;
  longitude: number;
  area_id: number;
  area_name: string;
  run_status: ForecastEvaluationStatus | string;
  horizon: number;
  run_created_at?: string | null;
  run_finished_at?: string | null;
  cell_status: ForecastEvaluationStatus | string;
  selected_model: string | null;
  trained_until: string | null;
  test_origin_count: number;
  selected_mae: number | null;
  baseline_mae: number | null;
  model_mae: number | null;
  skill: number | null;
  metrics: Record<string, unknown>;
  error_message: string | null;
}
export interface ForecastGridSummary {
  run: ForecastEvaluationRun | null;
  cells: ForecastGridCell[];
}
export interface ForecastEvaluationRequest {
  horizon: 1 | 2 | 3;
}
export interface ForecastEvaluationSubmission {
  eval_run_id: number;
  run_id: number;
  status: ForecastEvaluationStatus | string;
  horizon: number;
  job_id: number;
}
export interface AIStatus {
  configured: boolean;
  provider: string;
  model: string;
  allowed_views: string[];
  max_rows: number;
}
export interface QueryResult {
  id: number;
  question: string;
  sql: string;
  columns: string[];
  rows: unknown[][] | Record<string, unknown>[];
  row_count: number;
  elapsed_ms: number;
  explanation: string;
  provider: string;
  model: string | null;
  truncated: boolean;
}
export type GenericRow = Record<string, unknown>;
