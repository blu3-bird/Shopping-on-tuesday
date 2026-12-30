# Changelog

All notable changes to the codebase are recorded here. Format: `YYYY-MM-DD — description`.

## 2026-11-25
- Created docs directory structure (`plans/`, `changes/`, `approval/`, `progress/`, `architecture/`, `scraping/`, `deployment/`)
- Wrote `docs/plans/000-project-overview.md`
- Explored existing codebase: Flask app, models, routes, templates, requirements.txt
- **Phase 1 COMPLETED:**
  - Created `pyproject.toml` (Poetry, Python >=3.12,<3.14, package-mode=false)
  - Generated `poetry.lock` (46 dependencies resolved)
  - Deleted `requirements.txt` (pip removed)
  - Created `.env.example` (SECRET_KEY, DATABASE_URL, FLASK_CONFIG, INSTAGRAM_URL)
  - Added dependencies: `psycopg2-binary`, `beautifulsoup4`, `requests`
  - Dev dependencies: `pytest`, `pytest-flask`, `black`, `flake8`, `isort`
  - `config.py`: SQLALCHEMY_DATABASE_URI now uses `DATABASE_URL` env var (falls back to SQLite for local dev)
  - `app/__init__.py`: Fixed 404 error handler (`errors/400.html` → `errors/404.html`)
  - `admin/routes.py`: Fixed typo `hightlights` → `highlights`
  - `admin/forms.py`: Fixed `discount_percentage` validator max (`DISCOUNT_MIN` → `DISCOUNT_MAX`)
  - `admin/forms.py`: Fixed `original_price` placeholder (integer → string)
  - Verified: `poetry install` works, app starts, all pages load (200/302), DB tables created

## 2026-11-26
- **Phase 2 COMPLETED:** Meesho scraping layer
  - `app/models.py`: Added Meesho fields (`source_url`, `meesho_price`, `markup_percentage`, `last_synced`, `is_imported`) + `selling_price` property
  - `app/services/__init__.py`: New services package
  - `app/services/meesho_scraper.py`: `scrape_product()`, `scrape_category()`, `is_meesho_url()` using requests + BeautifulSoup4
  - `app/admin/routes.py`: Added `/admin/import-meesho` GET/POST route
  - `app/templates/admin/import_meesho.html`: Import form template
  - Recreated local SQLite DB with new columns
  - Verified: all pages load (200/302), import route works

## 2026-11-27
- **Phase 3 COMPLETED:** Cart + orders
  - `app/models.py`: Added `Cart`, `CartItem`, `Order`, `OrderItem` models
  - `app/customer/` blueprint: `/cart`, `/cart/add`, `/cart/remove`, `/cart/update`, `/checkout`, `/order/<id>`, `/orders`, `/admin/orders*`
  - Templates: cart, checkout, order_detail, orders, admin orders, admin order_detail
  - UI: cart link in nav, Add to Cart buttons on product pages
  - Fixed `session.sid` → `uuid4` bug in `_get_or_create_cart`
  - PostgreSQL connected to Supabase; all pages verified (200/302)

## 2026-12-08
- **Phase 6a (built, paused for review):** Supplier handoff + delivery estimate
  - `app/utils.py`: `delivery_window()` (4 pm IST cutoff, working days, 3–6 day range) and `build_order_sheet()`
  - `app/constants.py`: cut-off hour and delivery day bounds
  - `app/__init__.py`: `delivery` added to every template context
  - `app/customer/routes.py`: admin order detail receives the supplier sheet
  - `app/templates/admin/order_detail.html`: per-item Meesho link, order-sheet textarea, Copy button
  - `app/templates/main/product_detail.html`: dispatch date, arrival range, pincode result
  - `app/templates/customer/checkout.html`: delivery estimate
  - `app/static/css/cart.css`: estimate and handoff styles
  - `tests/test_fulfilment.py`: cutoff, weekend, template and handoff tests; suite now 28 passing
  - Docs: plan 006, backlog items 4 and 20, approvals

