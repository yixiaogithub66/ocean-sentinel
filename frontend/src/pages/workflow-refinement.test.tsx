import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import AIPage from "./AI";
import ObservationsPage from "./Observations";

vi.mock("../App", () => ({
  useAuth: () => ({ isAdmin: false, canAnalyze: true }),
}));
vi.mock("../charts", () => ({
  TrendChart: () => <div>合成图表测试替身</div>,
}));

// All HTTP responses below are explicitly synthetic workflow fixtures.
const exampleQuestion = "合成测试：按海域查看最新分析日期";
const exampleSql = "SELECT area_name FROM v_area_daily LIMIT 1";
const aiStatus = {
  configured: false,
  provider: "DeepSeek",
  model: "deepseek-chat",
  allowed_views: ["v_area_daily"],
  max_rows: 200,
};
function respond(data: unknown) {
  return new Response(JSON.stringify(data), {
    headers: { "Content-Type": "application/json" },
  });
}
function aiResponse(path: string) {
  if (path.endsWith("/ai/status")) return respond(aiStatus);
  if (path.endsWith("/ai/schema")) {
    return respond({
      views: [],
      example_questions: [exampleQuestion],
      examples: [{ question: exampleQuestion, sql: exampleSql }],
    });
  }
  if (path.includes("/ai/history"))
    return respond({ items: [], total: 0, page: 1, page_size: 15 });
  throw new Error(`Unexpected synthetic fixture request: ${path}`);
}
function mount(page: "ai" | "observations", initialEntry = `/${page}`) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialEntry]}>
        {page === "ai" ? <AIPage /> : <ObservationsPage />}
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("AI query recovery and request lifecycle", () => {
  it("keeps an unresolved provider status distinct from an unconfigured provider", async () => {
    let finishStatus!: (response: Response) => void;
    const pendingStatus = new Promise<Response>((resolve) => {
      finishStatus = resolve;
    });
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input);
      return path.endsWith("/ai/status") ? pendingStatus : aiResponse(path);
    });
    mount("ai");
    expect(screen.getByText("正在检查 DeepSeek")).toBeInTheDocument();
    expect(screen.queryByText("DeepSeek 尚未配置")).not.toBeInTheDocument();
    await act(async () => finishStatus(respond(aiStatus)));
    const fallback = await screen.findByRole("button", {
      name: "切换到安全 SQL",
    });
    fireEvent.click(fallback);
    expect(screen.getByRole("textbox", { name: "只读 SQL" })).toHaveFocus();
    expect(screen.getByRole("button", { name: "执行安全查询" })).toBeEnabled();
    expect(
      vi
        .mocked(fetch)
        .mock.calls.filter(([input]) => String(input).endsWith("/ai/query")),
    ).toHaveLength(0);
  });

  it("fills and focuses the active editor from an example without executing a query", async () => {
    const request = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input) => aiResponse(String(input)));
    mount("ai");
    fireEvent.click(
      await screen.findByRole("button", { name: exampleQuestion }),
    );
    expect(screen.getByRole("textbox", { name: "你想了解什么？" })).toHaveValue(
      exampleQuestion,
    );
    expect(
      screen.getByRole("textbox", { name: "你想了解什么？" }),
    ).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "安全 SQL" }));
    fireEvent.click(screen.getByRole("button", { name: exampleQuestion }));
    expect(screen.getByRole("textbox", { name: "只读 SQL" })).toHaveValue(
      exampleSql,
    );
    expect(screen.getByRole("textbox", { name: "只读 SQL" })).toHaveFocus();
    expect(
      request.mock.calls.some(([input]) => String(input).endsWith("/ai/query")),
    ).toBe(false);
  });

  it("freezes query controls while pending and guards repeated form submission", async () => {
    let finishQuery!: (response: Response) => void;
    const pendingQuery = new Promise<Response>((resolve) => {
      finishQuery = resolve;
    });
    const request = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input) => {
        const path = String(input);
        return path.endsWith("/ai/query") ? pendingQuery : aiResponse(path);
      });
    mount("ai");
    fireEvent.click(
      await screen.findByRole("button", { name: "切换到安全 SQL" }),
    );
    const execute = screen.getByRole("button", { name: "执行安全查询" });
    const form = execute.closest("form")!;
    fireEvent.click(execute);
    fireEvent.submit(form);
    expect(screen.getByRole("button", { name: "自然语言" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "查询历史" })).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "只读 SQL" })).toBeDisabled();
    expect(screen.getByText(/正在执行只读查询/)).toBeInTheDocument();
    expect(
      request.mock.calls.filter(([input]) =>
        String(input).endsWith("/ai/query"),
      ),
    ).toHaveLength(1);
    await act(async () =>
      finishQuery(
        respond({
          id: 99,
          question: "手动 SQL 查询",
          sql: exampleSql,
          columns: ["area_name"],
          rows: [["合成结果海域"]],
          row_count: 1,
          elapsed_ms: 3,
          explanation: "合成测试结果",
          provider: "manual",
          model: null,
          truncated: false,
        }),
      ),
    );
    expect(await screen.findByText("合成结果海域")).toBeInTheDocument();
    expect(screen.getByText("查询已完成，返回 1 行。")).toBeInTheDocument();
    expect(screen.getByText(/1 行 · 耗时 3 ms · 手动 SQL/)).toBeInTheDocument();
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "执行安全查询" }),
      ).toBeEnabled(),
    );
  });
});

