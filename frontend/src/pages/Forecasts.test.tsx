import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import ForecastsPage from "./Forecasts";
import type {
  ForecastData,
  ForecastEvaluationRun,
  ForecastGridCell,
  ForecastGridSummary,
  Point,
} from "../types";

vi.mock("../App", () => ({
  useAuth: () => ({ canAnalyze: true, isAdmin: false }),
}));
vi.mock("../charts", () => ({
  ForecastChart: () => <div>预测图测试替身</div>,
}));

// Explicitly synthetic HTTP fixtures for full-grid forecast UI states.
const pointA: Point = {
  id: 7,
  name: "合成回测格点 A",
  code: "synthetic-grid-a",
  latitude: 20,
  longitude: 120,
  area_id: 1,
  is_active: true,
  latest_date: "2024-12-31",
  latest_sst: 24.1,
  latest_anomaly: 0.2,
};
const pointB: Point = {
  id: 8,
  name: "合成回测格点 B",
  code: "synthetic-grid-b",
  latitude: 21,
  longitude: 121,
  area_id: 1,
  is_active: true,
  latest_date: "2024-12-31",
  latest_sst: 24.4,
  latest_anomaly: 0.3,
};
const emptyForecast: ForecastData = { runs: [], items: [] };
const emptyGrid: ForecastGridSummary = { run: null, cells: [] };
const completedRun: ForecastEvaluationRun = {
  id: 31,
  job_id: 44,
  status: "completed",
  horizon: 3,
  requested_points: 173,
  completed_points: 172,
  failed_points: 1,
  summary: {
    requested_points: 173,
    completed_points: 172,
    failed_points: 1,
    selected_mae_mean: 0.2,
    baseline_mae_mean: 0.3,
    skill_mean: 0.333333,
    elapsed_seconds: 12.345,
    worker_processes: 4,
    origin_step_days: 7,
  },
  parameters: {},
  error_message: null,
  created_at: "2026-12-06T01:00:00Z",
  finished_at: "2026-12-06T01:00:12Z",
  job_status: "completed",
  job_attempt_count: 1,
  job_max_attempts: 3,
};
const completedCell: ForecastGridCell = {
  eval_run_id: 31,
  point_id: pointA.id,
  point_name: pointA.name,
  point_code: pointA.code,
  latitude: pointA.latitude,
  longitude: pointA.longitude,
  area_id: 1,
  area_name: "合成海域",
  run_status: "completed",
  horizon: 3,
  cell_status: "completed",
  selected_model: "hist_gradient_boosting_delta",
  trained_until: "2024-12-31",
  test_origin_count: 30,
  selected_mae: 0.2,
  baseline_mae: 0.3,
  model_mae: 0.25,
  skill: 0.333333,
  metrics: {},
  error_message: null,
};
const failedCell: ForecastGridCell = {
  ...completedCell,
  point_id: pointB.id,
  point_name: pointB.name,
  point_code: pointB.code,
  latitude: pointB.latitude,
  longitude: pointB.longitude,
  cell_status: "failed",
  selected_model: null,
  trained_until: null,
  test_origin_count: 0,
  selected_mae: null,
  baseline_mae: null,
  model_mae: null,
  skill: null,
  error_message: "合成格点历史不足",
};

function respond(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
function mount() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  return render(
    <QueryClientProvider client={client}>
      <ForecastsPage />
    </QueryClientProvider>,
  );
}
function baseRequest(path: string): Response | null {
  if (
    path.startsWith("/points/7/series") ||
    path.startsWith("/points/8/series")
  )
    return respond({
      point: path.includes("/8/") ? pointB : pointA,
      items: [],
    });
  if (path.startsWith("/points?"))
    return respond({
      items: [pointA, pointB],
      total: 2,
      page: 1,
      page_size: 100,
    });
  if (path === "/forecasts" || path.startsWith("/forecasts?point_id="))
    return respond(emptyForecast);
  return null;
}
function summaryRequest(grid: () => ForecastGridSummary | Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const path = String(input).replace("/api/v1", "");
    const base = baseRequest(path);
    if (base) return base;
    if (path === "/forecasts/grid-summary") {
      const value = grid();
      return value instanceof Promise ? value : respond(value);
    }
    if (/^\/forecasts\/evaluations\/\d+$/.test(path)) return respond(emptyGrid);
    return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
  });
}

afterEach(() => {
  vi.useRealTimers();
});

