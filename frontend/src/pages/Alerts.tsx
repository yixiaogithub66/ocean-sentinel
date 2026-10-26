import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Check, Plus, RefreshCw, ShieldCheck } from "lucide-react";
import { api, patch, post, queryString } from "../api";
import { useAuth } from "../App";
import type { Alert, Page, Rule } from "../types";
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
  number,
} from "../components";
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
        description="将温度和距平阈值转化为可追踪、可确认的异常事件。"
        action={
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
        }
      />
      <Notice>
        当前采用显式阈值规则识别异常；结果不等同于基于长期气候态定义的“海洋热浪”。确认操作仅记录处理状态，不改变原始数据。
      </Notice>
      <SectionTabs
        label="异常监测视图"
        tabs={[
          { id: "alerts", label: "异常事件" },
          { id: "rules", label: "监测规则" },
        ]}
        active={tab}
        onChange={setTab}
      />
      {error != null && !ruleOpen && <ErrorNotice error={error} />}
      {success && <Notice tone="success">{success}</Notice>}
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
