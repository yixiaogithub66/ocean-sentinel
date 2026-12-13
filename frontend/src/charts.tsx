import { useEffect, useMemo, useRef, useState } from "react";
import * as echarts from "echarts/core";
import { LineChart, ScatterChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  GeoComponent,
  DataZoomComponent,
  MarkLineComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsCoreOption } from "echarts/core";
import type { Dashboard, Forecast, SeriesRow } from "./types";
import { Empty, SectionTabs, number } from "./components";
echarts.use([
  LineChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  GeoComponent,
  DataZoomComponent,
  MarkLineComponent,
  CanvasRenderer,
]);
type ChartEvent = { data?: { id?: number } };
export function Chart({
  option,
  height = 300,
  label,
  onClick,
}: {
  option: EChartsCoreOption;
  height?: number;
  label: string;
  onClick?: (event: ChartEvent) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: "canvas" });
    chart.setOption({
      textStyle: {
        fontFamily: '"Manrope Variable", "Microsoft YaHei", sans-serif',
        fontSize: 12,
      },
      ...option,
    });
    if (onClick)
      chart.on("click", (event) => {
        const data = event.data;
        if (
          data &&
          typeof data === "object" &&
          !Array.isArray(data) &&
          "id" in data
        )
          onClick({ data: { id: Number(data.id) } });
      });
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(ref.current);
    void document.fonts?.ready.then(() => {
      if (!chart.isDisposed()) chart.resize();
    });
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [option, onClick]);
  return (
    <div
      ref={ref}
      style={{ height, width: "100%" }}
      role="img"
      aria-label={label}
    />
  );
}
const palette = {
  teal: "#087f8c",
  mint: "#50c6b4",
  orange: "#cf8a3b",
  muted: "#708594",
  grid: "#e9eff2",
};
const axis = {
  axisLine: { show: false },
  axisTick: { show: false },
  axisLabel: { color: palette.muted, fontSize: 12 },
  splitLine: { lineStyle: { color: palette.grid, type: "dashed" } },
};
type DailyTrendPoint = {
  date: string;
  sst: number | null;
  anomaly: number | null;
};

export function fillDailyTrendGaps(
  data: Dashboard["trend"],
  startDate?: string,
  endDate?: string,
): DailyTrendPoint[] {
  if (!data.length) return [];

  const sorted = [...data].sort((left, right) =>
    left.date.localeCompare(right.date),
  );
  const pointsByDate = new Map(sorted.map((point) => [point.date, point]));
  const firstDate = startDate ?? sorted[0].date;
  const lastDate = endDate ?? sorted[sorted.length - 1].date;
  const current = new Date(`${firstDate}T00:00:00Z`);
  const dailyPoints: DailyTrendPoint[] = [];

  while (current.toISOString().slice(0, 10) <= lastDate) {
    const date = current.toISOString().slice(0, 10);
    const point = pointsByDate.get(date);
    dailyPoints.push({
      date,
      sst: point?.sst ?? null,
      anomaly: point?.anomaly ?? null,
    });
    current.setUTCDate(current.getUTCDate() + 1);
  }

  return dailyPoints;
}

