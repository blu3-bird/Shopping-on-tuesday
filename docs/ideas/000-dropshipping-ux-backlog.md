# Ideas — Dropshipping + UX Backlog

Ideas are not commitments. Each one needs a design doc and approval before it is built.

## Storefront

1. **Search** — product names, categories, tags. Needed once the Meesho catalogue passes ~100 SKUs. Server-side query with `?q=`.
2. **Sort and filter** — price, newest, category, in-stock. Category and sort are already client-side; move to query params when the catalogue grows.
3. **Ratings and reviews** — Meesho listings carry ratings and review counts. Show them as a stamp on the card and a block on the detail page. Do not invent reviews.
4. **Delivery promise** — built in Phase 6a: dated dispatch and arrival range from a 4 pm IST cut-off and working days. Still needs real supplier dispatch data to replace the estimate.
5. **Trust block** — COD, 7-day return, supplier dispatch, and who pays return shipping. Current badges are static.
6. **One primary CTA** — the product page has Add to Cart and Buy via Instagram. Pick one primary action and demote the other.
7. **Sticky mobile buy bar** — built in Phase 5.
8. **Cart count** — built in Phase 5.
9. **Order tracking** — a status timeline on the order page (placed, packed, shipped, delivered).
10. **WhatsApp support** — one link with the product name prefilled. Lower friction than Instagram for Indian buyers.
11. **Size and variant** — Meesho products have sizes/colours. The current model has none. Needed before apparel.
12. **Stock honesty** — show "Only 3 left" only when the supplier actually has low stock.
13. **Image quality** — supplier photos vary. Standardise with a square frame and a shelf background (done in Phase 5). Add a second-image hover (done).
14. **Recently viewed** — already built; surface it on the home page, not only on product pages.
15. **Wishlist** — needs a customer account; lower priority than search.

## Dropshipping pipeline (later)

16. **Weekly batch import** — import a Meesho batch, set markup, publish on Tuesday. This is the "drop" model.
17. **Markup rules** — per-category markup, round to ₹9 endings, minimum margin guard.
18. **Supplier stock sync** — scheduled check; auto-hide out-of-stock items.
19. **Price change log** — keep old prices so an order can be honoured.
20. **Order forwarding** — Phase 6a: admin order detail has a copy-ready supplier sheet with item links. Still manual; no automated placement.
21. **Returns ledger** — track which supplier accepts returns and at what cost.
22. **Image sync** — store supplier images locally instead of hotlinking, so they do not break.

## Content and growth

23. **The Tuesday Drop** — a weekly page with the new batch, an archive of past drops, and a countdown.
24. **Editorial product copy** — supplier descriptions are raw. Rewrite as short catalogue notes.
25. **SEO** — product title pattern, meta description, canonical URLs, sitemap, `Product` structured data.
26. **Share cards** — Open Graph image per product (the panel design already gives a template).
27. **Instagram/WhatsApp catalogue sync** — post the weekly drop automatically.

## Known issues

- Real database host in `.env` does not resolve in this environment. Preview uses SQLite.
- `uploads/logo.png` and `uploads/profile.jpg` are missing; fallbacks are in place.
- Admin forms still use browser `alert()` and `confirm()` for image limits and delete.