## 2026-12-09
- **Phase 5:** UI architecture cleanup + "The Tuesday Drop" redesign
  - New design system in `base.css`: ink/paper/shelf/drop-red tokens, self-hosted Anton display font, mono labels, square panels, hard offset shadows, ticker, stickers, focus rings, reduced-motion support
  - Rewrote `index.css`, `products.css`, `product_detail.css` for the catalogue look (hero with countdown, category panels, numbered product cards, framed gallery, delivery table, sticky mobile buy bar)
  - `dashboard.css` + `product_list.css` (byte-identical) replaced by one `admin.css`; templates updated
  - Deleted unused `style.css` (1628 lines) and removed it from the README tree
  - Merged every appended "Vercel theme" block into the original rules: `cart.css`, `add_edit_product.css`, `super_admin_login.css`, `error.css`, `product_detail.css`, `auth.css`
  - Product card, buttons, forms, alerts, empty state, section titles and trust strip now live once in `base.css`
  - Responsive: 480/768/1024 breakpoints, 2-up product grid on phones, fluid gutters, aspect-ratio gallery, wrapping pincode row, scrollable admin tables
  - UX: cart count and active nav link in the header, mobile menu closes on link/Escape/outside, category filter + sort on the listing, lazy images, `inr` price filter
  - Docs: `docs/plans/005-ui-redesign-tuesday-drop.md`, `docs/ideas/000-dropshipping-ux-backlog.md`, approvals and progress updated

## 2026-12-01
- **Phase 4 COMPLETED:** Responsive design + auth fix
  - `app/models.py`: New `Customer` model (username, email, password_hash); `Admin.get_id()`/`Customer.get_id()` return prefixed IDs to avoid collisions
  - `app/auth/forms.py`: Added `CustomerRegisterForm`, `CustomerLoginForm`; removed unused `AdminCreateClass`
  - `app/auth/routes.py`: Added `/auth/customer/register|login|logout`; removed open `/auth/arson` admin registration (now 404)
  - `app/__init__.py`: `user_loader` handles both `admin_<id>` and `customer_<id>`
  - `app/models.py` + DB: `Cart.user_id`/`Order.user_id` → `customer_id`, FKs re-pointed from `admin` to `customer`
  - `app/customer/routes.py`: Cart/order logic uses `Customer`; guest cart merges into customer cart on login (fixed delete-orphan cascade that was destroying merged items); removed duplicate imports
  - `app/templates/base.html`: Auth-aware nav (Login/Register vs Logout/Orders/Admin), hamburger menu + toggle JS, global flash message block
  - `app/static/css/base.css`: Rewritten mobile-first — hamburger nav, fluid heading sizes, sticky header, 768px/1024px breakpoints
  - New `app/static/css/auth.css`: Customer login/register styling
  - New `app/static/css/cart.css`: Cart/checkout/order tables stack into cards on mobile via `data-label`, status badges, form inputs
  - Templates: new `auth/customer_login.html`, `auth/customer_register.html`; deleted dead `auth/create_admin.html`; added missing `errors/404.html`; fixed `admin/orders.html` title typo; linked `cart.css` + `data-label`s across 6 order/cart templates; removed 11 per-template flash blocks
  - DB migration on Supabase: renamed `user_id` → `customer_id` on `cart`/`order`, re-pointed FKs to `customer`
  - Verified: 22/22 checks pass (routes, register/login/logout, duplicate+bad-password rejection, guest cart merge, checkout, order ownership, auth guards)

## 2026-12-09
- **SEO pass:** new `tests/test_seo.py` with 9 checks (title, one h1, meta description, canonical, Open Graph, Product JSON-LD, robots.txt, sitemap.xml, image alt text)
  - `app/templates/base.html`: meta description, canonical link, Open Graph + Twitter tags; title and description blocks are reused through `self.title()` / `self.description()`
  - `app/templates/main/index.html`, `main/products.html`, `main/product_detail.html`: page descriptions, `og:type`, product image as `og:image`, Product + Offer JSON-LD with an INR price and stock availability
  - `app/main/routes.py`: new `/robots.txt` (blocks admin, auth, cart, checkout, orders) and `/sitemap.xml` (home, shop, every product)
  - `app/__init__.py`: `canonical_url` added to the template context
  - Removed `.github/dependabot.yml`, so Dependabot stops opening version-update PRs
  - Verified: 37 tests pass; head tags, robots.txt and sitemap.xml checked on a local SQLite server

## 2026-12-11
- **Admin access fix:** `/admin/*` and the admin order routes only checked `@login_required`, so any logged-in customer could read every order and change its status
  - New `app/permissions.py`: `admin_required` decorator. A guest goes to the login page. A customer goes to the storefront with an "Admin access only" message
  - `app/models.py`: `is_admin = True` on `Admin`, `is_admin = False` on `Customer`
  - `app/admin/routes.py`: guard added to all 6 routes
  - `app/customer/routes.py`: guard added to `/admin/orders`, `/admin/orders/<id>` and `/admin/orders/<id>/status`
  - New `tests/test_admin_access.py` with 7 checks
  - Verified: 44 tests pass
