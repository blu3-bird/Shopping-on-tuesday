(function () {
  'use strict';

  var URL_KEYS = ['source_url', 'product_url', 'url', 'link', 'deeplink', 'share_url'];
  var SLUG_KEYS = ['slug', 'product_slug', 'seo_url', 'seourl'];
  var SKU_KEYS = ['sku', 'sku_id', 'meesho_sku', 'product_code', 'mpn', 'product_id', 'catalog_id', 'id', 'code'];
  var TITLE_KEYS = ['title', 'name', 'product_name', 'product_title', 'display_name'];
  var DESCRIPTION_KEYS = ['description', 'product_description', 'short_description'];
  var BRAND_KEYS = ['brand', 'brand_name'];
  var CATEGORY_KEYS = ['category', 'category_name', 'sub_category'];
  var PRICE_KEYS = ['price', 'selling_price', 'final_price', 'min_price', 'discounted_price', 'offer_price', 'sale_price', 'value', 'amount'];
  var MRP_KEYS = ['mrp', 'mrp_price', 'original_price', 'strike_price', 'max_price', 'retail_price'];
  var IMAGE_KEYS = ['images', 'image', 'image_url', 'product_img', 'product_image', 'img', 'media', 'thumbnail', 'thumb'];
  var RATING_KEYS = ['rating', 'average_rating', 'rating_value'];
  var REVIEW_KEYS = ['review_count', 'rating_count', 'reviews', 'reviewcount'];
  var AVAILABILITY_KEYS = ['availability', 'stock_status', 'in_stock', 'stock', 'is_available'];
  var OUT_OF_STOCK_KEYS = ['out_of_stock', 'sold_out'];
  var MAX_IMAGES = 10;
  var MAX_PRODUCTS = 200;

  function normKey(key) {
    return String(key || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  }

  function mapKeys(obj) {
    var map = {};
    if (!obj || typeof obj !== 'object') return map;
    Object.keys(obj).forEach(function (key) {
      var value = obj[key];
      if (value !== null && value !== undefined && value !== '') {
        map[normKey(key)] = value;
      }
    });
    return map;
  }

  function firstValue(obj, keys) {
    var map = mapKeys(obj);
    for (var i = 0; i < keys.length; i++) {
      var wanted = normKey(keys[i]);
      if (Object.prototype.hasOwnProperty.call(map, wanted)) return map[wanted];
    }
    return undefined;
  }

  function cleanText(value, limit) {
    if (value === null || value === undefined) return '';
    if (typeof value === 'object') {
      value = firstValue(value, ['name', 'title', 'text', 'value']);
    }
    var text = String(value === undefined || value === null ? '' : value)
      .replace(/\s+/g, ' ')
      .trim();
    return text.slice(0, limit || 300);
  }

  function parseNumber(value) {
    if (value === null || value === undefined || value === '') return null;
    if (typeof value === 'number') return isFinite(value) ? value : null;
    if (typeof value === 'string') {
      var match = value.replace(/,/g, '').match(/-?\d+(?:\.\d+)?/);
      return match ? parseFloat(match[0]) : null;
    }
    if (typeof value === 'object') {
      var nested = firstValue(value, PRICE_KEYS);
      if (nested !== undefined && nested !== value) return parseNumber(nested);
    }
    return null;
  }

  function resolveUrl(value, baseUrl) {
    if (!value || typeof value !== 'string') return '';
    value = value.trim();
    if (!value || /^(javascript|data):/i.test(value)) return '';
    try {
      var resolved = new URL(value, baseUrl || 'https://www.meesho.com');
      if (resolved.protocol !== 'http:' && resolved.protocol !== 'https:') return '';
      return resolved.href;
    } catch (e) {
      return '';
    }
  }

  function isMeeshoUrl(url) {
    try {
      var host = new URL(url).hostname.toLowerCase();
      return host === 'meesho.com' || host.slice(-'.meesho.com'.length) === '.meesho.com';
    } catch (e) {
      return false;
    }
  }

  function skuFromUrl(url) {
    var match = String(url || '').match(/\/p\/([^/?#]+)/);
    return match ? decodeURIComponent(match[1]).slice(0, 80) : '';
  }

  function buildSourceUrl(raw, sku, baseUrl) {
    var rawUrl = firstValue(raw, URL_KEYS);
    var url = resolveUrl(rawUrl, baseUrl);
    if (url && isMeeshoUrl(url)) return url.split('?')[0].split('#')[0];
    var slug = cleanText(firstValue(raw, SLUG_KEYS), 120);
    if (slug && sku) {
      slug = slug.replace(/^\/+|\/+$/g, '');
      return 'https://www.meesho.com/' + slug + '/p/' + encodeURIComponent(sku);
    }
    return '';
  }

  function collectImageUrls(value, out, depth) {
    if (value === null || value === undefined || out.length >= MAX_IMAGES || depth > 3) return;
    if (typeof value === 'string') {
      var url = resolveUrl(value, 'https://www.meesho.com');
      if (url && out.indexOf(url) === -1) out.push(url);
      return;
    }
    if (Array.isArray(value)) {
      value.forEach(function (item) { collectImageUrls(item, out, depth + 1); });
      return;
    }
    if (typeof value === 'object') {
      var keys = ['url', 'src', 'image', 'image_url', 'images', 'thumbnail', 'thumb', 'medium', 'small', 'large', 'original', 'path'];
      var found = false;
      keys.forEach(function (key) {
        var candidate = firstValue(value, [key]);
        if (candidate !== undefined && candidate !== value) {
          found = true;
          collectImageUrls(candidate, out, depth + 1);
        }
      });
      if (!found && depth === 0) {
        Object.keys(value).forEach(function (key) {
          if (/img|image|src|url|thumb|media/i.test(key)) {
            collectImageUrls(value[key], out, depth + 1);
          }
        });
      }
    }
  }

  function availabilityText(value) {
    if (value === false || value === 0) return 'OutOfStock';
    if (value === true) return 'InStock';
    if (typeof value === 'number') return value > 0 ? 'InStock' : 'OutOfStock';
    var text = String(value || '').toLowerCase().replace(/[\s_-]/g, '');
    if (text.indexOf('outofstock') !== -1 || text === 'false' || text === '0' || text === 'no' || text.indexOf('unavailable') !== -1) {
      return 'OutOfStock';
    }
    return 'InStock';
  }

  function normalizeProduct(raw, baseUrl) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;

    var title = cleanText(firstValue(raw, TITLE_KEYS), 300);
    if (!title) return null;

    var offer = raw.offers ? (Array.isArray(raw.offers) ? raw.offers[0] : raw.offers) : null;
    var priceValue = firstValue(raw, PRICE_KEYS);
    if (priceValue === undefined && offer) priceValue = firstValue(offer, PRICE_KEYS);
    var price = parseNumber(priceValue);
    if (price === null || price <= 0) return null;

    var sku = cleanText(firstValue(raw, SKU_KEYS), 80);
    var rawUrl = firstValue(raw, URL_KEYS);
    if (!rawUrl && offer) rawUrl = firstValue(offer, URL_KEYS);
    var sourceUrl = buildSourceUrl(raw, sku, baseUrl || 'https://www.meesho.com');
    if (!sku) sku = skuFromUrl(sourceUrl);
    if (!sku && offer && offer.url) sku = skuFromUrl(String(offer.url));
    if (!sku) return null;
    if (!sourceUrl) sourceUrl = buildSourceUrl({ link: offer && offer.url, slug: firstValue(raw, SLUG_KEYS) }, sku, baseUrl);
    if (!sourceUrl) return null;

    var mrp = parseNumber(firstValue(raw, MRP_KEYS));
    if (mrp === null && offer) mrp = parseNumber(firstValue(offer, MRP_KEYS));

    var images = [];
    var rawImages = firstValue(raw, IMAGE_KEYS);
    if (rawImages !== undefined) collectImageUrls(rawImages, images, 0);

    var rating = parseNumber(firstValue(raw, RATING_KEYS));
    var reviews = parseNumber(firstValue(raw, REVIEW_KEYS));
    var description = cleanText(firstValue(raw, DESCRIPTION_KEYS), 5000);
    var brand = cleanText(firstValue(raw, BRAND_KEYS), 120);
    var category = cleanText(firstValue(raw, CATEGORY_KEYS), 120);

    var outOfStock = firstValue(raw, OUT_OF_STOCK_KEYS);
    if (outOfStock === undefined && offer) outOfStock = firstValue(offer, OUT_OF_STOCK_KEYS);
    var availability;
    if (outOfStock !== undefined) {
      availability = (outOfStock === true || outOfStock === 1 || String(outOfStock).toLowerCase() === 'true' || String(outOfStock) === '1') ? 'OutOfStock' : 'InStock';
    } else {
      availability = firstValue(raw, AVAILABILITY_KEYS);
      if (availability === undefined && offer) availability = firstValue(offer, AVAILABILITY_KEYS);
      availability = availabilityText(availability);
    }

    return {
      title: title,
      description: description,
      brand: brand,
      sku: sku,
      price: price,
      mrp: mrp,
      rating: rating,
      review_count: reviews === null ? null : Math.round(reviews),
      images: images,
      availability: availability,
      source_url: sourceUrl,
      category: category,
      metadata: { source: 'chrome_extension' }
    };
  }

  function collectFromData(node, baseUrl, out, seen, depth, visited) {
    if (!node || typeof node !== 'object' || depth > 12 || out.length >= MAX_PRODUCTS) return;
    if (visited.indexOf(node) !== -1) return;
    visited.push(node);

    if (!Array.isArray(node)) {
      var product = normalizeProduct(node, baseUrl);
      if (product && !seen[product.sku]) {
        seen[product.sku] = true;
        out.push(product);
      }
    }

    if (Array.isArray(node)) {
      node.forEach(function (item) {
        collectFromData(item, baseUrl, out, seen, depth + 1, visited);
      });
      return;
    }

    Object.keys(node).forEach(function (key) {
      var child = node[key];
      if (child && typeof child === 'object') {
        collectFromData(child, baseUrl, out, seen, depth + 1, visited);
      }
    });
  }

  function extractTitleFromCard(card, link) {
    var img = card.querySelector && card.querySelector('img');
    var title = img ? cleanText(img.getAttribute('alt'), 300) : '';
    if (title) return title;

    var nodes = card.querySelectorAll ? card.querySelectorAll('h3, h4, [class*="Title"], [class*="title"], [class*="Name"], [class*="name"]') : [];
    for (var i = 0; i < nodes.length; i++) {
      var text = cleanText(nodes[i].textContent, 300);
      if (text && !/^(₹|rs\.?|inr)/i.test(text) && !/[₹]/.test(text)) {
        return text;
      }
    }

    var fallback = cleanText(link.textContent, 300);
    if (fallback && !/[₹]/.test(fallback)) return fallback;
    return '';
  }

  function findCard(link) {
    var node = link;
    for (var i = 0; i < 7 && node; i++) {
      if (node.querySelector && node.querySelector('img')) {
        var text = node.textContent || '';
        if (text.length < 1500 && /(?:₹|rs\.?|inr)\s*\d/i.test(text)) return node;
      }
      node = node.parentElement;
    }
    return link.parentElement || link;
  }

  function extractFromDom(doc, baseUrl) {
    var out = [];
    var links = doc.querySelectorAll ? doc.querySelectorAll('a[href*="/p/"]') : [];
    for (var i = 0; i < links.length && out.length < MAX_PRODUCTS; i++) {
      var link = links[i];
      var url = resolveUrl(link.getAttribute('href') || '', baseUrl);
      if (!url || !isMeeshoUrl(url)) continue;

      var sku = skuFromUrl(url);
      if (!sku) continue;

      var card = findCard(link);
      var cardText = (card.textContent || '').replace(/,/g, '');
      var priceMatch = cardText.match(/(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)/i);
      if (!priceMatch) continue;
      var price = parseFloat(priceMatch[1]);
      if (!price || price <= 0) continue;

      var title = extractTitleFromCard(card, link);
      if (!title) continue;

      var allPrices = [];
      var pricePattern = /(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)/gi;
      var found;
      while ((found = pricePattern.exec(cardText)) !== null) allPrices.push(parseFloat(found[1]));
      var mrp = null;
      for (var p = 0; p < allPrices.length; p++) {
        if (allPrices[p] > price && (mrp === null || allPrices[p] < mrp)) mrp = allPrices[p];
      }

      var images = [];
      var img = card.querySelector && card.querySelector('img');
      if (img) {
        var src = img.currentSrc || img.src || img.getAttribute('data-src') || img.getAttribute('src') || '';
        var imageUrl = resolveUrl(src, baseUrl);
        if (imageUrl) images.push(imageUrl);
      }

      var product = {
        title: title,
        description: '',
        brand: '',
        sku: sku,
        price: price,
        mrp: mrp,
        rating: null,
        review_count: null,
        images: images,
        availability: /out of stock|sold out/i.test(card.textContent || '') ? 'OutOfStock' : 'InStock',
        source_url: url.split('?')[0].split('#')[0],
        category: '',
        metadata: { source: 'chrome_extension_dom' }
      };
      if (normalizeProduct(product, baseUrl)) out.push(product);
    }
    return out;
  }

  function extractProducts(doc, href) {
    var baseUrl = href || (doc.location && doc.location.href) || 'https://www.meesho.com';
    var out = [];
    var seen = {};
    var visited = [];

    var jsonLdNodes = doc.querySelectorAll ? doc.querySelectorAll('script[type="application/ld+json"]') : [];
    for (var i = 0; i < jsonLdNodes.length; i++) {
      try {
        var parsed = JSON.parse(jsonLdNodes[i].textContent || '');
        collectFromData(parsed, baseUrl, out, seen, 0, visited);
      } catch (e) {}
    }

    var nextScript = doc.getElementById ? doc.getElementById('__NEXT_DATA__') : null;
    if (nextScript && nextScript.textContent) {
      try {
        collectFromData(JSON.parse(nextScript.textContent), baseUrl, out, seen, 0, []);
      } catch (e) {}
    }

    var domProducts = extractFromDom(doc, baseUrl);
    domProducts.forEach(function (product) {
      if (!seen[product.sku] && out.length < MAX_PRODUCTS) {
        seen[product.sku] = true;
        out.push(product);
      }
    });

    return out;
  }

  var api = {
    extractProducts: extractProducts,
    normalizeProduct: normalizeProduct,
    collectFromData: collectFromData,
    extractFromDom: extractFromDom,
    parseNumber: parseNumber,
    MAX_PRODUCTS: MAX_PRODUCTS
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
  if (typeof document !== 'undefined' && typeof window !== 'undefined') {
    return extractProducts(document, window.location.href);
  }
  return api;
})();
