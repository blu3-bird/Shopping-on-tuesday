# Business logic repair plan

Date: 2026-12-24. Status: implemented on branch `feat/admin-needs-action`; see Local results at the end.

## Review scope and evidence

Reviewed the cart and checkout routes, admin fulfilment routes, order/product models, stock ledger and expiry job, Meesho clip/sync service, product forms and publishing service, mail service, public delivery copy, role guards, deployment configuration, and related tests. This is a source review of this checkout, not a claim that every production path was exercised. The branch includes the order notification work; remote PR and deployment state were not checked in this review.

Plan 010 adds a read-only queue using current fields. That queue highlights recorded work but cannot repair inconsistent historical stock or prove supplier availability. The fixes below should be separate small changes, in this order. Use PostgreSQL for all data checks. Do not add paid services.

## 1. Repair reservation expiry, cancellation, and COD rules — critical

**Evidence:** [stock service](../../app/services/stock.py), [order status route](../../app/customer/routes.py), [scheduled job](../../.github/workflows/release-stale-orders.yml), [product page](../../app/templates/main/product_detail.html).

- `release_stale_orders()` adds stock with an `expired` reference but leaves the order pending/unpaid.
- Cancelling that same order calls `release_stock()` with a different `cancel` reference. The uniqueness rule permits both releases, so the same units can return twice.
- The status route allows a cancelled order to become paid or shipped without reserving stock again.
- The storefront advertises COD, but the expiry job treats all pending unpaid orders as abandoned. An order already bought on Meesho can still match it.

**Repair:** Store payment method and reservation state explicitly. Define when an unpaid prepaid order expires; COD is not a failed payment. Release a reservation only once, regardless of why it ends. Lock the order/reservation while changing it, and commit status and stock together. Reject reopening a terminal order unless a separate action successfully reserves stock again. Set an explicit expired state or cancellation reason so expired orders leave the action queue.

**Checks:** Sale → expiry → cancel returns the units once; two concurrent releases also return them once; COD and already-purchased orders do not expire as abandoned payments; failed re-reservation leaves status and stock unchanged.

**Rollout:** Start with a read-only report of orders with both release reasons, purchases after expiry, and reopened cancellations. Do not subtract historical stock automatically: supplier sync and manual edits can have changed the count. Review discrepancies before repair. Decide how to classify old orders with unknown payment method before enabling new expiry rules.

## 2. Keep supplier sync from restoring sold stock — critical

**Evidence:** [`sync_product()` and `save_clip()`](../../app/services/meesho.py), [stock ledger](../../app/services/stock.py).

`sync_product()` always copies supplier stock to `Product.stock`, including a price-only push. Example: clip stock is 1, checkout reduces shop stock to 0, supplier price changes, and Push changes restores stock to 1. Clip availability is only a 0/1 indicator; it is not a measured supplier unit count. A later cancellation can also restore units after an out-of-stock clip has zeroed them.

**Repair:** As the first patch, make price-only sync leave stock unchanged. Then separate supplier availability from the shop's quantity/reservations. Apply a clear sales policy for unknown supplier quantities. Record actual stock adjustments in the ledger, including admin edits; do not treat a supplier availability flag as a physical count.

**Checks:** A price-only push preserves sold-out stock; an unavailable supplier remains unavailable after cancellation; repeated clips do not inflate stock; ledger adjustments explain changes. Confirm both zero and nonzero markups.

## 3. Enforce publication rules through checkout — high

**Evidence:** [cart and checkout routes](../../app/customer/routes.py), [published product query](../../app/services/products.py), [existing publish tests](../../tests/test_product_publish.py).

Public product pages filter drafts, but `cart_add()` fetches any product id. Checkout checks quantity, not publication. A direct cart POST can add a draft; a product hidden after it entered the cart can still be bought.

**Repair:** Use the published-product rule for cart additions and recheck at checkout in the stock/order transaction. Explain unavailable items to the buyer without silently charging a different amount. Recheck merged guest carts too.

**Checks:** Direct draft add is rejected; publish → cart → unpublish → checkout creates no order or stock move; an existing published item still checks out. Cover concurrent unpublish/checkout using a defined lock order.

