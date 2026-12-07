import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import { setToken } from "./api";
import type { Dashboard, Role } from "./types";
vi.mock("./charts", () => ({
  CellMap: () => <div>地理图测试替身</div>,
  TrendChart: () => <div>趋势图测试替身</div>,
  ForecastChart: () => <div>预测图测试替身</div>,
}));
const emptyDashboard: Dashboard = {
  latest_date: null,
  observation_count: 0,
  point_count: 0,
  active_alert_count: 0,
  mean_sst: null,
  mean_anomaly: null,
  source_name: null,
  coverage_start: null,
  coverage_end: null,
  areas: [],
  trend: [],
  points: [],
  recent_alerts: [],
};
function respond(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
function authenticatedFetch(role: Role, extra: Record<string, unknown> = {}) {
  setToken("test-session");
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const path = String(input).replace("/api/v1", "");
    if (path in extra) return respond(extra[path]);
    if (path === "/auth/me")
      return respond({
        id: 1,
        username: "test-user",
        display_name: "测试用户",
        role,
      });
    if (path === "/health")
      return respond({ status: "ok", database: "connected", version: "test" });
    if (path === "/areas") return respond([]);
    if (path === "/dashboard") return respond(emptyDashboard);
    if (path.startsWith("/alerts?"))
      return respond({ items: [], total: 0, page: 1, page_size: 25 });
    if (path === "/alert-rules") return respond([]);
    if (path === "/data/sources") return respond([]);
    if (path === "/data/incremental/status")
      return respond({
        source_id: 1,
        source_code: "synthetic",
        source_name: "Synthetic source",
        initialized: false,
        expected_points: 0,
        latest_observation_date: null,
        target_through: "2026-01-01",
        watermark: null,
        missing_dates: [],
        missing_count: 0,
        status: "uninitialized",
      });
    if (path.startsWith("/data/imports?"))
      return respond({ items: [], total: 0, page: 1, page_size: 20 });
    if (path.startsWith("/ai/history?"))
      return respond({ items: [], total: 0, page: 1, page_size: 15 });
    if (path === "/ai/schema")
      return respond({ views: [], example_questions: [], examples: [] });
    if (path === "/ai/status")
      return respond({
        configured: false,
        provider: "DeepSeek",
        model: "deepseek-chat",
        allowed_views: [],
        max_rows: 200,
      });
    return respond({ detail: "Unexpected test request: " + path }, 404);
  });
}
function mount(path = "/") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
describe("Primary user workflows (explicitly synthetic HTTP fixtures)", () => {
  it("accepts a real-shaped login and preserves empty dataset semantics", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) =>
      String(input).endsWith("/auth/login")
        ? respond({
            access_token: "test-session",
            user: {
              id: 1,
              username: "test-user",
              display_name: "测试用户",
              role: "viewer",
            },
          })
        : String(input).endsWith("/dashboard")
          ? respond(emptyDashboard)
          : String(input).endsWith("/health")
            ? respond({ status: "ok" })
            : respond([]),
    );
    mount();
    fireEvent.change(screen.getByLabelText("用户名"), {
      target: { value: "test-user" },
    });
    fireEvent.change(screen.getByLabelText("密码"), {
      target: { value: "test-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "进入工作空间" }));
    await screen.findByRole("heading", { name: "海域总览" });
    await screen.findByText("尚未导入");
    expect((await screen.findAllByText("—")).length).toBeGreaterThan(0);
    expect(
      screen.queryByRole("link", { name: /系统管理/ }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: /智能问数/ }),
    ).not.toBeInTheDocument();
  });
  it("prevents a viewer from triggering anomaly evaluation or creating rules", async () => {
    authenticatedFetch("viewer");
    mount("/alerts");
    expect(
      await screen.findByRole("button", { name: "运行规则评估" }),
    ).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "监测规则" }));
    expect(screen.getByRole("button", { name: "新建规则" })).toBeDisabled();
  });
  it("keeps imports restricted to administrators", async () => {
    authenticatedFetch("analyst");
    mount("/sources");
    expect(
      await screen.findByRole("button", { name: "导入 NOAA 数据" }),
    ).toBeDisabled();
  });
  it("keeps safe SQL available when DeepSeek is unconfigured, and displays 2D result rows", async () => {
    const request = authenticatedFetch("analyst");
    request.mockImplementation(async (input, init) => {
      const path = String(input);
      if (path.endsWith("/auth/me"))
        return respond({
          id: 1,
          username: "analyst",
          display_name: "分析测试",
          role: "analyst",
        });
      if (path.endsWith("/ai/status"))
        return respond({
          configured: false,
          provider: "DeepSeek",
          model: "deepseek-chat",
          allowed_views: ["v_area_daily"],
          max_rows: 200,
        });
      if (path.endsWith("/ai/query")) {
        expect(init?.body).toContain('"sql"');
        return respond({
          id: 2,
          question: "手动 SQL 查询",
          sql: "SELECT area_name FROM v_area_daily LIMIT 1",
          columns: ["area_name"],
          rows: [["合成测试海域"]],
          row_count: 1,
          elapsed_ms: 2,
          explanation: "仅测试夹具",
          provider: "manual",
          model: null,
          truncated: false,
        });
      }
      if (path.endsWith("/ai/schema"))
        return respond({ views: [], example_questions: [], examples: [] });
      if (path.includes("/ai/history"))
        return respond({ items: [], total: 0, page: 1, page_size: 15 });
      return respond({ status: "ok" });
    });
    mount("/ai");
    expect(
      await screen.findByRole("button", { name: "生成并查询" }),
    ).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "安全 SQL" }));
    const execute = screen.getByRole("button", { name: "执行安全查询" });
    expect(execute).toBeEnabled();
    fireEvent.click(execute);
    expect(await screen.findByText("合成测试海域")).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByText("仅测试夹具")).toBeInTheDocument(),
    );
  });
});