function observationRequests() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const path = String(input);
    if (path.endsWith("/areas"))
      return respond([
        {
          id: 2,
          name: "合成测试海域",
          code: "synthetic",
          description: "测试元数据",
        },
      ]);
    if (path.includes("/observations?") || path.includes("/points?"))
      return respond({ items: [], total: 0, page: 1, page_size: 25 });
    throw new Error(`Unexpected synthetic fixture request: ${path}`);
  });
}

describe("Observation filter and export scope", () => {
  it("disables CSV export when the current filter exceeds the API row limit", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = String(input);
      if (path.endsWith("/areas"))
        return respond([
          {
            id: 2,
            name: "合成测试海域",
            code: "synthetic",
            description: "测试元数据",
          },
        ]);
      if (path.includes("/observations?"))
        return respond({ items: [], total: 100001, page: 1, page_size: 25 });
      if (path.includes("/points?"))
        return respond({ items: [], total: 0, page: 1, page_size: 25 });
      throw new Error(`Unexpected synthetic fixture request: ${path}`);
    });
    mount("observations", "/observations?point_id=7");
    await screen.findByText("合成测试海域");
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "导出 CSV" })).toBeDisabled(),
    );
    expect(
      screen.getByText(
        "当前筛选超过 100,000 行导出上限，请缩小日期或空间范围后再导出。",
      ),
    ).toBeInTheDocument();
  });

  it("shows observation export only beside observation records and preserves visible filter scope", async () => {
    observationRequests();
    mount("observations", "/observations?point_id=7");
    await screen.findByText("合成测试海域");
    fireEvent.change(screen.getByLabelText("开始日期"), {
      target: { value: "2024-01-01" },
    });
    expect(
      screen.getByRole("button", { name: "导出 CSV" }),
    ).toBeInTheDocument();
    expect(screen.getByText("开始：2024-01-01")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "监测网格目录" }));
    expect(
      screen.queryByRole("button", { name: "导出 CSV" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "清除开始日期筛选" }),
    ).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "海温记录" }));
    expect(screen.getByText("开始：2024-01-01")).toBeInTheDocument();
    expect(screen.getByText("网格 #7")).toBeInTheDocument();
  });

  it("blocks invalid date requests and export, then recovers after clearing one date filter", async () => {
    const request = observationRequests();
    mount("observations", "/observations?point_id=7");
    await screen.findByText("合成测试海域");
    fireEvent.change(screen.getByLabelText("开始日期"), {
      target: { value: "2024-02-01" },
    });
    fireEvent.change(screen.getByLabelText("结束日期"), {
      target: { value: "2024-01-01" },
    });
    expect(screen.getByRole("alert")).toHaveTextContent(
      "开始日期不能晚于结束日期",
    );
    expect(screen.getByRole("button", { name: "导出 CSV" })).toBeDisabled();
    expect(screen.getByLabelText("开始日期")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(
      request.mock.calls.some(([input]) => {
        const path = String(input);
        return (
          path.includes("start_date=2024-02-01") &&
          path.includes("end_date=2024-01-01")
        );
      }),
    ).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "清除开始日期筛选" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByLabelText("开始日期")).toHaveValue("");
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "导出 CSV" })).toBeEnabled(),
    );
    await waitFor(() =>
      expect(
        request.mock.calls.some(([input]) => {
          const path = String(input);
          return (
            path.includes("end_date=2024-01-01") &&
            !path.includes("start_date=")
          );
        }),
      ).toBe(true),
    );
    fireEvent.click(screen.getByRole("button", { name: "重置筛选" }));
    expect(
      screen.queryByRole("button", { name: "清除网格筛选" }),
    ).not.toBeInTheDocument();
    expect(screen.getByLabelText("结束日期")).toHaveValue("");
    expect(
      screen.getByText("全部海域 · 全部日期 · 全部网格"),
    ).toBeInTheDocument();
  });
});
