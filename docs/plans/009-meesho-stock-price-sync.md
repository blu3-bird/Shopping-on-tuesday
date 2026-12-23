# Meesho Stock and Price Sync (Free)

**Goal:** A re-clip on Meesho should not leave the shop product with the old price or stock. The admin sees when a posted product changed on Meesho, and can push the new price and stock with one click. Out of stock on Meesho takes the shop product out of stock at once.

## What it does

- A clip reads `availability` from the Meesho page data. Out of stock gives stock `0`. In stock gives stock `1` (low on purpose, to limit oversell).
- `meesho_product.posted_stock` (migration `g4b5c6d7e8f9`) keeps the stock that the linked product got at the last post or push. A sale on our shop does not count as a Meesho change.
- On `/admin/meesho`, a posted row shows `Changed: price, stock` when the Meesho price or stock differs from the shop product.
- A `Push changes` button posts to `/admin/meesho/<id>/sync`. It sets the product price from the Meesho price and the product's own markup, and copies the stock.
- A re-clip that says `OutOfStock` sets the linked shop product stock to `0` at once.
- Posting an out-of-stock row keeps stock `0` (before, `row.stock or 1` turned it into `1`).

## Not in this plan

- No automatic price push on a re-clip. The admin decides.
- No Meesho stock count. Meesho only gives in stock or out of stock.
