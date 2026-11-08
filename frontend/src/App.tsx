import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  NavLink,
  Link,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  ChevronRight,
  Database,
  Gauge,
  Layers3,
  LogOut,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
  UserRound,
  Waves,
  X,
} from "./icons";
import { api, getToken, post, setToken } from "./api";
import type { User } from "./types";
import { ErrorNotice, Field, Loading, Tag } from "./components";
import DashboardPage from "./pages/Dashboard";
import ObservationsPage from "./pages/Observations";
import AlertsPage from "./pages/Alerts";
import ForecastsPage from "./pages/Forecasts";
import AIPage from "./pages/AI";
import SourcesPage from "./pages/Sources";
import AdminPage from "./pages/Admin";

interface AuthContextValue {
  user: User;
  canAnalyze: boolean;
  isAdmin: boolean;
  logout: () => void;
  refreshIdentity: () => Promise<void>;
}
const AuthContext = createContext<AuthContextValue | null>(null);
export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("需要登录");
  return value;
}
function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="brand">
      <span className="brand-icon">
        <Waves size={27} strokeWidth={1.8} aria-hidden="true" />
      </span>
      {!compact && (
        <span>
          <strong>海温智测</strong>
          <small>OCEAN SENTINEL</small>
        </span>
      )}
    </div>
  );
}
function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      const result = await post<{ access_token: string; user: User }>(
        "/auth/login",
        { username, password },
      );
      setToken(result.access_token);
      onLogin(result.user);
    } catch (e) {
      setError(e);
    } finally {
      setPending(false);
    }
  }
  return (
    <main className="login-page">
      <section className="login-art">
        <Logo />
        <div className="ocean-orbit" aria-hidden="true">
          <div />
          <div />
          <div />
          <svg viewBox="0 0 400 400">
            <path d="M30 220Q95 100 160 220T290 220T420 220M-20 260Q45 140 110 260T240 260T370 260M-40 300Q25 180 90 300T220 300T350 300" />
          </svg>
          <span className="orbit-dot" />
        </div>
        <div className="login-art-copy">
          <div className="eyebrow">OBSERVE. UNDERSTAND. ANTICIPATE.</div>
          <h1>
            读懂海洋的
            <br />
            每一度变化。
          </h1>
          <p>
            汇聚真实海温数据，连接空间观测、
            <br />
            异常分析与可解释预测。
          </p>
          <div className="login-source">
            <span />
            NOAA OISST v2.1 · 开放海洋数据
          </div>
        </div>
        <footer>
          本地优先的数据分析工作空间 <span>01 / OCEAN INTELLIGENCE</span>
        </footer>
      </section>
      <section className="login-form-wrap">
        <div className="login-form">
          <div className="login-mobile-logo">
            <Logo />
          </div>
          <span className="pill">
            <ShieldCheck size={14} aria-hidden="true" /> 安全访问工作空间
          </span>
          <h2>欢迎回来</h2>
          <p>登录海温智测，开始今天的海洋数据探索。</p>
          <form onSubmit={(event) => void submit(event)}>
            <Field label="用户名">
              <input
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="输入你的用户名"
                autoFocus
              />
            </Field>
            <Field label="密码">
              <input
                required
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="输入登录密码"
              />
            </Field>
            {error != null && <ErrorNotice error={error} />}
            <button
              className="button primary login-submit"
              disabled={pending}
              aria-busy={pending}
            >
              {pending ? (
                <>
                  正在验证账户…
                  <ShieldCheck size={18} aria-hidden="true" />
                </>
              ) : (
                <>
                  进入工作空间
                  <ArrowRight size={18} aria-hidden="true" />
                </>
              )}
            </button>
          </form>
          <div className="login-help">
            <Database size={16} aria-hidden="true" />
            <p>
              使用本地部署时创建的账户登录。
              <br />
              账户与权限由工作空间管理员管理。
            </p>
          </div>
        </div>
        <footer>
          海温智测 · Ocean Sentinel <span>真实数据 / 严谨分析</span>
        </footer>
      </section>
    </main>
  );
}
const navigation = [
  { path: "/", icon: Gauge, label: "海域总览", english: "Overview", end: true },
  {
    path: "/observations",
    icon: Layers3,
    label: "观测数据",
    english: "Observations",
  },
  { path: "/alerts", icon: Activity, label: "异常监测", english: "Anomalies" },
  {
    path: "/forecasts",
    icon: TrendingUp,
    label: "海温预测",
    english: "Forecasts",
  },
  {
    path: "/ai",
    icon: BrainCircuit,
    label: "智能问数",
    english: "AI Explorer",
  },
  {
    path: "/sources",
    icon: Database,
    label: "数据管理",
    english: "Data sources",
  },
];
function Shell() {
  const { user, isAdmin, canAnalyze, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileViewport, setMobileViewport] = useState(
    () => window.matchMedia("(max-width: 800px)").matches,
  );
  const [refreshing, setRefreshing] = useState(false);
  const sidebarRef = useRef<HTMLElement>(null);
  const menuRef = useRef<HTMLButtonElement>(null);
  const client = useQueryClient();
  const location = useLocation();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: () =>
      api<{ status: string; version: string; database: string }>("/health"),
    refetchInterval: 60_000,
  });
  const current = navigation.find((x) => x.path === location.pathname);
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);
  useEffect(() => {
    const media = window.matchMedia("(max-width: 800px)");
    const change = () => {
      setMobileViewport(media.matches);
      if (!media.matches) setMobileOpen(false);
    };
    media.addEventListener("change", change);
    return () => media.removeEventListener("change", change);
  }, []);
  useEffect(() => {
    if (!mobileOpen) return;
    const node = sidebarRef.current;
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    node?.querySelector<HTMLButtonElement>(".mobile-nav-close")?.focus();
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileOpen(false);
      if (event.key !== "Tab") return;
      const targets = [
        ...(node?.querySelectorAll<HTMLElement>(
          'a[href],button:not(:disabled),[tabindex="0"]',
        ) ?? []),
      ].filter((target) => target.getClientRects().length > 0);
      const first = targets[0];
      const last = targets.at(-1);
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", handleKey);
    return () => {
      document.body.style.overflow = oldOverflow;
      document.removeEventListener("keydown", handleKey);
      menuRef.current?.focus();
    };
  }, [mobileOpen]);
  useEffect(() => {
    const title =
      current?.label ??
      (location.pathname === "/admin" ? "系统管理" : "页面未找到");
    document.title = `${title} · 海温智测`;
  }, [current?.label, location.pathname]);
  useEffect(() => {
    const content = document.getElementById("main-content");
    if (!content) return;
    const observed = new Set<HTMLElement>();
    const measure = (node: HTMLElement) => {
      const scrollable = node.scrollWidth > node.clientWidth + 1;
      node.dataset.scrollable = String(scrollable);
      node.tabIndex = scrollable ? 0 : -1;
      if (scrollable) {
        node.setAttribute("role", "region");
        node.setAttribute(
          "aria-label",
          `${node.querySelector("caption")?.textContent ?? "数据表格"}，可左右滚动查看`,
        );
      } else {
        node.removeAttribute("role");
        node.removeAttribute("aria-label");
      }
    };
    const resize = new ResizeObserver((entries) => {
      entries.forEach((entry) => measure(entry.target as HTMLElement));
    });
    const update = () => {
      content.querySelectorAll<HTMLElement>(".table-wrap").forEach((node) => {
        if (!observed.has(node)) {
          observed.add(node);
          resize.observe(node);
        }
        measure(node);
      });
      observed.forEach((node) => {
        if (!node.isConnected) {
          resize.unobserve(node);
          observed.delete(node);
        }
      });
    };
    const changes = new MutationObserver(update);
    changes.observe(content, { childList: true, subtree: true });
    update();
    return () => {
      changes.disconnect();
      resize.disconnect();
    };
  }, []);
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        跳到主要内容
      </a>
      <aside
        className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}
        ref={sidebarRef}
        id="workspace-navigation"
        inert={mobileViewport && !mobileOpen}
        role={mobileOpen ? "dialog" : undefined}
        aria-modal={mobileOpen ? true : undefined}
        aria-label="工作空间导航"
      >
        <button
          className="button icon ghost mobile-nav-close"
          aria-label="关闭导航"
          onClick={() => setMobileOpen(false)}
        >
          <X size={20} aria-hidden="true" />
        </button>
        <Logo />
        <div className="workspace-label">
          <span /> 本地研究工作空间
        </div>
        <nav aria-label="主导航">
          <div className="nav-section-label">海洋分析</div>
          {navigation
            .filter((item) => item.path !== "/ai" || canAnalyze)
            .map(({ path, icon: Icon, label, english, end }) => (
              <NavLink
                key={path}
                to={path}
                end={end}
                title={label}
                className={({ isActive }) =>
                  `nav-link ${isActive ? "active" : ""}`
                }
              >
                <Icon size={20} strokeWidth={1.7} aria-hidden="true" />
                <span>
                  {label}
                  <small>{english}</small>
                </span>
                <ChevronRight
                  size={14}
                  className="nav-arrow"
                  aria-hidden="true"
                />
              </NavLink>
            ))}
          {isAdmin && (
            <>
              <div className="nav-section-label nav-system">工作空间</div>
              <NavLink
                to="/admin"
                className={({ isActive }) =>
                  `nav-link ${isActive ? "active" : ""}`
                }
                title="系统管理"
              >
                <ShieldCheck size={20} strokeWidth={1.7} aria-hidden="true" />
                <span>
                  系统管理<small>Administration</small>
                </span>
              </NavLink>
            </>
          )}
        </nav>
        <div className="sidebar-data">
          <div className="sidebar-data-icon">
            <Waves size={20} aria-hidden="true" />
          </div>
          <strong>以真实数据为起点</strong>
          <p>
            NOAA OISST v2.1
            <br />
            每日 0.25° 海表温度网格分析
          </p>
          <span className="sidebar-data-note">分析网格 ≠ 实体测站</span>
        </div>
        <div className="sidebar-user">
          <div className="avatar">
            {user.display_name?.slice(0, 1) ||
              user.username.slice(0, 1).toUpperCase()}
          </div>
          <div>
            <strong>{user.display_name || user.username}</strong>
            <Tag value={user.role} />
          </div>
          <button
            className="logout-button"
            onClick={logout}
            aria-label="退出登录"
            title="退出登录"
          >
            <LogOut size={17} />
          </button>
        </div>
      </aside>
      {mobileOpen && (
        <button
          className="sidebar-scrim"
          aria-label="关闭导航遮罩"
          tabIndex={-1}
          onClick={() => setMobileOpen(false)}
        />
      )}
      <div className="workspace" inert={mobileOpen}>
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="button icon secondary mobile-menu"
              aria-label="打开导航"
              aria-expanded={mobileOpen}
              aria-controls="workspace-navigation"
              ref={menuRef}
              onClick={() => setMobileOpen(!mobileOpen)}
            >
              <span className="nav-toggle-line" aria-hidden="true" />
              <span className="nav-toggle-line" aria-hidden="true" />
            </button>
            <span>工作空间</span>
            <ChevronRight size={14} aria-hidden="true" />
            <strong>
              {current?.label ??
                (location.pathname === "/admin" ? "系统管理" : "页面未找到")}
            </strong>
          </div>
          <div className="topbar-actions">
            <span
              className={`connection ${health.isError ? "connection-error" : ""}`}
            >
              <span />
              {health.isPending
                ? "正在连接"
                : health.isError
                  ? "服务连接失败"
                  : "服务已连接"}
            </span>
            <span className="topbar-divider" />
            <button
              className="button ghost"
              aria-label="刷新当前数据"
              title="刷新数据"
              disabled={refreshing}
              aria-busy={refreshing}
              onClick={() => {
                setRefreshing(true);
                void client
                  .invalidateQueries()
                  .finally(() => setRefreshing(false));
              }}
            >
              <RefreshCw size={17} />
              <span className="refresh-label">
                {refreshing ? "正在刷新" : "刷新数据"}
              </span>
            </button>
            <div className="topbar-profile">
              <UserRound size={17} aria-hidden="true" />
              <span>{user.username}</span>
            </div>
          </div>
        </header>
        <main id="main-content" className="main-content" tabIndex={-1}>
          <Outlet />
        </main>
        <footer className="workspace-footer">
          <span>
            OCEAN SENTINEL <span className="footer-dot">/</span> 海温智测
          </span>
          <span>NOAA OISST · 数据分析与研究用途</span>
        </footer>
      </div>
    </div>
  );
}
function AnalystBoundary({ children }: { children: ReactNode }) {
  const { canAnalyze } = useAuth();
  return canAnalyze ? children : <Navigate to="/" replace />;
}
function AdminBoundary({ children }: { children: ReactNode }) {
  const { isAdmin } = useAuth();
  return isAdmin ? children : <Navigate to="/" replace />;
}
function NotFoundPage() {
  return (
    <section className="not-found">
      <span className="eyebrow">404 / OCEAN SENTINEL</span>
      <h1>暂时找不到这个页面</h1>
      <p>这个地址可能已变更。回到海域总览，继续查看真实海温资料。</p>
      <Link to="/" className="button primary">
        返回海域总览
        <ArrowRight size={18} aria-hidden="true" />
      </Link>
    </section>
  );
}
export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [restoring, setRestoring] = useState(Boolean(getToken()));
  const client = useQueryClient();
  useEffect(() => {
    let alive = true;
    if (getToken())
      api<User>("/auth/me")
        .then((result) => {
          if (alive) setUser(result);
        })
        .catch(() => setToken(null))
        .finally(() => {
          if (alive) setRestoring(false);
        });
    const expired = () => {
      setUser(null);
      client.clear();
    };
    window.addEventListener("ocean-session-expired", expired);
    return () => {
      alive = false;
      window.removeEventListener("ocean-session-expired", expired);
    };
  }, [client]);
  if (restoring)
    return (
      <div className="full-loading">
        <Loading text="正在恢复安全会话" />
      </div>
    );
  if (!user) return <Login onLogin={setUser} />;
  const logout = () => {
    setToken(null);
    setUser(null);
    client.clear();
  };
  return (
    <AuthContext.Provider
      value={{
        user,
        canAnalyze: user.role !== "viewer",
        isAdmin: user.role === "admin",
        logout,
        refreshIdentity: async () => {
          setUser(await api<User>("/auth/me"));
        },
      }}
    >
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<DashboardPage />} />
          <Route path="observations" element={<ObservationsPage />} />
          <Route path="alerts" element={<AlertsPage />} />
          <Route path="forecasts" element={<ForecastsPage />} />
          <Route
            path="ai"
            element={
              <AnalystBoundary>
                <AIPage />
              </AnalystBoundary>
            }
          />
          <Route path="sources" element={<SourcesPage />} />
          <Route
            path="admin"
            element={
              <AdminBoundary>
                <AdminPage />
              </AdminBoundary>
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </AuthContext.Provider>
  );
}