- **Order page leak fix:** `/order/<id>` showed any order to a guest who guessed the number, because the owner check ran only for logged-in users
  - `app/customer/routes.py`: new `_can_view_order()` and `_is_admin()` helpers. The page opens for an admin, the customer who owns the order, or the guest who placed it in this session. All other requests get a 404
  - `app/customer/routes.py`: checkout remembers the order in the session (`placed_order_ids`, last 10), so a guest still sees the confirmation page
  - New `tests/test_order_access.py` with 6 checks
  - Verified: 43 tests pass

## 2026-12-11
- **CSRF protection:** `app/__init__.py` creates and initialises `CSRFProtect`, so every POST now needs a token
  - Templates: token added to the 8 plain HTML forms (add to cart, cart update/remove, checkout, Meesho import, product delete); the empty `csrf_token` value in `admin/orders.html` now renders a real token
  - `admin/add_product.html`, `admin/edit_product.html`, `auth/login.html`, `auth/customer_register.html`, `auth/customer_login.html` already used `form.hidden_tag()`, which adds the token
  - Tests run with `WTF_CSRF_ENABLED = False`; `tests/test_csrf.py` turns it on for 5 checks
- **Login edge cases:** `app/auth/routes.py` new `_safe_next_url()` refuses `?next=` values that point to another site or use `//`
  - A logged-in customer who opens `/auth/login` now goes to the storefront, not the admin dashboard
  - `app/__init__.py`: `blueprint_login_views` sends a guest on `/orders` to the customer login; the admin routes now run `admin_required` first, so a guest still reaches the admin login
  - New `tests/test_login_redirects.py` with 8 checks
  - Verified: 63 tests pass; live check: home page 200, POST without a token 400

## 2026-12-11
- **Friendly 404 page:** `app/templates/errors/404.html` now extends `base.html`, so the header, ticker and footer stay in view
  - New copy: the page says the page is not here and shows two buttons, "Return to homepage" and "Browse the shop"
  - New links: orders and the contact email
  - New `app/static/css/not_found.css` for this page only; `error.css` stays for the 400 and 500 pages
  - New `tests/test_404_page.py` with 4 checks

## 2026-12-11
- **Footer, About box and bug report:** the two footer boxes had stale details and a button that did nothing
  - `config.py`: new `SITE_OWNER_NAME` and `SITE_OWNER_EMAIL`, so the name and email come from the environment
  - `app/__init__.py`: `owner_name` and `owner_email` added to the template context
  - `base.html`: the About box shows the owner name; "Copy email" copies the real address, not `pardeep@example.com`
  - `base.html`: the bug form now makes an email with the report and opens the mail app; the page URL fills itself in
  - `base.html`: the bug box had a second `<footer>`, which took the page footer styles and added a wide gap. It is now a small `.bug-footer`
  - `base.css`: styles for `.bug-footer` and `.bug-hint`

