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
import ForecastsPage from "./Forecasts";
import SourcesPage from "./Sources";
import type { ForecastData, ForecastRun, Point } from "../types";

vi.mock("../App", () => ({
  useAuth: () => ({ canAnalyze: true, isAdmin: true }),
}));
vi.mock("../charts", () => ({
  ForecastChart: () => <div>预测图测试替身</div>,
}));

// Explicitly synthetic HTTP fixtures for UI state transitions, not ocean evidence.
const point: Point = {
  id: 7,
  name: "合成状态测试网格",
  code: "synthetic-state-7",
  latitude: 20,
  longitude: 120,
  area_id: 1,
  is_active: true,
  latest_date: "2024-12-31",
  latest_sst: null,
  latest_anomaly: null,
};
const forecastRun = (id: number, status: string): ForecastRun => ({
  id,
  point_id: point.id,
  point_name: point.name,
  model_name: "persistence",
  status,
  trained_until: "2024-12-31",
  metrics: {},
  created_at: "2025-01-01T00:00:00Z",
});
const importRun = {
  id: 41,
  source_id: 1,
  status: "running",
  start_date: "2024-01-01",
  end_date: "2024-12-31",
  bounds: { west: 105, east: 135, south: 5, north: 40 },
  stride: 8,
  started_at: "2025-01-01T00:00:00Z",
  finished_at: null as string | null,
  records_imported: 0,
  records_skipped: 0,
  error_message: null as string | null,
  provenance: { fixture: "synthetic state metadata" },
};
const importPage = (items = [importRun]) => ({
  items,
  total: items.length,
  page: 1,
  page_size: 20,
});
const respond = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
function mount(page: "forecasts" | "sources") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      {page === "forecasts" ? <ForecastsPage /> : <SourcesPage />}
    </QueryClientProvider>,
  );
  return client;
}
function forecastFetch(
  getData: () => ForecastData,
  submit: () => Promise<Response>,
) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const path = String(input).replace("/api/v1", "");
    if (path === "/forecasts/run") return submit();
    if (path.startsWith("/forecasts")) return respond(getData());
    if (path === "/points/7/series") return respond({ point, items: [] });
    if (path.startsWith("/points?"))
      return respond({ items: [point], total: 1, page: 1, page_size: 100 });
    return respond({ detail: `Unexpected synthetic request: ${path}` }, 404);
  });
}

