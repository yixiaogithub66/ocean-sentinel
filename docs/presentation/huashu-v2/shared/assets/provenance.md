# Deck redesign asset provenance

Prepared 2026-11-08; verified at 2026-11-08T15:16:55Z (UTC).
All files here are local presentation assets. No source observations were synthesized.

## Brand assets

- `favicon.svg`: exact copy of `frontend/public/favicon.svg`, without changes. This is the repository's favicon: dark rounded square and two mint wave strokes.
- `brand-waves.svg`: static SVG export of the current `Logo` component's `Waves` glyph in `frontend/src/App.tsx:60`, imported through `frontend/src/icons.ts:47` from `@phosphor-icons/react` (`^2.1.10`). Export uses the existing `size={27}`, `strokeWidth={1.8}`, and CSS foreground `#77dec9` from `frontend/src/styles.css:555`. It preserves the existing glyph path. The current app's containing brand box is 40 x 40 px, background `#272727`, 1px `#313131` border, radius 8px; the exported glyph has a transparent background. The app wordmark is “海温智测 / OCEAN SENTINEL”.
- The favicon and app logo glyph are both existing project brand assets, but have distinct path geometry. Use `brand-waves.svg` when matching the current app header.

## Geography

- `land-110m.geojson`: exact copy of `frontend/public/data/land-110m.geojson`.
- Name embedded in source: `ne_110m_land`; geographic CRS is WGS84 longitude/latitude (CRS84).
- `frontend/README.md` documents the upstream source as [Natural Earth vector, ne_110m_land.geojson](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_land.geojson) and the [Natural Earth public-domain terms](https://www.naturalearthdata.com/about/terms-of-use/).
- This asset contains physical land outlines at 1:110m scale. It is not an administrative boundary dataset. Plot data at their original WGS84 coordinates; the dots are analysis grid-cell centers, not physical measuring stations.

## Latest cell snapshot

- `latest-cells.json`: compact projection of the running local API's `GET http://127.0.0.1:8000/api/v1/dashboard`, preserving the original numeric `latitude`, `longitude`, `sst`, and `anomaly` for every point whose `observed_on` equals `latest_date`.
- Shape: `{date,source,points:[{latitude,longitude,sst,anomaly}]}`. `date` is `2025-12-31`; source is `NOAA OISST v2.1 日海温网格分析（最终版）`.
- Verified 173 points, 173 distinct coordinate pairs, all SST values present. Latest-date SST range: 2.53–29.92 °C; anomaly range: −4.78–5.14 °C.
- Data-source record read with `GET /api/v1/data/sources`: id 1, code `noaa-oisst-v2.1-final`; provider URL `https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg.csv`; stored license `NOAA public domain; cite NOAA OISST v2.1 and preserve provenance`.
- Dataset coverage in the dashboard: `2023-01-01` through `2025-12-31`. This is a historical snapshot and is not current/live ocean data. SST is in °C; anomaly is the provider's anomaly, also in °C. NOAA OISST is a 0.25-degree gridded analysis, not individual station measurements.

## Example observation series and existing forecasts

- `example-series.json`: original response body from `GET /api/v1/points/140/series?start_date=2025-10-03&end_date=2025-12-31`.
- Point id 140 was verified by the returned coordinates: 29.125°N, 123.125°E. The file contains 90 consecutive daily observed SST/anomaly records, with no missing calendar dates. First SST/anomaly: 28.65/3.62 °C on 2025-10-03. Last: 20.16/4.11 °C on 2025-12-31.
- `example-forecasts.json`: original response body from `GET /api/v1/forecasts?point_id=140`, including three existing completed runs and nine existing forecast rows. No prediction endpoint was called and no model was executed for this extraction.
- For one clean chart, select run id 3 (created `2026-10-26T19:12:06.114542+08:00`, trained through `2025-12-31`). Its existing prediction values are: 2026-01-01 = 19.9844 °C [19.5896, 20.3792]; 2026-01-02 = 19.9367 °C [19.2386, 20.6348]; 2026-01-03 = 19.8850 °C [18.9286, 20.8415]. These are model outputs after the historical dataset cutoff, not observations or current forecasts.
- Run 3 stored test MAE: selected/model 0.308043 °C, persistence baseline 0.351250 °C. Its protocol is expanding-window weekly rolling origins, with model selection and interval calibration using validation data only. Interval level is 0.9, with per-horizon empirical test coverage recorded separately. Preserve these distinctions in presentation labels.
- `metrics.data_age_days` is a value stored when the forecast was run in October 2026. It is not the current dataset age as of this extraction date.

## Read-only extraction and checks

- Read `docs/architecture.md` and `docs/api-contract.md` before extraction. Local API health reported status `ok` and database `connected`.
- Authentication used the configured local credentials only in memory via the documented login endpoint. All science/data retrieval used GET; no database mutation, import, alert evaluation, language-model call, or forecast run was requested. No credential or bearer token is included in these files.
- JSON files were parsed successfully. Counts, distinct coordinates, non-null SST values, example coordinates, and daily continuity were checked directly against these saved files.

## SHA-256

| File | SHA-256 |
|---|---|
| `favicon.svg` | `b4e3c0eec9e4d3d13397c1c58afcbfd36d53cd7b4a9adcf46b615dedd529a661` |
| `brand-waves.svg` | `7146dd151320f3ab71f588b71578c91dbbd5755a21cc3a7346ef72914a142bb8` |
| `land-110m.geojson` | `9e0729ee253ca7d7a5c4ae9395fb1902264c5377c52e224d13dd85010e2835d9` |
| `latest-cells.json` | `567fff2524a91864b1918a1884a40aeccdc19af446ed73b6c1b3c44044af8d34` |
| `example-series.json` | `07a75213741614e6bda5bfc09ec92c1c3bfe82eb3e11c97d3a870d3bc8d2c4a8` |
| `example-forecasts.json` | `1d896d542f774872afe9779edffc72c7eb2ccf1c10fb63291c4eec5b8ae88854` |
