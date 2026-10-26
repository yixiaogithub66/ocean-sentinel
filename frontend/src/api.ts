export const API_BASE = "/api/v1";
const TOKEN_KEY = "ocean_sentinel_token";
export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export function setToken(token: string | null) {
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
}
export function queryString(
  values: Record<string, string | number | null | undefined>,
): string {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== "" && value != null) params.set(key, String(value));
  });
  return params.size ? `?${params}` : "";
}
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "请求未完成，请重试。";
}
async function request(
  path: string,
  options: RequestInit = {},
): Promise<Response> {
  const token = getToken();
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new Error("无法连接本地 API。请确认后端服务已启动，再重新加载。");
  }
  if (!response.ok) {
    if (response.status === 401 && path !== "/auth/login") {
      setToken(null);
      window.dispatchEvent(new Event("ocean-session-expired"));
    }
    const body: { detail?: unknown } = await response.json().catch(() => ({}));
    const detail = Array.isArray(body.detail)
      ? body.detail
          .map((item: { msg?: string }) => item.msg ?? "输入不合法")
          .join("；")
      : typeof body.detail === "string"
        ? body.detail
        : `请求失败（HTTP ${response.status}）`;
    throw new Error(detail);
  }
  return response;
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await request(path, options);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
export const post = <T>(path: string, body?: unknown) =>
  api<T>(path, {
    method: "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
export const patch = <T>(path: string, body: unknown) =>
  api<T>(path, { method: "PATCH", body: JSON.stringify(body) });
export async function downloadCsv(
  path: string,
  filename: string,
): Promise<void> {
  const response = await request(path);
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
