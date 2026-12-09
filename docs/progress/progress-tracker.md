# Progress Tracker

## Current phase
Phase 5 COMPLETED — UI architecture cleanup and the "Tuesday Drop" redesign built and verified.

## Completed
- [x] Explored existing codebase
- [x] Created docs directory structure
- [x] Wrote project overview plan
- [x] Recorded architecture decisions (Render, BeautifulSoup+requests, PostgreSQL, Python 3.13)
- [x] Phase 1: Poetry migration, PostgreSQL config, bug fixes — DONE, merged to main
- [x] Phase 2: Meesho scraping layer — DONE, PR #181 merged to main
- [x] Phase 3: Cart + orders — DONE, pushed to main
- [x] Phase 4: Responsive design + auth fix — DONE, pushed to main
  - New `Customer` model (username, email, password_hash) separate from `Admin`
  - Customer register/login/logout routes (`/auth/customer/*`)
  - Removed open `/auth/arson` admin registration (now 404) — admin via CLI/DB only
  - Prefixed `get_id()` (`admin_<id>` / `customer_<id>`) + dual-type `user_loader`
  - Cart/Order FKs moved from `admin` to `customer` (DB columns renamed, FKs re-pointed)
  - Guest cart merges into customer cart on login (delete-orphan cascade bug fixed)
  - Mobile-first `base.css` with hamburger nav, fluid type, sticky header
  - New `auth.css` + `cart.css`; cart/checkout/order tables stack on mobile via `data-label`
  - Global flash messages in `base.html` (removed 11 per-template copies)
  - Added missing `errors/404.html`; fixed `admin/orders.html` title typo
  - 22/22 verification checks pass (routes, auth, merge, checkout, order ownership)

- [x] Phase 5: UI architecture + "The Tuesday Drop" redesign — DONE
  - CSS consolidated: one rule per selector, no override blocks, `admin.css` replaces the duplicate admin files, dead `style.css` removed
  - New visual system (Anton display font, 4-colour palette, panels, ticker, stamps)
  - Responsive fixes + cart count, active nav, listing sort, mobile buy bar, `inr` filter
  - Docs: plan 005, ideas backlog, changelog, approvals, architecture decisions

- [x] Phase 6a: Supplier handoff + delivery estimate — DONE
  - Admin order page has a copy-ready supplier sheet and listing links
  - Product detail, pincode result and checkout show a dated delivery range
  - 28 tests pass; docs updated (plan 006)

## In progress
- [ ] None — awaiting Week 1 start

## Blocked
- [ ] None

## Next up
1. Free deployment on Render + Neon Postgres + Upstash Redis + UptimeRobot
2. Auth role fix (`@admin_required`) + one `users` table + Redis sessions
3. Product admin + inventory reservations
4. Phase 4b: Payments (Razorpay Individual + Instamojo/PayU fallback)

## Session notes
- 2026-11-27: Phase 3 completed. Cart + orders built and verified with Supabase PostgreSQL.
- 2026-12-09: Phase 5 completed. CSS consolidated, "Tuesday Drop" design shipped, responsive/UX fixes verified.
- 2026-12-01: Phase 4 completed. Auth split into Customer/Admin, site made responsive,
  DB FKs migrated from admin→customer, guest cart merge bug fixed. All checks pass.