describe("Forecast status boundaries (synthetic HTTP fixtures)", () => {
  it("waits for the API and follows pending work through to a confirmed completion", async () => {
    let data: ForecastData = { runs: [], items: [] };
    let finishRequest!: (value: Response) => void;
    const request = forecastFetch(
      () => data,
      () =>
        new Promise<Response>((resolve) => {
          finishRequest = resolve;
        }),
    );
    const client = mount("forecasts");
    const runButton = await screen.findByRole("button", { name: "运行预测" });
    await waitFor(() => expect(runButton).toBeEnabled());
    await waitFor(() =>
      expect(screen.getByText("最新资料日").parentElement).toHaveTextContent(
        point.latest_date!,
      ),
    );
    fireEvent.click(runButton);
    expect(screen.getByRole("button", { name: "请求处理中…" })).toBeDisabled();
    expect(screen.getByRole("combobox", { name: "分析网格" })).toBeDisabled();
    data = { runs: [forecastRun(22, "pending")], items: [] };
    await act(async () =>
      finishRequest(respond({ run_id: 22, status: "pending" })),
    );
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "等待预测任务完成" }),
      ).toBeDisabled(),
    );
    expect(screen.queryByText(/预测运行 #22 已完成/)).not.toBeInTheDocument();
    expect(screen.queryByText("选定模型测试 MAE")).not.toBeInTheDocument();
    expect(
      request.mock.calls.filter(([input]) =>
        String(input).endsWith("/forecasts/run"),
      ),
    ).toHaveLength(1);
    data = { runs: [forecastRun(22, "completed")], items: [] };
    await act(async () => {
      client.setQueryData(["forecasts", "7"], data);
    });
    expect(await screen.findByText(/预测运行 #22 已完成/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "运行预测" })).toBeEnabled();
  });

  it("selects a failed run instead of presenting the older successful run as its result", async () => {
    const oldRun = forecastRun(20, "completed");
    let data: ForecastData = { runs: [oldRun], items: [] };
    forecastFetch(
      () => data,
      async () => {
        data = {
          runs: [
            {
              ...forecastRun(23, "failed"),
              error_message: "合成失败原因",
            } as ForecastRun,
            oldRun,
          ],
          items: [],
        };
        return respond({
          run_id: 23,
          status: "failed",
          error_message: "合成失败原因",
        });
      },
    );
    mount("forecasts");
    await screen.findByText("选定模型测试 MAE");
    fireEvent.click(screen.getByRole("button", { name: "运行预测" }));
    expect(await screen.findByText("本次预测未完成")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("合成失败原因");
    expect(screen.queryByText("选定模型测试 MAE")).not.toBeInTheDocument();
    expect(screen.queryByText(/预测运行 #23 已完成/)).not.toBeInTheDocument();
  });

  it("reports an unrecognized service status without claiming success", async () => {
    let data: ForecastData = { runs: [], items: [] };
    forecastFetch(
      () => data,
      async () => {
        data = { runs: [forecastRun(24, "needs_review")], items: [] };
        return respond({ run_id: 24, status: "needs_review" });
      },
    );
    mount("forecasts");
    const button = await screen.findByRole("button", { name: "运行预测" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(
      await screen.findByText(/尚未确认完成，请刷新运行记录核实/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/预测运行 #24 已完成/)).not.toBeInTheDocument();
  });
});

describe("Import detail refresh boundaries (synthetic HTTP fixtures)", () => {
  it("updates an open detail from refreshed query data and preserves its latest version when omitted", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input);
      if (path.endsWith("/data/sources")) return respond([]);
      if (path.includes("/data/imports?")) return respond(importPage());
      return respond({ detail: "Unexpected synthetic request" }, 404);
    });
    const client = mount("sources");
    fireEvent.click(await screen.findByRole("button", { name: "溯源" }));
    const dialog = screen.getByRole("dialog");
    expect(
      within(dialog).getByText(/详情随当前列表每 3 秒更新/),
    ).toBeInTheDocument();
    const completed = {
      ...importRun,
      status: "completed",
      records_imported: 37,
      records_skipped: 5,
      finished_at: "2025-01-01T00:02:00Z",
    };
    await act(async () => {
      client.setQueryData(["imports", 1], importPage([completed]));
    });
    expect(await within(dialog).findByText("37 / 5")).toBeInTheDocument();
    expect(
      within(dialog).getByText(/任务已完成，新增记录/),
    ).toBeInTheDocument();
    await act(async () => {
      client.setQueryData(["imports", 1], importPage([]));
    });
    expect(
      await within(dialog).findByText(/此任务不在当前列表页/),
    ).toBeInTheDocument();
    expect(within(dialog).getByText("37 / 5")).toBeInTheDocument();
  });

  it("surfaces a failed import and its latest error while the detail remains open", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
      String(input).endsWith("/data/sources")
        ? respond([])
        : respond(importPage()),
    );
    const client = mount("sources");
    fireEvent.click(await screen.findByRole("button", { name: "溯源" }));
    await act(async () => {
      client.setQueryData(
        ["imports", 1],
        importPage([
          { ...importRun, status: "failed", error_message: "合成下载失败原因" },
        ]),
      );
    });
    const dialog = screen.getByRole("dialog");
    expect(
      await within(dialog).findByText(/任务未完成，请查看失败原因/),
    ).toBeInTheDocument();
    expect(within(dialog).getByRole("alert")).toHaveTextContent(
      "合成下载失败原因",
    );
  });
});
