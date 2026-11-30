---
name: phase-diagram
description: Create the interactive self-contained HTML diagram for a SmartPDF phase (architecture, sequence or state-machine view) in docs/diagrams/. Use at the end of every phase or when asked for a diagram of a phase.
---

# Phase diagram

Output: `docs/diagrams/phase-<n>-<slug>.html` – one file, no build step, no external JS.

## Required structure
- `<title>` = "SmartPDF · Phase <n>" style short name.
- Header: phase number, goal, branch name, requirement IDs covered.
- Tabs (buttons with `role="tab"`) for 2–3 views, e.g. **Architecture**, **Sequence**, **States**.
- Diagram drawn in inline SVG. Every node is a `<g class="node" data-id="...">` and is
  clickable/keyboard-focusable (`tabindex="0"`); selecting it shows a detail panel with:
  responsibility, files implementing it, requirement IDs.
- Sequence views have **Prev / Next / Play** controls that highlight one step at a time and
  show the step's description.
- "What's new in this phase" nodes get the `.new` class (accent outline); earlier-phase nodes
  are rendered muted.
- Links to the other phase diagrams in the footer.

## Styling rules
- Colours as CSS custom properties on `:root`; dark mode via
  `@media (prefers-color-scheme: dark)`. Body has an explicit background.
- System font stack; works at 360 px width (SVG uses `viewBox` + `width:100%`).
- Text in SVG ≥ 12px equivalent; contrast AA.

## Content source
Derive every node and step from the code actually written in the phase (file paths must
exist) and from `docs/REQUIREMENTS.md`. Copy the scaffolding from the latest existing diagram
in `docs/diagrams/` to keep a consistent look.
