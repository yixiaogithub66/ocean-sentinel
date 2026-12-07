import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  Clock3,
  FlaskConical,
  Play,
  Target,
  TrendingUp,
} from "../icons";
import { api, post, queryString } from "../api";
import { useAuth } from "../App";
import type {
  ForecastData,
  ForecastEvaluationRun,
  ForecastEvaluationSubmission,
  ForecastEvaluationSummary,
  ForecastGridCell,
  ForecastGridSummary,
  Page,
  Point,
  SeriesRow,
} from "../types";
import {
  Empty,
  ErrorNotice,
  Field,
  Loading,
  Notice,
  PageHeading,
  Panel,
  QueryState,
  Stat,
  Tag,
  dateTime,
  number,
} from "../components";
import { ForecastChart } from "../charts";
import {
  defaultForecastSelection,
  modelLabel,
  type ForecastMetrics,
} from "../forecast";
import "./analysis-refinement.css";

interface ForecastSubmission {
  run_id: number;
  status: string;
  error_message?: string | null;
  job_id?: number;
  pointId: string;
}
const isActiveRun = (status?: string) =>
  status === "pending" || status === "running";
const asRecord = (value: unknown): Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
const optionalNumber = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) ? value : null;
const optionalString = (value: unknown): string | null =>
  typeof value === "string" && value ? value : null;
const optionalStatus = (value: unknown): string =>
  optionalString(value) ?? "unknown";
const countValue = (value: number | null | undefined): string =>
  value == null ? "—" : number(value, 0);
function normalizeEvaluationSummary(
  value: unknown,
): ForecastEvaluationSummary | null {
  const row = asRecord(value);
  if (!Object.keys(row).length) return null;
  return {
    horizon: optionalNumber(row.horizon) ?? undefined,
    unit: optionalString(row.unit) ?? undefined,
    requested_points: optionalNumber(row.requested_points),
    completed_points: optionalNumber(row.completed_points),
    failed_points: optionalNumber(row.failed_points),
    selected_mae_mean: optionalNumber(row.selected_mae_mean),
    baseline_mae_mean: optionalNumber(row.baseline_mae_mean),
    model_mae_mean: optionalNumber(row.model_mae_mean),
    skill_mean: optionalNumber(row.skill_mean),
    selected_mae_min: optionalNumber(row.selected_mae_min),
    selected_mae_max: optionalNumber(row.selected_mae_max),
    aggregation: optionalString(row.aggregation) ?? undefined,
    origin_step_days: optionalNumber(row.origin_step_days) ?? undefined,
    elapsed_seconds: optionalNumber(row.elapsed_seconds),
    worker_processes: optionalNumber(row.worker_processes),
    protocol: optionalString(row.protocol) ?? undefined,
  };
}
function normalizeEvaluationRun(value: unknown): ForecastEvaluationRun | null {
  const row = asRecord(value);
  const id = optionalNumber(row.id);
  if (id == null) return null;
  return {
    id,
    job_id: optionalNumber(row.job_id),
    status: optionalStatus(row.status),
    horizon: optionalNumber(row.horizon),
    requested_points: optionalNumber(row.requested_points),
    completed_points: optionalNumber(row.completed_points),
    failed_points: optionalNumber(row.failed_points),
    summary: normalizeEvaluationSummary(row.summary),
    parameters: Object.keys(asRecord(row.parameters)).length
      ? asRecord(row.parameters)
      : null,
    error_message: optionalString(row.error_message),
    created_at: optionalString(row.created_at),
    finished_at: optionalString(row.finished_at),
    job_status: optionalString(row.job_status),
    job_attempt_count: optionalNumber(row.job_attempt_count),
    job_max_attempts: optionalNumber(row.job_max_attempts),
    job_heartbeat_at: optionalString(row.job_heartbeat_at),
    job_lease_expires_at: optionalString(row.job_lease_expires_at),
  };
}
function normalizeGridCell(value: unknown): ForecastGridCell | null {
  const row = asRecord(value);
  const pointId = optionalNumber(row.point_id);
  if (pointId == null) return null;
  return {
    eval_run_id: optionalNumber(row.eval_run_id) ?? 0,
    point_id: pointId,
    point_name: optionalString(row.point_name) ?? `网格 #${pointId}`,
    point_code: optionalString(row.point_code) ?? "—",
    latitude: optionalNumber(row.latitude) ?? 0,
    longitude: optionalNumber(row.longitude) ?? 0,
    area_id: optionalNumber(row.area_id) ?? 0,
    area_name: optionalString(row.area_name) ?? "—",
    run_status: optionalStatus(row.run_status),
    horizon: optionalNumber(row.horizon) ?? 0,
    run_created_at: optionalString(row.run_created_at),
    run_finished_at: optionalString(row.run_finished_at),
    cell_status: optionalStatus(row.cell_status),
    selected_model: optionalString(row.selected_model),
    trained_until: optionalString(row.trained_until),
    test_origin_count: optionalNumber(row.test_origin_count) ?? 0,
    selected_mae: optionalNumber(row.selected_mae),
    baseline_mae: optionalNumber(row.baseline_mae),
    model_mae: optionalNumber(row.model_mae),
    skill: optionalNumber(row.skill),
    metrics: asRecord(row.metrics),
    error_message: optionalString(row.error_message),
  };
}
function normalizeGridSummary(value: unknown): ForecastGridSummary {
  const row = asRecord(value);
  const cells = Array.isArray(row.cells)
    ? row.cells
        .map(normalizeGridCell)
        .filter((cell): cell is ForecastGridCell => cell !== null)
    : [];
  return { run: normalizeEvaluationRun(row.run), cells };
}

