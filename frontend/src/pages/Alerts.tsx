import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Check, Plus, RefreshCw, ShieldCheck } from "../icons";
import { api, patch, post, queryString } from "../api";
import { useAuth } from "../App";
import type {
  Alert,
  ClimatologyBaseline,
  MarineHeatwaveEvaluation,
  MarineHeatwaveEvent,
  MarineHeatwaveEventPage,
  MarineHeatwaveStatusResponse,
  Page,
  Rule,
} from "../types";
import {
  ErrorNotice,
  Field,
  Modal,
  Notice,
  PageHeading,
  Pagination,
  Panel,
  QueryState,
  SectionTabs,
  Tag,
  dateTime,
  number,
} from "../components";

function baselineYears(baseline: ClimatologyBaseline | null): number | null {
  const value = Number(baseline?.baseline_years);
  return Number.isFinite(value) && value > 0 ? Math.trunc(value) : null;
}

function shortHash(value: unknown): string {
  return typeof value === "string" && value.trim()
    ? `${value.trim().slice(0, 12)}…`
    : "—";
}

function eventCoordinates(event: MarineHeatwaveEvent): string {
  const latitude = event.latitude ?? event.coordinates?.latitude;
  const longitude = event.longitude ?? event.coordinates?.longitude;
  if (latitude == null || longitude == null) return "坐标未提供";
  return `${number(Math.abs(latitude), 3)}°${latitude >= 0 ? "N" : "S"}, ${number(Math.abs(longitude), 3)}°${longitude >= 0 ? "E" : "W"}`;
}

