import { useEffect, useRef, useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  BrainCircuit,
  Check,
  ChevronDown,
  Code2,
  Copy,
  Database,
  History,
  Send,
  ShieldCheck,
  Sparkles,
} from "../icons";
import { api, post, queryString } from "../api";
import type { AIStatus, GenericRow, Page, QueryResult } from "../types";
import {
  Empty,
  ErrorNotice,
  Field,
  Loading,
  Notice,
  PageHeading,
  Pagination,
  Panel,
  QueryState,
  SectionTabs,
  Tag,
  cell,
  dateTime,
  number,
} from "../components";
import "./workflow-refinement.css";
interface Schema {
  views: { name: string; columns: { name: string; type: string }[] }[];
  example_questions: string[];
  examples: { question: string; sql: string }[];
}
export default function AIPage() {
  const [mode, setMode] = useState("natural");
  const questionEditor = useRef<HTMLTextAreaElement>(null);
  const sqlEditor = useRef<HTMLTextAreaElement>(null);
  const submitting = useRef(false);
  const focusSqlOnSwitch = useRef(false);
  const [question, setQuestion] = useState("");
  const [sql, setSql] = useState(
    "SELECT area_name, observed_on, mean_sst\nFROM v_area_daily\nORDER BY observed_on DESC\nLIMIT 20",
  );
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<QueryResult | null>(null);
  const [copied, setCopied] = useState(false);
  const [page, setPage] = useState(1);
  const [lowerTab, setLowerTab] = useState("results");
  const client = useQueryClient();
  const status = useQuery({
    queryKey: ["ai-status"],
    queryFn: () => api<AIStatus>("/ai/status"),
  });
  const schema = useQuery({
    queryKey: ["ai-schema"],
    queryFn: () => api<Schema>("/ai/schema"),
  });
  const history = useQuery({
    queryKey: ["ai-history", page],
    queryFn: () =>
      api<Page<GenericRow>>(
        `/ai/history${queryString({ page, page_size: 15 })}`,
      ),
  });
  useEffect(() => {
    if (mode === "sql" && focusSqlOnSwitch.current) {
      sqlEditor.current?.focus();
      focusSqlOnSwitch.current = false;
    }
  }, [mode]);
  async function execute(event: FormEvent) {
    event.preventDefault();
    if (submitting.current || (mode === "natural" && !status.data?.configured))
      return;
    if (!(mode === "sql" ? sql.trim() : question.trim())) {
      setError(
        new Error(
          mode === "sql" ? "请填写要执行的只读 SQL。" : "请填写海温分析问题。",
        ),
      );
      return;
    }
    submitting.current = true;
    setPending(true);
    setError(null);
    setResult(null);
    setLowerTab("results");
    try {
      const data = await post<QueryResult>("/ai/query", {
        question: question.trim() || "手动 SQL 查询",
        ...(mode === "sql" ? { sql: sql.trim() } : {}),
      });
      setResult(data);
      await client.invalidateQueries({ queryKey: ["ai-history"] });
    } catch (e) {
      setError(e);
      await client.invalidateQueries({ queryKey: ["ai-history"] });
    } finally {
      submitting.current = false;
      setPending(false);
    }
  }
  async function copySql() {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.sql);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError(new Error("无法访问剪贴板，请手动选择 SQL 复制。"));
    }
  }
  const examples = schema.data?.example_questions ?? [];
  return (
    <>
      <PageHeading
        kicker="AI EXPLORER / 自然语言分析"
        title="智能问数"
        description="用自然语言提出问题，让可检查的 SQL 连接真实海温数据。"
        action={
          <span
            className={`pill ${status.data?.configured ? "" : "pill-muted"}`}
          >
            <span
              className={`status-dot ${status.data?.configured ? "" : "status-dot-muted"}`}
            />
            {status.isPending
              ? "正在检查 DeepSeek"
              : status.isError
                ? "DeepSeek 状态读取失败"
                : status.data?.configured
                  ? `DeepSeek · ${status.data.model}`
                  : "DeepSeek 尚未配置"}
          </span>
        }
      />
      {status.isError && (
        <ErrorNotice error={status.error} retry={status.refetch} />
      )}
      {status.data && !status.data.configured && (
        <Notice tone="warning">
          <div className="workflow-mode-notice">
            <span>
              DeepSeek API Key 尚未配置。可使用安全 SQL 查询相同的受限数据视图。
            </span>
            {mode === "natural" && (
              <button
                type="button"
                className="button secondary small"
                disabled={pending}
                onClick={() => {
                  focusSqlOnSwitch.current = true;
                  setMode("sql");
                }}
              >
                切换到安全 SQL
                <ArrowRight size={15} aria-hidden="true" />
              </button>
            )}
          </div>
        </Notice>
      )}
      <div className="ai-layout">
        <div className="ai-main">
          <Panel className="ask-panel">
            <div className="ask-heading">
              <span className="ask-icon">
                <BrainCircuit size={24} aria-hidden="true" />
              </span>
              <div>
                <h2>从一个问题开始</h2>
                <p>了解海域趋势、对比温度、探索异常。</p>
              </div>
              <fieldset className="workflow-tab-guard" disabled={pending}>
                <SectionTabs
                  label="查询模式"
                  tabs={[
                    { id: "natural", label: "自然语言" },
                    { id: "sql", label: "安全 SQL" },
                  ]}
                  active={mode}
                  onChange={setMode}
                />
              </fieldset>
            </div>
            <form onSubmit={(event) => void execute(event)} aria-busy={pending}>
              <fieldset className="workflow-query-fields" disabled={pending}>
                <Field
                  label={
                    mode === "natural" ? "你想了解什么？" : "分析目的（可选）"
                  }
                >
                  <textarea
                    ref={questionEditor}
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    rows={mode === "natural" ? 4 : 2}
                    maxLength={2000}
                    required={mode === "natural"}
                    placeholder={
                      mode === "natural"
                        ? "例如：最新数据日，哪个海域的平均海温最高？"
                        : "为这次查询添加一句说明，便于回溯。"
                    }
                  />
                </Field>
                {mode === "sql" && (
                  <Field label="只读 SQL">
                    <textarea
                      ref={sqlEditor}
                      value={sql}
                      onChange={(e) => setSql(e.target.value)}
                      rows={7}
                      className="sql-editor mono"
                      required
                      spellCheck={false}
                    />
                  </Field>
                )}
                <div className="ask-footer">
                  <span>
                    <ShieldCheck size={15} aria-hidden="true" />
                    仅查询已授权的科学数据视图
                  </span>
                  <button
                    className="button primary"
                    disabled={
                      pending ||
                      (mode === "natural" && !status.data?.configured)
                    }
                  >
                    <Send size={17} aria-hidden="true" />
                    {pending
                      ? "正在查询…"
                      : mode === "natural"
                        ? "生成并查询"
                        : "执行安全查询"}
                  </button>
                </div>
              </fieldset>
            </form>
            {examples.length > 0 && (
              <div className="example-questions">
                <span>
                  <Sparkles size={14} aria-hidden="true" />
                  试着问
                </span>
                {examples.slice(0, 3).map((example) => (
                  <button
                    key={example}
                    type="button"
                    disabled={pending}
                    onClick={() => {
                      setQuestion(example);
                      const match = schema.data?.examples.find(
                        (item) => item.question === example,
                      );
                      if (match) setSql(match.sql);
                      if (mode === "sql" && match) sqlEditor.current?.focus();
                      else questionEditor.current?.focus();
                    }}
                  >
                    {example}
                    <ArrowRight size={13} aria-hidden="true" />
                  </button>
                ))}
              </div>
            )}
          </Panel>
          {error != null && <ErrorNotice error={error} />}
          <fieldset className="workflow-tab-guard" disabled={pending}>
            <SectionTabs
              label="查询结果与历史"
              tabs={[
                { id: "results", label: "查询结果" },
                { id: "history", label: "查询历史" },
              ]}
              active={lowerTab}
              onChange={setLowerTab}
            />
          </fieldset>
          {lowerTab === "results" ? (
            <Panel
              title="分析结果"
              subtitle={
                result
                  ? `${result.row_count} 行 · 耗时 ${number(result.elapsed_ms, 0)} ms · ${result.provider === "manual" ? "手动 SQL" : (result.model ?? "模型名称未知")}`
                  : "查询后显示实际数据与可检查的 SQL"
              }
              action={
                result && <span className="micro-label">查询 #{result.id}</span>
              }
            >
              {pending ? (
                <div className="workflow-query-progress">
                  <Loading
                    text={
                      mode === "natural"
                        ? "正在生成并校验查询"
                        : "正在执行只读查询"
                    }
                  />
                  <p>结果来自本地 PostgreSQL，只有实际成功后才会显示。</p>
                </div>
              ) : result ? (
                <>
                  <div className="workflow-query-complete" role="status">
                    <Check size={18} aria-hidden="true" />
                    <span>
                      查询已完成，返回 {result.row_count} 行
                      {result.truncated ? "，结果已按安全上限截取" : ""}。
                    </span>
                  </div>
                  <div className="sql-result">
                    <div>
                      <Code2 size={15} aria-hidden="true" />
                      <strong>执行的 SQL</strong>
                      <button
                        className="button icon ghost"
                        aria-label="复制执行的 SQL"
                        onClick={() => void copySql()}
                      >
                        {copied ? <Check size={15} /> : <Copy size={15} />}
                      </button>
                    </div>
                    <pre>
                      <code>{result.sql}</code>
                    </pre>
                  </div>
                  {result.explanation && (
                    <div className="result-explanation">
                      <Sparkles size={17} aria-hidden="true" />
                      <p>{result.explanation}</p>
                    </div>
                  )}
                  {result.truncated && (
                    <Notice tone="warning">
                      结果达到安全行数上限，仅展示截取的数据；请缩小日期或海域范围。
                    </Notice>
                  )}
                  {result.rows.length ? (
                    <div className="table-wrap query-results">
                      <table>
                        <caption className="sr-only">
                          SQL 查询结果，共 {result.row_count} 行
                        </caption>
                        <thead>
                          <tr>
                            {result.columns.map((column) => (
                              <th key={column}>{column}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {result.rows.map((row, index) => (
                            <tr key={index}>
                              {result.columns.map((column, i) => (
                                <td
                                  key={column}
                                  className={
                                    typeof (Array.isArray(row)
                                      ? row[i]
                                      : row[column]) === "number"
                                      ? "mono numeric"
                                      : ""
                                  }
                                >
                                  {cell(
                                    Array.isArray(row) ? row[i] : row[column],
                                  )}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <Empty
                      title="查询成功，返回 0 行"
                      description="当前筛选条件未匹配记录，可调整问题或 SQL。"
                    />
                  )}
                </>
              ) : (
                <Empty
                  title={error ? "本次查询未获得结果" : "让数据回答你的问题"}
                  description={
                    error
                      ? "请根据上方错误调整问题或 SQL，再次执行查询。"
                      : "输入一个海温问题，或运行安全 SQL。结果、查询语句和解释会一起保留。"
                  }
                />
              )}
            </Panel>
          ) : (
            <Panel
              title="查询历史"
              subtitle="回溯自己的分析问题、SQL 与执行状态"
            >
              <QueryState
                query={history}
                empty={history.data?.items.length === 0}
                emptyTitle="还没有查询历史"
                emptyDescription="执行查询后可以在这里回溯。"
              >
                <div className="history-list">
                  {history.data?.items.map((row) => (
                    <article key={String(row.id)}>
                      <div className="history-icon">
                        <History size={18} aria-hidden="true" />
                      </div>
                      <div>
                        <h3>{cell(row.question)}</h3>
                        <p>
                          {dateTime(row.created_at)} <span>·</span>{" "}
                          {cell(row.row_count ?? 0)} 行 <span>·</span>{" "}
                          {cell(row.provider ?? "—")}
                        </p>
                        {row.error_message != null && (
                          <p className="text-danger">
                            {cell(row.error_message)}
                          </p>
                        )}
                        <details>
                          <summary>
                            查看 SQL
                            <ChevronDown size={13} aria-hidden="true" />
                          </summary>
                          <pre className="mono">{cell(row.sql)}</pre>
                        </details>
                      </div>
                      <Tag
                        value={
                          row.status === "success" || row.success === true
                            ? "success"
                            : String(row.status ?? "info")
                        }
                      />
                    </article>
                  ))}
                </div>
                <Pagination
                  page={page}
                  pageSize={15}
                  total={history.data?.total ?? 0}
                  onChange={setPage}
                />
              </QueryState>
            </Panel>
          )}
        </div>
        <aside className="ai-schema">
          <Panel
            title="可用数据视图"
            subtitle="模型只能看到以下科学数据结构"
            action={<Database size={18} className="muted" aria-hidden="true" />}
          >
            <QueryState query={schema}>
              {schema.data?.views.map((view) => (
                <details className="schema-view" key={view.name}>
                  <summary>
                    <Database size={14} aria-hidden="true" />
                    <strong className="mono">{view.name}</strong>
                    <ChevronDown size={14} aria-hidden="true" />
                  </summary>
                  <ul>
                    {view.columns.map((column) => (
                      <li key={column.name}>
                        <span className="mono">{column.name}</span>
                        <small>{column.type}</small>
                      </li>
                    ))}
                  </ul>
                </details>
              ))}
            </QueryState>
          </Panel>
          <div className="ai-boundary">
            <ShieldCheck size={24} aria-hidden="true" />
            <h3>可验证的查询边界</h3>
            <p>查询须通过语法树校验与视图白名单，使用数据库只读权限执行。</p>
            <div>
              <span>结果行数上限</span>
              <strong className="mono">{status.data?.max_rows ?? "—"}</strong>
            </div>
            <div>
              <span>执行保护</span>
              <strong>超时 / 审计</strong>
            </div>
            <div>
              <span>敏感凭据</span>
              <strong>不发送给模型</strong>
            </div>
          </div>
        </aside>
      </div>
    </>
  );
}
