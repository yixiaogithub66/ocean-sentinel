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
export interface Area {
  id: number;
  name: string;
  code: string;
  description: string;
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
  trained_until: string;
  metrics: Record<string, unknown>;
  created_at: string;
}
export interface ForecastData {
  runs: ForecastRun[];
  items: Forecast[];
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
  model: string;
  truncated: boolean;
}
export type GenericRow = Record<string, unknown>;
