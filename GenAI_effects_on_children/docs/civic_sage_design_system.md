---
name: "Civic Sage"
description: "Warm civic editorial design system for policy researchers, educators, and AI ethics teams scanning GenAI's impact on children."
---

## Overview

Civic Sage brings the calm authority of public-interest research institutes and long-form policy journals to strategic horizon scanning. Designed for policy analysts, educators, and AI ethics teams, it balances analytical rigor with human warmth—avoiding both cold, robotic tech-dashboard clichés and overly playful, childlike aesthetics. The visual language pairs a grounded **Editorial Minimalism** layout with warm alabaster paper surfaces, deep forest sage anchors, and clear semantic signals for beneficial impacts, emerging trends, and child-safety risks.

## Colors

The palette is anchored by a deep **Forest Sage** primary for navigation and key actions, paired with **Warm Ochre** for rising trends and **Terracotta** for risk signals. Surfaces use warm, paper-like neutrals so long research sessions feel comfortable on the eyes, while dedicated semantic roles (`positive`, `trending`, `risk`) ensure charts comparing beneficial versus harmful GenAI effects remain immediately legible.

- **Primary (Forest Sage):** Conveys trust, stewardship, and measured public-interest authority.
- **Secondary (Warm Ochre / Trending):** Highlights rising topics, velocity shifts, and emerging signals without triggering alarm.
- **Positive (Botanical Green):** Marks beneficial GenAI applications such as personalized tutoring, accessibility, and creative scaffolding.
- **Risk (Terracotta):** Flags high-priority harms, privacy gaps, and developmental concerns.

```yaml
colors:
  light:
    primary: "#0E5244"
    on-primary: "#FFFFFF"
    primary-container: "#2D6A5B"
    on-primary-container: "#A9E7D4"
    secondary: "#8D4F00"
    on-secondary: "#FFFFFF"
    secondary-container: "#FCA550"
    on-secondary-container: "#6F3D00"
    tertiary: "#264684"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#405E9E"
    on-tertiary-container: "#CDDAFF"
    error: "#A7382B"
    on-error: "#FFFFFF"
    error-container: "#FFDAD5"
    on-error-container: "#872017"
    background: "#F6FBF3"
    on-background: "#181D18"
    surface: "#F6FBF3"
    surface-dim: "#D7DBD4"
    surface-bright: "#F6FBF3"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F1F5ED"
    surface-container: "#EBEFE8"
    surface-container-high: "#E5E9E2"
    surface-container-highest: "#DFE4DC"
    on-surface: "#181D18"
    surface-variant: "#DBE5E0"
    on-surface-variant: "#404945"
    outline: "#707975"
    outline-variant: "#BFC9C4"
    inverse-surface: "#2D322D"
    inverse-on-surface: "#EEF2EA"
    inverse-primary: "#95D3C0"
    shadow: "#000000"
    scrim: "#000000"
    positive: "#006C49"
    on-positive: "#FFFFFF"
    positive-container: "#8CF7C3"
    on-positive-container: "#002113"
    risk: "#A7382B"
    on-risk: "#FFFFFF"
    risk-container: "#FFDAD5"
    on-risk-container: "#410000"
    trending: "#8D4F00"
    on-trending: "#FFFFFF"
    trending-container: "#FFDCC0"
    on-trending-container: "#2E1600"
  dark:
    primary: "#95D3C0"
    on-primary: "#00382D"
    primary-container: "#2D6A5B"
    on-primary-container: "#A9E7D4"
    secondary: "#FFB877"
    on-secondary: "#4B2700"
    secondary-container: "#9F5900"
    on-secondary-container: "#FFE8D7"
    tertiary: "#AFC6FF"
    on-tertiary: "#042D6B"
    tertiary-container: "#405E9E"
    on-tertiary-container: "#CDDAFF"
    error: "#FFB4A8"
    on-error: "#660604"
    error-container: "#872017"
    on-error-container: "#FFDAD5"
    background: "#101510"
    on-background: "#DFE4DC"
    surface: "#101510"
    surface-dim: "#101510"
    surface-bright: "#353A35"
    surface-container-lowest: "#0B0F0B"
    surface-container-low: "#181D18"
    surface-container: "#1C211C"
    surface-container-high: "#262B26"
    surface-container-highest: "#313631"
    on-surface: "#DFE4DC"
    surface-variant: "#404945"
    on-surface-variant: "#BFC9C4"
    outline: "#89938F"
    outline-variant: "#404945"
    inverse-surface: "#DFE4DC"
    inverse-on-surface: "#2D322D"
    inverse-primary: "#2B685A"
    shadow: "#000000"
    scrim: "#000000"
    positive: "#6FDBA8"
    on-positive: "#003824"
    positive-container: "#005236"
    on-positive-container: "#8CF7C3"
    risk: "#FFB4A8"
    on-risk: "#660604"
    risk-container: "#872017"
    on-risk-container: "#FFDAD5"
    trending: "#FFB877"
    on-trending: "#4B2700"
    trending-container: "#6C3B00"
    on-trending-container: "#FFDCC0"
```

