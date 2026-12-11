# Phase 6a — Supplier Handoff + Delivery Estimate

**Status:** Approved 2026-12-08; built and verified 2026-12-10
**Scope:** Admin order handoff sheet and a dated delivery estimate on the product, pincode, and checkout views. No model or schema changes.

## Intent

Two follow-ups ranked highest after the redesign:

1. An order can arrive, but the admin has no fast path to place it with the supplier.
2. The product page promised "3–6 working days" to every customer, with no dates and no cut-off.

## Decisions

### Supplier handoff
- A plain-text order sheet is built on the server and shown on the admin order page.
- The sheet holds the order number, customer, phone, email, address, each item with quantity, the supplier URL, and the total.
- A Copy button uses the clipboard API, with a `select()` + `execCommand` fallback.
- Each item also gets an **Open listing** link when `product.source_url` is set.
- No email, WhatsApp, or supplier API is sent. This is a copy-paste workflow.

### Delivery estimate
- Dispatch is estimated from a 4 pm IST cut-off and working days (Mon–Fri).
- Before the cut-off on a working day: dispatch today. Otherwise: the next working day.
- Delivery is 3–6 working days after dispatch.
- The product detail table shows the dispatch date and an arrival range, not a generic day count.
- The PIN-code check returns the same range for the entered code.
- Checkout shows the same arrival range.
- The estimate is calculated, not confirmed by the supplier. When supplier dispatch data exists, replace `delivery_window()` in `app/utils.py` with it.

## Files

- `app/constants.py`: cut-off hour, minimum and maximum delivery days.
- `app/utils.py`: `delivery_window()`, `build_order_sheet()`, working-day helpers.
- `app/__init__.py`: adds `delivery` to the template context.
- `app/customer/routes.py`: passes `order_sheet` to the admin order page.
- `app/templates/main/product_detail.html`: dated delivery table and pincode result.
- `app/templates/customer/checkout.html`: delivery estimate.
- `app/templates/admin/order_detail.html`: supplier links, order sheet, Copy button.
- `app/static/css/cart.css`: estimate and handoff styles.
- `tests/test_fulfilment.py`: cut-off, weekend, handoff, and template checks.
- `tests/conftest.py`: sample Meesho source link.

## Out of scope

- Payments.
- Supplier API or automated order placement.
- Email or WhatsApp notifications.
- Real courier or PIN-code serviceability data.

## Verification

- `poetry run pytest -q`: 28 passed.
- New tests cover a before-cut-off order, an after-cut-off order, a Saturday order, the product date text, the checkout estimate, and the admin sheet with a supplier link.