## 2026-12-12
- **Admin account on the live site:** the live database had no admin, so `/admin` could not be opened
  - New `scripts/create_admin.py`: makes an admin from `ADMIN_USERNAME`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`, or resets the password of the existing account. Needs 8 characters or more
- **Stock moves with an order:** checkout made the order but never lowered `Product.stock`
  - `app/customer/routes.py`: checkout now refuses an order when a cart line is above the stock, and takes the quantity off the shelf in the same commit
  - `app/customer/routes.py`: `cart_add` refuses a sold-out product, and stops the cart at the stock. `cart_update` lowers the quantity to the stock and tells the buyer
- **Limit on wrong logins:** five wrong tries in 15 minutes now block more tries for that address and name
  - New `app/rate_limit.py`: in-memory count, no database table. A good login clears the count. It reads the visitor address from `X-Forwarded-For`
  - `app/auth/routes.py`: the admin login and the customer login both use the limit
  - New `tests/test_stock_and_login_limit.py` with 6 checks

## 2026-12-12
- **Product page rebuild:** the page put the notes and the seller data above "Add to cart", and showed the discount two times
  - `app/models.py`: new `Product.gallery_images` keeps the primary image first, then the display order
  - `app/templates/main/product_detail.html`: one order (name, price, stock, quantity, cart, links, delivery). One main button. Details, In the box and Delivery now fold open below the panel. The PIN box says it gives an estimate only and that we ship to every PIN code
  - `app/static/css/product_detail.css`: new styles. The photo fills its column on a desktop screen. On a phone the fixed cart bar no longer covers the page foot
  - `app/customer/routes.py`: `cart_add` takes the quantity from the page and still stops at the stock
  - `app/templates/components/product_card.html`: the hover image uses the gallery order
  - New `tests/test_product_gallery.py` with 5 checks; 2 more checks for the cart quantity

## 2026-12-16
- **Release stale orders workflow fixed:** the job installs from `pyproject.toml` now, so `redis` and the other imports are present
  - `.github/workflows/release-stale-orders.yml`: `poetry install --no-root --only main` and `poetry run flask release-stale-orders`; `checkout@v5`, `setup-python@v6`
  - The Neon database was three migrations behind (`df3204e44ec5`); `flask db upgrade` brought it to `d1e4f5a6b7c8`, and the Render deploy of `main` now runs
- **Signup mail and password rules:**
  - `app/auth/forms.py`: new `strong_password` check. Signup and password reset need a letter, a number and `@`
  - `app/auth/routes.py`: after signup, and after a login with an unverified email, the app goes to `/auth/customer/check-email` and says if the mail failed, not to the "Welcome Back" login page
  - New `app/templates/auth/check_email.html`; `scripts/create_admin.py` uses the same password rule
  - The `SMTP_*` values were added to Render, with port 2525: Render free web services block SMTP ports 25, 465 and 587

## 2026-12-14
- **Stock oversell guard:** checkout takes each unit off the shelf with one guarded `UPDATE`, so two buyers cannot both get the last unit
  - `app/models.py`: new `StockMove` model, one row per stock change, unique on `ref` + `product_id`
  - New `app/services/stock.py`: `take_stock()` (guarded take), `release_stock()` (gives units back, safe to call twice), `release_stale_orders()` (unpaid orders older than 48 hours)
  - `app/customer/routes.py`: checkout takes stock and rolls back with a "sold out while you were paying" message when the shelf is short; admin cancel gives the units back once
  - Migration `b7c1d2e3f4a5` (new `stock_move` table); new `tests/test_stock_ledger.py` with 6 checks
- **Product admin:** drafts, one save path, and a preview page
  - `app/models.py`: `Product.slug` (unique) and `Product.status` (default `published`, so old rows stay live); `is_published` property
  - New `app/services/products.py`: `published_query()` (the only shop filter), `make_slug()`, `save_product()`
  - `app/admin/routes.py`: add and edit call `save_product`; new `/admin/products/<id>/preview` page for drafts; `ProductForm.status` select; Status column and Preview link in the product list
  - Shop, related products, recently viewed and `sitemap.xml` show published products only; drafts return 404 to shoppers
  - Migration `c8d2e3f4a5b6` (`slug`, `status`, indexes); new `tests/test_product_publish.py` with 6 checks
- **Redis sessions:** sessions move out of the cookie when `REDIS_URL` is set
  - New `app/extensions.py`: `make_redis_client()` (1 s timeouts) and `init_session()` (Redis with `sot:sess:` prefix, cookie without `REDIS_URL`)
  - `app/__init__.py`: `init_session(app)`, and a `redis.RedisError` handler that shows the new `errors/503.html` page
  - `app/main/routes.py`: `/healthz` now reports the database and, when set, Redis
  - `REDIS_URL` added to `.env.example`; new `tests/test_sessions.py` with 4 checks
- **Migration chain fix:** `flask db upgrade` now works on an empty database
  - New first revision `a1b2c3d4e5f6` makes the base tables; `0b46114fef21` now revises it
  - Checked on an empty SQLite file: all 6 revisions apply, `flask db current` is the head, and `flask db check` reports no pending change
- **Scheduled stale-order release:**
  - New `app/cli.py`: `flask release-stale-orders` (48 hours by default, `--hours` to change)
  - New `.github/workflows/release-stale-orders.yml`: runs it every hour
- **Redis login limit:** the wrong-login count now lives in Redis when it is set, so it survives a restart and is shared by all workers
  - `app/rate_limit.py`: uses the session Redis client (`sot:login:` keys); falls back to memory when Redis is missing or down
  - `tests/conftest.py`: tests never read `REDIS_URL` from the developer's `.env`
- **One users table:** admins and customers now share the `users` table with a `role` column
  - `app/models.py`: new `User` model (`role`, `email_verified_at`, `totp_secret`, `totp_enabled_at`); `Admin` and `Customer` are gone; carts and orders point at `users.id`
  - Migration `d1e4f5a6b7c8`: renames `customer` to `users`, so carts and orders keep their links, and copies admin rows in with new ids; old rows count as verified
  - Login id is `user_<id>_<password tag>`, so a password change logs that user out on every device
  - `scripts/create_admin.py` makes an admin `User`; `app/templates/base.html` checks `current_user.is_admin`
- **Email verification and password reset:** signed links, valid 48 hours and 30 minutes
  - New `app/services/mail.py`: plain-text email over SMTP; without `SMTP_HOST` the link goes to the app log
  - `app/auth/routes.py`: new `/verify/<token>`, `/forgot-password` and `/reset-password/<token>`; a new account must verify its email before the first login, and a login with an unverified address sends a fresh link
  - New templates `forgot_password.html`, `reset_password.html`; link added to both login pages; `SMTP_*` lines added to `.env.example`
- **Admin login code (TOTP):** 6-digit codes from any authenticator app, standard library only
  - New `app/services/totp.py` (`code()`, `verify()`, `new_secret()`), checked against the RFC 6238 test vectors
  - `app/auth/routes.py`: `/auth/totp` is the second login step, `/auth/totp/setup` shows the key and turns the code on
  - `app/permissions.py`: the admin pages stay closed until the code is on
  - New `tests/test_auth_users.py` with 6 checks; the admin fixture in `tests/conftest.py` now passes the code
- **Nightly database backup:**
  - New `.github/workflows/db-backup.yml`: a `pg_dump` of Neon at 01:11 IST, kept as an artifact for 30 days

## 2026-12-16 — Meesho dropshipping pipeline
- **Staging table:** new `meesho_product` model and migration `e2f3a4b5c6d7`; one row per Meesho SKU, with images and all page metadata in JSON
- **Clipper:** `app/services/meesho.py` checks and saves clips, maps categories, and posts rows as draft products with markup
- **Bookmarklet and clip page:** `/admin/meesho/clip` reads the page data from the link fragment and saves the product; the `Clip to Shop` link is on the list page
- **List and post:** `/admin/meesho` lists clipped products; tick rows and post them as drafts; a re-clip updates the same SKU

## 2026-12-23 — Order handoff with Meesho details
- **Order snapshot:** `OrderItem` now keeps `meesho_sku`, `meesho_price` and `source_url` from checkout; migration `f3a4b5c6d7e8`
- **Handoff:** admin order page shows SKU, Meesho price and link; new `Bought on Meesho` form saves the Meesho order number
- **Tracking:** admin saves the tracking number and courier; the order becomes `shipped`; the customer order page shows the tracking number
- **Order sheet:** now lists SKU, Meesho cost and margin

## 2026-12-23 — Meesho stock and price sync
- **Out of stock:** a clip now reads `availability`; out of stock sets stock 0, and a re-clip takes the linked shop product out of stock at once
- **Change mark:** new `meesho_product.posted_stock` (migration `g4b5c6d7e8f9`); `/admin/meesho` shows `Changed: price, stock` when a posted product differs from Meesho
- **Push changes:** new `POST /admin/meesho/<id>/sync` sets the shop price from the Meesho price and the product markup, and copies the stock
- **Post fix:** posting an out-of-stock row keeps stock 0

## 2026-12-23 — PostgreSQL tests and local setup
- **Local Docker Postgres:** `config.py` defaults to `postgresql+psycopg2://shopping:shopping@127.0.0.1:5433/shopping_on_tuesday`; README shows the container command and the `.env` line
- **Tests on Postgres:** `TestingConfig` uses `TEST_DATABASE_URL` or `shopping_on_tuesday_test`; `tests/conftest.py` stops if the database name does not end with `_test`
- **CI:** `.github/workflows/tests.yml` starts a `postgres:16-alpine` service on port 5433 for the test run

