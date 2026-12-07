import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import AlertsPage from "./Alerts";
import type {
  ClimatologyBaseline,
  MarineHeatwaveEvaluation,
  MarineHeatwaveEvent,
  MarineHeatwaveEventPage,
  MarineHeatwaveStatusResponse,
} from "../types";

vi.mock("../App", () => ({
  useAuth: () => ({ canAnalyze: true, isAdmin: false }),
}));

// Explicitly synthetic HTTP fixtures for UI state transitions, not ocean evidence.
const baseline: ClimatologyBaseline = {
  id: 61,
  name: "合成30年气候态基线",
  source_url: "https://example.invalid/synthetic-climatology.csv",
  sha256: "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
  baseline_years: 30,
  point_count: 173,
  day_count: 366,
  row_count: 63318,
  is_standard_30y: true,
};
const method =
  "Hobday event: SST > daily p90; >=5 exceedance days; <=2-day bridge";
const standardStatus: MarineHeatwaveStatusResponse = {
  climatology_status: "standard_30y",
  detection_ready: true,
  baseline,
  method,
  reason: null,
  event_count: 0,
  last_evaluated_at: "2026-12-07T00:00:00Z",
  last_events_created: 0,
};
const syntheticEvent: MarineHeatwaveEvent = {
  event_id: 91,
  point_id: 7,
  point_name: "合成热浪格点",
  point_code: "SYNTHETIC_MHW_GRID",
  latitude: 20.125,
  longitude: 120.875,
  area_name: "合成海域",
  start_date: "2024-06-01",
  end_date: "2024-06-05",
  duration_days: 5,
  exceedance_days: 5,
  mean_intensity: 1.2,
  max_intensity: 2.4,
  cumulative_intensity: 6,
  peak_date: "2024-06-03",
  baseline_years: 30,
  climatology_status: "standard_30y",
  method,
  dataset_kind: "NOAA gridded analysis cells; not physical stations",
};

function respond(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function eventPage(
  items: MarineHeatwaveEvent[] = [],
  overrides: Partial<MarineHeatwaveEventPage> = {},
): MarineHeatwaveEventPage {
  return {
    ...standardStatus,
    items,
    total: items.length,
    page: 1,
    page_size: 25,
    ...overrides,
  };
}

function baseRequest(path: string): Response | null {
  if (path.startsWith("/alerts?"))
    return respond({ items: [], total: 0, page: 1, page_size: 25 });
  if (path === "/alert-rules") return respond([]);
  return null;
}

function mount() {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, staleTime: Number.POSITIVE_INFINITY },
    },
  });
  render(
    <QueryClientProvider client={client}>
      <AlertsPage />
    </QueryClientProvider>,
  );
  return client;
}

async function openMarineHeatwaveTab() {
  fireEvent.click(await screen.findByRole("button", { name: "海洋热浪" }));
}