## 4. Make checkout retries safe and validate input — high

**Evidence:** [checkout](../../app/customer/routes.py), [cart/order models](../../app/models.py).

Order creation has no request idempotency key or cart lock. Stock protection stops overselling the last unit, but two requests that read the same cart can create two orders when stock is sufficient. Order numbers use six random digits with a unique constraint and no collision retry. Checkout validates only that address/contact fields are nonempty; oversized input can reach database errors.

**Repair:** Lock or claim the cart for checkout and persist a unique checkout key. A retry must return the original order. Calculate lines and total from one consistent price snapshot, clear the cart in the same transaction, and use a bounded retry for an order-number collision. Add server-side email, phone, quantity, and length validation. Add cart/cart-item uniqueness rules after checking existing duplicate rows.

**Checks:** Two simultaneous submissions make one order and one set of stock moves; a simulated number collision recovers; invalid or oversized fields create nothing; total equals the saved line totals. This concurrency risk is from source inspection, not a completed concurrent-load test.

## 5. Make fulfilment transitions consistent — high

**Evidence:** [status, purchase, and tracking handlers](../../app/customer/routes.py), [order model](../../app/models.py).

Status changes accept any listed status from any previous status. Setting shipped directly does not set `shipped_at`. Saving a purchase number again replaces `bought_at`; saving tracking again replaces `shipped_at` and emails the buyer again. Tracking can be edited on a cancelled order and still sends a shipping update.

**Repair:** Move transitions into a small order service. Define allowed transitions and required fields; preserve the first purchase/dispatch time. Treat tracking corrections as edits and send updates only when relevant values change. Reject fulfilment writes on cancelled orders. Keep fulfilment status separate from payment status. Continue surfacing shipped orders without tracking in the queue while historical records are cleaned up.

**Checks:** Re-saving unchanged tracking sends no duplicate email and preserves time; changing courier or tracking sends one update; cancellation blocks purchase/shipping writes; delivered orders cannot be accidentally reopened. Audit old conflicting states before changing queue rules.

## 6. Fix product editing and price consistency — high

**Evidence:** [product form](../../app/admin/forms.py), [product save service](../../app/services/products.py), [`Product.selling_price`](../../app/models.py), [Meesho sync](../../app/services/meesho.py).

- Stock uses `DataRequired`, which rejects numeric zero even though the minimum is zero.
- Meesho posting can create `general` products, but the edit form only offers anime and stationery.
- Saving a new `price` on an imported product can leave the charged `selling_price` derived from the old supplier cost/markup. The admin's price edit may not change checkout pricing.
- Monetary columns are floats; order emails round values to whole rupees.

**Repair:** Use input-presence validation that accepts zero, support existing categories, and choose one explicit price authority for imported products (manual override or markup). Display that same price in cards, detail, cart, checkout, and emails. Follow with a separate Numeric/Decimal migration with a defined paise rounding policy; preserve historical order totals.

**Checks:** Save zero stock; edit a general-category import; set 0% markup; update a manual price and verify the charged amount; confirm paise values agree everywhere. Audit rounding differences before migrating old rows.

## 7. Persist notification work and limit private data in logs — medium

**Evidence:** [mail service](../../app/services/mail.py), [checkout and tracking notifications](../../app/customer/routes.py).

Mail runs inside the HTTP request after the order commit. Failed mail has no saved retry state. A missing SMTP host logs the whole message, including buyer contact/address data in the handoff sheet. Owner email includes a URL built from the incoming request host.

**Repair:** Save an email-outbox row in the order transaction and send it with a bounded retry task. Record pending/sent/failed state and a unique event key. Do not log bodies or private contact details. Build outgoing links from a configured public origin. A timeout after the provider accepts a message is ambiguous: use provider idempotency when supported and do not promise exactly-once SMTP delivery.

**Checks:** Order and outbox commit together; a crash before sending leaves pending work; retries are bounded; unchanged tracking creates no new event; request latency no longer includes SMTP; logs do not contain the buyer's address.

## 8. Preserve order history and make delivery claims accurate — medium

