# Meesho Batch Clip — Chrome extension

This free extension sends every product on a Meesho search or category page to your store's clip list. You install it from this folder. It needs no store account, no API key, and no paid service.

## Install

1. Open `chrome://extensions` in Chrome (or any Chromium browser).
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked**.
4. Pick this folder: `extension/meesho-batch-clipper`.

The extension icon now shows in the toolbar. Pin it if it is inside the puzzle menu.

## Use

1. Open your store and log in as admin in the same browser (`/auth/login`).
2. Open a Meesho search or category page. Scroll down to load the products you want.
3. Click the extension icon, then click **Clip this page**.
4. A new tab opens with a preview of all products found on the page.
5. Untick anything you do not want, then click **Save selected to Meesho List**.
6. Open `/admin/meesho` to tick the saved products and post them as drafts.

The default clip page is `https://shopping-on-tuesday.onrender.com/admin/meesho/clip`. To use another store or a local server, open the extension settings and change **Store clip page URL**.

## What it reads

The extension runs in the Meesho page itself, with your normal browser session, so no server-side scraping happens:

- JSON-LD product data on the page.
- `__NEXT_DATA__` page data.
- Visible product cards on the page.

Every product is checked before it is sent. Products with no title, price, Meesho link, or SKU are dropped. Duplicate SKUs are removed.

## Limits

- One page per click, up to 200 products.
- Scroll down to load more products before clicking.
- The clip preview still asks you to confirm. Nothing is posted to the shop from the extension.
- If Meesho changes its page structure, update `extractor.js` in this folder and reload the extension on `chrome://extensions`.
