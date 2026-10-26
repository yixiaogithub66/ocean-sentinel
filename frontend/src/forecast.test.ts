import { describe, expect, it } from "vitest";
import { defaultForecastSelection } from "./forecast";
import type { ForecastRun, Point } from "./types";

// Explicitly synthetic metadata; these fixtures do not contain ocean observations.
const point: Point = {
  id: 1,
  name: "合成目录网格",
  code: "test-1",
  latitude: 20,
  longitude: 120,
  area_id: 1,
  is_active: true,
  latest_sst: null,
  latest_anomaly: null,
  latest_date: null,
};
const run = (
  id: number,
  pointId: number,
  createdAt: string,
  status = "completed",
): ForecastRun => ({
  id,
  point_id: pointId,
  point_name: `合成运行网格${pointId}`,
  model_name: "persistence",
  status,
  trained_until: "2024-12-31",
  created_at: createdAt,
  metrics: {},
});

describe("Forecast initial selection", () => {
  it("opens the latest completed run even when its point is outside the directory page", () => {
    const runs = [
      run(3, 140, "2025-02-02T00:00:00Z"),
      run(4, 2, "2025-02-03T00:00:00Z", "failed"),
      run(2, 1, "2025-02-01T00:00:00Z"),
    ];
    expect(defaultForecastSelection(runs, [point])).toEqual({
      pointId: "140",
      runId: 3,
      pointName: "合成运行网格140",
    });
    expect(runs.map((item) => item.id)).toEqual([3, 4, 2]);
  });
  it("falls back to the first available point when there are no completed runs", () => {
    expect(
      defaultForecastSelection(
        [run(1, 140, "2025-02-02T00:00:00Z", "failed")],
        [point],
      ),
    ).toEqual({ pointId: "1", runId: null, pointName: point.name });
    expect(defaultForecastSelection([], [])).toBeNull();
  });
});
