import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { Dashboard, Observation } from "../types";
import DashboardPage from "./Dashboard";
import ObservationsPage from "./Observations";

const downloadCsvMock = vi.hoisted(() => vi.fn());

vi.mock("../App", () => ({
  useAuth: () => ({ isAdmin: false, canAnalyze: true }),
}));
vi.mock("../charts", () => ({
  CellMap: () => <div>合成地理位置图</div>,
  TrendChart: () => <div>合成趋势图</div>,
}));
vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, downloadCsv: downloadCsvMock };
});

// Every HTTP response in this file is an explicitly synthetic test fixture.
const defaultDashboard: Dashboard = {
  latest_date: "2025-01-01",
  observation_count: 12,
  point_count: 2,
  active_alert_count: 0,
  mean_sst: 20.5,
  mean_anomaly: 0.4,
  source_name: "合成默认来源",
  coverage_start: "2024-01-01",
  coverage_end: "2025-01-01",
  areas: [],
  trend: [{ date: "2025-01-01", sst: 20.5, anomaly: 0.4 }],
  points: [],
  recent_alerts: [],
  spatial_filter: null,
};

const filteredDashboard: Dashboard = {
  ...defaultDashboard,
  observation_count: 3,
  point_count: 1,
  mean_sst: 21.25,
  source_name: "合成空间筛选来源",
  spatial_filter: {
    center_lat: 20.5,
    center_lon: 120.25,
    radius_km: 150,
    distance_method: "ocean_haversine_km; spherical WGS84 mean Earth radius",
  },
};

const legacyFilteredDashboard: Dashboard = { ...filteredDashboard };
delete legacyFilteredDashboard.spatial_filter;
legacyFilteredDashboard.source_name = "合成旧响应来源";

const filteredObservation: Observation = {
  id: 91,
  point_id: 9,
  point_name: "合成空间筛选网格",
  area_name: "合成测试海域",
  observed_on: "2025-01-01",
  sst: 21.25,
  anomaly: 0.5,
  source_id: 1,
  quality_flag: "SYNTHETIC_SPATIAL_FIXTURE",
};

function respond(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function urlFor(input: RequestInfo | URL): URL {
  return new URL(String(input), "http://localhost");
}

function requestedUrls(suffix: string): URL[] {
  return vi
    .mocked(fetch)
    .mock.calls.map(([input]) => urlFor(input))
    .filter((url) => url.pathname.endsWith(suffix));
}

function latestRequestedUrl(suffix: string): URL {
  const urls = requestedUrls(suffix);
  expect(urls.length).toBeGreaterThan(0);
  return urls.at(-1)!;
}

function mountDashboard() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  });
  const view = render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return view;
}

function mountObservations(initialEntry = "/observations") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <ObservationsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function fillSpatialFilter(
  latitude = "20.5",
  longitude = "120.25",
  radius = "150",
) {
  fireEvent.change(screen.getByLabelText(/^中心纬度/), {
    target: { value: latitude },
  });
  fireEvent.change(screen.getByLabelText(/^中心经度/), {
    target: { value: longitude },
  });
  fireEvent.change(screen.getByLabelText(/^半径/), {
    target: { value: radius },
  });
}

function mockDashboard(
  responseFor: (url: URL) => Response | Promise<Response>,
) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = urlFor(input);
    if (url.pathname.endsWith("/areas")) return respond([]);
    if (url.pathname.endsWith("/dashboard")) return responseFor(url);
    throw new Error(`Unexpected synthetic fixture request: ${url.pathname}`);
  });
}

function mockObservations(
  responseFor: (url: URL) => Response | Promise<Response>,
) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = urlFor(input);
    if (url.pathname.endsWith("/areas")) return respond([]);
    if (url.pathname.endsWith("/observations")) return responseFor(url);
    throw new Error(`Unexpected synthetic fixture request: ${url.pathname}`);
  });
}

beforeEach(() => {
  downloadCsvMock.mockReset();
  downloadCsvMock.mockResolvedValue(undefined);
});

