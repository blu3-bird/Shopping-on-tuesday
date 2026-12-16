(function () {
  function findProduct() {
    var nodes = document.querySelectorAll('script[type="application/ld+json"]');
    for (var i = 0; i < nodes.length; i++) {
      try {
        var raw = JSON.parse(nodes[i].textContent);
        var items = Array.isArray(raw) ? raw : [raw];
        for (var j = 0; j < items.length; j++) {
          var item = items[j];
          if (!item) continue;
          var type = item['@type'];
          if (type === 'Product' || (Array.isArray(type) && type.indexOf('Product') !== -1)) return item;
          if (item['@graph']) {
            for (var k = 0; k < item['@graph'].length; k++) {
              var g = item['@graph'][k];
              if (g && g['@type'] === 'Product') return g;
            }
          }
        }
      } catch (e) {}
    }
    return null;
  }

  var product = findProduct();
  if (!product) {
    alert('No Meesho product data found on this page. Open a single product page and try again.');
    return;
  }

  var offers = Array.isArray(product.offers) ? product.offers[0] : (product.offers || {});
  var rating = product.aggregateRating || {};
  var data = {
    title: product.name || document.title,
    description: product.description || '',
    brand: (product.brand && product.brand.name) || product.brand || '',
    sku: product.sku || product.mpn || '',
    price: offers.price || '',
    availability: offers.availability || '',
    rating: rating.ratingValue || '',
    review_count: rating.reviewCount || '',
    images: [].concat(product.image || []),
    source_url: offers.url || location.href.split('?')[0],
    category: product.category || '',
    metadata: product
  };

  window.open('__CLIP_URL__#data=' + encodeURIComponent(JSON.stringify(data)), '_blank');
})();
