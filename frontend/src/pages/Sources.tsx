import { useEffect, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  Database,
  FileClock,
  FileDown,
  Fingerprint,
  RefreshCw,
  UploadCloud,
} from "../icons";
import { api, post } from "../api";
import { useAuth } from "../App";
import type { GenericRow, IncrementalStatus, Page } from "../types";
import {
  ErrorNotice,
  Field,
  Loading,
  Modal,
  Notice,
  PageHeading,
  Pagination,
  Panel,
  QueryState,
  Stat,
  Tag,
  cell,
  dateTime,
  number,
} from "../components";
import "./analysis-refinement.css";
interface Source {
  id: number;
  name: string;
  code: string;
  url: string;
  description: string;
  license: string;
  created_at: string;
}
interface ImportRun {
  id: number;
  source_id: number;
  status: string;
  start_date: string;
  end_date: string;
  bounds: Record<string, number>;
  stride: number;
  started_at: string;
  finished_at: string | null;
  records_imported: number;
  records_skipped: number;
  data_maturity?: string;
  error_message: string | null;
  provenance: GenericRow;
  job_id?: number | null;
  job_status?: string | null;
  job_attempt_count?: number | null;
  job_max_attempts?: number | null;
  job_heartbeat_at?: string | null;
  job_lease_expires_at?: string | null;
}
export default function SourcesPage() {
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [syncPending, setSyncPending] = useState(false);
  const [refetchPending, setRefetchPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState<{
    text: string;
    tone: "info" | "success";
  } | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<ImportRun | null>(null);
  const [refetchDate, setRefetchDate] = useState("");
  const { isAdmin } = useAuth();
  const client = useQueryClient();
  const sources = useQuery({
    queryKey: ["sources"],
    queryFn: () => api<Source[]>("/data/sources"),
  });
  const imports = useQuery({
    queryKey: ["imports", page],
    queryFn: () =>
      api<Page<ImportRun>>(`/data/imports?page=${page}&page_size=20`),
    refetchInterval: (query) =>
      query.state.data?.items.some(
        (run) => run.status === "running" || run.status === "pending",
      )
        ? 3000
        : false,
  });
  const incremental = useQuery({
    queryKey: ["incremental-status"],
    queryFn: () => api<IncrementalStatus>("/data/incremental/status"),
  });
  const currentDetail = imports.data?.items.find(
    (run) => run.id === selectedDetail?.id,
  );
  const detail = currentDetail ?? selectedDetail;
  // Preserve the latest known version if a later list page omits this run.
  useEffect(() => {
    if (currentDetail) setSelectedDetail(currentDetail);
  }, [currentDetail]);
  async function startImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || !isAdmin) return;
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    setMessage(null);
    try {
      const result = await post<{
        id: number;
        status: string;
        job_id?: number;
      }>("/data/import", {
        start_date: form.get("start_date"),
        end_date: form.get("end_date"),
        stride: Number(form.get("stride")),
        bounds: {
          west: Number(form.get("west")),
          east: Number(form.get("east")),
          south: Number(form.get("south")),
          north: Number(form.get("north")),
        },
      });
      if (result.status === "failed") {
        throw new Error(
          `导入任务 #${result.id} 返回失败状态，请查看运行记录。`,
        );
      }
      setMessage({
        tone: result.status === "completed" ? "success" : "info",
        text:
          result.status === "completed"
            ? `导入任务 #${result.id} 已完成，新增与跳过计数请查看运行记录。`
            : result.status === "pending" || result.status === "running"
              ? `导入任务 #${result.id} 已受理。提交时状态为${result.status === "pending" ? "排队中" : "运行中"}，当前状态请查看运行记录。`
              : `导入任务 #${result.id} 返回状态“${result.status}”。尚未确认完成，请刷新运行记录核实。`,
      });
      setOpen(false);
      setPage(1);
      await client.invalidateQueries({ queryKey: ["imports"] });
      await client.invalidateQueries({ queryKey: ["incremental-status"] });
    } catch (e) {
      setError(e);
      await client.invalidateQueries({ queryKey: ["imports"] });
    } finally {
      setPending(false);
    }
  }
  async function startIncrementalSync() {
    if (syncPending || !isAdmin) return;
    setSyncPending(true);
    setError(null);
    setMessage(null);
    try {
      const result = await post<{
        status: string;
        run_id?: number;
        job_id?: number;
        missing_dates?: string[];
      }>("/data/incremental/sync", {
        through_date: incremental.data?.target_through,
      });
      if (result.status === "up_to_date") {
        setMessage({
          tone: "success",
          text: "水位已覆盖截至目标日的完整日期。",
        });
      } else if (result.job_id) {
        setMessage({
          tone: "info",
          text: `增量任务 #${result.job_id} 已受理，待处理 ${result.missing_dates?.length ?? 0} 个日期。`,
        });
      } else {
        throw new Error("接口未返回增量任务编号，状态未确认。");
      }
      await client.invalidateQueries({ queryKey: ["imports"] });
      await client.invalidateQueries({ queryKey: ["incremental-status"] });
    } catch (e) {
      setError(e);
    } finally {
      setSyncPending(false);
    }
  }
  async function startRefetch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (refetchPending || !isAdmin || !refetchDate) return;
    setRefetchPending(true);
    setError(null);
    setMessage(null);
    try {
      const result = await post<{
        status: string;
        job_id: number;
        run_id: number;
      }>("/data/incremental/refetch", { target_date: refetchDate });
      setMessage({
        tone: "info",
        text: `日期 ${refetchDate} 的复核任务 #${result.job_id} 已受理。`,
      });
      await client.invalidateQueries({ queryKey: ["imports"] });
      await client.invalidateQueries({ queryKey: ["incremental-status"] });
    } catch (e) {
      setError(e);
    } finally {
      setRefetchPending(false);
    }
  }
  const activeRuns = imports.data?.items.filter(
    (run) => run.status === "running" || run.status === "pending",
  ).length;
  return (
    <>
      <PageHeading
        kicker="DATA PROVENANCE / 数据溯源"
        title="数据管理"
        description="连接公开海洋产品，保留每一次导入的范围、状态与来源证据。"
        action={
          <button
            className="button primary"
            disabled={!isAdmin || pending}
            title={!isAdmin ? "需要管理员权限" : undefined}
            aria-busy={pending}
            onClick={() => {
              setError(null);
              setOpen(true);
            }}
          >
            <UploadCloud size={17} aria-hidden="true" />
            {pending ? "正在提交导入任务…" : "导入 NOAA 数据"}
          </button>
        }
      />
      {message && <Notice tone={message.tone}>{message.text}</Notice>}
      {error != null && !open && <ErrorNotice error={error} />}
      {pending && !open && (
        <Loading text="正在提交导入任务，关闭窗口不会取消此次提交" />
      )}
      <div className="source-summary analysis-source-summary">
        <div className="source-product">
          <span className="source-logo">
            <WavesLogo />
          </span>
          <div>
            <span className="eyebrow">PRIMARY DATA PRODUCT</span>
            <h2>
              NOAA OISST <span>v2.1</span>
            </h2>
            <p>每日海表温度网格分析，保留来源与导入证据。</p>
          </div>
          <a
            href="https://www.ncei.noaa.gov/products/optimum-interpolation-sst"
            target="_blank"
            rel="noreferrer"
            className="button secondary small"
          >
            产品文档
            <ArrowUpRight size={15} aria-hidden="true" />
          </a>
        </div>
        <div className="source-product-specs">
          <div>
            <span>空间分辨率</span>
            <strong className="mono">0.25° × 0.25°</strong>
          </div>
          <div>
            <span>时间分辨率</span>
            <strong>每日</strong>
          </div>
          <div>
            <span>数据类型</span>
            <strong>网格分析产品</strong>
          </div>
          <div>
            <span>温度单位</span>
            <strong className="mono">°C</strong>
          </div>
        </div>
      </div>
      <div className="stat-grid source-stats">
        <Stat
          label="已登记数据源"
          value={number(sources.data?.length, 0)}
          unit="个"
          detail="公开产品及其来源元数据"
          icon={<Database size={18} aria-hidden="true" />}
        />
        <Stat
          label="导入任务记录"
          value={number(imports.data?.total, 0)}
          unit="次"
          detail="含成功、失败与运行中的记录"
          icon={<FileClock size={18} aria-hidden="true" />}
        />
        <Stat
          label="当前页运行任务"
          value={number(activeRuns, 0)}
          unit="个"
          detail="有任务运行时每 3 秒刷新状态"
          icon={<RefreshCw size={18} aria-hidden="true" />}
        />
        <Stat
          label="数据质量约束"
          value="幂等"
          detail="网格、日期、来源的唯一性约束"
          icon={<Fingerprint size={18} aria-hidden="true" />}
        />
      </div>
      <Panel
        title="增量水位"
        subtitle="只在水位之后缺少完整网格集合的日期进入同步任务；失败不会推进水位。"
        action={
          <button
            className="button secondary small"
            onClick={() => void incremental.refetch()}
            disabled={incremental.isFetching}
            aria-busy={incremental.isFetching}
          >
            <RefreshCw size={15} aria-hidden="true" />
            {incremental.isFetching ? "正在刷新…" : "刷新水位"}
          </button>
        }
      >
        <QueryState
          query={incremental}
          empty={!incremental.data}
          emptyTitle="尚无水位记录"
          emptyDescription="完成一次基准导入后，系统会建立来源水位。"
        >
          {incremental.data && (
            <div className="incremental-panel">
              {!incremental.data.initialized ? (
                <Notice tone="warning">
                  尚未建立完整基准水位。请先导入历史区间，系统不会把未知日期当作已同步。
                </Notice>
              ) : (
                <>
                  <div className="detail-grid">
                    <div>
                      <span>最新完整日</span>
                      <strong className="mono">
                        {incremental.data.watermark?.latest_complete_date ??
                          "—"}
                      </strong>
                    </div>
                    <div>
                      <span>目标截止日</span>
                      <strong className="mono">
                        {incremental.data.target_through}
                      </strong>
                    </div>
                    <div>
                      <span>活动网格</span>
                      <strong>{incremental.data.expected_points} 个</strong>
                    </div>
                    <div>
                      <span>待补日期</span>
                      <strong>{incremental.data.missing_count} 天</strong>
                    </div>
                    <div>
                      <span>final 修订累计</span>
                      <strong>
                        {incremental.data.watermark?.revision_count ?? 0} 条点值
                      </strong>
                    </div>
                    <div>
                      <span>最近尝试</span>
                      <strong className="mono">
                        {incremental.data.watermark?.last_attempted_date ?? "—"}
                      </strong>
                    </div>
                  </div>
                  {incremental.data.watermark?.last_error && (
                    <ErrorNotice
                      error={new Error(incremental.data.watermark.last_error)}
                    />
                  )}
                  {incremental.data.missing_dates.length > 0 && (
                    <p className="muted">
                      待处理日期：{" "}
                      <span className="mono">
                        {incremental.data.missing_dates.slice(0, 8).join("、")}
                        {incremental.data.missing_dates.length > 8
                          ? ` … 共 ${incremental.data.missing_count} 天`
                          : ""}
                      </span>
                    </p>
                  )}
                  <div className="incremental-actions">
                    <button
                      className="button primary"
                      disabled={!isAdmin || syncPending}
                      title={!isAdmin ? "需要管理员权限" : undefined}
                      onClick={() => void startIncrementalSync()}
                    >
                      <RefreshCw size={16} aria-hidden="true" />
                      {syncPending ? "正在创建增量任务…" : "同步缺失日期"}
                    </button>
                    <form
                      className="incremental-refetch"
                      onSubmit={(event) => void startRefetch(event)}
                    >
                      <Field label="单日复核">
                        <input
                          type="date"
                          value={refetchDate}
                          max={new Date().toISOString().slice(0, 10)}
                          onChange={(event) =>
                            setRefetchDate(event.target.value)
                          }
                        />
                      </Field>
                      <button
                        className="button secondary"
                        disabled={!isAdmin || refetchPending || !refetchDate}
                        title={!isAdmin ? "需要管理员权限" : undefined}
                      >
                        {refetchPending ? "正在提交复核…" : "重新拉取该日"}
                      </button>
                    </form>
                  </div>
                </>
              )}
            </div>
          )}
        </QueryState>
      </Panel>
      <Panel title="数据源目录" subtitle="产品身份、授权说明与原始入口">
        <QueryState
          query={sources}
          empty={sources.data?.length === 0}
          emptyTitle="尚未登记数据源"
          emptyDescription="首次真实导入后登记来源元数据。"
        >
          <div className="source-cards">
            {sources.data?.map((source) => (
              <article key={source.id} className="source-card">
                <div className="source-card-heading">
                  <Database size={21} aria-hidden="true" />
                  <div>
                    <h3>{source.name}</h3>
                    <small className="mono">{source.code}</small>
                  </div>
                  <Tag value="info" label="公开数据" />
                </div>
                <p>{source.description}</p>
                <div className="source-card-footer">
                  <span>{source.license || "授权信息以来源页面为准"}</span>
                  {source.url && (
                    <a href={source.url} target="_blank" rel="noreferrer">
                      原始来源
                      <ArrowUpRight size={14} aria-hidden="true" />
                    </a>
                  )}
                </div>
              </article>
            ))}
          </div>
        </QueryState>
      </Panel>
      <Panel
        title="导入运行记录"
        subtitle="增量与重复记录分开计数；失败信息不会隐藏。"
        action={
          <button
            className="button secondary small"
            onClick={() => void imports.refetch()}
            disabled={imports.isFetching}
            aria-busy={imports.isFetching}
          >
            <RefreshCw size={15} aria-hidden="true" />
            {imports.isFetching ? "正在刷新…" : "刷新记录"}
          </button>
        }
      >
        <QueryState
          query={imports}
          empty={imports.data?.items.length === 0}
          emptyTitle="暂无导入任务"
          emptyDescription="管理员可提交指定日期和海域范围的真实 NOAA 数据导入。"
        >
          <div className="table-wrap">
            <table>
              <caption className="sr-only">数据导入任务</caption>
              <thead>
                <tr>
                  <th>任务</th>
                  <th>日期覆盖范围</th>
                  <th>抽样步长</th>
                  <th className="numeric">新增 / 跳过</th>
                  <th>开始时间</th>
                  <th>状态</th>
                  <th>详情</th>
                </tr>
              </thead>
              <tbody>
                {imports.data?.items.map((run) => (
                  <tr key={run.id}>
                    <td className="mono">#{run.id}</td>
                    <td className="mono">
                      {run.start_date}
                      <span className="muted"> → </span>
                      {run.end_date}
                    </td>
                    <td className="mono">stride {run.stride}</td>
                    <td className="numeric mono">
                      {number(run.records_imported, 0)} /{" "}
                      {number(run.records_skipped, 0)}
                    </td>
                    <td className="mono">{dateTime(run.started_at)}</td>
                    <td>
                      <Tag value={run.status} />
                      {run.job_id && (
                        <small className="table-subline mono">
                          任务 #{run.job_id} · {run.data_maturity ?? "final"} ·
                          尝试 {run.job_attempt_count ?? 0}/
                          {run.job_max_attempts ?? "—"}
                        </small>
                      )}
                    </td>
                    <td>
                      <button
                        className="table-link"
                        onClick={() => setSelectedDetail(run)}
                      >
                        溯源
                        <ArrowUpRight size={14} aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            page={page}
            total={imports.data?.total ?? 0}
            pageSize={20}
            onChange={setPage}
          />
        </QueryState>
      </Panel>
      <div className="data-footnote">
        <CheckCircle2 size={15} aria-hidden="true" />
        原始 NOAA 日数据文件的
        URL、校验和与抓取时间随导入记录保存；中断和重试不会以合成海温补齐。
      </div>
      {open && (
        <Modal title="导入 NOAA 真实数据" onClose={() => setOpen(false)} wide>
          <form
            className="form-stack"
            onSubmit={(event) => void startImport(event)}
          >
            <Notice tone="warning">
              将从 NOAA
              公开服务读取指定范围。较长日期范围需要下载多个日文件，任务会在后台执行。请按需选择范围。
            </Notice>
            <div className="form-row">
              <Field label="开始日期">
                <input
                  type="date"
                  name="start_date"
                  defaultValue="2024-01-01"
                  required
                  max={new Date().toISOString().slice(0, 10)}
                />
              </Field>
              <Field label="结束日期">
                <input
                  type="date"
                  name="end_date"
                  defaultValue="2024-12-31"
                  required
                  max={new Date().toISOString().slice(0, 10)}
                />
              </Field>
            </div>
            <div className="bounds-label">
              <CalendarDays size={15} aria-hidden="true" />
              WGS84 空间范围
            </div>
            <div className="form-row">
              <Field label="西边界 / °E">
                <input
                  name="west"
                  type="number"
                  defaultValue={105}
                  min={-180}
                  max={180}
                  step="0.25"
                  required
                />
              </Field>
              <Field label="东边界 / °E">
                <input
                  name="east"
                  type="number"
                  defaultValue={135}
                  min={-180}
                  max={180}
                  step="0.25"
                  required
                />
              </Field>
              <Field label="南边界 / °N">
                <input
                  name="south"
                  type="number"
                  defaultValue={5}
                  min={-90}
                  max={90}
                  step="0.25"
                  required
                />
              </Field>
              <Field label="北边界 / °N">
                <input
                  name="north"
                  type="number"
                  defaultValue={40}
                  min={-90}
                  max={90}
                  step="0.25"
                  required
                />
              </Field>
            </div>
            <Field
              label="网格抽样步长"
              hint="步长 8 表示每 8 个原始网格取一个分析位置；原始产品分辨率仍为 0.25°。"
            >
              <select name="stride" defaultValue="8">
                <option value="4">4 · 更密集</option>
                <option value="8">8 · 标准子集</option>
                <option value="16">16 · 稀疏子集</option>
              </select>
            </Field>
            {error != null && <ErrorNotice error={error} />}
            {pending && (
              <Loading text="正在提交导入任务，等待接口返回任务编号" />
            )}
            <div className="modal-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => setOpen(false)}
                disabled={pending}
              >
                取消
              </button>
              <button
                className="button primary"
                disabled={pending}
                aria-busy={pending}
              >
                <FileDown size={16} aria-hidden="true" />
                {pending ? "正在获取任务编号…" : "提交导入任务"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {detail && (
        <Modal
          title={`导入任务 #${detail.id} · 来源证据`}
          onClose={() => setSelectedDetail(null)}
          wide
        >
          <div className="analysis-detail-status" aria-live="polite">
            <div>
              <span className="eyebrow">导入运行状态</span>
              <Tag value={detail.status} />
            </div>
            <p>
              {!currentDetail
                ? "此任务不在当前列表页，以下保留最近读取的记录。返回所属列表页后可继续刷新状态。"
                : imports.isError
                  ? "刷新失败，以下保留最近读取的记录。请重试后核实任务状态。"
                  : detail.status === "pending" || detail.status === "running"
                    ? "任务仍在处理中，详情随当前列表每 3 秒更新。"
                    : detail.status === "completed"
                      ? "任务已完成，新增记录、重复记录与原始来源如下。"
                      : detail.status === "failed"
                        ? "任务未完成，请查看失败原因与已保留的来源证据。"
                        : "请根据接口返回的运行状态核实任务结果。"}
            </p>
          </div>
          {imports.isError && (
            <ErrorNotice error={imports.error} retry={imports.refetch} />
          )}
          <div className="detail-grid">
            <div>
              <span>运行状态</span>
              <Tag value={detail.status} />
            </div>
            <div>
              <span>覆盖日期</span>
              <strong className="mono">
                {detail.start_date} → {detail.end_date}
              </strong>
            </div>
            <div>
              <span>开始时间</span>
              <strong>{dateTime(detail.started_at)}</strong>
            </div>
            <div>
              <span>结束时间</span>
              <strong>{dateTime(detail.finished_at)}</strong>
            </div>
            <div>
              <span>空间范围</span>
              <strong className="mono">{cell(detail.bounds)}</strong>
            </div>
            <div>
              <span>新增 / 跳过</span>
              <strong>
                {number(detail.records_imported, 0)} /{" "}
                {number(detail.records_skipped, 0)}
              </strong>
            </div>
            <div>
              <span>执行模式</span>
              <strong className="mono">
                {detail.job_id
                  ? `任务 #${detail.job_id} · ${detail.job_status ?? "—"}`
                  : "历史单进程记录"}
              </strong>
            </div>
            {detail.job_id && (
              <div>
                <span>尝试 / 最近心跳</span>
                <strong className="mono">
                  {detail.job_attempt_count ?? 0}/
                  {detail.job_max_attempts ?? "—"} ·{" "}
                  {dateTime(detail.job_heartbeat_at)}
                </strong>
              </div>
            )}
          </div>
          {detail.error_message && (
            <ErrorNotice error={new Error(detail.error_message)} />
          )}
          <h3 className="subheading">原始来源与校验记录</h3>
          <pre className="provenance-code mono">
            {JSON.stringify(detail.provenance, null, 2)}
          </pre>
          <div className="modal-actions">
            <button
              className="button secondary"
              onClick={() => setSelectedDetail(null)}
            >
              关闭
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
function WavesLogo() {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <path
        d="M8 24c10-14 14 14 24 0s14 14 24 0M8 39c10-14 14 14 24 0s14 14 24 0"
        fill="none"
        stroke="currentColor"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </svg>
  );
}
