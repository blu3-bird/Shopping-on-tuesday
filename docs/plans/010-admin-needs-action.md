# Admin needs-action queue

Date: 2026-12-24. Scope approved by the user's request to build a simple queue.

## Behaviour

- Add `/admin/orders/needs-action`, with the same admin and two-factor guard as other order pages.
- Link it from the dashboard and the full order list. Each row opens the existing order detail page.
- Show one row per order, with all applicable reasons, payment status, and estimated dispatch date.
- Awaiting Meesho purchase: a pending or paid order contains a Meesho item, has no purchase number or purchase timestamp, and has no dispatch evidence.
- Missing tracking: an active order has a purchase number, purchase timestamp, shipped status, or dispatch timestamp, but no tracking number.
- Overdue for dispatch: a pending or paid order has no dispatch evidence and its estimated dispatch day has ended in IST. Calculate the estimate from the order's creation time with the existing 4 pm cutoff and Monday–Friday rule. It is an estimate, not a courier deadline.
- Tracking, shipped status, or a dispatch timestamp counts as dispatch evidence. Cancelled and delivered orders never appear.
- Include unpaid active orders: the shop advertises COD. This queue is for review; it does not authorize a supplier purchase.
- Recognize Meesho snapshots, linked clip rows, and older Meesho source URLs. Ordinary shop products alone must not trigger a Meesho purchase reminder.
- Sort overdue rows first, then oldest first, with the order id as a stable tie breaker.

## Implementation and check

Use a small service to classify orders. Read existing fields; no migration, scheduler, bulk action, or new order state. Match the existing table styles. Use one query with an existence check for Meesho items, so multi-item orders do not repeat and each row does not need its own item query.

Run focused PostgreSQL tests for classification, cutoff/weekend boundaries, access control, empty state, and removal after purchase/tracking. Check the rendered local page with sample data if the browser is available. Review other business logic separately in plan 011; do not build those fixes in this change.

## Local results

- 23 focused cases passed across the queue, handoff, and fulfilment test files. The first run had 22 passes and one failing test that injected a login session; replacing it with the real login flow made that remaining case pass. Existing deprecation warnings remain.
- Opened the queue in the local browser after password and two-factor login, using a separate temporary PostgreSQL database. The page returned 200 and showed three sample orders, all three reasons, overdue rows first, and links to the order detail pages. The delivered sample stayed out of the queue.
- Checked the rendered table at the browser panel's narrow width. Grouped multiple reasons so they stack within a single mobile table cell.
- The local health endpoint reported PostgreSQL OK. Shared layout requests for `static/uploads/profile.jpg` and `static/uploads/logo.png` returned 404; these assets were already missing and were not changed here.
- No full-suite rerun, real email send, production data change, or deploy was needed for this read-only queue.
