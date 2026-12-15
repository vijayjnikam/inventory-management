---
name: saas-ui-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface - replace a top navigation bar with a vertical left sidebar (grouped sections, collapsible to an icon rail, off-canvas drawer on mobile), introduce a consistent spacing/color/typography token system, and polish cards, tables, buttons and page headers. Use this whenever the user wants to modernize, restyle, "make professional", "make it look like a SaaS dashboard", move nav to a sidebar, or fix inconsistent spacing/look in a Vue 3 (vue-router) app, even if they don't say "redesign".
---

# SaaS UI redesign for Vue 3

Goal: the app should look like a polished modern SaaS product (think Linear, Stripe Dashboard, Vercel) while **keeping every route, feature, and piece of data behavior exactly as it was**. This is a visual and layout refactor, not a rewrite. Users should find every page where they expect it, just in a better shell.

## Workflow

### 1. Survey before touching anything
- Find the app shell (usually `App.vue`) and the router (`main.js` / `router/index.js`). List every route and every nav link, including dropdowns, profile menus, language switchers, and global filter bars that live in the header.
- Find where global styles live (`App.vue` unscoped `<style>`, `style.css`, `main.css`). If they live in an unscoped `<style>` block in `App.vue`, put the tokens there too rather than creating a new stylesheet; one source of global styles is easier to maintain.
- Read project rules (`CLAUDE.md`, README) for palette, "no emojis", and **workflow rules**: if the project says `.vue` work must be delegated to a specific agent, follow that and hand this skill's instructions to that agent. **Project rules win over this skill's defaults**: if the project defines colors, build the tokens from them.
- Search for anything positioned relative to the old header: `position: sticky`/`fixed` with a hard-coded `top` (e.g. a filter bar at `top: 70px`), `margin-top`/`padding-top` equal to the header height, `calc(100vh - Npx)`. These silently break when the header changes height, so list them now and fix them in step 3.
- Note i18n: if nav labels use `t('...')`, keep using the same keys and add new ones (e.g. section headings) to every locale file.
- Record a quick inventory of recurring UI patterns: cards, stat tiles, tables, badges, buttons, modals, form controls. These get restyled through shared classes, not one by one.

### 2. Establish tokens first
Add CSS custom properties on `:root` in the global stylesheet, and use them everywhere you touch. Consistency comes from the tokens, not from eyeballing each page.

```css
:root {
  /* Spacing: 4px scale. Use only these. */
  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 20px; --space-6: 24px; --space-8: 32px; --space-10: 40px;
  /* Radius, shadow */
  --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, .06);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, .08);
  /* Surfaces & text (derive from project palette when one exists) */
  --color-bg: #f8fafc; --color-surface: #ffffff; --color-border: #e2e8f0;
  --color-text: #0f172a; --color-text-muted: #64748b;
  --color-sidebar-bg: #0f172a; --color-sidebar-text: #cbd5e1; --color-sidebar-active: #1e293b;
  --color-primary: #2563eb;
  /* Typography */
  /* Keep the project's font if it has one. Only name a web font (e.g. Inter) if you also load it. */
  --font-sans: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
  --text-xs: 12px; --text-sm: 13px; --text-base: 14px; --text-lg: 16px; --text-xl: 20px; --text-2xl: 24px;
  /* Layout */
  --sidebar-width: 240px; --sidebar-collapsed-width: 64px; --topbar-height: 56px;
}
```

Spacing rules that make it read as "designed": card padding `--space-6`, gap between cards/grid cells `--space-6`, page padding `--space-8` desktop / `--space-4` mobile, table cell padding `--space-3 --space-4`, stack spacing inside a card `--space-4`. Avoid ad-hoc values like `13px` or `1.1rem` for padding, margins and gaps. The scale is for spacing only: component heights (buttons/inputs ~36px, topbar 56px) and display text sizes (stat numbers ~28-32px) can be fixed values, ideally as their own named tokens.

### 3. Build the shell
Replace the top nav with this layout in the app shell (prefer extracting `components/AppSidebar.vue` and, if needed, `components/AppTopbar.vue` so `App.vue` stays small):

```
+------------+---------------------------------------+
| Logo/name  | Topbar: page title · filters · user   |
|------------+---------------------------------------|
| SECTION    |                                       |
|  > Link    |        <router-view /> in a           |
|  > Link    |        max-width content container    |
| SECTION    |                                       |
|  > Link    |                                       |
|            |                                       |
| [collapse] |                                       |
+------------+---------------------------------------+
```

