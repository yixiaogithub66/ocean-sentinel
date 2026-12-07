import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Database,
  FileSearch,
  HardDrive,
  Plus,
  Save,
  ShieldCheck,
  Users,
} from "../icons";
import { api, patch, post, queryString } from "../api";
import { useAuth } from "../App";
import type { GenericRow, Page, Role, User } from "../types";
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
  Stat,
  Tag,
  cell,
  dateTime,
  number,
} from "../components";
interface DatabaseInfo {
  engine: string;
  database_size_bytes: number;
  counts: Record<string, number>;
  indexes: GenericRow[];
  storage_note: string;
}
const tableNames: Record<string, string> = {
  users: "用户",
  sea_areas: "海域",
  monitoring_points: "监测位置",
  observations: "海温记录",
  alerts: "异常事件",
  alert_rules: "监测规则",
  import_runs: "导入运行",
  forecast_runs: "预测运行",
  forecasts: "预测结果",
  query_logs: "查询审计",
  audit_logs: "操作审计",
  data_sources: "数据源",
  worker_jobs: "租约任务",
  worker_job_items: "任务分片",
  ingestion_watermarks: "增量水位",
  forecast_eval_runs: "全海域回测运行",
  forecast_cell_metrics: "逐格回测指标",
  climatology_baselines: "气候态基线",
  climatology_daily_stats: "逐日气候态",
  mhw_events: "海洋热浪事件",
};
export default function AdminPage() {
  const { user, refreshIdentity } = useAuth();
  const [tab, setTab] = useState("users");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState("");
  const [auditDetail, setAuditDetail] = useState<GenericRow | null>(null);
  const client = useQueryClient();
  const users = useQuery({
    queryKey: ["users"],
    queryFn: () => api<(User & { created_at: string })[]>("/admin/users"),
  });
  const audit = useQuery({
    queryKey: ["audit", page],
    queryFn: () =>
      api<Page<GenericRow>>(
        `/admin/audit${queryString({ page, page_size: 25 })}`,
      ),
    enabled: tab === "audit",
  });
  const database = useQuery({
    queryKey: ["database"],
    queryFn: () => api<DatabaseInfo>("/admin/database"),
    enabled: tab === "database",
  });
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSaving(true);
    setError(null);
    try {
      const data: {
        username?: string;
        password?: string;
        display_name: string;
        role: Role;
        is_active?: boolean;
      } = {
        display_name: String(form.get("display_name")),
        role: String(form.get("role")) as Role,
        is_active: form.get("is_active") === "on",
      };
      const password = String(form.get("password") ?? "");
      if (password) data.password = password;
      if (editing === "new") {
        delete data.is_active;
        data.username = String(form.get("username"));
        await post("/admin/users", data);
      } else if (editing) {
        await patch(`/admin/users/${editing.id}`, data);
        if (editing.id === user.id) await refreshIdentity();
      }
      setEditing(null);
      setMessage("用户信息已保存。权限变更由服务端统一校验并记录。");
      await client.invalidateQueries({ queryKey: ["users"] });
      await client.invalidateQueries({ queryKey: ["audit"] });
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  }
  return (
    <>
      <PageHeading
        kicker="ADMINISTRATION / 工作空间治理"
        title="系统管理"
        description="管理访问权限、检查数据库状态，回溯关键操作。"
        action={
          <span className="pill">
            <ShieldCheck size={15} aria-hidden="true" />
            管理员工作空间
          </span>
        }
      />
      <SectionTabs
        label="系统管理模块"
        tabs={[
          { id: "users", label: "用户与权限" },
          { id: "audit", label: "操作审计" },
          { id: "database", label: "数据库状态" },
        ]}
        active={tab}
        onChange={setTab}
      />
      {message && <Notice tone="success">{message}</Notice>}
      {tab === "users" ? (
        <>
          <div className="roles-grid">
            <div>
              <ShieldCheck size={19} aria-hidden="true" />
              <strong>管理员</strong>
              <p>数据导入、网格与规则配置、账户和系统治理</p>
            </div>
            <div>
              <FileSearch size={19} aria-hidden="true" />
              <strong>分析员</strong>
              <p>查看数据、运行预测、智能查询与异常确认</p>
            </div>
            <div>
              <Users size={19} aria-hidden="true" />
              <strong>查看者</strong>
              <p>读取观测、海域概览、异常与已有预测结果</p>
            </div>
          </div>
          <Panel
            title="工作空间成员"
            subtitle="最小权限访问；密码只在服务端以安全摘要保存。"
            action={
              <button
                className="button primary small"
                onClick={() => {
                  setError(null);
                  setEditing("new");
                }}
              >
                <Plus size={16} aria-hidden="true" />
                添加用户
              </button>
            }
          >
            <QueryState query={users} empty={users.data?.length === 0}>
              <div className="table-wrap">
                <table>
                  <caption className="sr-only">用户与角色管理</caption>
                  <thead>
                    <tr>
                      <th>用户</th>
                      <th>用户名</th>
                      <th>角色</th>
                      <th>状态</th>
                      <th>创建时间</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.data?.map((item) => (
                      <tr key={item.id}>
                        <td>
                          <div className="user-cell">
                            <span className="avatar light">
                              {(item.display_name || item.username).slice(0, 1)}
                            </span>
                            <strong>{item.display_name}</strong>
                            {item.id === user.id && (
                              <span className="micro-label">当前账户</span>
                            )}
                          </div>
                        </td>
                        <td className="mono">{item.username}</td>
                        <td>
                          <Tag value={item.role} />
                        </td>
                        <td>
                          <Tag
                            value={item.is_active ? "enabled" : "disabled"}
                          />
                        </td>
                        <td className="mono">{dateTime(item.created_at)}</td>
                        <td>
                          <button
                            className="table-link"
                            onClick={() => {
                              setError(null);
                              setEditing(item);
                            }}
                          >
                            编辑权限
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </QueryState>
          </Panel>
        </>
      ) : tab === "audit" ? (
        <Panel
          title="操作审计日志"
          subtitle="记录账户、数据、规则等关键修改行为；不包含密码和 API Key。"
        >
          <QueryState
            query={audit}
            empty={audit.data?.items.length === 0}
            emptyTitle="暂无操作审计记录"
            emptyDescription="关键业务操作完成后生成审计记录。"
          >
            <div className="table-wrap">
              <table>
                <caption className="sr-only">操作审计记录</caption>
                <thead>
                  <tr>
                    <th>时间</th>
                    <th>用户 ID</th>
                    <th>操作</th>
                    <th>实体类型</th>
                    <th>实体 ID</th>
                    <th>详情</th>
                  </tr>
                </thead>
                <tbody>
                  {audit.data?.items.map((item) => (
                    <tr key={String(item.id)}>
                      <td className="mono">{dateTime(item.created_at)}</td>
                      <td className="mono">{cell(item.user_id)}</td>
                      <td>
                        <span className="audit-action mono">
                          {cell(item.action)}
                        </span>
                      </td>
                      <td>{cell(item.entity_type)}</td>
                      <td className="mono">{cell(item.entity_id)}</td>
                      <td>
                        <button
                          className="table-link"
                          onClick={() => setAuditDetail(item)}
                        >
                          查看详情
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              total={audit.data?.total ?? 0}
              onChange={setPage}
            />
          </QueryState>
        </Panel>
      ) : (
        <QueryState query={database}>
          <div className="stat-grid database-stats">
            <Stat
              label="数据库引擎"
              value={database.data?.engine ?? "—"}
              detail="关系数据库作为权威存储"
              icon={<Database size={18} aria-hidden="true" />}
              accent
            />
            <Stat
              label="数据库大小"
              value={
                database.data
                  ? number(database.data.database_size_bytes / 1024 / 1024, 2)
                  : "—"
              }
              unit="MiB"
              detail="PostgreSQL 实际数据库占用"
              icon={<HardDrive size={18} aria-hidden="true" />}
            />
            <Stat
              label="业务关系表"
              value={
                database.data
                  ? number(Object.keys(database.data.counts).length, 0)
                  : "—"
              }
              unit="张"
              detail="来自真实数据库表计数"
              icon={<FileSearch size={18} aria-hidden="true" />}
            />
          </div>
          <Panel title="数据实体统计" subtitle="从数据库读取实际记录数">
            <div className="entity-grid">
              {Object.entries(database.data?.counts ?? {}).map(
                ([key, value]) => (
                  <div key={key}>
                    <span>
                      {tableNames[key] ?? key}
                      <small className="mono">{key}</small>
                    </span>
                    <strong className="mono">{number(value, 0)}</strong>
                  </div>
                ),
              )}
            </div>
          </Panel>
          <Panel
            title="索引与存储信息"
            subtitle="数据库报告的索引结构与空间查询边界"
          >
            {database.data?.storage_note && (
              <Notice>{database.data.storage_note}</Notice>
            )}
            <div className="table-wrap">
              <table>
                <caption className="sr-only">数据库索引</caption>
                <thead>
                  <tr>
                    <th>表</th>
                    <th>索引</th>
                    <th>定义</th>
                  </tr>
                </thead>
                <tbody>
                  {database.data?.indexes.map((item, index) => (
                    <tr key={index}>
                      <td className="mono">
                        {cell(item.tablename ?? item.table_name)}
                      </td>
                      <td className="mono">
                        {cell(item.indexname ?? item.index_name)}
                      </td>
                      <td className="mono index-definition">
                        {cell(item.indexdef ?? item.definition)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </QueryState>
      )}
      {editing && (
        <Modal
          title={
            editing === "new"
              ? "添加工作空间用户"
              : `编辑用户 · ${editing.username}`
          }
          onClose={() => setEditing(null)}
        >
          <form className="form-stack" onSubmit={(event) => void save(event)}>
            {editing === "new" && (
              <Field label="用户名">
                <input
                  name="username"
                  required
                  pattern="[A-Za-z0-9_.-]+"
                  minLength={3}
                  maxLength={64}
                  autoComplete="off"
                  placeholder="字母、数字、下划线或连字符"
                />
              </Field>
            )}
            <Field label="显示名称">
              <input
                name="display_name"
                required
                defaultValue={editing !== "new" ? editing.display_name : ""}
                maxLength={100}
              />
            </Field>
            <Field
              label={
                editing === "new" ? "初始密码" : "新密码（留空保留现有密码）"
              }
              hint="至少 10 个字符，支持密码管理器与粘贴。"
            >
              <input
                name="password"
                type="password"
                minLength={10}
                maxLength={128}
                required={editing === "new"}
                autoComplete="new-password"
              />
            </Field>
            <Field label="角色">
              <select
                name="role"
                defaultValue={editing !== "new" ? editing.role : "viewer"}
              >
                <option value="viewer">查看者 · 读取分析结果</option>
                <option value="analyst">分析员 · 分析、预测与智能问数</option>
                <option value="admin">管理员 · 全部管理权限</option>
              </select>
            </Field>
            {editing !== "new" && (
              <label className="checkbox-field">
                <input
                  name="is_active"
                  type="checkbox"
                  defaultChecked={Boolean(editing.is_active)}
                />
                启用此账户
              </label>
            )}
            {editing !== "new" && editing.id === user.id && (
              <Notice>
                这是当前登录账户。系统会阻止停用或降级最后一个启用的管理员。
              </Notice>
            )}
            {error != null && <ErrorNotice error={error} />}
            <div className="modal-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => setEditing(null)}
              >
                取消
              </button>
              <button className="button primary" disabled={saving}>
                <Save size={16} aria-hidden="true" />
                {saving ? "保存中…" : "保存用户"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {auditDetail && (
        <Modal
          title={`操作审计 #${cell(auditDetail.id)}`}
          onClose={() => setAuditDetail(null)}
          wide
        >
          <pre className="provenance-code mono">
            {JSON.stringify(auditDetail, null, 2)}
          </pre>
          <div className="modal-actions">
            <button
              className="button secondary"
              onClick={() => setAuditDetail(null)}
            >
              关闭
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
