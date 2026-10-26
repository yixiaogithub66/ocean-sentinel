# Ocean Sentinel / 海温智测 — Design system

Validated guidance: ui-ux-pro-max query `research data dashboard`, 2026-10-26, resolves to **Analytics Dashboard / Data-Dense Dashboard**. Use its dense card grid, hover tooltip, visible filter, row highlighting, data-export and keyboard/contrast requirements. The returned **Enterprise Gateway landing pattern** is not applicable and is not adopted. This document records the project's intentional design decisions; it is not a persisted unverified generator output.

- Product: Chinese local-first ocean-data analysis workspace, not a marketing page.
- Composition: 232px deep-navy sidebar; white top bar; cool off-white workspace; white bordered cards. Main visual: geographic ocean analysis and source-labelled time series. Flat surfaces, restrained 10px corners, sparse shadows.
- Palette: navy `#092D40`, active navy `#14475B`, teal `#087F8C`, bright mint `#4BD4BA`, text `#163647`, secondary `#5B7180`, background `#F3F6F8`, border `#DCE5EA`, warning `#B77016`, danger `#C34840`.
- Typography: system `Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Microsoft YaHei, PingFang SC, sans-serif`; numerical data `ui-monospace, Cascadia Code, Consolas, monospace`. No remote font dependency. 14–16px body, 30px page heading, 34px primary metric.
- Scale: 4/8px rhythm; 24px workspace padding; 20px card padding; 16px between cards. Controls at least 40–44px, visible keyboard focus.
- Icons: Lucide 18–20px, stroke 1.7–2; decorative icons aria-hidden. Icon-only controls named.
- Data truth: no fake sample metrics or charts; render loading, connection error and empty states. NOAA OISST cells are analysis grid cells, not physical stations. Latest available date stays visible. Missing data stays null. Forecasts and empirical intervals are explicitly labelled.
- Mapping: bundled Natural Earth 110m land geometry, public domain; true WGS84 scatter coordinates. Physical land only; no inferred administrative borders. A coordinate scatter fallback survives map load errors; source attribution is visible.
- Accessibility: semantic headings, form labels, buttons, table captions; no colour-only states. Dialog keyboard dismissal and focus. Motion is subtle and disabled by `prefers-reduced-motion`.
- Responsive: 1100px compact sidebar; 800px icon navigation and stacked grids; 520px stacked filters/cards. Wide tables remain locally scrollable, without page horizontal overflow.
