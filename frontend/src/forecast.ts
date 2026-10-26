import type { ForecastRun, Point } from "./types";

/** Stored science-service evaluation contract, separate from view rendering. */
export interface ForecastScore {
  mae: number;
  rmse: number;
  n: number;
}
export interface HorizonMetric {
  selected_model: string;
  validation: { persistence: ForecastScore; model: ForecastScore };
  test: {
    persistence: ForecastScore;
    model: ForecastScore;
    selected: ForecastScore;
  };
  test_interval_coverage: number;
  test_mae_skill_vs_persistence: number | null;
  test_origin_count: number;
}
export interface ForecastMetrics {
  baseline_mae?: number;
  model_mae?: number;
  selected_mae?: number;
  interval_level?: number;
  limitations?: string;
  split?: {
    train_start: string;
    train_end: string;
    validation_start: string;
    validation_end: string;
    test_start: string;
    test_end: string;
    continuous_days: number;
    discarded_days_before_last_gap: number;
  };
  per_horizon?: Record<string, HorizonMetric>;
}
export function modelLabel(name: string): string {
  const labels: Record<string, string> = {
    persistence: "持续性基线",
    hist_gradient_boosting_delta: "梯度提升模型",
    horizon_selected_persistence_hgb: "按步长选择模型",
  };
  return labels[name] ?? name;
}

/** One-time page default. Later query refreshes must not overwrite user choice. */
export function defaultForecastSelection(
  runs: ForecastRun[],
  points: Point[],
): { pointId: string; runId: number | null; pointName: string } | null {
  const completed = runs
    .filter((run) => run.status === "completed")
    .sort(
      (a, b) =>
        Date.parse(b.created_at) - Date.parse(a.created_at) || b.id - a.id,
    )[0];
  if (completed)
    return {
      pointId: String(completed.point_id),
      runId: completed.id,
      pointName: completed.point_name,
    };
  const first = points[0];
  return first
    ? { pointId: String(first.id), runId: null, pointName: first.name }
    : null;
}
