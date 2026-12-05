# AgentOS design guide

These are the colours, type and components the app already uses (Tailwind 4 classes). New screens should reuse them so every page looks the same.

## Logo

logo.svg in this folder (copy in public/): a soft green rounded square with a dark green ring and play triangle (an agent running), plus a pink dot on the ring (a human approval). Use it on the login page, the sidebar and the slides. Keep clear space of at least a quarter of its width.

## Colours

Pastel and calm. The palette is defined once in app/globals.css (Tailwind 4 `@theme`), so every page uses the same names.

| Role | Tailwind class | Hex | Used for |
|------|----------------|-----|----------|
| Page background | gray-50 | #faf9f6 | Main area (warm off-white) |
| Card, sidebar | white + border-gray-200 | #ffffff / #e7e4dc | Cards, forms, sidebar. Borders, no heavy shadows |
| Body text | gray-900 / gray-700 | #1f1e1a / #48453d | Text and labels |
| Muted text | gray-500 | #7c776b | Hints, dates, empty states |
| Primary | leaf-700 | #386446 | Primary button, links |
| Success, active nav | leaf-100 / leaf-800 | #e1eee4 / #2e5139 | Done, ready, selected menu item |
| Waiting for you | blush-100 / blush-800 | #f8e3e9 / #773447 | Approval needed |
| Running | butter-100 / butter-800 | #f7eecb / #66501b | Run or step in progress |
| Danger | clay-100 / clay-700 | #f7e0d9 / #883c2b | Failed, blocked, delete, errors |

Status colours are fixed across the app: running = butter, waiting for approval = blush (pink), done = leaf (green), failed / blocked / rejected = clay. Never use colour alone; every badge also has a text label. Charts use leaf-400 (#7cae8b).

## Typography

- Font: IBM Plex Sans, and IBM Plex Mono for code and JSON. Both are bundled with the app (@fontsource), so they work offline.
- Page title: text-2xl font-semibold. Section title: font-semibold. Body: text-sm or base. Hints and meta: text-xs text-gray-500.
- Code and JSON: text-xs on gray-50 with a gray-200 border.
- No emoji anywhere in the interface.

## Spacing and shape

- Page padding p-8; gap between cards space-y-3; inside cards p-4 (lists) or p-6 (forms).
- Corners: rounded (4px) or rounded-md (6px). Cards use a 1px gray-200 border instead of a shadow.
- Focus ring: ring-2 ring-leaf-200 with a leaf-400 border on every input.

## Components

All in frontend/components/ui and frontend/components/runs.

| Component | Use |
|-----------|-----|
| Button (primary, secondary, danger) and buttonClass() for links | Every action. Danger only for delete, reject and stop. |
| Field, Input, Textarea, Select | Every form control, label above, hint below. |
| Badge (gray, green, amber, red, blue) | Short status or tool labels. |
| StatusBadge | Run and step status with the standard colours. |
| StepGraph, StepDetail, ApprovalCard | Run page only. |

## Rules

- One primary button per screen.
- Every list has a loading state and an empty state with one sentence telling the user what to do.
- Errors appear in red text under the form or at the top of the page, in plain words.
- Ask before delete or stop (confirm dialog).
