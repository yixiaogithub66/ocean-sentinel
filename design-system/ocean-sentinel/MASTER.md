# 海温智测 / Ocean Sentinel — Design system

Updated 2026-11-08. The existing research workspace is refreshed using the explicitly requested `landing-page-design` skill. Its visual rules apply to this application; marketing sections, testimonials, pricing and promotional claims do not belong in this product.

## Product and composition

- Purpose: help Chinese-speaking analysts inspect real NOAA sea-surface-temperature data, follow anomalies, inspect forecasts and execute auditable queries.
- The overview leads with the latest available dataset date, historical-data label, four measured metrics, the geographic distribution and the time series. The primary action opens the observation workflow.
- Flat cool gray workspace `#F3F6F7`, white bordered content, restrained teal emphasis. No background gradients. Charts use flat data fills.
- Desktop sidebar: 240px wide, inset 16px on all applicable edges, 16px radius, neutral dark `#181818`. Inner dark surfaces use `#1F1F1F`, `#272727` and `#313131`. Ocean teal remains an accent, not a dark navy surface.
- Floating white top bar: 16px from the top, 32px horizontal margins, 12px radius, translucent white with blur. Content uses 32px padding and 24px main gaps. At 1280px and below, padding steps down to 24px.
- Main cards use 16px corners and 24px padding; metric cards use 12px corners. Cards have complete borders. Lists are visibly grouped without edge-to-edge decorative rules.

## Tokens and typography

The single primary family is locally bundled **Manrope Variable**. Chinese glyphs use Microsoft YaHei, PingFang SC or Noto Sans SC as necessary script coverage; this is not a decorative font pairing. **Geist Mono Variable** is locally bundled for code, query output and numeric data where alignment is useful. Main metric numbers use Manrope with tabular numerals. No remote font request is necessary.

Every typography choice resolves to a reusable kebab-case class and CSS font shorthand token in `frontend/src/styles.css`:

| Group   | Tokens                                              | Size / line height                       | Weight               |
| ------- | --------------------------------------------------- | ---------------------------------------- | -------------------- |
| Heading | `heading-1` to `heading-6`                          | 60/60, 48/48, 36/40, 30/36, 24/32, 20/28 | 600                  |
| Title   | `title-1` to `title-5`                              | 20/28, 18/28, 16/24, 14/20, 12/16        | 500                  |
| Body    | `body-1` to `body-6`                                | 16/24 for 1–3, 14/20 for 4–6             | 600, 500, 400        |
| Button  | `button-lg`, `button-md`, `button-sm`, `button-xsm` | 18/28, 16/24, 14/20, 12/16               | 600                  |
| Caption | `caption-1` to `caption-5`                          | 14/20 for 1–2, 12/16 for 3–5             | 500/400, 600/500/400 |

- Page heading: Heading 4, 30/36. Desktop metric: Heading 3, 36/40. Mobile metric: Heading 4, 30/36. Card heading: Title 3, 16/24.
- Minimum interface text is 12/16. Main body and tables use 14/20; large text inputs and the principal action use 16/24.
- No italic or ultra-bold type. Headings use `text-wrap: balance`, prose `text-wrap: pretty`. Body copy does not introduce decorative hyphens.
- Spacing tokens: `space-0/25/50/75/100/200/300/400/500/600/700/800/900`, mapping to **0, 2, 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 96px**. Padding, margins and gaps use this scale. Geometric dimensions and chart coordinates are not spacing tokens.
- Corner radii: 4, 6, 8, 12, 16, 24px or full. When a nested gap is under 32px, subtract the gap from the outer radius if the result remains above 2px.

## Color roles

| Role           | Token                | Value     |
| -------------- | -------------------- | --------- |
| Primary text   | `--ink`              | `#1E343B` |
| Secondary text | `--muted`            | `#63777E` |
| Ocean action   | `--teal`             | `#087F8C` |
| Ocean hover    | `--teal-strong`      | `#066974` |
| Border         | `--border`, `--line` | `#DCE5E7` |
| Workspace      | `--bg`               | `#F3F6F7` |
| Card           | `--surface`          | `#FFFFFF` |
| Subtle surface | `--surface-soft`     | `#F7F9FA` |
| Ocean surface  | `--surface-teal`     | `#EDF7F6` |
| Danger         | `--danger`           | `#B23C34` |
| Warning        | `--warm`             | `#916119` |

Badges show readable status text alongside semantic color. Error, empty and stale states remain visible; color never carries the complete meaning.

## Controls, states and motion

- Buttons use 8px vertical and 12px horizontal padding, with at least 44px height. Small text variants retain the same touch target. Icon-only controls have accessible names.
- Phosphor is the shared icon source. Decorative icons are hidden from assistive technology.
- Hover changes the local surface; pressed controls can scale to 0.98. Focus is a visible 3px ocean ring with 4px offset.
- Loading uses blocks and lines shaped like content, plus an explicit status message. Pending action icons become muted; no rotating spinner is used.
- Main empty states explain what data or action is needed. Inline errors explain failure and offer a retry where supported. SQL and forecast results appear only after actual service success.
- Only `transform` and `opacity` animate. Shared curve: `cubic-bezier(0.22, 1, 0.36, 1)`; interaction 300ms, navigation 500ms. Skeleton pulse varies opacity only. Reduced motion removes animation and movement while retaining state visibility.

## Responsive and accessibility behavior

- Above 1180px: full 240px sidebar. From 801px through 1180px: 80px icon rail with named links/tooltips. At 800px and below: full-height inset navigation panel with independent scrolling, explicit close control and backdrop. Closed navigation is hidden and inert; open navigation traps focus and Escape closes it.
- Mobile links rise by 24px and fade in with 60ms stagger, capped at 360ms. Reduced motion shows them immediately.
- At 800px, metrics become two columns and the principal map moves above the contextual cards. At 540px, secondary grids and AI reference cards become one column; filters wrap and the query action spans the available width.
- Wide tables scroll inside `.table-wrap`; code wraps or scrolls locally. No clipping is used to hide general page overflow.
- The 390px viewport is a release check. Controls remain at least 44px, labels stay readable and keyboard focus is visible.
- Semantic headings, nav, main, sections and table captions; skip-to-content link; dialog keyboard dismissal, focus containment and focus restoration. A branded missing-page view offers a route back.

## Data truth and provenance

- NOAA OISST v2.1 cells represent daily 0.25° **gridded analysis**, not physical measuring stations.
- The latest available data date, original source and historical/stale label remain visible. Missing values stay missing. No invented observations, model calls, benchmarks or forecasts.
- Forecast curves and empirical intervals stay distinct from historical analysis values. Evaluation metrics describe actual runs and temporal splits.
- Mapping uses bundled public-domain Natural Earth 110m land geometry and real WGS84 cell coordinates. A coordinate scatter fallback survives map failure. Source attribution stays visible.
- AI analysis preserves safe semantic views, inspectable SQL and execution provenance. UI presentation never claims the model succeeded before the service returns.

## Implementation boundary

`frontend/src/styles.css` owns shared foundations, controls, shell, surfaces, all page families, responsive states and reduced-motion behavior. `frontend/src/pages/workflow-refinement.css` owns only additional AI/observation workflow layouts using the shared tokens. Avoid appending corrective duplicates to the global stylesheet; revise the owning component rule or breakpoint.

Visual guidance is not verification evidence. Build, tests and browser findings are recorded separately by the lead in the release verification notes.