describe("Spatial filter user workflows (explicitly synthetic HTTP fixtures)", () => {
  it("keeps the dashboard query unfiltered by default", async () => {
    mockDashboard(() => respond(defaultDashboard));
    mountDashboard();

    await waitFor(() => expect(requestedUrls("/dashboard")).toHaveLength(1));
    expect(await screen.findByText(/合成默认来源/)).toBeInTheDocument();
    expect(requestedUrls("/dashboard")).toHaveLength(1);
    expect(latestRequestedUrl("/dashboard").search).toBe("");
    expect(screen.getByText(/尚未应用空间半径筛选/)).toBeInTheDocument();
    expect(screen.getByText("ocean_haversine_km")).toBeInTheDocument();
  });

  it("rejects an incomplete latitude, longitude and radius triplet without requesting", async () => {
    mockDashboard(() => respond(defaultDashboard));
    mountDashboard();
    await screen.findByText(/合成默认来源/);

    fillSpatialFilter("20.5", "120.25", "");
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "中心纬度、中心经度和半径必须同时填写。",
    );
    expect(requestedUrls("/dashboard")).toHaveLength(1);
  });

  it("validates coordinate and radius ranges before requesting", async () => {
    mockDashboard(() => respond(defaultDashboard));
    mountDashboard();
    await screen.findByText(/合成默认来源/);

    fillSpatialFilter("91", "120.25", "150");
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "中心纬度必须在 -90 至 90 度之间。",
    );

    fireEvent.change(screen.getByLabelText(/^中心纬度/), {
      target: { value: "20.5" },
    });
    fireEvent.change(screen.getByLabelText(/^半径/), {
      target: { value: "20001" },
    });
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "半径必须大于 0 且不超过 20000 公里。",
    );
    expect(requestedUrls("/dashboard")).toHaveLength(1);
  });

  it("requests and renders the selected dashboard radius, including legacy responses without spatial_filter", async () => {
    mockDashboard((url) =>
      respond(
        url.searchParams.has("center_lat")
          ? legacyFilteredDashboard
          : defaultDashboard,
      ),
    );
    mountDashboard();
    await screen.findByText(/合成默认来源/);

    fillSpatialFilter();
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));

    expect(await screen.findByText(/合成旧响应来源/)).toBeInTheDocument();
    const request = latestRequestedUrl("/dashboard");
    expect(request.searchParams.get("center_lat")).toBe("20.5");
    expect(request.searchParams.get("center_lon")).toBe("120.25");
    expect(request.searchParams.get("radius_km")).toBe("150");
    expect(
      screen.getByText(
        /当前空间筛选：中心 20\.5000°，120\.2500° · 半径 150\.0 km/,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("ocean_haversine_km")).toBeInTheDocument();
    expect(screen.getByText(/非 PostGIS/)).toBeInTheDocument();
  });

  it("restores the original dashboard query when the spatial filter is cleared", async () => {
    mockDashboard((url) =>
      respond(
        url.searchParams.has("center_lat")
          ? filteredDashboard
          : defaultDashboard,
      ),
    );
    mountDashboard();
    await screen.findByText(/合成默认来源/);

    fillSpatialFilter();
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));
    await screen.findByText(/合成空间筛选来源/);

    fireEvent.click(screen.getByRole("button", { name: "清除空间筛选" }));

    expect(await screen.findByText(/合成默认来源/)).toBeInTheDocument();
    expect(screen.getByLabelText(/^中心纬度/)).toHaveValue(null);
    expect(screen.getByLabelText(/^中心经度/)).toHaveValue(null);
    expect(screen.getByLabelText(/^半径/)).toHaveValue(null);
    expect(screen.queryByText(/当前空间筛选：/)).not.toBeInTheDocument();
  });

  it("applies the same spatial parameters to observations and resets pagination to page one", async () => {
    mockObservations((url) => {
      if (url.searchParams.has("center_lat")) {
        return respond({
          items: [filteredObservation],
          total: 1,
          page: 1,
          page_size: 25,
        });
      }
      const page = Number(url.searchParams.get("page") ?? "1");
      return respond({
        items: [
          {
            ...filteredObservation,
            id: page,
            point_id: page,
            point_name: page === 2 ? "合成第二页网格" : "合成第一页网格",
          },
        ],
        total: 50,
        page,
        page_size: 25,
      });
    });
    mountObservations();
    await screen.findByText("合成第一页网格");

    fireEvent.click(screen.getByRole("button", { name: "下一页" }));
    await screen.findByText("合成第二页网格");

    fillSpatialFilter();
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));
    await screen.findByText("合成空间筛选网格");

    const request = latestRequestedUrl("/observations");
    expect(request.searchParams.get("center_lat")).toBe("20.5");
    expect(request.searchParams.get("center_lon")).toBe("120.25");
    expect(request.searchParams.get("radius_km")).toBe("150");
    expect(request.searchParams.get("page")).toBe("1");
    expect(
      screen.getByText("空间：中心 20.5000°，120.2500° · 半径 150.0 km"),
    ).toBeInTheDocument();
  });

  it("exports CSV with exactly the same spatial parameters as observations", async () => {
    mockObservations((url) =>
      respond(
        url.searchParams.has("center_lat")
          ? {
              items: [filteredObservation],
              total: 1,
              page: 1,
              page_size: 25,
            }
          : { items: [], total: 0, page: 1, page_size: 25 },
      ),
    );
    mountObservations();
    await waitFor(() => expect(requestedUrls("/observations")).toHaveLength(1));

    fillSpatialFilter();
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));
    await screen.findByText("合成空间筛选网格");
    fireEvent.click(screen.getByRole("button", { name: "导出 CSV" }));

    await waitFor(() => expect(downloadCsvMock).toHaveBeenCalledTimes(1));
    const [exportPath] = downloadCsvMock.mock.calls[0] as [string, string];
    const exportUrl = new URL(exportPath, "http://localhost");
    const observationUrl = latestRequestedUrl("/observations");

    expect(exportUrl.pathname).toBe("/observations/export");
    for (const key of ["center_lat", "center_lon", "radius_km"]) {
      expect(exportUrl.searchParams.get(key)).toBe(
        observationUrl.searchParams.get(key),
      );
    }
    expect(exportUrl.searchParams.has("page")).toBe(false);
    expect(exportUrl.searchParams.has("page_size")).toBe(false);
  });

  it("does not present previous dashboard results when a newly filtered request fails", async () => {
    mockDashboard((url) =>
      url.searchParams.has("center_lat")
        ? respond({ detail: "合成空间查询失败" }, 503)
        : respond(defaultDashboard),
    );
    mountDashboard();
    await screen.findByText(/合成默认来源/);

    fillSpatialFilter();
    fireEvent.click(screen.getByRole("button", { name: "应用空间筛选" }));

    expect(await screen.findByText("合成空间查询失败")).toBeInTheDocument();
    expect(screen.queryByText(/合成默认来源/)).not.toBeInTheDocument();
    expect(
      screen.getByText(
        /当前空间筛选：中心 20\.5000°，120\.2500° · 半径 150\.0 km/,
      ),
    ).toBeInTheDocument();
  });

  it("preserves the existing empty dashboard semantics alongside the filter form", async () => {
    mockDashboard(() =>
      respond({
        ...defaultDashboard,
        latest_date: null,
        observation_count: 0,
        point_count: 0,
        mean_sst: null,
        mean_anomaly: null,
        source_name: null,
        coverage_start: null,
        coverage_end: null,
        trend: [],
      }),
    );
    mountDashboard();

    expect(await screen.findByText("尚未导入")).toBeInTheDocument();
    expect(screen.getByText("尚无海域记录")).toBeInTheDocument();
    expect(screen.getByText("暂无异常记录")).toBeInTheDocument();
    expect(screen.getByText(/尚未应用空间半径筛选/)).toBeInTheDocument();
  });
});
