import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowDownToLine,
  ArrowUpRight,
  CalendarDays,
  CircleDot,
  Layers3,
  Thermometer,
  Waves,
} from "../icons";
import { api, queryString } from "../api";
import type { Area, Dashboard, SpatialFilter } from "../types";
import {
  Empty,
  PageHeading,
  Panel,
  QueryState,
  Stat,
  Tag,
  number,
  signed,
} from "../components";
import { CellMap, TrendChart } from "../charts";
import SpatialFilterForm from "../SpatialFilter";

function trendWindowStart(
  latestDate: string | null | undefined,
): string | undefined {
  if (!latestDate) return undefined;
  const start = new Date(`${latestDate}T00:00:00Z`);
  start.setUTCDate(start.getUTCDate() - 89);
  return start.toISOString().slice(0, 10);
}

export default function DashboardPage() {
  const [area, setArea] = useState("");
  const [spatialFilter, setSpatialFilter] = useState<SpatialFilter | null>(
    null,
  );
  const navigate = useNavigate();
  const areas = useQuery({
    queryKey: ["areas"],
    queryFn: () => api<Area[]>("/areas"),
  });
  const query = useQuery({
    queryKey: ["dashboard", area, spatialFilter],
    queryFn: () =>
      api<Dashboard>(
        `/dashboard${queryString({
          area_id: area,
          center_lat: spatialFilter?.center_lat,
          center_lon: spatialFilter?.center_lon,
          radius_km: spatialFilter?.radius_km,
        })}`,
      ),
  });
  const data = query.isError ? undefined : query.data;
  const trendStart = trendWindowStart(data?.latest_date);
  const age = data?.latest_date
    ? Math.max(
        0,
        Math.floor(
          (Date.now() - new Date(data.latest_date).getTime()) / 86_400_000,
        ),
      )
    : null;
  return (
    <>
      <PageHeading
        kicker="OCEAN OBSERVATION / 海洋观测"
        title="海域总览"
        description="从最新资料日出发，查看近海温度、距平与待确认异常。"
        action={
          <>
            <select
              aria-label="筛选海域"
              value={area}
              onChange={(e) => setArea(e.target.value)}
            >
              <option value="">全部海域</option>
              {areas.data?.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
            <Link className="button primary" to="/observations">
              <ArrowDownToLine size={17} aria-hidden="true" />
              探索观测数据
            </Link>
          </>
        }
      />
      <Panel
        title="空间半径筛选"
        subtitle="三项参数同时提交，由后端按球面距离筛选 NOAA 分析网格。"
      >
        <SpatialFilterForm
          value={spatialFilter}
          onApply={setSpatialFilter}
          onClear={() => setSpatialFilter(null)}
        />
      </Panel>
      <div
        className={`dataset-strip ${age != null && age > 7 ? "dataset-stale" : ""}`}
      >
        <div>
          <CalendarDays size={16} aria-hidden="true" />
          <strong>最新可用数据</strong>
          <span className="mono">
            {query.isPending
              ? "正在读取"
              : query.isError
                ? "暂不可用"
                : (data?.latest_date ?? "尚未导入")}
          </span>
          {age != null && (
            <span className="freshness">
              {age > 7 ? "历史资料 · " : ""}距今 {age} 天
            </span>
          )}
        </div>
        <span>
          {data?.source_name ?? "NOAA OISST v2.1"}{" "}
          <span className="strip-dot">·</span> 日尺度网格分析，非实时测量
        </span>
      </div>
      <QueryState query={query}>
        <div className="stat-grid">
          <Stat
            label="平均海表温度"
            value={number(data?.mean_sst)}
            unit="°C"
            detail="最新资料日的抽样海洋格心均值"
            icon={<Thermometer size={18} aria-hidden="true" />}
            accent
          />
          <Stat
            label="平均海温距平"
            value={signed(data?.mean_anomaly)}
            unit="°C"
            detail="相对 NOAA 产品参考气候态"
            icon={<Waves size={18} aria-hidden="true" />}
          />
          <Stat
            label="监测网格"
            value={number(data?.point_count, 0)}
            unit="个"
            detail={`${number(data?.observation_count, 0)} 条历史海温记录`}
            icon={<Layers3 size={18} aria-hidden="true" />}
          />
          <Stat
            label="待确认异常"
            value={number(data?.active_alert_count, 0)}
            unit="条"
            detail="依据已启用阈值规则生成"
            icon={<Activity size={18} aria-hidden="true" />}
          />
        </div>
        <div className="overview-grid">
          <Panel
            title="海温空间分布"
            subtitle="点击网格，探索逐日海温记录"
            action={
              <span className="micro-label">
                <CircleDot size={13} aria-hidden="true" /> 分析网格
              </span>
            }
            className="map-panel"
          >
            <CellMap
              points={data?.points ?? []}
              onSelect={(id) => navigate(`/observations?point_id=${id}`)}
            />
          </Panel>
          <div className="overview-side">
            <Panel
              title="海域概况"
              subtitle="按海域筛选，查看格心均值"
              action={<span className="mono panel-index">01</span>}
            >
              <div className="area-list">
                {data?.areas.length ? (
                  data.areas.map((item, index) => (
                    <button
                      key={item.id}
                      className={`area-row ${area === String(item.id) ? "area-selected" : ""}`}
                      aria-pressed={area === String(item.id)}
                      onClick={() =>
                        setArea(area === String(item.id) ? "" : String(item.id))
                      }
                    >
                      <span className="area-number mono">0{index + 1}</span>
                      <span className="area-name">
                        <strong>{item.name}</strong>
                        <small>{item.point_count} 个分析网格</small>
                      </span>
                      <span className="area-temp mono">
                        {number(item.mean_sst)}
                        <small> °C</small>
                      </span>
                      <ArrowUpRight size={15} aria-hidden="true" />
                    </button>
                  ))
                ) : (
                  <Empty
                    title="尚无海域记录"
                    description="导入海温数据后显示海域概况。"
                  />
                )}
              </div>
            </Panel>
            <div className="science-note">
              <div>
                <Waves size={20} aria-hidden="true" />
                <span>了解你的数据</span>
              </div>
              <h3>一张网格，一份海洋分析。</h3>
              <p>
                OISST
                融合卫星与现场观测，形成每日网格分析。图中的格心是分析单元，并非实体测站。
              </p>
              <Link to="/sources">
                查看数据来源
                <ArrowUpRight size={15} aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
        <div className="overview-bottom">
          <Panel
            title="海温变化趋势"
            subtitle={`${trendStart ?? "—"} 至 ${data?.latest_date ?? "—"} · 最近 90 日范围内的日均海温`}
            action={<span className="legend-label">日尺度 / °C</span>}
          >
            <TrendChart
              data={data?.trend ?? []}
              startDate={trendStart}
              endDate={data?.latest_date ?? undefined}
            />
          </Panel>
          <Panel
            title="最近异常"
            subtitle="已生成的规则触发记录"
            action={
              <Link to="/alerts" className="text-link">
                全部
                <ArrowUpRight size={14} aria-hidden="true" />
              </Link>
            }
          >
            {data?.recent_alerts.length ? (
              <div className="recent-alerts">
                {data.recent_alerts.slice(0, 4).map((alert) => (
                  <Link key={alert.id} to="/alerts" className="recent-alert">
                    <span className={`alert-dot alert-dot-${alert.severity}`} />
                    <div>
                      <strong>
                        {alert.point_name || `网格 ${alert.point_id}`}
                      </strong>
                      <p>{alert.message}</p>
                      <small>{alert.observed_on}</small>
                    </div>
                    <Tag value={alert.severity} />
                  </Link>
                ))}
              </div>
            ) : (
              <Empty
                title="暂无异常记录"
                description="导入数据并评估规则后，规则触发情况将在这里显示。"
              />
            )}
          </Panel>
        </div>
      </QueryState>
    </>
  );
}