- **Grouped sections**: group links by purpose (e.g. Overview / Operations / Finance / Analytics). Pick groups that match the app's actual domain; small uppercase muted headings. Don't invent pages.
- **Active state**: use `router-link`'s `active-class`/`exact-active-class` (or `$route.path` checks the app already uses). Active link: tinted background + accent left indicator or accent text. Visible focus ring for keyboard users.
- **Icons**: each link needs an icon so the collapsed rail is usable. Use inline SVG (simple 20x20 stroke icons) stored in the sidebar component, unless the project already ships an icon library. Don't add a dependency just for icons, and don't use emojis.
- **Collapse to icon rail** (desktop): a toggle button at the bottom of the sidebar. Collapsed width `--sidebar-collapsed-width`; labels and section headings hidden; show the label as a `title` tooltip. Persist the choice in `localStorage` (wrap in try/catch). Animate `width` with a short transition.
- **Mobile drawer** (below ~768px): sidebar is off-canvas (`transform: translateX(-100%)`), opened by a hamburger button in the topbar; a backdrop closes it; it also closes on route change (`watch(() => route.path, ...)`) and on Escape. The collapse toggle is hidden on mobile.
- **Topbar**: holds what used to live in the header besides nav: global filters, language switcher, profile menu. Keep these components working unchanged; just re-home them. If views already render their own page heading, don't repeat the title in the topbar (a duplicated title looks unfinished); use a breadcrumb or section name there instead, or leave that slot empty.
- Fix every header-relative offset found in step 1 (sticky `top`, padding-top, `calc(100vh - ...)`) to use `--topbar-height`.
- Main area: `margin-left` (or a CSS grid column) matching the sidebar width, background `--color-bg`, content in a container `max-width: ~1400px` with page padding.

### 4. Polish shared patterns
Restyle via the global stylesheet so every view benefits at once:
- **Page header**: title `--text-2xl` semibold, description muted `--text-sm`, `--space-6` below.
- **Cards**: surface bg, 1px border, `--radius-lg`, `--shadow-sm`, padding `--space-6`. Card title `--text-lg` semibold.
- **Stat tiles**: muted small label, large number, consistent heights in a CSS grid `repeat(auto-fit, minmax(220px, 1fr))`.
- **Tables**: header row with subtle bg and uppercase `--text-xs` muted labels; row borders `--color-border`; hover bg; numbers right-aligned if the project already does so; wrap in `overflow-x: auto` for mobile.
- **Buttons**: primary (filled accent), secondary (bordered surface), consistent height (~36px), `--radius-md`, focus ring.
- **Badges**: pill, `--text-xs`, soft tinted bg + darker text per status color.
- **Form controls**: same height and radius as buttons, border `--color-border`, focus ring in accent.

Only edit individual views where their scoped styles fight the new system (hard-coded margins, old header offsets, fixed widths). Leave their template structure and script logic alone.

### 5. Verify
- Every route from step 1 is reachable from the sidebar; the active state tracks navigation.
- Global filters, language switching, profile menu, and modals still work.
- Check desktop (~1440px), collapsed rail, tablet (~1024px), and mobile (~375px): no horizontal page scroll, drawer opens/closes, tables scroll inside their card.
- Run the build (`npm run build`) and, if available, browser tooling (e.g. Playwright) to screenshot each breakpoint. Fix console errors/warnings you introduced.
- If no browser tool is available, say so plainly in the report, start the dev server, and give the user a short checklist to click through (each nav link, collapse toggle, narrow the window below 768px, open/close the drawer, filters, language switch). Don't claim visual checks you couldn't do.

## Guardrails
- Don't change API calls, stores, composables' logic, routes, or i18n semantics. If a view's logic looks wrong, mention it, don't fix it here.
- Don't add CSS frameworks or UI libraries unless the user asks; plain CSS with tokens is enough and avoids churn.
- Keep existing component and class names where views depend on them; add new classes rather than renaming.
- Comment non-obvious layout tricks (e.g. why the main area offsets by the sidebar width, why the drawer closes on route change).

## Final report
Summarize: new files, changed files, the nav grouping you chose, the token set, anything you deliberately left alone, and anything you couldn't verify (e.g. no browser tool available).