describe("Full-grid forecast evaluation (synthetic HTTP fixtures)", () => {
  it("shows an explicit empty state before any full-grid run exists", async () => {
    summaryRequest(() => emptyGrid);
    mount();
    expect(await screen.findByText("暂无全海域回测")).toBeInTheDocument();
    expect(
      screen.getByText(/全部活跃 格点未加权格点均值，不是面积加权海洋均值/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/NOAA 网格分析，不是物理观测站/),
    ).toBeInTheDocument();
  });

  it("submits the selected horizon and reads the accepted run detail", async () => {
    let posted: unknown = null;
    let detailCalls = 0;
    const request = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input, init) => {
        const path = String(input).replace("/api/v1", "");
        const base = baseRequest(path);
        if (base) return base;
        if (path === "/forecasts/grid-summary") return respond(emptyGrid);
        if (path === "/forecasts/evaluate") {
          posted = JSON.parse(String(init?.body));
          return respond(
            {
              eval_run_id: 41,
              run_id: 41,
              status: "pending",
              horizon: 2,
              job_id: 52,
            },
            202,
          );
        }
        if (path === "/forecasts/evaluations/41") {
          detailCalls += 1;
          return respond({
            run: {
              ...completedRun,
              id: 41,
              status: "pending",
              horizon: 2,
              requested_points: 0,
              completed_points: 0,
              failed_points: 0,
              summary: {},
              job_id: 52,
              job_status: "queued",
              finished_at: null,
            },
            cells: [],
          });
        }
        return respond(
          { detail: `Unexpected synthetic request: ${path}` },
          404,
        );
      });
    mount();
    const horizon = await screen.findByRole("combobox", {
      name: "全海域回测步长",
    });
    fireEvent.change(horizon, { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "运行全海域回测" }));
    expect(
      await screen.findByRole("button", { name: "等待回测任务完成" }),
    ).toBeDisabled();
    expect(posted).toEqual({ horizon: 2 });
    await waitFor(() => expect(detailCalls).toBeGreaterThan(0));
    expect(
      screen.getByText(/全海域回测已排队，每 3 秒刷新状态/),
    ).toBeInTheDocument();
    expect(
      request.mock.calls.some(([input]) =>
        String(input).endsWith("/forecasts/evaluations/41"),
      ),
    ).toBe(true);
  });

  it("polls an active run until the latest summary becomes completed", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let summaryCalls = 0;
    summaryRequest(() => {
      summaryCalls += 1;
      return summaryCalls === 1
        ? {
            run: {
              ...completedRun,
              id: 32,
              status: "running",
              completed_points: 1,
              failed_points: 0,
              summary: {},
              finished_at: null,
            },
            cells: [completedCell],
          }
        : {
            run: { ...completedRun, id: 32 },
            cells: [completedCell, failedCell],
          };
    });
    mount();
    expect(
      await screen.findByText(/全海域回测运行中，每 3 秒刷新进度/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "等待回测任务完成" }),
    ).toBeDisabled();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3100);
    });
    expect(
      await screen.findByText(
        "全海域回测 #32 已完成，172 个格点保存了有效指标。",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "运行全海域回测" }),
    ).toBeEnabled();
    expect(summaryCalls).toBeGreaterThanOrEqual(2);
  });

  it("renders aggregate metrics, completion counts, elapsed time and per-cell MAE", async () => {
    summaryRequest(() => ({
      run: completedRun,
      cells: [completedCell, failedCell],
    }));
    mount();
    expect(await screen.findByText("格点平均 MAE")).toBeInTheDocument();
    expect(screen.getAllByText("0.2000").length).toBeGreaterThan(0);
    expect(screen.getAllByText("0.3000").length).toBeGreaterThan(0);
    const countContext = screen.getByText("完成 / 失败格数").closest("div");
    expect(countContext).not.toBeNull();
    expect(within(countContext!).getByText("172 / 1")).toBeInTheDocument();
    const elapsedCard = screen.getByText("回测耗时").closest("article");
    expect(elapsedCard).not.toBeNull();
    expect(within(elapsedCard!).getByText("12.345")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "选择格点 合成回测格点 A" }),
    ).toBeInTheDocument();
    expect(screen.getByText("合成格点历史不足")).toBeInTheDocument();
  });

  it("selects a clicked grid cell and reuses the single-cell forecast detail", async () => {
    summaryRequest(() => ({
      run: completedRun,
      cells: [completedCell, failedCell],
    }));
    const request = vi.mocked(fetch);
    mount();
    fireEvent.click(
      await screen.findByRole("button", {
        name: "选择格点 合成回测格点 B",
      }),
    );
    const gridSelect = screen.getByRole("combobox", { name: "分析网格" });
    expect(gridSelect).toHaveValue(String(pointB.id));
    await waitFor(() =>
      expect(
        request.mock.calls.some(([input]) =>
          String(input).includes(`/points/${pointB.id}/series`),
        ),
      ).toBe(true),
    );
    expect(screen.getByText("NOAA 网格分析位置")).toBeInTheDocument();
  });

  it("shows a retryable error when the latest summary cannot be read", async () => {
    let calls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/forecasts/grid-summary") {
        calls += 1;
        return calls === 1
          ? respond({ detail: "合成汇总读取失败" }, 503)
          : respond(emptyGrid);
      }
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("合成汇总读取失败");
    fireEvent.click(within(alert).getByRole("button", { name: "重试" }));
    expect(await screen.findByText("暂无全海域回测")).toBeInTheDocument();
    expect(calls).toBeGreaterThanOrEqual(2);
  });

  it("falls back safely when an older completed response omits new summary fields", async () => {
    summaryRequest(() => ({
      run: {
        id: 51,
        status: "completed",
        horizon: 1,
        created_at: "2026-12-06T01:00:00Z",
        finished_at: "2026-12-06T01:00:03Z",
      },
      cells: [],
    }));
    mount();
    expect(
      await screen.findByText(
        "旧响应未包含汇总指标；运行状态仍可用，完整指标请刷新或重新运行后查看。",
      ),
    ).toBeInTheDocument();
    const countContext = screen.getByText("完成 / 失败格数").closest("div");
    expect(countContext).not.toBeNull();
    expect(within(countContext!).getByText("— / —")).toBeInTheDocument();
    expect(screen.getByText("暂无逐格结果")).toBeInTheDocument();
  });

  it("renders a failed run without presenting it as a completed result", async () => {
    summaryRequest(() => ({
      run: {
        ...completedRun,
        id: 33,
        status: "failed",
        completed_points: 0,
        failed_points: 173,
        summary: {},
        error_message: "合成全域回测执行失败",
        finished_at: "2026-12-06T01:00:03Z",
      },
      cells: [],
    }));
    mount();
    expect(await screen.findByText("合成全域回测执行失败")).toBeInTheDocument();
    expect(screen.getByText("0 / 173")).toBeInTheDocument();
    expect(screen.queryByText(/全海域回测 #33 已完成/)).not.toBeInTheDocument();
  });
});