## 2026-12-23 — Production deploy migrations
- **Render config:** `render.yaml` now points at `main`, not `feat/friendly-404`
- **Release migration:** the build command runs `python -m flask --app run.py db upgrade` before the service starts (the free plan has no pre-deploy command)
- **Production database:** applied migrations `e2f3a4b5c6d7`, `f3a4b5c6d7e8` and `g4b5c6d7e8f9` on Neon; head is `g4b5c6d7e8f9`

## 2026-12-23 — New-order emails and WhatsApp update
- **Owner email:** checkout sends the owner the new order with the Meesho handoff sheet and a link to the admin order page
- **Buyer email:** checkout sends the buyer an order confirmation with items, total and shipping address; no supplier details
- **WhatsApp:** the admin order page has a `Send WhatsApp update` link with the order status and tracking number
- **Tracking email:** saving a tracking number sends the buyer the tracking number and courier
- New `tests/test_order_notifications.py` covers the emails and the link

## 2026-12-24 — Admin needs-action queue
- Added `/admin/orders/needs-action` with links from the dashboard and order list.
- Shows Meesho purchases awaiting action, missing tracking, and dispatch estimates that have passed; overdue orders appear first.
- Uses the existing working-day calendar in IST and excludes cancelled/delivered/expired orders. Uses the stored dispatch date when present.
- Added focused queue/access tests and plans 010 (queue) and 011 (business logic repairs).