export function TrendChart({
  data,
  height = 270,
  startDate,
  endDate,
}: {
  data: Dashboard["trend"];
  height?: number;
  startDate?: string;
  endDate?: string;
}) {
  const dailyData = useMemo(
    () => fillDailyTrendGaps(data, startDate, endDate),
    [data, startDate, endDate],
  );
  const option = useMemo<EChartsCoreOption>(
    () => ({
      animation: false,
      color: [palette.teal, palette.orange],
      tooltip: {
        trigger: "axis",
        valueFormatter: (value: unknown) => `${number(value)} °C`,
      },
      legend: {
        top: 2,
        left: "center",
        icon: "circle",
        itemWidth: 8,
        itemHeight: 8,
        textStyle: { color: palette.muted, fontSize: 12 },
      },
      grid: { left: 45, right: 42, top: 67, bottom: 32 },
      xAxis: {
        ...axis,
        type: "category",
        boundaryGap: false,
        data: dailyData.map((x) => x.date),
        axisLabel: {
          ...axis.axisLabel,
          formatter: (value: string) => value.slice(5),
        },
        splitLine: { show: false },
      },
      yAxis: [
        {
          ...axis,
          type: "value",
          name: "海温 °C",
          nameGap: 15,
          nameTextStyle: { color: palette.muted, fontSize: 12 },
          scale: true,
        },
        {
          ...axis,
          type: "value",
          name: "距平 °C",
          nameGap: 15,
          nameTextStyle: { color: palette.muted, fontSize: 12 },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: "平均海温",
          type: "line",
          symbol: "none",
          lineStyle: { width: 2.5 },
          connectNulls: false,
          data: dailyData.map((x) => x.sst),
          areaStyle: { color: "#087f8c10" },
        },
        {
          name: "平均距平",
          type: "line",
          symbol: "none",
          yAxisIndex: 1,
          lineStyle: { width: 1.6, type: "dashed" },
          connectNulls: false,
          data: dailyData.map((x) => x.anomaly),
        },
      ],
    }),
    [dailyData],
  );
  if (!data.length)
    return (
      <Empty
        title="尚无时间序列"
        description="导入数据后显示已覆盖日期的区域均值。"
      />
    );
  return (
    <Chart
      option={option}
      height={height}
      label={`海温与距平趋势，共 ${data.length} 个日期。海温和距平分别使用左右坐标轴。`}
    />
  );
}
let landPromise: Promise<void> | null = null;
export function CellMap({
  points,
  onSelect,
}: {
  points: Dashboard["points"];
  onSelect?: (id: number) => void;
}) {
  const [metric, setMetric] = useState("sst");
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!landPromise)
      landPromise = fetch("/data/land-110m.geojson")
        .then((r) => {
          if (!r.ok) throw new Error("map");
          return r.json();
        })
        .then((geo) => {
          echarts.registerMap("natural-earth-land", geo);
        });
    let active = true;
    landPromise
      .then(() => {
        if (active) setReady(true);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, []);
  const option = useMemo<EChartsCoreOption>(() => {
    const values = points
      .filter((p) => p[metric === "sst" ? "sst" : "anomaly"] != null)
      .map((p) => ({
        id: p.id,
        name: p.name,
        value: [
          p.longitude,
          p.latitude,
          p[metric === "sst" ? "sst" : "anomaly"],
        ],
      }));
    const coords = points.length
      ? {
          west: Math.min(105, ...points.map((p) => p.longitude)) - 1,
          east: Math.max(134, ...points.map((p) => p.longitude)) + 1,
          south: Math.min(8, ...points.map((p) => p.latitude)) - 1,
          north: Math.max(40, ...points.map((p) => p.latitude)) + 1,
        }
      : { west: 104, east: 135, south: 7, north: 41 };
    const temps = values.map((p) => p.value[2] as number);
    const min =
      metric === "anomaly"
        ? -Math.max(2, ...temps.map(Math.abs))
        : Math.floor(Math.min(10, ...temps));
    const max = metric === "anomaly" ? -min : Math.ceil(Math.max(30, ...temps));
    return {
      backgroundColor: "#edf4f6",
      animation: false,
      tooltip: {
        trigger: "item",
        renderMode: "richText",
        confine: true,
        formatter: (raw: unknown) => {
          const p = raw as { data?: { name: string; value: number[] } };
          if (!p.data) return "";
          return `${p.data.name}\n${metric === "sst" ? "海表温度" : "海温距平"}：${number(p.data.value[2])} °C\n${number(p.data.value[1], 3)}°N, ${number(p.data.value[0], 3)}°E`;
        },
      },
      visualMap: {
        type: "continuous",
        min,
        max,
        dimension: 2,
        calculable: false,
        orient: "horizontal",
        left: 20,
        bottom: 14,
        itemWidth: 9,
        itemHeight: 155,
        text: [`${max} °C`, `${min} °C`],
        textStyle: { color: "#4e6878", fontSize: 12 },
        inRange: {
          color:
            metric === "anomaly"
              ? ["#337da9", "#96ccda", "#f7f6dc", "#e8ab5a", "#c75b43"]
              : ["#3e86b3", "#55b7ba", "#8ad4b4", "#ecdb86", "#e48a51"],
        },
      },
      ...(ready
        ? {
            geo: {
              map: "natural-earth-land",
              roam: true,
              boundingCoords: [
                [coords.west, coords.north],
                [coords.east, coords.south],
              ],
              left: 8,
              right: 8,
              top: 8,
              bottom: 8,
              silent: true,
              aspectScale: 1,
              itemStyle: {
                areaColor: "#d2dfe0",
                borderColor: "#b8cbcc",
                borderWidth: 0.8,
              },
              emphasis: { disabled: true },
            },
          }
        : {
            grid: { top: 24, right: 30, bottom: 65, left: 55 },
            xAxis: {
              ...axis,
              min: coords.west,
              max: coords.east,
              name: "经度 °E",
              nameLocation: "middle",
              nameGap: 25,
            },
            yAxis: {
              ...axis,
              min: coords.south,
              max: coords.north,
              name: "纬度 °N",
            },
          }),
      series: [
        {
          type: "scatter",
          coordinateSystem: ready ? "geo" : "cartesian2d",
          symbolSize: Math.min(
            10,
            Math.max(4, 600 / Math.sqrt(Math.max(1, values.length))),
          ),
          itemStyle: {
            opacity: 0.88,
            borderColor: "#ffffff88",
            borderWidth: 0.5,
          },
          data: values,
          emphasis: {
            scale: 1.7,
            itemStyle: { borderColor: "#163647", borderWidth: 1 },
          },
        },
      ],
    };
  }, [points, metric, ready]);
  return (
    <div className="map-container">
      <div className="map-tools">
        <SectionTabs
          label="地图指标"
          tabs={[
            { id: "sst", label: "海表温度" },
            { id: "anomaly", label: "海温距平" },
          ]}
          active={metric}
          onChange={setMetric}
        />
        <span
          className="map-coordinate"
          title="原生产品分辨率为0.25°；当前展示导入的抽样子集，网格间距由抽样步长决定。"
        >
          WGS84 · 原生 0.25°
        </span>
      </div>
      <Chart
        option={option}
        height={520}
        label={`中国近海温度分析网格地理分布，${points.length} 个网格点，颜色表示${metric === "sst" ? "海表温度" : "距平"}。`}
        onClick={
          onSelect
            ? (e) => {
                if (e.data?.id) onSelect(e.data.id);
              }
            : undefined
        }
      />
      {!points.length && (
        <div className="map-empty-label">
          暂无网格数据 · 导入后显示真实空间分布
        </div>
      )}
      <div className="map-credit">
        {failed
          ? "底图不可用，已显示经纬度散点"
          : "陆地底图：Natural Earth 1:110m（公共领域）"}{" "}
        · 仅供数据分析
      </div>
    </div>
  );
}
export function ForecastChart({
  observations,
  forecasts,
}: {
  observations: SeriesRow[];
  forecasts: Forecast[];
}) {
  const option = useMemo<EChartsCoreOption>(() => {
    const history = observations.slice(-30);
    const dates = [
      ...new Set([
        ...history.map((x) => x.observed_on),
        ...forecasts.map((x) => x.target_date),
      ]),
    ].sort();
    return {
      color: [palette.teal, palette.orange],
      animation: false,
      tooltip: {
        trigger: "axis",
        valueFormatter: (v: unknown) => `${number(v)} °C`,
      },
      legend: {
        top: 0,
        data: ["历史分析值", "预测海温", "经验区间上界", "经验区间下界"],
        textStyle: { color: palette.muted, fontSize: 12 },
      },
      grid: { top: 72, left: 48, right: 24, bottom: 32 },
      xAxis: {
        ...axis,
        type: "category",
        data: dates,
        axisLabel: {
          ...axis.axisLabel,
          formatter: (value: string) => value.slice(5),
        },
        boundaryGap: false,
      },
      yAxis: { ...axis, type: "value", scale: true, name: "°C" },
      series: [
        {
          type: "line",
          name: "历史分析值",
          symbol: "none",
          data: dates.map(
            (d) => history.find((x) => x.observed_on === d)?.sst ?? null,
          ),
          lineStyle: { width: 2.5 },
        },
        {
          type: "line",
          name: "预测海温",
          symbol: "circle",
          symbolSize: 7,
          lineStyle: { width: 2, type: "dashed" },
          data: dates.map(
            (d) =>
              forecasts.find((x) => x.target_date === d)?.predicted_sst ?? null,
          ),
        },
        {
          type: "line",
          name: "经验区间上界",
          symbol: "none",
          lineStyle: { width: 1, type: "dotted", color: "#cf8a3b88" },
          data: dates.map(
            (d) =>
              forecasts.find((x) => x.target_date === d)?.upper_bound ?? null,
          ),
        },
        {
          type: "line",
          name: "经验区间下界",
          symbol: "none",
          lineStyle: { width: 1, type: "dotted", color: "#cf8a3b88" },
          data: dates.map(
            (d) =>
              forecasts.find((x) => x.target_date === d)?.lower_bound ?? null,
          ),
        },
      ],
    };
  }, [observations, forecasts]);
  return (
    <Chart
      option={option}
      height={310}
      label="网格历史海温及未来一至三天预测，虚线表示模型预测，点线表示经验预测区间。"
    />
  );
}