## Typography

Civic Sage pairs **Crimson Pro** for editorial headlines and brief titles with **PT Sans** for high-legibility chart labels, body copy, and filter controls, and **PT Mono** for tabular metrics, confidence intervals, and trend deltas. Sizes follow a 1.25 modular scale, with mobile counterparts for all headings above `32px`.

```yaml
typography:
  display-lg:
    fontFamily: "Crimson Pro"
    fontSize: 44px
    fontWeight: 600
    lineHeight: 48px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Crimson Pro"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Crimson Pro"
    fontSize: 36px
    fontWeight: 600
    lineHeight: 44px
    letterSpacing: -0.25px
  headline-lg-mobile:
    fontFamily: "Crimson Pro"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: 0px
  headline-md:
    fontFamily: "Crimson Pro"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: 0px
  headline-sm:
    fontFamily: "PT Sans"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "PT Sans"
    fontSize: 16px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "PT Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "PT Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  label-lg:
    fontFamily: "PT Sans"
    fontSize: 14px
    fontWeight: 700
    lineHeight: 20px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "PT Sans"
    fontSize: 12px
    fontWeight: 700
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "PT Mono"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

The dashboard uses a **12-column Fluid Grid** on desktop (max-width `1360px`) with `24px` gutters and a fixed `240px` left navigation rail, collapsing to a 4-column layout with `16px` gutters on mobile (`< 768px`) and 8-column on tablet (`768px–1199px`). A strict `4px` base unit structures all spacing, separating internal card padding (`16px`–`20px`) from section-level gaps (`32px`–`48px`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Civic Sage relies on **Tonal Layers** and **Low-Contrast Outlines** rather than heavy drop shadows. Primary dashboard cards sit on `surface-container-lowest` (`#FFFFFF` in light mode) over a `surface` (`#F6FBF3`) canvas, framed by `1px` `outline-variant` borders. Popovers and filter menus use a soft ambient shadow (`0 8px 24px rgba(24, 29, 24, 0.08)`).

## Shapes

Corners are softly structured—never pill-heavy or brutally sharp—to feel approachable yet scholarly. Data cards and chart panels use `12px` (`md`), interactive buttons and inputs use `8px` (`DEFAULT`), and status tags use `full` pills.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is calm and deliberate, reinforcing the feeling of turning pages in a well-organized research brief. Interactive hover states respond quickly (`120ms`), while chart transitions and drawer reveals decelerate smoothly (`260ms`). Continuous loops are avoided; `prefers-reduced-motion` disables non-essential transitions.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 260ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 160ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

Copy is **measured, evidence-led, and plain-spoken**—avoiding alarmist hype or cold technical jargon. Use sentence case for all headings, chart titles, and button labels. Prefer clear, consistent terminology ("Signal", "Evidence score", "Age cohort", "Risk severity") and verb-first action labels ("Export brief", "Filter by age group"). Empty states explain what filter narrowed the results and offer a one-click reset; numbers use compact formatting (`1.4k` signals, `+18%` QoQ) with explicit timeframes.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