describe("Marine heatwave UI boundaries (synthetic HTTP fixtures)", () => {
  it("shows baseline_unavailable as undeterminable without an empty-event conclusion", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status")
        return respond({
          climatology_status: "baseline_unavailable",
          detection_ready: false,
          baseline: null,
          method,
          reason: "合成测试：尚未导入逐日气候态",
        });
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    await openMarineHeatwaveTab();

    expect(
      await screen.findByText("未导入气候态，不可判定"),
    ).toBeInTheDocument();
    expect(screen.getByText(/两套物理隔离口径/)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "运行海洋热浪检测" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText("本次未检出符合条件的事件"),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("无热浪")).not.toBeInTheDocument();
  });

  it("shows a short-sample baseline as degraded and disables detection", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status")
        return respond({
          climatology_status: "short_sample_degraded",
          detection_ready: false,
          baseline: { ...baseline, baseline_years: 20, is_standard_30y: false },
          method,
          reason: "合成测试：基线不足30年",
        });
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    await openMarineHeatwaveTab();

    expect(
      await screen.findByText("基线仅 20 年，不足 30 年，不可判定"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "运行海洋热浪检测" }),
    ).toBeDisabled();
    expect(
      screen.queryByText("本次未检出符合条件的事件"),
    ).not.toBeInTheDocument();
  });

  it("distinguishes a completed no-event result from a degraded baseline", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status") return respond(standardStatus);
      if (path.startsWith("/alerts/mhw?")) return respond(eventPage());
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    await openMarineHeatwaveTab();

    expect(
      await screen.findByText("本次未检出符合条件的事件"),
    ).toBeInTheDocument();
    expect(screen.getByText("标准30年基线")).toBeInTheDocument();
    expect(screen.getByText("abcdef012345…")).toBeInTheDocument();
    expect(screen.getByText(method)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "运行海洋热浪检测" }),
    ).toBeEnabled();
  });

  it("renders persisted events and sends date filters to the backend", async () => {
    const request = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input) => {
        const path = String(input).replace("/api/v1", "");
        const base = baseRequest(path);
        if (base) return base;
        if (path === "/alerts/mhw/status") return respond(standardStatus);
        if (path.startsWith("/alerts/mhw?"))
          return respond(eventPage([syntheticEvent]));
        return respond(
          { detail: `Unexpected synthetic request: ${path}` },
          404,
        );
      });
    mount();
    await openMarineHeatwaveTab();

    const row = await screen.findByRole("row", { name: /合成热浪格点/ });
    expect(
      within(row).getByText("合成海域 · 20.125°N, 120.875°E"),
    ).toBeInTheDocument();
    expect(
      within(row).getByText("2024-06-01 → 2024-06-05"),
    ).toBeInTheDocument();
    expect(within(row).getByText("峰值日 2024-06-03")).toBeInTheDocument();
    expect(within(row).getByText("5 日")).toBeInTheDocument();
    expect(within(row).getByText("超阈 5 日")).toBeInTheDocument();
    expect(within(row).getByText("1.20")).toBeInTheDocument();
    expect(within(row).getByText("2.40")).toBeInTheDocument();
    expect(within(row).getByText("6.00")).toBeInTheDocument();
    expect(within(row).getByText("30 年基线")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("事件开始日期"), {
      target: { value: "2024-01-01" },
    });
    await waitFor(() =>
      expect(
        request.mock.calls.some(([input]) =>
          String(input).includes("start_date=2024-01-01"),
        ),
      ).toBe(true),
    );
  });

  it("prevents duplicate evaluation and invalidates status, events and dashboard", async () => {
    let finishEvaluation!: (value: Response) => void;
    let postCalls = 0;
    let statusCalls = 0;
    let eventCalls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status") {
        statusCalls += 1;
        return respond(standardStatus);
      }
      if (path.startsWith("/alerts/mhw?")) {
        eventCalls += 1;
        return respond(eventPage());
      }
      if (path === "/alerts/mhw/evaluate") {
        postCalls += 1;
        expect(JSON.parse(String(init?.body))).toEqual({ baseline_id: 61 });
        return new Promise<Response>((resolve) => {
          finishEvaluation = resolve;
        });
      }
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    const client = mount();
    client.setQueryData(["dashboard"], { latest_date: null });
    expect(client.getQueryState(["dashboard"])?.isInvalidated).toBe(false);
    await openMarineHeatwaveTab();

    const button = await screen.findByRole("button", {
      name: "运行海洋热浪检测",
    });
    fireEvent.click(button);
    expect(screen.getByRole("button", { name: "正在检测" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "正在检测" }));
    expect(postCalls).toBe(1);

    const result: MarineHeatwaveEvaluation = {
      ...standardStatus,
      evaluated_points: 173,
      no_observation_points: 0,
      degraded_points: 0,
      events_created: 1,
      data_cutoff: "2024-12-31",
    };
    await act(async () => {
      finishEvaluation(respond(result));
    });
    expect(
      await screen.findByText("检测完成：评估 173 个格点，生成 1 条事件。"),
    ).toBeInTheDocument();
    await waitFor(() => expect(statusCalls).toBeGreaterThanOrEqual(2));
    await waitFor(() => expect(eventCalls).toBeGreaterThanOrEqual(2));
    await waitFor(() =>
      expect(client.getQueryState(["dashboard"])?.isInvalidated).toBe(true),
    );
    expect(postCalls).toBe(1);
  });

  it("shows a 403 evaluation error without claiming success", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status") return respond(standardStatus);
      if (path.startsWith("/alerts/mhw?")) return respond(eventPage());
      if (path === "/alerts/mhw/evaluate")
        return respond({ detail: "合成权限错误：需要分析员权限" }, 403);
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    await openMarineHeatwaveTab();

    fireEvent.click(
      await screen.findByRole("button", { name: "运行海洋热浪检测" }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("合成权限错误：需要分析员权限");
    expect(screen.queryByText(/检测完成/)).not.toBeInTheDocument();
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "运行海洋热浪检测" }),
      ).toBeEnabled(),
    );
  });

  it("safely degrades an older standard response with missing baseline metadata", async () => {
    let eventCalls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status")
        return respond({
          climatology_status: "standard_30y",
          detection_ready: true,
          baseline: null,
          method: null,
        });
      if (path.startsWith("/alerts/mhw?")) {
        eventCalls += 1;
        return respond(eventPage());
      }
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    await openMarineHeatwaveTab();

    expect(
      await screen.findByText(
        "气候态响应缺少可核验的30年基线元数据，暂不可判定",
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "运行海洋热浪检测" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText("本次未检出符合条件的事件"),
    ).not.toBeInTheDocument();
    expect(eventCalls).toBe(0);
  });

  it("shows a retryable event-list error and recovers", async () => {
    let eventCalls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input).replace("/api/v1", "");
      const base = baseRequest(path);
      if (base) return base;
      if (path === "/alerts/mhw/status") return respond(standardStatus);
      if (path.startsWith("/alerts/mhw?")) {
        eventCalls += 1;
        return eventCalls === 1
          ? respond({ detail: "合成事件读取失败" }, 503)
          : respond(eventPage());
      }
      return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
    });
    mount();
    await openMarineHeatwaveTab();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("合成事件读取失败");
    fireEvent.click(within(alert).getByRole("button", { name: "重试" }));
    expect(
      await screen.findByText("本次未检出符合条件的事件"),
    ).toBeInTheDocument();
    expect(eventCalls).toBeGreaterThanOrEqual(2);
  });
});