**Evidence:** [order item model](../../app/models.py), [handoff builder](../../app/utils.py), [delivery/PIN copy](../../app/templates/main/product_detail.html), [product deletion](../../app/admin/routes.py).

Order items keep price and some supplier fields, but names and missing supplier details fall back to the current product. Product edits can change old order sheets; products referenced by orders cannot be safely deleted with the current relationship constraints. The PIN check only validates six digits but then claims delivery and COD are available.

**Repair:** Snapshot product title and all required handoff fields on checkout. Archive sold products instead of deleting them. Label old backfilled fields as best available data, not verified historical facts. Store the dispatch estimate at checkout. Describe PIN validation as format validation until serviceability is confirmed; do not promise universal delivery/COD.

**Checks:** Editing/archiving a product does not change an old order sheet; the stored estimate stays fixed across days; a syntactically valid PIN alone never claims confirmed serviceability.

## Delivery order and completion criteria

1. Fix reservation/COD rules and supplier stock sync first. These can corrupt stock and affect fulfilment.
2. Fix draft checkout, checkout retries, and fulfilment transitions. Add focused failure/concurrency tests for those paths.
3. Fix product editing/prices, then notification persistence and historical snapshots. Keep schema changes additive first; the Render build currently migrates while the previous version may still be serving traffic.
4. Before a data-changing production migration, take a backup and test the migration/restore in a separate PostgreSQL database. Include a rollback or forward-repair plan per change.

For each patch: write its failing regression case, implement the narrow fix, run the related PostgreSQL tests, and describe any required data repair. Seek approval before opening a PR under the repository rules. Do not run a broad rewrite or apply historical-data repairs as part of the needs-action queue.

## Local results

Implemented items 1–8 with additive migration `h5c6d7e8f9a0`, which adds order payment method, reservation release, expiry, checkout key and dispatch date; order line product name; product archive time; the email outbox table; and a unique cart line rule after merging duplicates.

- **Reservation and COD:** `release_stock()` returns units only once via `order.stock_released_at`. `release_stale_orders()` expires only old unpaid prepaid orders with no Meesho purchase, sets status `expired`, and those orders leave the action queue. Closed orders cannot be reopened; cancelled orders reject purchase and tracking writes. Status, purchase and tracking routes lock the order row. COD and bought orders do not expire.
- **Supplier sync:** a price-only push keeps stock unchanged. An out-of-stock clip and admin stock edits write `StockMove` rows. A cancel does not restore units when a linked clip is out of stock.
- **Publication:** cart add uses the published query; cart merge skips drafts; checkout rechecks publication and stock with the cart row locked.
- **Checkout:** retries with the same form key return the original order; order-number collisions retry in a savepoint; email, phone, name and address are validated before any order or stock move.
- **Fulfilment:** times are kept once set; unchanged tracking queues no new email; changed tracking or courier queues one update.
- **Product editing:** stock zero is accepted, `general` is a category choice, `Product.price` is the charged price, and manual stock edits are logged.
- **Notifications:** order email goes to `email_outbox` in the order transaction; `flask send-emails` (workflow every 15 minutes) sends with up to 5 tries; logs omit the message body and recipient; admin links use `PUBLIC_BASE_URL` when set.
- **History and claims:** order lines keep the product name; deleting a product used by orders archives it; the dispatch estimate is stored at checkout and used by the queue; PIN copy no longer promises delivery or COD for every PIN.
- **Queue review:** expired orders stay out of the queue through the explicit status; stored dispatch dates keep the estimate fixed for old orders through the fallback. No other blocking gap was found.
- **Deferred:** converting money columns from float to Numeric/Decimal needs a separate migration and rounding audit. Historical stock data was not repaired automatically.

Checks: full PostgreSQL suite passed (157 tests in local run before the final migration index fix); migration upgrade/downgrade/check on local PostgreSQL; local app page checks after the change.

## Small local UI finding

The shared layout requests `static/uploads/profile.jpg` and `static/uploads/logo.png`, which returned 404 during the queue browser check. Add the intended assets or remove the dead references in a separate housekeeping change. This is below the business-logic repairs in priority.
