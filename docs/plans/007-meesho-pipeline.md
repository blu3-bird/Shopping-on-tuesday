# Meesho Dropshipping Product Pipeline (Free)

**Goal:** The admin browses Meesho, picks products, and sends them to our shop. Our admin page shows a list of picked Meesho products with all the Meesho details (name, SKU, price, MRP, stock, images, rating, category, metadata). The admin selects items from that list and posts them to our shop as drafts with our markup. The admin publishes them.

**Cost:** ₹0. It uses only Render free, Neon free, and the admin's own browser.

**Who we are:** We are resellers (dropshippers), not Meesho suppliers. We take orders on our shop and place them on Meesho by hand with the order details.

## What we know

- Meesho has no free public API.
- Meesho blocks server requests. A test from this machine got HTTP 403 (Akamai bot challenge). So the current `/admin/import-meesho` page (paste URL and scrape on the server) fails live.
- The supplier Excel download does not apply to us. We have no supplier account.
- The Meesho product page has structured data: name, SKU, brand, image list, price, availability, rating and reviews. More data is in the page data (`__NEXT_DATA__`).
- Our session cookie is `SameSite=Lax`. So a script on meesho.com cannot POST directly to our admin with the admin login. The transfer must use a URL fragment or a paste step.

## Free way to do it: a browser bookmarklet

1. Admin opens `/admin/meesho` and drags a "Clip to Shop" link to the bookmarks bar. This is the bookmarklet.
2. Admin opens a Meesho product page in the same browser.
3. Admin clicks the bookmarklet. It reads the structured data from the page. It opens our admin clip page with the data in the URL fragment (`#data=...`). The fragment never leaves the browser until our page reads it.
4. Our clip page shows a preview (title, price, images, metadata). The admin confirms. The product goes into a staging table `meesho_product`.
5. On `/admin/meesho`, the admin sees the list of clipped products. He ticks products and clicks "Post selected". Each one becomes a draft `Product` in our shop with our markup. The admin edits or publishes it.

**Why it works for free:** The script runs in the admin's own browser on the Meesho page, with the admin's normal browser session. No server-side scrape. No paid proxy. No new service.

**Limit:** One product per click. That is fine for a shop of tens to hundreds of items.

**Later, optional:** A small Chrome extension can add a button and send a whole search/category page of products in one go. It is still free. Build it only if one-by-one is too slow.

## Data model

New table `meesho_product` (staging, separate from `product`):

| Field | Type | Note |
|---|---|---|
| `id` | int | primary key |
| `meesho_sku` | str, unique | Meesho product code from the page; key for updates |
| `title` | str | |
| `description` | text | |
| `brand` | str | |
| `category` | str | from breadcrumb or page data |
| `mrp` | float | |
| `meesho_price` | float | Meesho selling price |
| `rating` | float | |
| `review_count` | int | |
| `stock` | int | 1 when Meesho only says "InStock" |
| `images` | JSON | list of image URLs |
| `metadata` | JSON | all other fields from the page data |
| `source_url` | str | Meesho product URL |
| `product_id` | int, FK, nullable | the shop product created from this row |
| `created_at` / `updated_at` | datetime | |

Rules:
- A clip with the same `meesho_sku` updates the existing row. It never makes a duplicate.
- `product_id` links the Meesho row to our shop product.

## Admin pages

1. `/admin/meesho` — the list. Table with checkbox, image, title, SKU, Meesho price, our price (with markup), stock, status (new / posted). Filter: status, search. A "Clip to Shop" bookmarklet link sits at the top with a short instruction.
2. `/admin/meesho/clip` — takes the fragment data, shows a preview, saves to `meesho_product` on confirm. Rejects data with no title or no valid Meesho URL.
3. `/admin/meesho/post` — POST with selected IDs and markup %. For each selected row with no `product_id`:
   - Create a draft `Product`: name, description, images, `meesho_price`, `source_url`, `markup_percentage`, `status='draft'`, `is_imported=True`.
   - Our price = Meesho price + markup %. `original_price` from MRP when MRP > price.
   - Map Meesho category to our category (anime / stationery / general). Default: `general`.
   - Save `product_id` on the staging row.
4. The normal edit and publish pages work as they do now.

## Steps (order of work)

1. **Migration:** add `meesho_product` table.
2. **Bookmarklet script:** small JS that reads JSON-LD `Product` and `__NEXT_DATA__` from a Meesho page, trims it, and opens `/admin/meesho/clip#data=...`. Put the JS in a static file and the bookmarklet link in the admin template.
3. **Clip page:** read the fragment in JavaScript, POST the data to `/admin/meesho/clip/save` as JSON with the CSRF token. Save with SKU matching.
4. **List page and post action:** checkboxes, markup %, create drafts. Unit tests for the save and post logic.
5. **Later:** extension for batch clip, stock/price refresh from a re-clip, and a stock sync note on the order sheet.

## Limits and notes

- Images stay as Meesho image links at first. If hotlink protection starts, copy the images to free storage later.
- Check Meesho's reseller terms. Some sellers block dropshipping. We place orders by hand, so keep it small and be ready to change the source.
- Meesho changes page data sometimes. The bookmarklet must fail with a clear message, not save half data.
- The old server-side scraper stays in the code but must be marked as unused, or replaced.
