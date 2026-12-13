import { describe, expect, it } from "vitest";
import { fillDailyTrendGaps } from "./charts";

// Synthetic chart points exercise calendar spacing, not ocean observations.
describe("fillDailyTrendGaps", () => {
  it("inserts null values for missing dates between observed dates", () => {
    expect(
      fillDailyTrendGaps([
        { date: "2024-03-10", sst: 20, anomaly: 0.4 },
        { date: "2024-03-12", sst: 22, anomaly: 0.8 },
      ]),
    ).toEqual([
      { date: "2024-03-10", sst: 20, anomaly: 0.4 },
      { date: "2024-03-11", sst: null, anomaly: null },
      { date: "2024-03-12", sst: 22, anomaly: 0.8 },
    ]);
  });

  it("keeps missing leading and trailing days within the requested window", () => {
    expect(
      fillDailyTrendGaps(
        [{ date: "2024-03-11", sst: 21, anomaly: 0.5 }],
        "2024-03-10",
        "2024-03-12",
      ),
    ).toEqual([
      { date: "2024-03-10", sst: null, anomaly: null },
      { date: "2024-03-11", sst: 21, anomaly: 0.5 },
      { date: "2024-03-12", sst: null, anomaly: null },
    ]);
  });

  it("preserves month and leap-day spacing", () => {
    expect(
      fillDailyTrendGaps([
        { date: "2024-03-01", sst: 21, anomaly: null },
        { date: "2024-02-28", sst: 20, anomaly: 0.4 },
      ]),
    ).toEqual([
      { date: "2024-02-28", sst: 20, anomaly: 0.4 },
      { date: "2024-02-29", sst: null, anomaly: null },
      { date: "2024-03-01", sst: 21, anomaly: null },
    ]);
  });

  it("returns no dates when the API provides no trend points", () => {
    expect(fillDailyTrendGaps([])).toEqual([]);
  });
});