function MarineHeatwaveSection({ canAnalyze }: { canAnalyze: boolean }) {
  const [page, setPage] = useState(1);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [evaluating, setEvaluating] = useState(false);
  const [evaluationError, setEvaluationError] = useState<unknown>(null);
  const [success, setSuccess] = useState("");
  const client = useQueryClient();
  const status = useQuery({
    queryKey: ["mhw-status"],
    queryFn: () => api<MarineHeatwaveStatusResponse>("/alerts/mhw/status"),
  });
  const baseline = status.data?.baseline ?? null;
  const years = baselineYears(baseline);
  const baselineId =
    baseline?.id != null && Number.isFinite(Number(baseline.id))
      ? Number(baseline.id)
      : null;
  const standardBaselineReady =
    status.data?.climatology_status === "standard_30y" &&
    status.data.detection_ready === true &&
    baselineId != null &&
    years != null &&
    years >= 30 &&
    baseline?.is_standard_30y === true &&
    typeof baseline.sha256 === "string" &&
    baseline.sha256.trim() !== "" &&
    typeof baseline.source_url === "string" &&
    baseline.source_url.trim() !== "" &&
    typeof status.data.method === "string" &&
    status.data.method.trim() !== "";
  const invalidDateRange =
    Boolean(startDate) && Boolean(endDate) && startDate > endDate;
  const events = useQuery({
    queryKey: ["mhw-events", baselineId, startDate, endDate, page],
    queryFn: () =>
      api<MarineHeatwaveEventPage>(
        `/alerts/mhw${queryString({
          baseline_id: baselineId,
          start_date: startDate,
          end_date: endDate,
          page,
          page_size: 25,
        })}`,
      ),
    enabled:
      status.data?.climatology_status === "standard_30y" &&
      standardBaselineReady &&
      !invalidDateRange,
  });

  async function evaluate() {
    if (evaluating || !standardBaselineReady || baselineId == null) return;
    setEvaluating(true);
    setEvaluationError(null);
    setSuccess("");
    try {
      const result = await post<MarineHeatwaveEvaluation>(
        "/alerts/mhw/evaluate",
        { baseline_id: baselineId },
      );
      await Promise.all([
        client.invalidateQueries({ queryKey: ["mhw-status"] }),
        client.invalidateQueries({ queryKey: ["mhw-events"] }),
        client.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
      if (result.climatology_status !== "standard_30y") {
        setEvaluationError(
          new Error("检测未在标准30年基线上完成；请核对气候态状态后重试。"),
        );
        return;
      }
      const evaluated = Number(result.evaluated_points);
      const created = Number(result.events_created);
      const degraded = Number(result.degraded_points);
      const noObservation = Number(result.no_observation_points);
      const details = [
        Number.isFinite(evaluated)
          ? `评估 ${evaluated.toLocaleString("zh-CN")} 个格点`
          : "评估格点数未返回",
        Number.isFinite(created)
          ? `生成 ${created.toLocaleString("zh-CN")} 条事件`
          : "事件生成数未返回",
      ];
      if (Number.isFinite(degraded) && degraded > 0) {
        details.push(`${degraded} 个格点因资料不完整降级`);
      }
      if (Number.isFinite(noObservation) && noObservation > 0) {
        details.push(`${noObservation} 个格点无观测`);
      }
      setSuccess(`检测完成：${details.join("，")}。`);
    } catch (error) {
      setEvaluationError(error);
    } finally {
      setEvaluating(false);
    }
  }

  function statusContent(data: MarineHeatwaveStatusResponse) {
    if (data.climatology_status === "baseline_unavailable") {
      return (
        <>
          <Notice tone="warning">
            <strong>未导入气候态，不可判定</strong>
            <p>
              当前没有可用于逐日 P90 判定的气候态文件，不能生成海洋热浪事件，
              也不得把该状态解释为零事件。
            </p>
            {data.reason && <p>{data.reason}</p>}
          </Notice>
          <Panel
            title="气候态门槛"
            subtitle="Hobday 检测必须建立在完整、可追溯的长期气候态之上。"
          >
            <div className="detail-grid">
              <div>
                <span>判定状态</span>
                <strong>不可判定</strong>
              </div>
              <div>
                <span>气候态基线</span>
                <strong>未导入</strong>
              </div>
              <div>
                <span>检测方法</span>
                <strong className="mono">{data.method ?? "接口未提供"}</strong>
              </div>
              <div>
                <span>数据口径</span>
                <strong>NOAA 网格分析，不是物理观测站</strong>
              </div>
            </div>
          </Panel>
        </>
      );
    }
    if (data.climatology_status === "short_sample_degraded") {
      const shortYears = baselineYears(data.baseline);
      return (
        <>
          <Notice tone="warning">
            <strong>
              {shortYears == null
                ? "基线年数不足30年，不可判定"
                : `基线仅 ${shortYears} 年，不足 30 年，不可判定`}
            </strong>
            <p>
              短样本气候态已降级，系统不会生成事件，也不会把未判定状态改写为零事件。
            </p>
            {data.reason && <p>{data.reason}</p>}
          </Notice>
          <Panel
            title="气候态基线（降级）"
            subtitle="不足30年的样本不能用于标准 Hobday 事件结论。"
            action={<Tag value="disabled" label="不足30年" />}
          >
            <div className="detail-grid">
              <div>
                <span>基线名称</span>
                <strong>{data.baseline?.name ?? "—"}</strong>
              </div>
              <div>
                <span>基线年数</span>
                <strong>{shortYears == null ? "—" : `${shortYears} 年`}</strong>
              </div>
              <div>
                <span>来源</span>
                <strong>{data.baseline?.source_url ?? "—"}</strong>
              </div>
              <div>
                <span>方法</span>
                <strong className="mono">{data.method ?? "接口未提供"}</strong>
              </div>
            </div>
            <button
              className="button secondary"
              disabled
              title="基线不足30年，禁止生成海洋热浪事件"
            >
              <RefreshCw size={17} aria-hidden="true" />
              运行海洋热浪检测
            </button>
          </Panel>
        </>
      );
    }
    if (data.climatology_status !== "standard_30y") {
      return (
        <Notice tone="warning">
          <strong>无法识别气候态状态，不可判定</strong>
          <p>
            接口返回了未知状态“{String(data.climatology_status ?? "未提供")}”。
            系统不会据此给出零事件结论或运行检测。
          </p>
        </Notice>
      );
    }
    if (!standardBaselineReady || !baseline) {
      return (
        <>
          <Notice tone="warning">
            <strong>气候态响应缺少可核验的30年基线元数据，暂不可判定</strong>
            <p>
              需同时具备基线标识、至少30年、SHA-256、来源和方法，才允许生成事件；
              当前已禁用检测，且不给出零事件结论。
            </p>
          </Notice>
          <Panel
            title="气候态响应"
            subtitle="旧版或字段不完整的响应会安全降级。"
          >
            <div className="detail-grid">
              <div>
                <span>基线年数</span>
                <strong>{years == null ? "—" : `${years} 年`}</strong>
              </div>
              <div>
                <span>SHA-256</span>
                <strong className="mono">{shortHash(baseline?.sha256)}</strong>
              </div>
              <div>
                <span>来源</span>
                <strong>{baseline?.source_url ?? "—"}</strong>
              </div>
              <div>
                <span>方法</span>
                <strong className="mono">{data.method ?? "—"}</strong>
              </div>
            </div>
          </Panel>
        </>
      );
    }

    const totalEvents = Number(data.event_count);
    const currentPage = Math.max(1, Number(events.data?.page) || page);
    const pageSize = Math.max(1, Number(events.data?.page_size) || 25);
    return (
      <>
        {success && <Notice tone="success">{success}</Notice>}
        {evaluationError != null && (
          <ErrorNotice error={evaluationError} retry={() => void evaluate()} />
        )}
        <Panel
          title="标准30年气候态基线"
          subtitle="事件按 Hobday 规则判定：海温高于逐日 P90，至少5个超阈日，允许不超过2日间隔。"
          action={
            <button
              className="button primary"
              disabled={!canAnalyze || evaluating}
              title={
                !canAnalyze
                  ? "需要分析员或管理员权限"
                  : "基于当前30年基线重新生成事件，提交期间不可重复运行"
              }
              onClick={() => void evaluate()}
            >
              <RefreshCw
                size={17}
                className={evaluating ? "spin" : ""}
                aria-hidden="true"
              />
              {evaluating ? "正在检测" : "运行海洋热浪检测"}
            </button>
          }
        >
          <div className="detail-grid">
            <div>
              <span>检测口径</span>
              <Tag value="completed" label="标准30年基线" />
            </div>
            <div>
              <span>基线名称</span>
              <strong>{baseline.name ?? "—"}</strong>
            </div>
            <div>
              <span>基线年数</span>
              <strong>{years} 年</strong>
            </div>
            <div>
              <span>SHA-256 短标识</span>
              <strong className="mono" title={baseline.sha256}>
                {shortHash(baseline.sha256)}
              </strong>
            </div>
            <div>
              <span>来源</span>
              <strong>{baseline.source_url}</strong>
            </div>
            <div>
              <span>方法</span>
              <strong className="mono">{data.method}</strong>
            </div>
            <div>
              <span>基线覆盖</span>
              <strong>
                {number(baseline.point_count, 0)} 个格点 ·{" "}
                {number(baseline.day_count, 0)} 日
              </strong>
            </div>
            <div>
              <span>观测覆盖</span>
              <strong>
                {data.coverage_start ?? "—"} 至 {data.coverage_end ?? "—"} ·{" "}
                {number(data.observation_count, 0)} 条
              </strong>
            </div>
            <div>
              <span>资料截止 / 年龄</span>
              <strong>
                {data.data_cutoff ?? "—"} ·{" "}
                {data.stale_days == null ? "—" : `${data.stale_days} 天`}
              </strong>
            </div>
            <div>
              <span>最近评估</span>
              <strong className="mono">
                {data.last_evaluated_at
                  ? dateTime(data.last_evaluated_at)
                  : "尚未运行"}
              </strong>
            </div>
            <div>
              <span>当前基线事件记录</span>
              <strong>
                {Number.isFinite(totalEvents)
                  ? `${totalEvents.toLocaleString("zh-CN")} 条`
                  : "—"}
              </strong>
            </div>
          </div>
          <div className="filter-explainer">
            <Activity size={17} aria-hidden="true" />
            NOAA OISST 网格分析格点；不是物理观测站。
          </div>
        </Panel>
        {data.stale_days != null && data.stale_days > 0 && (
          <Notice tone="warning">
            <strong>
              观测资料截至 {data.coverage_end}，距今 {data.stale_days} 天。
            </strong>{" "}
            当前 {totalEvents.toLocaleString("zh-CN")} 条事件只覆盖{" "}
            {data.coverage_start} 至 {data.coverage_end}
            的资料窗口；窗口首日事件可能开始于覆盖之前，末日事件可能在覆盖之后仍持续。
          </Notice>
        )}
        <div className="filter-bar">
          <Field label="事件开始日期" hint="保留与所选区间有重叠的事件">
            <input
              type="date"
              value={startDate}
              max={endDate || undefined}
              onChange={(event) => {
                setStartDate(event.target.value);
                setPage(1);
              }}
            />
          </Field>
          <Field label="事件结束日期" hint="与开始日期共同构成重叠筛选区间">
            <input
              type="date"
              value={endDate}
              min={startDate || undefined}
              onChange={(event) => {
                setEndDate(event.target.value);
                setPage(1);
              }}
            />
          </Field>
          <button
            className="button secondary small filter-reset"
            disabled={!startDate && !endDate}
            onClick={() => {
              setStartDate("");
              setEndDate("");
              setPage(1);
            }}
          >
            清除日期筛选
          </button>
        </div>
        {invalidDateRange ? (
          <Notice tone="warning">
            <strong>日期区间无效</strong>
            <p>开始日期不得晚于结束日期。</p>
          </Notice>
        ) : (
          <Panel
            title="海洋热浪事件"
            subtitle="事件区间、持续天数、超阈天数与强度均来自当前标准30年基线的检测记录。"
            action={<span className="micro-label">NOAA 网格分析格点</span>}
          >
            {events.data?.detection_ready === false ? (
              <Notice tone="warning">
                <strong>事件接口返回不可判定状态</strong>
                <p>
                  事件列表响应与气候态状态不一致；本次不给出零事件结论，请刷新后核实。
                </p>
              </Notice>
            ) : (
              <QueryState
                query={events}
                empty={events.data?.items.length === 0}
                emptyTitle={
                  (events.data?.total ?? 0) > 0
                    ? "当前页没有事件"
                    : status.data?.last_evaluated_at
                      ? "本次未检出符合条件的事件"
                      : "尚未运行海洋热浪检测"
                }
                emptyDescription={
                  status.data?.last_evaluated_at
                    ? "标准30年基线口径下没有持久化事件；可调整日期筛选或重新运行检测。"
                    : "当前没有已验证的检测运行记录；请先运行检测，不能把“未运行”解释为“无热浪”。"
                }
              >
                <div className="table-wrap">
                  <table>
                    <caption className="sr-only">海洋热浪事件</caption>
                    <thead>
                      <tr>
                        <th>事件点位 / 海域</th>
                        <th>事件区间</th>
                        <th>持续 / 超阈</th>
                        <th className="numeric">平均强度 / °C</th>
                        <th className="numeric">峰值强度 / °C</th>
                        <th className="numeric">累计强度 / °C·日</th>
                        <th>基线</th>
                      </tr>
                    </thead>
                    <tbody>
                      {events.data?.items.map((event, index) => {
                        const meanIntensity =
                          event.mean_intensity ?? event.intensities?.mean;
                        const maxIntensity =
                          event.max_intensity ?? event.intensities?.max;
                        const cumulativeIntensity =
                          event.cumulative_intensity ??
                          event.intensities?.cumulative;
                        return (
                          <tr
                            key={
                              event.event_id ??
                              event.id ??
                              `${event.point_id}-${event.start_date}-${index}`
                            }
                          >
                            <td>
                              <strong>
                                {event.point_name ??
                                  event.point_code ??
                                  `格点 #${event.point_id ?? "—"}`}
                              </strong>
                              <small className="table-subline">
                                {event.area_name ?? "海域未提供"} ·{" "}
                                {eventCoordinates(event)}
                              </small>
                              <small className="table-subline mono">
                                事件 #{event.event_id ?? event.id ?? "—"}
                              </small>
                            </td>
                            <td>
                              <strong className="mono">
                                {event.start_date ?? "—"} →{" "}
                                {event.end_date ?? "—"}
                              </strong>
                              <small className="table-subline">
                                峰值日 {event.peak_date ?? "—"}
                              </small>
                            </td>
                            <td>
                              <strong className="mono">
                                {number(event.duration_days, 0)} 日
                              </strong>
                              <small className="table-subline">
                                超阈 {number(event.exceedance_days, 0)} 日
                              </small>
                            </td>
                            <td className="numeric mono">
                              {number(meanIntensity)}
                            </td>
                            <td className="numeric mono">
                              {number(maxIntensity)}
                            </td>
                            <td className="numeric mono">
                              {number(cumulativeIntensity)}
                            </td>
                            <td>
                              <Tag
                                value="completed"
                                label={
                                  event.baseline_years == null
                                    ? "标准30年基线"
                                    : `${event.baseline_years} 年基线`
                                }
                              />
                              <small
                                className="table-subline mono"
                                title={event.method ?? data.method ?? undefined}
                              >
                                {event.method?.includes("Hobday")
                                  ? "Hobday P90"
                                  : "方法见页首"}
                              </small>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <Pagination
                  page={currentPage}
                  total={events.data?.total ?? 0}
                  pageSize={pageSize}
                  onChange={setPage}
                />
              </QueryState>
            )}
          </Panel>
        )}
      </>
    );
  }

  return (
    <QueryState query={status}>
      {status.data ? (
        statusContent(status.data)
      ) : (
        <Notice tone="warning">
          <strong>气候态状态响应为空，不可判定</strong>
          <p>系统不会在缺少状态字段时给出零事件结论或运行检测。</p>
        </Notice>
      )}
    </QueryState>
  );
}

export default function AlertsPage() {
  const [tab, setTab] = useState("alerts");
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const [page, setPage] = useState(1);
  const [ruleOpen, setRuleOpen] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [success, setSuccess] = useState("");
  const { canAnalyze, isAdmin } = useAuth();
  const client = useQueryClient();
  const alerts = useQuery({
    queryKey: ["alerts", status, severity, page],
    queryFn: () =>
      api<Page<Alert>>(
        `/alerts${queryString({ status, severity, page, page_size: 25 })}`,
      ),
  });
  const rules = useQuery({
    queryKey: ["alert-rules"],
    queryFn: () => api<Rule[]>("/alert-rules"),
  });
  async function evaluate() {
    setBusy("evaluate");
    setError(null);
    setSuccess("");
    try {
      const result = await post<{ evaluated: number; created: number }>(
        "/alerts/evaluate",
      );
      setSuccess(
        `已评估 ${result.evaluated} 条记录，新生成 ${result.created} 条异常。`,
      );
      await client.invalidateQueries({ queryKey: ["alerts"] });
      await client.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }
  async function acknowledge(id: number) {
    setBusy(String(id));
    setError(null);
    try {
      await post(`/alerts/${id}/acknowledge`);
      await client.invalidateQueries({ queryKey: ["alerts"] });
      await client.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }
  async function toggleRule(rule: Rule) {
    setBusy(`rule-${rule.id}`);
    setError(null);
    try {
      await patch(`/alert-rules/${rule.id}`, { is_active: !rule.is_active });
      await client.invalidateQueries({ queryKey: ["alert-rules"] });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }
  async function saveRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy("save");
    setError(null);
    const data = new FormData(event.currentTarget);
    try {
      await post("/alert-rules", {
        name: data.get("name"),
        metric: data.get("metric"),
        operator: data.get("operator"),
        threshold: Number(data.get("threshold")),
        severity: data.get("severity"),
        is_active: true,
      });
      setRuleOpen(false);
      setSuccess("规则已创建。运行规则评估后生成异常记录。");
      await client.invalidateQueries({ queryKey: ["alert-rules"] });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }
  return (
    <>
      <PageHeading
        kicker="ANOMALY MONITOR / 异常分析"
        title="异常监测"
        description="分别管理静态阈值异常事件与基于逐日 P90 气候态的标准海洋热浪检测。"
        action={
          tab === "mhw" ? undefined : (
            <button
              className="button primary"
              disabled={!canAnalyze || busy === "evaluate"}
              title={!canAnalyze ? "需要分析员或管理员权限" : undefined}
              onClick={() => void evaluate()}
            >
              <RefreshCw
                size={17}
                className={busy === "evaluate" ? "spin" : ""}
                aria-hidden="true"
              />
              {busy === "evaluate" ? "正在评估" : "运行规则评估"}
            </button>
          )
        }
      />
      <Notice>
        静态阈值异常与基于逐日 P90 气候态的 Hobday 热浪是两套物理隔离口径；NOAA
        为网格分析，不是物理观测站。阈值确认仅记录处理状态，不改变原始数据。
      </Notice>
      <SectionTabs
        label="异常监测视图"
        tabs={[
          { id: "alerts", label: "阈值异常" },
          { id: "rules", label: "监测规则" },
          { id: "mhw", label: "海洋热浪" },
        ]}
        active={tab}
        onChange={setTab}
      />
      {tab !== "mhw" && error != null && !ruleOpen && (
        <ErrorNotice error={error} />
      )}
      {tab !== "mhw" && success && <Notice tone="success">{success}</Notice>}
      {tab === "alerts" ? (
        <>
          <div className="filter-bar">
            <Field label="处理状态">
              <select
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">全部状态</option>
                <option value="active">待确认</option>
                <option value="acknowledged">已确认</option>
              </select>
            </Field>
            <Field label="严重程度">
              <select
                value={severity}
                onChange={(e) => {
                  setSeverity(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">全部级别</option>
                <option value="info">提示</option>
                <option value="warning">警告</option>
                <option value="critical">严重</option>
              </select>
            </Field>
            <div className="filter-explainer">
              <Activity size={17} aria-hidden="true" />
              由真实记录与当前规则触发
            </div>
          </div>
          <Panel
            title="异常事件列表"
            subtitle="保留触发日期、实际数值与规则阈值"
            action={<span className="micro-label">可审计的处理记录</span>}
          >
            <QueryState
              query={alerts}
              empty={alerts.data?.items.length === 0}
              emptyTitle="暂无符合条件的异常"
              emptyDescription="导入数据后运行规则评估，或调整筛选条件。"
            >
              <div className="table-wrap">
                <table>
                  <caption className="sr-only">异常事件</caption>
                  <thead>
                    <tr>
                      <th>日期 / 网格</th>
                      <th>异常说明</th>
                      <th>严重程度</th>
                      <th className="numeric">实际值 / °C</th>
                      <th className="numeric">阈值 / °C</th>
                      <th>状态</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {alerts.data?.items.map((alert) => (
                      <tr key={alert.id}>
                        <td>
                          <strong className="mono">{alert.observed_on}</strong>
                          <small className="table-subline">
                            {alert.point_name}
                          </small>
                        </td>
                        <td className="message-cell">{alert.message}</td>
                        <td>
                          <Tag value={alert.severity} />
                        </td>
                        <td className="numeric mono cell-strong">
                          {number(alert.actual_value)}
                        </td>
                        <td className="numeric mono">
                          {number(alert.threshold)}
                        </td>
                        <td>
                          <Tag value={alert.status} />
                        </td>
                        <td>
                          <button
                            className="button small secondary"
                            disabled={
                              !canAnalyze ||
                              alert.status === "acknowledged" ||
                              busy === String(alert.id)
                            }
                            onClick={() => void acknowledge(alert.id)}
                          >
                            <Check size={14} aria-hidden="true" />
                            {alert.status === "acknowledged"
                              ? "已确认"
                              : "确认"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination
                page={page}
                total={alerts.data?.total ?? 0}
                onChange={setPage}
              />
            </QueryState>
          </Panel>
        </>
      ) : tab === "mhw" ? (
        <MarineHeatwaveSection canAnalyze={canAnalyze} />
      ) : (
        <Panel
          title="阈值监测规则"
          subtitle="规则只表达明确的数值条件，启停会被记录到审计日志。"
          action={
            <button
              className="button secondary small"
              disabled={!isAdmin}
              title={!isAdmin ? "仅管理员可创建规则" : undefined}
              onClick={() => {
                setError(null);
                setRuleOpen(true);
              }}
            >
              <Plus size={16} aria-hidden="true" />
              新建规则
            </button>
          }
        >
          <QueryState
            query={rules}
            empty={rules.data?.length === 0}
            emptyTitle="尚未配置规则"
            emptyDescription="管理员可创建海温或距平阈值规则。"
          >
            <div className="rules-grid">
              {rules.data?.map((rule) => (
                <article className="rule-card" key={rule.id}>
                  <div className="rule-top">
                    <ShieldCheck size={20} aria-hidden="true" />
                    <Tag value={rule.severity} />
                  </div>
                  <h3>{rule.name}</h3>
                  <div className="rule-expression mono">
                    {rule.metric === "anomaly" ? "距平" : "海温"}{" "}
                    <span>{rule.operator}</span> {number(rule.threshold)}{" "}
                    <small>°C</small>
                  </div>
                  <div className="rule-bottom">
                    <span>规则 #{rule.id}</span>
                    <button
                      className="tag-button"
                      disabled={!isAdmin || busy === `rule-${rule.id}`}
                      onClick={() => void toggleRule(rule)}
                      aria-label={`${rule.is_active ? "停用" : "启用"}规则 ${rule.name}`}
                    >
                      <Tag value={rule.is_active ? "enabled" : "disabled"} />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </QueryState>
        </Panel>
      )}
      {ruleOpen && (
        <Modal title="新建监测规则" onClose={() => setRuleOpen(false)}>
          <form className="form-stack" onSubmit={(e) => void saveRule(e)}>
            <Field label="规则名称">
              <input
                name="name"
                placeholder="例如：海温正距平预警"
                required
                maxLength={120}
              />
            </Field>
            <div className="form-row">
              <Field label="监测指标">
                <select name="metric">
                  <option value="anomaly">海温距平</option>
                  <option value="sst">海表温度</option>
                </select>
              </Field>
              <Field label="触发条件">
                <select name="operator">
                  <option value=">">大于 &gt;</option>
                  <option value=">=">大于等于 ≥</option>
                  <option value="<">小于 &lt;</option>
                  <option value="<=">小于等于 ≤</option>
                </select>
              </Field>
            </div>
            <Field label="阈值 / °C">
              <input
                type="number"
                name="threshold"
                required
                step="0.01"
                min={-100}
                max={100}
              />
            </Field>
            <Field label="严重程度">
              <select name="severity" defaultValue="warning">
                <option value="info">提示</option>
                <option value="warning">警告</option>
                <option value="critical">严重</option>
              </select>
            </Field>
            {error != null && <ErrorNotice error={error} />}
            <div className="modal-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => setRuleOpen(false)}
              >
                取消
              </button>
              <button className="button primary" disabled={busy === "save"}>
                {busy === "save" ? "创建中…" : "创建并启用"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
