import { useState, type FormEvent } from "react";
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
} from "lucide-react";
import { api, post } from "../api";
import { useAuth } from "../App";
import type { GenericRow, Page } from "../types";
import {
  ErrorNotice,
  Field,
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
  error_message: string | null;
  provenance: GenericRow;
}
export default function SourcesPage() {
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState("");
  const [detail, setDetail] = useState<ImportRun | null>(null);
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
  async function startImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    try {
      const result = await post<{ id: number; status: string }>(
        "/data/import",
        {
          start_date: form.get("start_date"),
          end_date: form.get("end_date"),
          stride: Number(form.get("stride")),
          bounds: {
            west: Number(form.get("west")),
            east: Number(form.get("east")),
            south: Number(form.get("south")),
            north: Number(form.get("north")),
          },
        },
      );
      setMessage(
        `导入任务 #${result.id} 已提交。处理状态会自动更新；网络失败不会生成替代数据。`,
      );
      setOpen(false);
      setPage(1);
      await client.invalidateQueries({ queryKey: ["imports"] });
    } catch (e) {
      setError(e);
    } finally {
      setPending(false);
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
            disabled={!isAdmin}
            title={!isAdmin ? "需要管理员权限" : undefined}
            onClick={() => {
              setError(null);
              setOpen(true);
            }}
          >
            <UploadCloud size={17} aria-hidden="true" />
            导入 NOAA 数据
          </button>
        }
      />
      {message && <Notice tone="success">{message}</Notice>}
      {error != null && !open && <ErrorNotice error={error} />}
      <div className="source-summary">
        <div className="source-product">
          <span className="source-logo">
            <WavesLogo />
          </span>
          <div>
            <span className="eyebrow">PRIMARY DATA PRODUCT</span>
            <h2>
              NOAA OISST <span>v2.1</span>
            </h2>
            <p>高分辨率海表温度最优插值分析</p>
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
          >
            <RefreshCw size={15} aria-hidden="true" />
            刷新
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
                    </td>
                    <td>
                      <button
                        className="table-link"
                        onClick={() => setDetail(run)}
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
            <div className="modal-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => setOpen(false)}
              >
                取消
              </button>
              <button className="button primary" disabled={pending}>
                {pending ? (
                  <RefreshCw className="spin" size={16} aria-hidden="true" />
                ) : (
                  <FileDown size={16} aria-hidden="true" />
                )}
                {pending ? "提交中…" : "提交导入任务"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {detail && (
        <Modal
          title={`导入任务 #${detail.id} · 来源证据`}
          onClose={() => setDetail(null)}
          wide
        >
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
                {detail.records_imported} / {detail.records_skipped}
              </strong>
            </div>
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
              onClick={() => setDetail(null)}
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
