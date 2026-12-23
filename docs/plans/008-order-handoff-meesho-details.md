# Order Handoff with Meesho Details

**Status:** Plan only. No code yet.
**Goal:** The admin sees the Meesho SKU, source link and Meesho price on each order item. He marks the order as bought on Meesho with the Meesho order number. He saves the tracking number, and the customer sees it.

**Why:** The shop takes the order. We then buy it on Meesho by hand. Today the admin page has the item name and a supplier link, but not the SKU, not the Meesho price, and no place to save the Meesho order number or the tracking number.

**Cost:** ₹0. No new service. No new table.

## What exists today

- `Order` has status (pending, paid, shipped, delivered, cancelled) and payment status.
- `OrderItem` keeps `product_id`, `quantity` and `price` (the price the customer pays).
- `MeeshoProduct` has `meesho_sku`, `meesho_price` and `source_url`, and links to `Product` with `product_id`.
- `/admin/orders/<id>` shows the items with an "Open listing" link and a copy-ready order sheet (`build_order_sheet()` in `app/utils.py`).
- The customer order page `/order/<id>` shows status, payment and items. It shows no tracking number.

## What we add

### 1. Snapshot of Meesho data on each order item

The Meesho data must not change after the order is placed. The admin needs the price he pays on the day he buys it. Add columns to `OrderItem`:

| Field | Type | Note |
|---|---|---|
| `meesho_sku` | str, nullable | copied from the linked `MeeshoProduct` at checkout |
| `meesho_price` | float, nullable | Meesho selling price at checkout |
| `source_url` | str, nullable | Meesho product link at checkout |

At checkout, look up the `MeeshoProduct` row by `product_id`. Copy the three values into the new `OrderItem`. If the product has no Meesho source, leave them empty. The product link still works as a fallback when `source_url` is empty.

### 2. Bought on Meesho step

The admin can buy more than one shop order item in one Meesho order, so the Meesho order number sits on `Order`, not on `OrderItem`. Add columns to `Order`:

| Field | Type | Note |
|---|---|---|
| `meesho_order_number` | str, nullable | the order number from Meesho |
| `bought_at` | datetime, nullable | when the admin saved the number |
| `tracking_number` | str, nullable | courier tracking number |
| `tracking_courier` | str, nullable | optional courier name |
| `shipped_at` | datetime, nullable | when the admin saved the tracking number |

Admin page `/admin/orders/<id>`:

- A short form "Bought on Meesho" with one text field for the Meesho order number and a Save button.
- When saved, show a green "Bought on Meesho" badge, the number and the time. The number can be edited later.
- A form "Tracking" with a text field for the tracking number and an optional courier name.
- When saved: set `shipped_at`, and set `order.status = 'shipped'` if the status is `pending` or `paid`. If the order is `delivered` or `cancelled`, keep the status as is and only show a note.
- New routes (POST, admin only, CSRF on):
  - `/admin/orders/<id>/meesho` — save or clear the Meesho order number.
  - `/admin/orders/<id>/tracking` — save the tracking number and courier.
- The status dropdown stays. Nothing else changes in the status flow.

### 3. Order sheet with cost and margin

Update `build_order_sheet()` to add for each item: SKU, Meesho link and Meesho price × quantity. Add a cost total and a margin line (customer total minus Meesho cost). Show the Meesho order number on the sheet when it is set. This helps the admin place the order and check the profit.

## Files (likely)

- `app/models.py`: new `Order` and `OrderItem` columns.
- `migrations/versions/<new>_order_handoff_columns.py`: add the columns, `down_revision` = `e2f3a4b5c6d7`.
- `app/customer/routes.py`: copy snapshots at checkout; add the two admin POST routes.
- `app/utils.py`: `build_order_sheet()` cost and margin lines.
- `app/templates/admin/order_detail.html`: SKU, link and cost columns; the two forms and badges.
- `app/templates/customer/order_detail.html`: show the tracking number and courier after shipped. Never show the Meesho price, Meesho order number or margin.
- `tests/test_order_handoff.py`: new tests.
- `docs/changes/changelog.md`: one entry.

## Rules

- The customer sees the tracking number and courier only. The Meesho price, Meesho order number and margin stay admin only.
- Old order items have no snapshot. Show the linked product's data when it exists, or a dash.
- No stock change when the admin marks the order as bought or shipped. Stock was taken at checkout.
- Do not send SMS, email or WhatsApp. The admin copies the number from Meesho by hand.

## Out of scope

- Auto-buy on Meesho. Meesho has no free public order API.
- Courier tracking updates. The admin types the number by hand.
- A customer tracking page on a courier site. Show the number as text.
- Partial Meesho orders (one Meesho order per item). Start with one number per order.

## Steps (order of work)

1. Migration and model columns.
2. Snapshot copy at checkout, with tests.
3. Admin forms and routes for Meesho order number and tracking.
4. Admin item table and order sheet with SKU, link, cost and margin.
5. Customer tracking display.
6. Changelog and full test run.

## Checks

- `poetry run pytest -q`: all old tests pass, new tests pass.
- Local browser check: place an order from a posted Meesho product. See the SKU, link and Meesho price on the admin page. Save a Meesho order number. Save a tracking number. Check the status becomes shipped. Check the customer page shows the tracking number and no Meesho price.