## 2026-12-24 — Business logic repairs
- **Migration `h5c6d7e8f9a0`:** payment method, release time, expiry time, checkout key and dispatch date on orders; product name snapshot on order items; archive time on products; `email_outbox` table; unique cart lines after merging duplicates.
- **Reservations and COD:** expiry releases stock once and marks the order `expired`; COD and bought orders do not expire; closed orders cannot be reopened; fulfilment writes are blocked on cancelled orders.
- **Supplier sync:** price-only push keeps sold-out stock; supplier clips and admin edits write stock ledger rows; a cancel does not restock an out-of-stock supplier item.
- **Checkout:** draft cart adds are rejected and checkout rechecks publication; a checkout key makes retries return the same order; number collisions retry; input validation; order row changes use row locks.
- **Fulfilment and products:** purchase/dispatch times are kept; unchanged tracking sends no new email; zero stock and `general` category edits work; stored `Product.price` is the charged price.
- **Order email:** checkout and tracking email go to `email_outbox` and are sent by `flask send-emails` with bounded retries; logs hide bodies and recipients; `PUBLIC_BASE_URL` sets admin links.
- **History and copy:** order lines keep the product name; products used by orders are archived instead of deleted; dispatch date is stored at checkout; PIN copy only confirms the PIN format.
- New `tests/test_logic_repairs.py` and updated notification tests cover these repairs. Deferred: Numeric money migration and historical stock repair.

## 2026-12-29 — Meesho batch clip Chrome extension
- **Batch save:** new `POST /admin/meesho/clip/batch` saves many clips in one request, one row at a time; bad rows are reported and do not stop the rest. New `save_clips()` service and batch limit of 200.
- **Clip page:** `/admin/meesho/clip` now reads `#batch=` links, shows a checkbox preview of all products, and saves the selected ones with a result summary.
- **Chrome extension:** new free Manifest V3 extension in `extension/meesho-batch-clipper`. It reads Meesho search/category pages (JSON-LD, `__NEXT_DATA__`, and visible product cards), dedupes by SKU, and opens the clip page with the batch.
- **Docs and tests:** extension README, admin list hint, and batch/extension tests.

## 2026-12-30 — Platform security and backup hardening
- **Encrypted backups:** nightly `pg_dump` pipes through gzip and GPG; only encrypted files go to a private repository with 31-day retention, and the job stops on missing config or failed encryption. No artifact upload remains.
- **Production config:** startup requires a strong `SECRET_KEY`, explicit `DATABASE_URL` and HTTPS `PUBLIC_BASE_URL`; secure cookies, trusted hosts, `ProxyFix` and HTTPS scheme.
- **Sessions and logs:** Redis session open/save failures show the 503 page instead of a 500; login IP uses the proxy-fixed address; mail logs omit recipients, subjects and error text.
- **Admin and uptime:** admin order access requires completed TOTP; uptime ping runs during shop hours (03:00–17:50 UTC) and checks `/healthz` and `/`.
- **Tests:** platform security, session outage, cookie-mode and TOTP order guard checks.

## Planned (not yet done)
- Phase 4b: Payments (Razorpay vs Stripe — awaiting choice)
- Phase 5: Free deployment on Render