function GridEvaluationPanel({
  canAnalyze,
  selectedPointId,
  onSelectPoint,
}: {
  canAnalyze: boolean;
  selectedPointId: string;
  onSelectPoint: (cell: ForecastGridCell) => void;
}) {
  const [evaluationHorizon, setEvaluationHorizon] = useState("3");
  const [evaluationId, setEvaluationId] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<unknown>(null);
  const client = useQueryClient();
  const evaluation = useQuery({
    queryKey: ["forecast-evaluation", evaluationId ?? "latest"],
    queryFn: async () =>
      normalizeGridSummary(
        await api<unknown>(
          evaluationId
            ? `/forecasts/evaluations/${evaluationId}`
            : "/forecasts/grid-summary",
        ),
      ),
    refetchInterval: (current) =>
      isActiveRun(current.state.data?.run?.status) ? 3000 : false,
  });
  const run = evaluation.data?.run ?? null;
  const summary = run?.summary ?? {};
  const requestedPoints =
    run?.requested_points ?? summary.requested_points ?? null;
  const completedPoints =
    run?.completed_points ?? summary.completed_points ?? null;
  const failedPoints = run?.failed_points ?? summary.failed_points ?? null;
  const aggregateGridLabel =
    requestedPoints != null || completedPoints != null
      ? countValue(requestedPoints ?? completedPoints)
      : "全部活跃";
  const evaluationActive = isActiveRun(run?.status);
  const dataCutoff =
    typeof run?.parameters?.data_cutoff === "string"
      ? run.parameters.data_cutoff
      : null;
  const hasAggregateMetrics =
    summary.selected_mae_mean != null ||
    summary.baseline_mae_mean != null ||
    summary.elapsed_seconds != null;

  async function submitEvaluation() {
    if (submitting || evaluationActive || !canAnalyze) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const result = await post<ForecastEvaluationSubmission>(
        "/forecasts/evaluate",
        { horizon: Number(evaluationHorizon) as 1 | 2 | 3 },
      );
      setEvaluationId(result.eval_run_id);
      await client.invalidateQueries({ queryKey: ["forecast-evaluation"] });
    } catch (error) {
      setSubmitError(error);
      await client.invalidateQueries({ queryKey: ["forecast-evaluation"] });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Panel
      title="全海域回测"
      subtitle="对全部活跃 NOAA 分析格点逐一执行同一滚动起点协议，再汇总逐格误差。"
      action={run ? <Tag value={run.status} /> : undefined}
    >
      <div className="incremental-panel">
        <div className="incremental-actions">
          <Field
            label="全海域回测步长"
            hint="逐格复用单格预测的时间切分与滚动起点回测。"
          >
            <select
              value={evaluationHorizon}
              onChange={(event) => setEvaluationHorizon(event.target.value)}
              disabled={submitting || evaluationActive}
            >
              <option value="1">T + 1 天</option>
              <option value="2">T + 1–2 天</option>
              <option value="3">T + 1–3 天</option>
            </select>
          </Field>
          <button
            type="button"
            className="button primary"
            disabled={!canAnalyze || submitting || evaluationActive}
            title={!canAnalyze ? "需要分析员或管理员权限" : undefined}
            aria-busy={submitting || evaluationActive}
            onClick={() => void submitEvaluation()}
          >
            <Play size={17} aria-hidden="true" />
            {submitting
              ? "正在提交回测…"
              : evaluationActive
                ? "等待回测任务完成"
                : "运行全海域回测"}
          </button>
        </div>
        <Notice tone="warning">
          <strong>
            {aggregateGridLabel} 格点未加权格点均值，不是面积加权海洋均值。
          </strong>{" "}
          统计对象为 NOAA
          网格分析，不是物理观测站；完成与失败格数以本次运行返回为准。
        </Notice>
        {submitError != null && (
          <ErrorNotice error={submitError} retry={submitEvaluation} />
        )}
        <div aria-live="polite">
          {evaluation.isPending ? (
            <Loading text="正在读取最近一次全海域回测" />
          ) : evaluation.isError ? (
            <ErrorNotice error={evaluation.error} retry={evaluation.refetch} />
          ) : !run ? (
            <Empty
              title="暂无全海域回测"
              description="运行后将为每个活跃分析格点保存回测指标；不会用模拟值填充失败格点。"
            />
          ) : (
            <>
              <dl
                className="analysis-context"
                aria-label="全海域回测运行上下文"
              >
                <div>
                  <dt>运行状态</dt>
                  <dd>
                    <span className="mono">#{run.id}</span>{" "}
                    <Tag value={run.status} />
                  </dd>
                  <small>
                    {run.job_id
                      ? `任务 #${run.job_id} · ${run.job_status ?? "—"} · 尝试 ${run.job_attempt_count ?? 0}/${run.job_max_attempts ?? "—"}`
                      : evaluationActive
                        ? "任务状态每 3 秒刷新"
                        : "本次运行已结束"}
                  </small>
                </div>
                <div>
                  <dt>回测范围</dt>
                  <dd>
                    T + 1
                    {run.horizon && run.horizon > 1 ? `–${run.horizon}` : ""} 天
                  </dd>
                  <small>
                    请求 {countValue(requestedPoints)} 个活跃分析格点 · 起点每{" "}
                    {summary.origin_step_days ?? "—"} 天滚动
                  </small>
                </div>
                <div>
                  <dt>完成 / 失败格数</dt>
                  <dd className="mono">
                    {countValue(completedPoints)} / {countValue(failedPoints)}
                  </dd>
                  <small>失败格点不参与误差均值，也不会被静默忽略。</small>
                </div>
                <div>
                  <dt>创建时间</dt>
                  <dd className="mono">{dateTime(run.created_at)}</dd>
                  <small>时间以数据库保存记录为准</small>
                </div>
                <div>
                  <dt>完成时间</dt>
                  <dd className="mono">{dateTime(run.finished_at)}</dd>
                  <small>运行中或排队中显示为 —</small>
                </div>
                <div>
                  <dt>资料截止</dt>
                  <dd className="mono">{dataCutoff ?? "—"}</dd>
                  <small>首次执行时冻结；缺失时不做推测</small>
                </div>
                <div>
                  <dt>汇总口径</dt>
                  <dd>未加权格点均值</dd>
                  <small>不是面积加权海洋均值</small>
                </div>
              </dl>
              {evaluationActive && (
                <Loading
                  text={
                    run.status === "running"
                      ? "全海域回测运行中，每 3 秒刷新进度"
                      : "全海域回测已排队，每 3 秒刷新状态"
                  }
                />
              )}
              {run.status === "failed" && (
                <ErrorNotice
                  error={
                    new Error(
                      run.error_message ||
                        "全海域回测未完成；请查看任务状态后重试。",
                    )
                  }
                  retry={evaluation.refetch}
                />
              )}
              {run.status === "completed" && (
                <Notice tone="success">
                  全海域回测 #{run.id} 已完成，{countValue(completedPoints)}{" "}
                  个格点保存了有效指标。
                </Notice>
              )}
              {run.status === "completed" && (failedPoints ?? 0) > 0 && (
                <Notice tone="warning">
                  {countValue(failedPoints)} 个格点失败；其余格点结果仍有效，
                  失败原因见逐格表。
                </Notice>
              )}
              {run.status === "completed" && !hasAggregateMetrics && (
                <Notice tone="warning">
                  旧响应未包含汇总指标；运行状态仍可用，完整指标请刷新或重新运行后查看。
                </Notice>
              )}
              {(run.status === "completed" || hasAggregateMetrics) && (
                <div className="stat-grid forecast-stats">
                  <Stat
                    label="格点平均 MAE"
                    value={number(summary.selected_mae_mean, 4)}
                    unit="°C"
                    detail="完成格点未加权平均，不是面积加权海洋均值"
                    icon={<Target size={18} aria-hidden="true" />}
                    accent
                  />
                  <Stat
                    label="持续性基线 MAE"
                    value={number(summary.baseline_mae_mean, 4)}
                    unit="°C"
                    detail="与选定模型使用相同回测格点和测试片段"
                    icon={<TrendingUp size={18} aria-hidden="true" />}
                  />
                  <Stat
                    label="平均技巧分"
                    value={
                      summary.skill_mean == null
                        ? "—"
                        : number(summary.skill_mean * 100, 1)
                    }
                    unit={summary.skill_mean == null ? undefined : "%"}
                    detail="相对持续性基线，仅统计完成格点"
                    icon={<FlaskConical size={18} aria-hidden="true" />}
                  />
                  <Stat
                    label="回测耗时"
                    value={number(summary.elapsed_seconds, 3)}
                    unit="s"
                    detail={`${summary.worker_processes ?? "—"} 个进程 · 并行处理独立格点`}
                    icon={<Clock3 size={18} aria-hidden="true" />}
                  />
                </div>
              )}
              {evaluation.data.cells.length ? (
                <div className="table-wrap">
                  <table>
                    <caption className="sr-only">
                      全海域回测逐格 MAE 与状态
                    </caption>
                    <thead>
                      <tr>
                        <th>分析格点</th>
                        <th>位置</th>
                        <th>状态</th>
                        <th>选定模型</th>
                        <th>训练截至</th>
                        <th className="numeric">测试评估次数</th>
                        <th className="numeric">选定 MAE</th>
                        <th className="numeric">基线 MAE</th>
                        <th className="numeric">技巧分</th>
                        <th>备注</th>
                      </tr>
                    </thead>
                    <tbody>
                      {evaluation.data.cells.map((cell) => (
                        <tr
                          key={`${cell.eval_run_id}-${cell.point_id}`}
                          className={
                            String(cell.point_id) === selectedPointId
                              ? "selected-row"
                              : ""
                          }
                          onClick={() => onSelectPoint(cell)}
                          title="选择该格点并查看单格预测详情"
                        >
                          <td>
                            <button
                              type="button"
                              className="table-link"
                              aria-label={`选择格点 ${cell.point_name}`}
                              onClick={(event) => {
                                event.stopPropagation();
                                onSelectPoint(cell);
                              }}
                            >
                              {cell.point_name}
                              <ArrowRight size={14} aria-hidden="true" />
                            </button>
                            <span className="table-subline">
                              {cell.point_code} · {cell.area_name}
                            </span>
                          </td>
                          <td className="mono">
                            {number(cell.latitude, 3)},{" "}
                            {number(cell.longitude, 3)}
                          </td>
                          <td>
                            <Tag value={cell.cell_status} />
                          </td>
                          <td>
                            {cell.selected_model
                              ? modelLabel(cell.selected_model)
                              : "—"}
                          </td>
                          <td className="mono">{cell.trained_until ?? "—"}</td>
                          <td className="numeric mono">
                            {countValue(cell.test_origin_count)}
                          </td>
                          <td className="numeric mono cell-strong">
                            {number(cell.selected_mae, 4)}
                          </td>
                          <td className="numeric mono">
                            {number(cell.baseline_mae, 4)}
                          </td>
                          <td className="numeric mono">
                            {cell.skill == null
                              ? "—"
                              : `${number(cell.skill * 100, 1)}%`}
                          </td>
                          <td className="message-cell">
                            {cell.error_message ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : run.status === "completed" ? (
                <Empty
                  title="暂无逐格结果"
                  description="该运行没有返回格点指标；请重新运行后核实任务结果。"
                />
              ) : null}
            </>
          )}
        </div>
      </div>
    </Panel>
  );
}

export default function ForecastsPage() {
  const [pointId, setPointId] = useState("");
  const [search, setSearch] = useState("");
  const [horizon, setHorizon] = useState("3");
  const [runId, setRunId] = useState<number | null>(null);
  const [hideSelectedRun, setHideSelectedRun] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [submission, setSubmission] = useState<ForecastSubmission | null>(null);
  const initialSelectionDone = useRef(false);
  const { canAnalyze } = useAuth();
  const client = useQueryClient();
  const points = useQuery({
    queryKey: ["forecast-points", search],
    queryFn: () =>
      api<Page<Point>>(`/points${queryString({ search, page_size: 100 })}`),
  });
  const recentRuns = useQuery({
    queryKey: ["forecasts", "recent"],
    queryFn: () => api<ForecastData>("/forecasts"),
  });
  const defaultSelection = defaultForecastSelection(
    recentRuns.data?.runs ?? [],
    points.data?.items ?? [],
  );
  useEffect(() => {
    if (initialSelectionDone.current || recentRuns.isPending) return;
    const selection = defaultForecastSelection(
      recentRuns.data?.runs ?? [],
      points.data?.items ?? [],
    );
    if (selection) {
      initialSelectionDone.current = true;
      setPointId(selection.pointId);
      setRunId(selection.runId);
    }
  }, [points.data, recentRuns.data, recentRuns.isPending]);
  const query = useQuery({
    queryKey: ["forecasts", pointId],
    queryFn: () =>
      api<ForecastData>(`/forecasts${queryString({ point_id: pointId })}`),
    enabled: Boolean(pointId),
    refetchInterval: (current) => {
      const runs = current.state.data?.runs ?? [];
      const submitted = runs.find((item) => item.id === submission?.run_id);
      return runs.some((item) => isActiveRun(item.status)) ||
        (submission?.pointId === pointId &&
          isActiveRun(submitted?.status ?? submission.status))
        ? 3000
        : false;
    },
  });
  const series = useQuery({
    queryKey: ["series", Number(pointId)],
    queryFn: () =>
      api<{ point: Point; items: SeriesRow[] }>(`/points/${pointId}/series`),
    enabled: Boolean(pointId),
  });
  const run = hideSelectedRun
    ? undefined
    : runId != null
      ? query.data?.runs.find((item) => item.id === runId)
      : (query.data?.runs.find((item) => item.status === "completed") ??
        query.data?.runs[0]);
  const forecasts =
    run?.status === "completed"
      ? (query.data?.items.filter((item) => item.run_id === run.id) ?? [])
      : [];
  const metrics =
    run?.status === "completed" ? (run.metrics as ForecastMetrics) : undefined;
  const split = metrics?.split;
  const submittedRun = query.data?.runs.find(
    (item) => item.id === submission?.run_id,
  );
  const submittedStatus =
    submission?.pointId === pointId
      ? (submittedRun?.status ?? submission.status)
      : undefined;
  const activeRun = query.data?.runs.find((item) => isActiveRun(item.status));
  const backgroundPending = Boolean(activeRun || isActiveRun(submittedStatus));
  const selectedPoint =
    series.data?.point ??
    points.data?.items.find((point) => String(point.id) === pointId);
  const latestDate =
    series.data?.items.reduce<string | null>(
      (latest, item) =>
        !latest || item.observed_on > latest ? item.observed_on : latest,
      null,
    ) ?? selectedPoint?.latest_date;
  const selectedRunError = (
    run as typeof run & { error_message?: string | null }
  )?.error_message;
  async function runForecast() {
    if (!pointId || running || backgroundPending || !canAnalyze) return;
    setRunning(true);
    setError(null);
    setSubmission(null);
    setHideSelectedRun(true);
    try {
      const result = await post<Omit<ForecastSubmission, "pointId">>(
        "/forecasts/run",
        { point_id: Number(pointId), horizon: Number(horizon) },
      );
      setRunId(result.run_id);
      setSubmission({ ...result, pointId });
      setHideSelectedRun(false);
      await client.invalidateQueries({ queryKey: ["forecasts"] });
    } catch (e) {
      setRunId(null);
      setError(e);
      await client.invalidateQueries({ queryKey: ["forecasts"] });
    } finally {
      setRunning(false);
    }
  }
  function selectGridEvaluationCell(cell: ForecastGridCell) {
    initialSelectionDone.current = true;
    setPointId(String(cell.point_id));
    setRunId(null);
    setHideSelectedRun(false);
    setError(null);
    setSubmission(null);
    document
      .getElementById("single-cell-forecast")
      ?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  }
  return (
    <>
      <PageHeading
        kicker="FORECAST LAB / 预测实验室"
        title="海温预测"
        description="以时间顺序回测验证预测，让模型与持续性基线同台比较。"
        action={
          <span className="pill">
            <FlaskConical size={15} aria-hidden="true" />
            1–3 天统计外推
          </span>
        }
      />
      <GridEvaluationPanel
        canAnalyze={canAnalyze}
        selectedPointId={pointId}
        onSelectPoint={selectGridEvaluationCell}
      />
      <section
        id="single-cell-forecast"
        className="panel analysis-forecast-setup"
        aria-label="预测设置"
      >
        <div className="analysis-setup-heading">
          <h2>选择网格，检验未来海温走势</h2>
          <p>以最后可用资料日为起点，生成所选步长的统计预测与时间回测结果。</p>
        </div>
        <div className="analysis-forecast-controls">
          <Field label="搜索网格">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="名称或代码"
              disabled={running}
            />
          </Field>
          <Field label="分析网格">
            <select
              value={pointId}
              onChange={(e) => {
                initialSelectionDone.current = true;
                setPointId(e.target.value);
                setRunId(null);
                setHideSelectedRun(false);
                setError(null);
                setSubmission(null);
              }}
              aria-busy={points.isPending}
              disabled={running}
            >
              <option value="">选择网格</option>
              {pointId &&
                !points.data?.items.some(
                  (point) => String(point.id) === pointId,
                ) && (
                  <option value={pointId}>
                    {series.data?.point.name ??
                      (defaultSelection?.pointId === pointId
                        ? defaultSelection.pointName
                        : `网格 #${pointId}`)}
                  </option>
                )}
              {points.data?.items.map((point) => (
                <option key={point.id} value={point.id}>
                  {point.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="预测步长">
            <select
              value={horizon}
              onChange={(e) => setHorizon(e.target.value)}
              disabled={running}
            >
              <option value="1">资料日后 1 天</option>
              <option value="2">资料日后 2 天</option>
              <option value="3">资料日后 3 天</option>
            </select>
          </Field>
          <button
            className="button primary"
            disabled={!canAnalyze || !pointId || running || backgroundPending}
            title={!canAnalyze ? "需要分析员或管理员权限" : undefined}
            onClick={() => void runForecast()}
            aria-busy={running || backgroundPending}
          >
            <Play size={17} aria-hidden="true" />
            {running
              ? "请求处理中…"
              : backgroundPending
                ? "等待预测任务完成"
                : "运行预测"}
          </button>
        </div>
        <dl className="analysis-context" aria-label="当前预测上下文">
          <div>
            <dt>分析网格</dt>
            <dd>
              {selectedPoint?.name ??
                (pointId
                  ? defaultSelection?.pointId === pointId
                    ? defaultSelection.pointName
                    : `网格 #${pointId}`
                  : "尚未选择")}
            </dd>
            <small>NOAA 网格分析位置</small>
          </div>
          <div>
            <dt>最新资料日</dt>
            <dd className="mono">{latestDate ?? "—"}</dd>
            <small>
              {pointId && series.isPending
                ? "正在读取该网格资料"
                : latestDate
                  ? "预测起点取最后可用资料日"
                  : "该网格尚无可用日期"}
            </small>
          </div>
          <div>
            <dt>运行状态</dt>
            <dd>
              {running ? (
                "正在等待接口返回"
              ) : activeRun ? (
                <>
                  <span className="mono">#{activeRun.id}</span>{" "}
                  <Tag value={activeRun.status} />
                </>
              ) : submittedStatus ? (
                <>
                  <span className="mono">#{submission?.run_id}</span>{" "}
                  <Tag value={submittedStatus} />
                </>
              ) : run ? (
                <>
                  <span className="mono">#{run.id}</span>{" "}
                  <Tag value={run.status} />
                </>
              ) : error != null ? (
                "本次请求失败"
              ) : (
                "尚未运行"
              )}
            </dd>
            <small>
              {running || backgroundPending
                ? "请等待任务状态更新"
                : !canAnalyze
                  ? "运行预测需要分析员或管理员权限"
                  : error != null
                    ? "请查看错误并重试，历史运行可在下方重新选择"
                    : "每次运行保留独立结果"}
            </small>
            {run?.job_id && (
              <small className="mono">
                任务 #{run.job_id} · {run.job_status ?? "—"} · 尝试{" "}
                {run.job_attempt_count ?? 0}/{run.job_max_attempts ?? "—"} ·
                心跳 {dateTime(run.job_heartbeat_at)}
              </small>
            )}
          </div>
        </dl>
      </section>
      <Notice tone="warning">
        预测日期可能属于历史时段；至少需要最近连续 270
        天数据。结果为统计外推，请结合实际资料日期解读。
      </Notice>
      {points.isError && (
        <ErrorNotice error={points.error} retry={points.refetch} />
      )}
      {error != null && <ErrorNotice error={error} />}
      {submittedStatus === "completed" && (
        <Notice tone="success">
          预测运行 #{submission?.run_id}{" "}
          已完成。评估指标以该运行保存的结果为准。
        </Notice>
      )}
      {submittedStatus === "failed" && (
        <ErrorNotice
          error={
            new Error(
              submission?.error_message ||
                selectedRunError ||
                `预测运行 #${submission?.run_id} 失败，请查看运行记录后重试。`,
            )
          }
        />
      )}
      {submittedStatus &&
        !["completed", "failed", "running", "pending"].includes(
          submittedStatus,
        ) && (
          <Notice tone="warning">
            预测运行 #{submission?.run_id} 返回状态“{submittedStatus}
            ”。尚未确认完成，请刷新运行记录核实。
          </Notice>
        )}
      {(running || backgroundPending) && (
        <Loading
          text={
            running
              ? "正在请求训练与回测，请等待接口返回"
              : "预测任务尚未完成，每 3 秒读取运行状态"
          }
        />
      )}
      {!pointId ? (
        <Panel>
          {!initialSelectionDone.current &&
          (recentRuns.isPending || points.isPending) ? (
            <Loading text="正在读取最近预测记录" />
          ) : (
            <Empty
              title="选择一个分析网格"
              description="导入海温历史数据后，可为选定网格运行预测。"
            />
          )}
        </Panel>
      ) : (
        <QueryState query={query}>
          {run && metrics && (
            <div className="stat-grid forecast-stats">
              <Stat
                label="选定模型测试 MAE"
                value={number(metrics.selected_mae, 4)}
                unit="°C"
                detail="各预测步长的测试 MAE 等权平均"
                icon={<Target size={18} aria-hidden="true" />}
                accent
              />
              <Stat
                label="持续性基线 MAE"
                value={number(metrics.baseline_mae, 4)}
                unit="°C"
                detail="用起点海温预测未来 · 同一测试集"
                icon={<TrendingUp size={18} aria-hidden="true" />}
              />
              <Stat
                label="候选模型 MAE"
                value={number(metrics.model_mae, 4)}
                unit="°C"
                detail="梯度提升候选模型 · 同一测试集"
                icon={<FlaskConical size={18} aria-hidden="true" />}
              />
              <Stat
                label="数据截止日期"
                value={run.trained_until ?? "—"}
                detail="预测日期基于最后可用资料日"
                icon={<Clock3 size={18} aria-hidden="true" />}
              />
            </div>
          )}
          <div className="forecast-grid">
            <Panel
              title="历史与预测"
              subtitle={
                run
                  ? `运行 #${run.id} · ${modelLabel(run.model_name)} · 训练截至 ${run.trained_until ?? "—"}`
                  : "运行预测后显示历史分析值与预测区间"
              }
              action={run && <Tag value={run.status} />}
            >
              {forecasts.length ? (
                <>
                  <ForecastChart
                    observations={(series.data?.items ?? []).filter(
                      (item) =>
                        !run?.trained_until ||
                        item.observed_on <= run.trained_until,
                    )}
                    forecasts={forecasts}
                  />
                  <div className="table-wrap">
                    <table className="compact-table">
                      <caption className="sr-only">预测数值与经验区间</caption>
                      <thead>
                        <tr>
                          <th>目标日期</th>
                          <th>步长</th>
                          <th className="numeric">预测 / °C</th>
                          <th className="numeric">经验区间 / °C</th>
                        </tr>
                      </thead>
                      <tbody>
                        {forecasts.map((item) => (
                          <tr key={`${item.run_id}-${item.horizon}`}>
                            <td className="mono">{item.target_date}</td>
                            <td>T + {item.horizon}</td>
                            <td className="numeric mono cell-strong">
                              {number(item.predicted_sst, 4)}
                            </td>
                            <td className="numeric mono">
                              [{number(item.lower_bound, 4)},{" "}
                              {number(item.upper_bound, 4)}]
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : isActiveRun(run?.status) ||
                (submission?.run_id === runId &&
                  isActiveRun(submittedStatus)) ? (
                <Loading text="正在等待该运行的预测结果" />
              ) : run?.status === "failed" ? (
                <Empty
                  title="本次预测未完成"
                  description={
                    selectedRunError ||
                    "请检查数据范围后重新运行；失败运行不提供有效预测结果。"
                  }
                />
              ) : error != null ? (
                <Empty
                  title="本次预测未完成"
                  description="请查看上方错误；历史运行仍可在下方列表中重新选择。"
                />
              ) : (
                <Empty
                  title="尚无预测结果"
                  description="选择网格并运行预测；数据不足或计算失败会显示具体原因。"
                />
              )}
              {series.isError && (
                <ErrorNotice error={series.error} retry={series.refetch} />
              )}
            </Panel>
            <Panel title="评估方法" subtitle="先划分时间，再选择模型">
              <div className="protocol-steps">
                <div>
                  <span>01</span>
                  <div>
                    <strong>训练集 · 前 60%</strong>
                    <p className="mono">
                      {split
                        ? `${split.train_start} → ${split.train_end}`
                        : "等待运行结果"}
                    </p>
                  </div>
                </div>
                <div>
                  <span>02</span>
                  <div>
                    <strong>验证集 · 中间 20%</strong>
                    <p className="mono">
                      {split
                        ? `${split.validation_start} → ${split.validation_end}`
                        : "等待运行结果"}
                    </p>
                    <small>选择低 MAE 模型，校准经验区间</small>
                  </div>
                </div>
                <div>
                  <span>03</span>
                  <div>
                    <strong>测试集 · 后 20%</strong>
                    <p className="mono">
                      {split
                        ? `${split.test_start} → ${split.test_end}`
                        : "等待运行结果"}
                    </p>
                    <small>滚动预测起点，仅报告最终性能</small>
                  </div>
                </div>
              </div>
              <div className="protocol-note">
                {split
                  ? `连续日序列 ${split.continuous_days} 天；最近断点之前舍弃 ${split.discarded_days_before_last_gap} 天。`
                  : "训练特征只使用预测起点已知的历史数据。"}
                <br />
                名义区间覆盖率{" "}
                {metrics?.interval_level != null
                  ? `${number(metrics.interval_level * 100, 0)}%`
                  : "尚未返回"}
                ，实际覆盖率以测试结果为准。
              </div>
            </Panel>
          </div>
          {metrics?.per_horizon && (
            <Panel
              title="逐步长测试结果"
              subtitle="同一时间测试块中的 MAE、RMSE 和经验区间覆盖率"
            >
              <div className="table-wrap">
                <table>
                  <caption className="sr-only">逐预测步长的模型比较</caption>
                  <thead>
                    <tr>
                      <th>预测步长</th>
                      <th>选定模型</th>
                      <th className="numeric">基线 MAE</th>
                      <th className="numeric">候选 MAE</th>
                      <th className="numeric">选定 MAE / RMSE</th>
                      <th className="numeric">测试覆盖率</th>
                      <th className="numeric">测试起点数</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(metrics.per_horizon).map(([step, item]) => (
                      <tr key={step}>
                        <td className="mono">T + {step} 天</td>
                        <td>{modelLabel(item.selected_model)}</td>
                        <td className="numeric mono">
                          {number(item.test.persistence.mae, 4)}
                        </td>
                        <td className="numeric mono">
                          {number(item.test.model.mae, 4)}
                        </td>
                        <td className="numeric mono">
                          {number(item.test.selected.mae, 4)} /{" "}
                          {number(item.test.selected.rmse, 4)}
                        </td>
                        <td className="numeric mono">
                          {number(item.test_interval_coverage * 100, 1)}%
                        </td>
                        <td className="numeric mono">
                          {item.test_origin_count}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {metrics.limitations && (
                <div className="data-footnote">{metrics.limitations}</div>
              )}
            </Panel>
          )}
          <Panel
            title="运行历史"
            subtitle="每次预测均保存独立模型、截止日期与评估结果"
          >
            <QueryState
              query={query}
              empty={query.data?.runs.length === 0}
              emptyTitle="暂无预测运行记录"
              emptyDescription="运行记录将在计算开始后持久保存。"
            >
              <div className="table-wrap">
                <table>
                  <caption className="sr-only">历史预测运行</caption>
                  <thead>
                    <tr>
                      <th>运行编号</th>
                      <th>网格</th>
                      <th>模型</th>
                      <th>数据截止</th>
                      <th>创建时间</th>
                      <th>状态</th>
                      <th>结果</th>
                    </tr>
                  </thead>
                  <tbody>
                    {query.data?.runs.map((item) => (
                      <tr
                        key={item.id}
                        className={run?.id === item.id ? "selected-row" : ""}
                      >
                        <td className="mono">#{item.id}</td>
                        <td>{item.point_name}</td>
                        <td>{modelLabel(item.model_name)}</td>
                        <td className="mono">{item.trained_until ?? "—"}</td>
                        <td className="mono">{dateTime(item.created_at)}</td>
                        <td>
                          <Tag value={item.status} />
                        </td>
                        <td>
                          <button
                            className="table-link"
                            onClick={() => {
                              setRunId(item.id);
                              setHideSelectedRun(false);
                            }}
                          >
                            查看
                            <ArrowRight size={14} aria-hidden="true" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </QueryState>
          </Panel>
        </QueryState>
      )}
    </>
  );
}
