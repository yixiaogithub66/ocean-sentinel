import {
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useRef,
  type ReactNode,
} from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Database,
  RefreshCw,
  X,
} from "./icons";
import { errorMessage } from "./api";

export const number = (value: unknown, digits = 2): string =>
  value == null || value === "" || !Number.isFinite(Number(value))
    ? "—"
    : Number(value).toLocaleString("zh-CN", {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      });
export const signed = (value: unknown, digits = 2) =>
  value == null
    ? "—"
    : `${Number(value) > 0 ? "+" : ""}${number(value, digits)}`;
export const dateTime = (value: unknown) =>
  typeof value === "string" && value
    ? new Date(value).toLocaleString("zh-CN", { hour12: false })
    : "—";
export function cell(value: unknown): string {
  if (value == null) return "—";
  if (typeof value === "boolean") return value ? "是" : "否";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}
export function PageHeading({
  kicker,
  title,
  description,
  action,
}: {
  kicker: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <header className="page-heading">
      <div className="page-heading-copy">
        <div className="eyebrow">{kicker}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action && <div className="heading-action">{action}</div>}
    </header>
  );
}
export function Panel({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      {title && (
        <div className="panel-heading">
          <div>
            <h2>{title}</h2>
            {subtitle && <p>{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}
export function Empty({
  title = "暂无数据",
  description = "导入真实的 NOAA 数据后，这里将显示分析结果。",
  action,
}: {
  title?: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-icon">
        <Database size={25} aria-hidden="true" />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  );
}
export function Loading({ text = "正在读取数据" }: { text?: string }) {
  return (
    <div
      className="loading-state skeleton-state"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span className="caption-2">{text}…</span>
      <div className="skeleton-grid" aria-hidden="true">
        <div className="skeleton-block" />
        <div className="skeleton-block" />
        <div className="skeleton-block" />
      </div>
      <div className="skeleton-line" aria-hidden="true" />
      <div className="skeleton-line" aria-hidden="true" />
    </div>
  );
}
export function ErrorNotice({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => unknown;
}) {
  return (
    <div className="notice notice-error" role="alert">
      <AlertCircle size={19} aria-hidden="true" />
      <div>
        <strong>请求未完成</strong>
        <p>{errorMessage(error)}</p>
      </div>
      {retry && (
        <button
          type="button"
          className="button small secondary"
          onClick={() => void retry()}
        >
          <RefreshCw size={15} aria-hidden="true" />
          重试
        </button>
      )}
    </div>
  );
}
export function Notice({
  children,
  tone = "info",
}: {
  children: ReactNode;
  tone?: "info" | "warning" | "success";
}) {
  return (
    <div
      className={`notice notice-${tone}`}
      role={tone === "success" ? "status" : undefined}
    >
      {tone === "success" ? (
        <CheckCircle2 size={18} aria-hidden="true" />
      ) : (
        <AlertCircle size={18} aria-hidden="true" />
      )}
      <div>{children}</div>
    </div>
  );
}
export function QueryState({
  query,
  children,
  empty = false,
  emptyTitle,
  emptyDescription,
}: {
  query: {
    isPending: boolean;
    isError: boolean;
    error: unknown;
    refetch: () => unknown;
  };
  children: ReactNode;
  empty?: boolean;
  emptyTitle?: string;
  emptyDescription?: string;
}) {
  if (query.isPending) return <Loading />;
  if (query.isError)
    return <ErrorNotice error={query.error} retry={query.refetch} />;
  if (empty) return <Empty title={emptyTitle} description={emptyDescription} />;
  return children;
}
export function Stat({
  label,
  value,
  unit,
  detail,
  icon,
  accent,
}: {
  label: string;
  value: string;
  unit?: string;
  detail: string;
  icon: ReactNode;
  accent?: boolean;
}) {
  return (
    <article className={`stat-card ${accent ? "stat-accent" : ""}`}>
      <div className="stat-label">
        {label}
        <span className="stat-icon">{icon}</span>
      </div>
      <div className="stat-value mono">
        {value}
        <span>{unit}</span>
      </div>
      <div className="stat-detail">{detail}</div>
    </article>
  );
}
const labels: Record<string, string> = {
  error: "错误",
  blocked: "已拦截",
  admin: "管理员",
  analyst: "分析员",
  viewer: "查看者",
  active: "待确认",
  open: "待确认",
  acknowledged: "已确认",
  resolved: "已解除",
  pending: "排队中",
  running: "运行中",
  completed: "已完成",
  success: "已完成",
  failed: "失败",
  high: "高",
  critical: "严重",
  medium: "中",
  warning: "警告",
  low: "低",
  info: "提示",
  enabled: "已启用",
  disabled: "已停用",
};
export function Tag({ value, label }: { value: string; label?: string }) {
  return (
    <span className={`tag tag-${value}`}>
      {label ?? labels[value] ?? value}
    </span>
  );
}
export function Pagination({
  page,
  total,
  pageSize = 25,
  onChange,
}: {
  page: number;
  total: number;
  pageSize?: number;
  onChange: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="pagination">
      <span>
        {total > 0
          ? `显示 ${((page - 1) * pageSize + 1).toLocaleString("zh-CN")} 至 ${Math.min(page * pageSize, total).toLocaleString("zh-CN")} 条，`
          : ""}
        共 <strong className="mono">{total.toLocaleString("zh-CN")}</strong>{" "}
        条记录
      </span>
      <div>
        <button
          className="button icon secondary"
          aria-label="上一页"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
        >
          <ArrowLeft size={16} />
        </button>
        <span className="mono">
          {page} / {pages}
        </span>
        <button
          className="button icon secondary"
          aria-label="下一页"
          disabled={page >= pages}
          onClick={() => onChange(page + 1)}
        >
          <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
}
export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: ReactNode;
}) {
  const labelId = useId();
  const control =
    isValidElement<{ "aria-labelledby"?: string; "aria-describedby"?: string }>(
      children,
    ) &&
    typeof children.type === "string" &&
    ["input", "select", "textarea"].includes(children.type)
      ? cloneElement(children, {
          "aria-labelledby": labelId,
          "aria-describedby":
            [
              children.props["aria-describedby"],
              hint ? `${labelId}-hint` : null,
            ]
              .filter(Boolean)
              .join(" ") || undefined,
        })
      : children;
  return (
    <label className="field">
      <span id={labelId}>{label}</span>
      {control}
      {hint && <small id={`${labelId}-hint`}>{hint}</small>}
    </label>
  );
}
export function Modal({
  title,
  children,
  onClose,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  useEffect(() => {
    const old = document.activeElement as HTMLElement | null;
    const node = ref.current;
    node
      ?.querySelector<HTMLElement>(
        'button,input,select,textarea,[tabindex="0"]',
      )
      ?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCloseRef.current();
      if (event.key === "Tab" && node) {
        const targets = [
          ...node.querySelectorAll<HTMLElement>(
            'button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),a[href],[tabindex="0"]',
          ),
        ];
        const first = targets[0];
        const last = targets.at(-1);
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
      old?.focus();
    };
  }, []);
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={`modal ${wide ? "modal-wide" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
        ref={ref}
      >
        <header>
          <h2 id="modal-title">{title}</h2>
          <button
            className="button icon secondary"
            onClick={onClose}
            aria-label="关闭弹窗"
          >
            <X size={20} />
          </button>
        </header>
        {children}
      </div>
    </div>
  );
}
export function SectionTabs({
  tabs,
  active,
  onChange,
  label,
}: {
  tabs: { id: string; label: string }[];
  active: string;
  onChange: (id: string) => void;
  label: string;
}) {
  return (
    <div className="section-tabs" role="group" aria-label={label}>
      {tabs.map((tab) => (
        <button
          key={tab.id}
          className={active === tab.id ? "active" : ""}
          aria-pressed={active === tab.id}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
