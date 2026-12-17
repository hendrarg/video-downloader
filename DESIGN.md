# KlipBox Design Direction

Dial: ENERGY 2 / RHYTHM 2 / MOTION 1

Reading this as: Media capture utility web app for Indonesian and global social media users, in an archival-editorial workbench style, dial ENERGY 2 / RHYTHM 2 / MOTION 1.

## Identity & Tone

- **Product Name**: KlipBox
- **Visual Character**: An archival-editorial capture bench inspired by physical darkroom contact sheets and crisp print-studio tools. No dark-mode-only neon cosplay, no purple-blue AI gradients, no glowing pills, no sparkle icons.
- **Voice**: Direct, practical, Indonesian/English-friendly UI copy. State what a control does and what happened when something fails. Zero buzzwords or fabricated metrics.

## Color Palette (2 Core Neutrals + 1 Deliberate Accent)

### Light Mode (Archival Paper)
- `--bg-canvas`: `#F6F4EF` (warm archival paper canvas; reduces glare vs pure `#FFFFFF`)
- `--bg-surface`: `#FFFFFF` (crisp sheet surface for active capture workbench & cards)
- `--bg-muted`: `#EDEAE2` (secondary recessed surface for format options & history rows)
- `--text-primary`: `#18181B` (16.12:1 on `#F6F4EF`)
- `--text-secondary`: `#52525B` (7.03:1 on `#F6F4EF`, 7.73:1 on `#FFFFFF`)
- `--border-subtle`: `#D6D1C7` (structural hairline divider)
- `--border-control`: `#787267` (4.34:1+ non-text contrast for inputs, checkboxes, focusable controls)
- `--accent`: `#C2410C` (Terracotta vermilion; single deliberate focal accent for primary action buttons & active progress bars; `#FFFFFF` text on `#C2410C` = 5.18:1)
- `--accent-hover`: `#9A3412` (`#FFFFFF` text = 7.31:1)
- `--accent-text`: `#B93809` (5.26:1 on `#F6F4EF`, 5.78:1 on `#FFFFFF`)

### Dark Mode (Darkroom Slate)
- `--bg-canvas`: `#141413` (warm darkroom charcoal)
- `--bg-surface`: `#1E1E1C` (raised workbench panel)
- `--bg-muted`: `#2A2A27` (recessed option surface)
- `--text-primary`: `#F4F3EE` (16.59:1 on `#141413`)
- `--text-secondary`: `#B8B5AC` (8.99:1 on `#141413`, 8.14:1 on `#1E1E1C`)
- `--border-subtle`: `#3A3934` (structural divider)
- `--border-control`: `#7D7A72` (3.90:1 non-text contrast on `#1E1E1C`)
- `--accent`: `#F97316` (warm darkroom amber-orange; `#141413` dark ink on `#F97316` = 6.58:1)
- `--accent-hover`: `#FB923C` (`#141413` dark ink = 8.14:1)
- `--accent-text`: `#FB923C` (8.14:1 on `#141413`, 7.38:1 on `#1E1E1C`)

### Semantic States (Paired with Text + Icon, Never Color Alone)
- Success: `#166534` on `#DCFCE7` (Light) / `#86EFAC` on `#052E16` (Dark)
- Warning: `#92400E` on `#FEF3C7` (Light) / `#FCD34D` on `#451A03` (Dark)
- Error: `#991B1B` on `#FEE2E2` (Light) / `#FCA5A5` on `#450A0A` (Dark)

## Typography

- **Display (`--font-display`)**: `Bricolage Grotesque`, sans-serif. Chosen for its warm editorial character and crisp geometric terminals in headings.
- **Body (`--font-sans`)**: `DM Sans`, sans-serif. Chosen for clean legibility across Indonesian/English labels and multi-line captions.
- **Technical (`--font-mono`)**: `IBM Plex Mono`, monospace. Used strictly for URLs, resolution tags, file sizes, transfer speeds, and ETA readouts (`tabular-nums`).

## Layout, Rhythm & Surface Rules

- **Focal Point**: The URL Capture Bar sits immediately above the fold as the primary focal point with high-contrast framing.
- **Rhythm (Dial 2)**: Header (single compact bar, no fake nav links) -> Asymmetric Capture Bench (input + supported platform strip) -> Two-column split on desktop when preview/queue are active (Media Workbench on the left, Active Downloads & Recent History rail on the right) -> Compact engine status footer. Collapses cleanly into a single prioritized vertical stack on tablet and phone.
- **Radius Scale**: `rounded-md` (6px) for compact tags/badges, `rounded-lg` (8px) for inputs/buttons, `rounded-xl` (12px) for workbench panels. No pill-everything styling.
- **Elevation**: Flat solid surfaces with 1px structural borders; shadow reserved strictly for the primary Capture Bar and focused image modal/preview elevation. Zero glassmorphism blur stacks.
- **Motion (Dial 1)**: Purposeful hover/active transitions and smooth progress width transitions only. Respects `prefers-reduced-motion: reduce`. Zero endless pulsing dots.
- **Icons**: Custom geometric inline SVG marks for the 5 supported platforms (TikTok, YouTube, Facebook, X, Instagram) and sharp 1.75px stroke utility icons tailored to capture/download actions.
