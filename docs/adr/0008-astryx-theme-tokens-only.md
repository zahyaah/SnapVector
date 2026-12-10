# ADR-0008: Adopt Astryx theme tokens as CSS only, without its React components

- **Status:** Accepted
- **Date:** 2026-12-10
- **Deciders:** @zahyaah

## Context

The UI needed a more consistent look. Astryx is a design system with a neutral theme,
and it ships both CSS tokens and React components. ADR-0002 chose vanilla TypeScript
with no UI framework. The Astryx components require React 19.

## Decision

Take only the theme: add `@astryxdesign/theme-neutral` (pinned to `0.7.21`) as a
devDependency, import its `fonts.css` and `theme.css` from `src/styles/tokens.css`, and
set `data-astryx-theme="neutral"` on `<html>`. App styles use its tokens (through
`light-dark()`) with local aliases (`--color-canvas`, `--color-surface`, `--color-brand`).
No Astryx component and no React is added.

Motion follows the same restraint: CSS `@starting-style` fades, `:active` press scale,
a Web Animations API mask fade, and a View Transition for the theme toggle. All of it
respects `prefers-reduced-motion`.

## Consequences

**Good**

- Consistent typography, spacing, shadows, and light/dark colors with no new runtime
  code. The build output gains CSS only.
- ADR-0002 and the "no runtime dependency beyond onnxruntime-web" rule still hold, since
  the package is a devDependency that compiles into CSS.

**Bad**

- Components are restyled by hand to match Astryx, not imported, so they can drift from
  the system.
- The tokens come from a 0.x package; the exact pin limits surprise upgrades.

## Alternatives considered

**Full Astryx with React.** Rejected: contradicts ADR-0002 and adds a framework for one
page.

**Hand-written tokens only.** Rejected: more work for a less consistent result.
