# Phase 5 — UI Architecture + "The Tuesday Drop" Redesign

**Status:** Approved 2026-12-09
**Scope:** CSS architecture cleanup, responsive fixes, and a new visual identity. No changes to routes, models, or business logic, except one cart-count context processor and one price template filter.

## Intent

The store looked like a generic template: rounded cards, soft shadows, mixed colours, and page CSS that repeated rules and overrode itself. The goal is a store that people remember, that suits both anime merchandise and stationery, and that works on a phone.

The name "Shopping on Tuesday" becomes the idea: **a weekly drop, presented like a printed catalogue.** Products change every Tuesday. The layout borrows from manga panels and print catalogues, not from standard e-commerce themes.

## Why this direction

Three directions were considered:

| Direction | Trade-off | Verdict |
|-----------|-----------|---------|
| Manga print catalogue | Fits both categories, works with uneven supplier photos, pure CSS | **Chosen** |
| Desk / paper collage | Good for stationery, weak for anime, needs custom illustration | Rejected |
| Neon arcade | Loud but reads as gaming, fights product photos | Rejected |

## References

- MSCHF — numbered catalogue, mono labels, deliberate anti-polish.
- Brutalist web design (2026) — short palette, visible structure, no soft surfaces.
- Yestalgia / Decathlon — oversized type and editorial product sequences.
- Sebago redesign — two typefaces, narrow palette, strict grid.
- ALAÏA — products framed as gallery pieces.

## Visual system

### Palette
| Token | Value | Use |
|-------|-------|-----|
| Ink | `#0A0A0A` | Text, borders, buttons |
| Paper | `#FFFFFF` | Canvas |
| Shelf | `#F2EFE8` | Image frames, panels |
| Drop Red | `#FF3B00` | Stamps, sale, focus ring |

No colour gradients, no glass, no soft shadows. Primary buttons get a hard 4px offset shadow.

### Type
- Display: **Anton**, self-hosted (`app/static/fonts/anton-latin.woff2`, OFL, 18 KB), `font-display: swap`.
- Body: system stack.
- Labels, prices, issue numbers: `ui-monospace`.
- Scale contrast: display 48–120px, body 16px, labels 11px uppercase, tracking 0.08em.

### Signature elements
1. Black ticker under the header. CSS marquee. Pauses on hover. Hidden for reduced motion.
2. Issue numbers: `DROP 014`, `NO. 003`, `01 / 04`. Section titles are catalogue entries.
3. Product cards as panels: 1.5px ink border, square corners, shelf image frame, rotated category sticker, index chip. Hover shifts 2px, adds a hard shadow, swaps to the second image.
4. Home hero: asymmetric split, oversized "THE TUESDAY / DROP" with the second word outlined, countdown to the next Tuesday, two products stacked like taped prints.
5. Die-cut `SOT` stamp in the footer and on error pages.

### Layout
- 12-column grid on desktop; 2-column product grid on phones.
- Hairline rules between sections; generous white space.
- Radius 0 for panels and buttons; 2px for inputs.
- Product detail: framed gallery with page number; buy column with price, discount stamp, and a delivery / COD / returns table.

## Pages

- **Home:** ticker, hero, two category panels (01 Anime / 02 Stationery), "This week's finds" numbered grid, trust strip as a four-cell table, footer with a giant outline wordmark.
- **Products:** header with count and drop number; sticky filter/sort bar (All / Anime / Stationery, Newest / Price); 2-up phone grid.
- **Detail:** framed gallery, big title and price, discount sticker, delivery table, sticky mobile Add to Cart bar, "More from the shelf".
- **Cart, checkout, auth, admin:** same tokens, calmer. No poster type in tables or forms. One black primary button, bordered secondary.

## CSS architecture

Per-page files stay. No single global stylesheet.

| File | Owns |
|------|------|
| `base.css` | Tokens, type, header, ticker, nav, footer, buttons, forms, alerts, product card, section title, panels, stickers, trust strip, modals, focus |
| `index.css` | Hero, categories only |
| `products.css` | Page header, filter/sort bar only |
| `product_detail.css` | Breadcrumb, gallery, buy column, highlights, share menu |
| `admin.css` | Admin dashboard and product list (one file; `dashboard.css` and `product_list.css` were identical) |
| `cart.css` | Cart, checkout, orders, tables, status labels |
| `auth.css` | Customer login/register |
| `super_admin_login.css` | Admin login |
| `add_edit_product.css` | Product form and image inputs |
| `error.css` | Standalone error pages (they do not extend `base.html`) |

Rules:
- A selector appears once per file.
- No appended override blocks. Theme values live in the original declaration.
- Shared components live only in `base.css`.

## Responsive rules

- Breakpoints: 480, 768, 1024.
- Fluid gutters with `clamp()`.
- Product grid: 2 columns below 768, 3 at 768, 4 at 1024.
- Product page stacks at 768.
- Gallery uses `aspect-ratio`, not a fixed height.
- Tables scroll or stack; nothing clips.
- Touch targets at least 44px.
- `:focus-visible` ring on every interactive element.
- `prefers-reduced-motion` disables ticker and hover motion.

## UX changes

- Cart count in the header.
- Active navigation link (`aria-current="page"`).
- Mobile menu closes on link click, Escape, or outside click, and reports `aria-expanded`.
- Product listing: client-side category filter and sort (newest, price).
- Price rendered by an `inr` filter (`₹199`, not `₹199.0`).
- Lazy images with width/height.
- Category cards are real links, not `div onclick`.
- Sticky Add to Cart bar on mobile product pages.
- Trust badges are a static strip, not fake links.

## Non-goals

- Meesho import pipeline, payments, deployment.
- Customer accounts or new routes.
- JavaScript libraries or frameworks.
- Search (logged in the ideas backlog).

## Verification

- Duplicate-selector script reports zero repeats per file.
- No "Vercel theme" override blocks remain.
- Every stylesheet linked by a template exists.
- App boots on a temporary SQLite database.
- Pages checked at 390, 768 and 1440px: home, products, detail, cart, checkout, auth, admin, 404.
- Keyboard focus, reduced motion, and mobile menu checked.
