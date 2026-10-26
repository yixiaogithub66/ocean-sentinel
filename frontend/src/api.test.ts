import { describe, expect, it, vi } from "vitest";
import { api, downloadCsv, getToken, post, queryString, setToken } from "./api";
describe("API boundary", () => {
  it("applies the same authentication and row-bound errors to CSV export", async () => {
    setToken("export-test-token");
    const request = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(
          JSON.stringify({ detail: "导出最多100000条，请缩小海域或日期范围" }),
          { status: 422 },
        ),
      );
    await expect(
      downloadCsv("/observations/export?area_id=2", "test.csv"),
    ).rejects.toThrow("导出最多100000条");
    expect(request).toHaveBeenCalledWith(
      "/api/v1/observations/export?area_id=2",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer export-test-token",
        }),
      }),
    );
  });
  it("preserves zero values while excluding unused filters", () => {
    expect(
      queryString({
        area_id: "",
        point_id: null,
        start_date: "2024-01-01",
        page: 0,
      }),
    ).toBe("?start_date=2024-01-01&page=0");
  });
  it("sends bearer identity and structured JSON to the same-origin API", async () => {
    setToken("test-token");
    const request = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(JSON.stringify({ id: 7 }), { status: 201 }),
      );
    await expect(post("/alert-rules", { threshold: 2 })).resolves.toEqual({
      id: 7,
    });
    expect(request).toHaveBeenCalledWith(
      "/api/v1/alert-rules",
      expect.objectContaining({
        method: "POST",
        body: '{"threshold":2}',
        headers: expect.objectContaining({
          Authorization: "Bearer test-token",
          "Content-Type": "application/json",
        }),
      }),
    );
  });
  it("expires a rejected session and informs the application", async () => {
    setToken("expired");
    const expired = vi.fn();
    window.addEventListener("ocean-session-expired", expired);
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "登录已过期" }), { status: 401 }),
    );
    await expect(api("/auth/me")).rejects.toThrow("登录已过期");
    expect(getToken()).toBeNull();
    expect(expired).toHaveBeenCalledTimes(1);
    window.removeEventListener("ocean-session-expired", expired);
  });
  it("keeps failed-login feedback without broadcasting session expiry", async () => {
    const expired = vi.fn();
    window.addEventListener("ocean-session-expired", expired);
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "用户名或密码错误" }), {
        status: 401,
      }),
    );
    await expect(
      post("/auth/login", { username: "unknown", password: "invalid" }),
    ).rejects.toThrow("用户名或密码错误");
    expect(expired).not.toHaveBeenCalled();
    window.removeEventListener("ocean-session-expired", expired);
  });
  it("shows connectivity failure honestly, without replacement data", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("offline"));
    await expect(api("/dashboard")).rejects.toThrow("无法连接本地 API");
  });
  it("renders server field-validation errors in a readable message", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ detail: [{ msg: "开始日期晚于结束日期" }] }),
        { status: 422 },
      ),
    );
    await expect(api("/data/import")).rejects.toThrow("开始日期晚于结束日期");
  });
});
