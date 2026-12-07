import { useCallback, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  ArrowUpRight,
  Filter,
  Plus,
  Search,
  X,
} from "../icons";
import { api, downloadCsv, patch, post, queryString } from "../api";
import { useAuth } from "../App";
import type {
  Area,
  Observation,
  Page,
  Point,
  SeriesRow,
  SpatialFilter,
} from "../types";
import {
  Empty,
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
  signed,
} from "../components";
import { TrendChart } from "../charts";
import SpatialFilterForm, { spatialFilterLabel } from "../SpatialFilter";
import "./workflow-refinement.css";

function PointDetail({
  id,
  onClose,
  onFilter,
}: {
  id: number;
  onClose: () => void;
  onFilter: (id: number) => void;
}) {
  const query = useQuery({
    queryKey: ["series", id],
    queryFn: () =>
      api<{ point: Point & { kind?: string }; items: SeriesRow[] }>(
        `/points/${id}/series`,
      ),
  });
  const point = query.data?.point;
  return (
    <Modal title={point?.name ?? `网格 ${id}`} onClose={onClose} wide>
      <QueryState query={query}>
        <div className="point-meta">
          <span>
            代码 <strong className="mono">{point?.code}</strong>
          </span>
          <span>
            纬度{" "}
            <strong className="mono">{number(point?.latitude, 4)}°N</strong>
          </span>
          <span>
            经度{" "}
            <strong className="mono">{number(point?.longitude, 4)}°E</strong>
          </span>
          <Tag
            value="info"
            label={
              point?.kind === "physical_station" ? "实体测站" : "NOAA 分析网格"
            }
          />
        </div>
        <TrendChart
          data={
            query.data?.items.map((row) => ({
              date: row.observed_on,
              sst: row.sst,
              anomaly: row.anomaly,
            })) ?? []
          }
          height={320}
        />
        <Notice>
          温度单位为 °C，距平相对 NOAA
          产品参考气候态。缺测数据不会通过插值伪装为观测值。
        </Notice>
        <div className="modal-actions">
          <button className="button secondary" onClick={onClose}>
            关闭
          </button>
          <button className="button primary" onClick={() => onFilter(id)}>
            <Filter size={16} aria-hidden="true" />
            筛选此网格记录
          </button>
        </div>
      </QueryState>
    </Modal>
  );
}
export default function ObservationsPage() {
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState("observations");
  const [area, setArea] = useState("");
  const [spatialFilter, setSpatialFilter] = useState<SpatialFilter | null>(
    null,
  );
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [page, setPage] = useState(1);
  const [pointPage, setPointPage] = useState(1);
  const [search, setSearch] = useState("");
  const [pointSearch, setPointSearch] = useState("");
  const [detailId, setDetailId] = useState<number | null>(null);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const pointId = params.get("point_id") ?? "";
  const { isAdmin } = useAuth();
  const client = useQueryClient();
  const areas = useQuery({
    queryKey: ["areas"],
    queryFn: () => api<Area[]>("/areas"),
  });
  const filters = {
    area_id: area,
    point_id: pointId,
    start_date: start,
    end_date: end,
    center_lat: spatialFilter?.center_lat,
    center_lon: spatialFilter?.center_lon,
    radius_km: spatialFilter?.radius_km,
  };
  const dateError =
    start && end && start > end
      ? "开始日期不能晚于结束日期，请调整日期范围。"
      : "";
  function applySpatialFilter(filter: SpatialFilter) {
    setSpatialFilter(filter);
    setPage(1);
    setPointPage(1);
    setError(null);
  }
  function clearSpatialFilter() {
    setSpatialFilter(null);
    setPage(1);
    setPointPage(1);
    setError(null);
  }
  function resetFilters() {
    setArea("");
    setSpatialFilter(null);
    setPage(1);
    setPointPage(1);
    if (tab === "observations") {
      setStart("");
      setEnd("");
      setParams({});
    } else {
      setSearch("");
      setPointSearch("");
    }
  }
  const activeFilters = [
    ...(spatialFilter
      ? [
          {
            key: "spatial",
            label: `空间：${spatialFilterLabel(spatialFilter)}`,
            clearLabel: "移除空间筛选",
            clear: clearSpatialFilter,
          },
        ]
      : []),
    ...(area
      ? [
          {
            key: "area",
            label: `海域：${areas.data?.find((item) => String(item.id) === area)?.name ?? area}`,
            clearLabel: "清除海域筛选",
            clear: () => {
              setArea("");
              setPage(1);
              setPointPage(1);
            },
          },
        ]
      : []),
    ...(tab === "observations"
      ? [
          ...(pointId
            ? [
                {
                  key: "point",
                  label: `网格 #${pointId}`,
                  clearLabel: "清除网格筛选",
                  clear: () => {
                    setParams({});
                    setPage(1);
                  },
                },
              ]
            : []),
          ...(start
            ? [
                {
                  key: "start",
                  label: `开始：${start}`,
                  clearLabel: "清除开始日期筛选",
                  clear: () => {
                    setStart("");
                    setPage(1);
                  },
                },
              ]
            : []),
          ...(end
            ? [
                {
                  key: "end",
                  label: `结束：${end}`,
                  clearLabel: "清除结束日期筛选",
                  clear: () => {
                    setEnd("");
                    setPage(1);
                  },
                },
              ]
            : []),
        ]
      : pointSearch
        ? [
            {
              key: "search",
              label: `网格：${pointSearch}`,
              clearLabel: "清除网格搜索",
              clear: () => {
                setSearch("");
                setPointSearch("");
                setPointPage(1);
              },
            },
          ]
        : []),
  ];
  const observations = useQuery({
    queryKey: ["observations", filters, page],
    queryFn: () =>
      api<Page<Observation>>(
        `/observations${queryString({ ...filters, page, page_size: 25 })}`,
      ),
    enabled: tab === "observations" && !dateError,
  });
  const points = useQuery({
    queryKey: ["points", area, pointSearch, pointPage, spatialFilter],
    queryFn: () =>
      api<Page<Point & { kind?: string }>>(
        `/points${queryString({
          area_id: area,
          search: pointSearch,
          center_lat: spatialFilter?.center_lat,
          center_lon: spatialFilter?.center_lon,
          radius_km: spatialFilter?.radius_km,
          page: pointPage,
          page_size: 25,
        })}`,
      ),
    enabled: tab === "points",
  });
  const exportTooLarge = (observations.data?.total ?? 0) > 100_000;
  const closeDetail = useCallback(() => setDetailId(null), []);
  async function exportData() {
    if (
      exporting ||
      tab !== "observations" ||
      dateError ||
      observations.isPending ||
      exportTooLarge
    )
      return;
    setExporting(true);
    setError(null);
    try {
      await downloadCsv(
        `/observations/export${queryString(filters)}`,
        `ocean-observations-${start || "all"}-${end || "latest"}.csv`,
      );
    } catch (e) {
      setError(e);
    } finally {
      setExporting(false);
    }
  }
  async function togglePoint(point: Point) {
    setError(null);
    try {
      await patch(`/points/${point.id}`, { is_active: !point.is_active });
      await client.invalidateQueries({ queryKey: ["points"] });
    } catch (e) {
      setError(e);
    }
  }
  async function createPoint(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const form = new FormData(event.currentTarget);
    try {
      await post("/points", {
        name: form.get("name"),
        code: form.get("code"),
        latitude: Number(form.get("latitude")),
        longitude: Number(form.get("longitude")),
        area_id: Number(form.get("area_id")),
        kind: "analysis_cell",
        is_active: true,
      });
      setCreateOpen(false);
      await client.invalidateQueries({ queryKey: ["points"] });
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  }
  return (
    <>
      <PageHeading
        kicker="OBSERVATIONS / 数据探索"
        title="观测数据"
        description="检索每一个分析网格的逐日记录，追溯海温数据来源。"
        action={
          tab === "observations" && (
            <button
              className="button primary"
              onClick={() => void exportData()}
              disabled={
                exporting ||
                Boolean(dateError) ||
                observations.isPending ||
                exportTooLarge
              }
              title={
                exportTooLarge
                  ? "当前筛选超过 100,000 行导出上限，请先缩小日期或空间范围"
                  : undefined
              }
              aria-describedby="observation-export-scope"
            >
              <ArrowDownToLine
                size={17}
                className={exporting ? "spin" : ""}
                aria-hidden="true"
              />
              {exporting ? "正在导出" : "导出 CSV"}
            </button>
          )
        }
      />
      <SectionTabs
        label="观测数据视图"
        tabs={[
          { id: "observations", label: "海温记录" },
          { id: "points", label: "监测网格目录" },
        ]}
        active={tab}
        onChange={setTab}
      />
      <Panel
        title="空间半径筛选"
        subtitle="三项参数同时提交，由后端按球面距离筛选 NOAA 分析网格。"
      >
        <SpatialFilterForm
          value={spatialFilter}
          onApply={applySpatialFilter}
          onClear={clearSpatialFilter}
        />
      </Panel>
      <div className="filter-bar">
        <Field label="海域范围">
          <select
            value={area}
            onChange={(e) => {
              setArea(e.target.value);
              setPage(1);
              setPointPage(1);
            }}
          >
            <option value="">全部海域</option>
            {areas.data?.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </Field>
        {tab === "observations" ? (
          <>
            <Field label="开始日期">
              <input
                type="date"
                value={start}
                max={end || undefined}
                aria-invalid={Boolean(dateError)}
                aria-describedby={
                  dateError ? "observation-date-error" : undefined
                }
                onChange={(e) => {
                  setStart(e.target.value);
                  setPage(1);
                }}
              />
            </Field>
            <Field label="结束日期">
              <input
                type="date"
                value={end}
                min={start || undefined}
                aria-invalid={Boolean(dateError)}
                aria-describedby={
                  dateError ? "observation-date-error" : undefined
                }
                onChange={(e) => {
                  setEnd(e.target.value);
                  setPage(1);
                }}
              />
            </Field>
          </>
        ) : (
          <form
            className="inline-search"
            onSubmit={(e) => {
              e.preventDefault();
              setPointSearch(search);
              setPointPage(1);
            }}
          >
            <Field label="网格名称或代码">
              <div className="search-input">
                <Search size={16} aria-hidden="true" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="搜索网格"
                />
              </div>
            </Field>
            <button className="button secondary">搜索</button>
          </form>
        )}
      </div>
      <div className="workflow-filter-summary" aria-label="当前筛选">
        <strong className="workflow-filter-label">当前筛选</strong>
        {activeFilters.length ? (
          <>
            <ul className="workflow-filter-chips">
              {activeFilters.map((filter) => (
                <li key={filter.key}>
                  <span>{filter.label}</span>
                  <button
                    type="button"
                    aria-label={filter.clearLabel}
                    onClick={filter.clear}
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="button ghost small"
              onClick={resetFilters}
            >
              重置筛选
            </button>
          </>
        ) : (
          <span className="workflow-filter-default">
            {tab === "observations"
              ? "全部海域 · 全部日期 · 全部网格"
              : "全部海域 · 全部网格"}
          </span>
        )}
      </div>
      {tab === "observations" && (
        <p className="workflow-export-scope" id="observation-export-scope">
          {exportTooLarge
            ? "当前筛选超过 100,000 行导出上限，请缩小日期或空间范围后再导出。"
            : "CSV 导出包含当前筛选下的全部分页记录，受 API 导出上限约束。"}
        </p>
      )}
      {tab === "observations" && dateError && (
        <p
          className="workflow-inline-error"
          id="observation-date-error"
          role="alert"
        >
          {dateError}
        </p>
      )}
      {error != null && <ErrorNotice error={error} />}
      <Panel
        title={tab === "observations" ? "海表温度记录" : "分析网格目录"}
        subtitle={
          tab === "observations"
            ? "SST 海表温度 · Anomaly 海温距平 · 单位 °C"
            : "位置采用 WGS84；监测状态控制后续分析，保留既有历史记录。"
        }
        action={
          tab === "points" && isAdmin ? (
            <button
              className="button secondary small"
              onClick={() => setCreateOpen(true)}
            >
              <Plus size={16} aria-hidden="true" />
              新增网格
            </button>
          ) : (
            <span className="micro-label">NOAA OISST v2.1</span>
          )
        }
      >
        {tab === "observations" && dateError ? (
          <Empty
            title="请先调整日期范围"
            description="开始日期应早于或等于结束日期，调整后将自动更新记录。"
          />
        ) : (
          <QueryState
            query={tab === "observations" ? observations : points}
            empty={
              tab === "observations"
                ? observations.data?.items.length === 0
                : points.data?.items.length === 0
            }
            emptyTitle="没有符合条件的记录"
            emptyDescription="尝试调整海域、日期、网格或空间半径筛选；也可在数据管理中检查导入记录。"
          >
            {tab === "observations" ? (
              <>
                <div className="table-wrap">
                  <table>
                    <caption className="sr-only">海温观测记录列表</caption>
                    <thead>
                      <tr>
                        <th>分析日期</th>
                        <th>分析网格</th>
                        <th>所属海域</th>
                        <th className="numeric">海表温度 / °C</th>
                        <th className="numeric">距平 / °C</th>
                        <th>质量标记</th>
                        <th>来源 ID</th>
                      </tr>
                    </thead>
                    <tbody>
                      {observations.data?.items.map((row) => (
                        <tr key={row.id}>
                          <td className="mono">{row.observed_on}</td>
                          <td>
                            <button
                              className="table-link"
                              onClick={() => setDetailId(row.point_id)}
                            >
                              {row.point_name}
                              <ArrowUpRight size={13} aria-hidden="true" />
                            </button>
                          </td>
                          <td>{row.area_name}</td>
                          <td className="numeric mono cell-strong">
                            {number(row.sst)}
                          </td>
                          <td
                            className={`numeric mono ${row.anomaly != null && row.anomaly > 0 ? "text-warm" : "text-cool"}`}
                          >
                            {signed(row.anomaly)}
                          </td>
                          <td>{row.quality_flag ?? "—"}</td>
                          <td className="mono muted">{row.source_id}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pagination
                  page={page}
                  pageSize={25}
                  total={observations.data?.total ?? 0}
                  onChange={setPage}
                />
              </>
            ) : (
              <>
                <div className="table-wrap">
                  <table>
                    <caption className="sr-only">监测网格目录</caption>
                    <thead>
                      <tr>
                        <th>网格 / 代码</th>
                        <th>类型</th>
                        <th className="numeric">纬度 / °N</th>
                        <th className="numeric">经度 / °E</th>
                        <th className="numeric">最新海温 / °C</th>
                        <th>最新日期</th>
                        <th>监测状态</th>
                      </tr>
                    </thead>
                    <tbody>
                      {points.data?.items.map((point) => (
                        <tr key={point.id}>
                          <td>
                            <button
                              className="table-link"
                              onClick={() => setDetailId(point.id)}
                            >
                              {point.name}
                              <ArrowUpRight size={13} aria-hidden="true" />
                            </button>
                            <small className="table-subline mono">
                              {point.code}
                            </small>
                          </td>
                          <td>
                            <span className="micro-label">
                              {point.kind === "physical_station"
                                ? "实体测站"
                                : "分析网格"}
                            </span>
                          </td>
                          <td className="numeric mono">
                            {number(point.latitude, 3)}
                          </td>
                          <td className="numeric mono">
                            {number(point.longitude, 3)}
                          </td>
                          <td className="numeric mono cell-strong">
                            {number(point.latest_sst)}
                          </td>
                          <td className="mono">{point.latest_date ?? "—"}</td>
                          <td>
                            {isAdmin ? (
                              <button
                                className="tag-button"
                                aria-label={`${point.is_active ? "停用" : "启用"} ${point.name}`}
                                onClick={() => void togglePoint(point)}
                              >
                                <Tag
                                  value={
                                    point.is_active ? "enabled" : "disabled"
                                  }
                                />
                              </button>
                            ) : (
                              <Tag
                                value={point.is_active ? "enabled" : "disabled"}
                              />
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pagination
                  page={pointPage}
                  pageSize={25}
                  total={points.data?.total ?? 0}
                  onChange={setPointPage}
                />
              </>
            )}
          </QueryState>
        )}
      </Panel>
      <div className="data-footnote">
        <span className="footnote-marker">i</span>这里展示的是 NOAA
        网格分析值，不是物理观测站，也不能解释为该位置实体测站的直接测量。CSV
        采用当前筛选条件，具体导出上限由 API 安全限制。
      </div>
      {detailId != null && (
        <PointDetail
          id={detailId}
          onClose={closeDetail}
          onFilter={(id) => {
            setParams({ point_id: String(id) });
            setPage(1);
            setTab("observations");
            setDetailId(null);
          }}
        />
      )}
      {createOpen && (
        <Modal title="新增分析网格" onClose={() => setCreateOpen(false)}>
          <form onSubmit={(e) => void createPoint(e)} className="form-stack">
            <Notice>
              新增网格只创建监测位置，海温记录仍须来自真实数据导入。历史坐标不可覆盖修改。
            </Notice>
            <Field label="网格名称">
              <input name="name" required maxLength={120} />
            </Field>
            <Field label="唯一代码">
              <input name="code" required maxLength={80} />
            </Field>
            <div className="form-row">
              <Field label="纬度 / °N">
                <input
                  name="latitude"
                  type="number"
                  required
                  min={-90}
                  max={90}
                  step="0.0001"
                />
              </Field>
              <Field label="经度 / °E">
                <input
                  name="longitude"
                  type="number"
                  required
                  min={-180}
                  max={180}
                  step="0.0001"
                />
              </Field>
            </div>
            <Field label="所属海域">
              <select name="area_id" required>
                <option value="">选择海域</option>
                {areas.data?.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </Field>
            {error != null && <ErrorNotice error={error} />}
            <div className="modal-actions">
              <button
                type="button"
                className="button secondary"
                onClick={() => setCreateOpen(false)}
              >
                取消
              </button>
              <button className="button primary" disabled={saving}>
                {saving ? "保存中…" : "创建网格"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
