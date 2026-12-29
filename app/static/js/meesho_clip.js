(function () {
  var box = document.getElementById('meesho-clip');
  if (!box) return;

  var errorBox = document.getElementById('clip-error');

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function setText(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = value === null || value === undefined || value === '' ? '-' : String(value);
  }

  function parseHashPayload(raw) {
    if (raw.indexOf('data=') === 0) {
      return { kind: 'single', data: JSON.parse(decodeURIComponent(raw.slice(5))) };
    }
    if (raw.indexOf('batch=') === 0) {
      var batch = JSON.parse(decodeURIComponent(raw.slice(6)));
      var products = Array.isArray(batch) ? batch : (batch && batch.products);
      if (!Array.isArray(products)) throw new Error('The batch has no product list.');
      return { kind: 'batch', data: products };
    }
    return null;
  }

  var raw = window.location.hash.replace(/^#/, '');
  var payload = null;
  if (raw) {
    try {
      payload = parseHashPayload(raw);
    } catch (e) {
      showError('The clip data is broken. Go back to the page and try again.');
    }
  }

  if (!payload) {
    if (errorBox.hidden) {
      showError('No Meesho data in this link. Open a Meesho product, or a search page with the Chrome extension, and try again.');
    }
    return;
  }

  if (payload.kind === 'batch') {
    setupBatch(payload.data);
  } else {
    setupSingle(payload.data);
  }

  function setupSingle(data) {
    var preview = document.getElementById('clip-preview');
    var saveBtn = document.getElementById('clip-save');

    setText('clip-title', data.title);
    setText('clip-sku', data.sku);
    setText('clip-brand', data.brand);
    setText('clip-price', data.price);
    setText('clip-rating', data.rating);
    setText('clip-reviews', data.review_count);
    setText('clip-url', data.source_url);

    var img = document.getElementById('clip-image');
    if (img && data.images && data.images.length) {
      img.src = data.images[0];
      img.hidden = false;
    }

    var details = document.getElementById('clip-details');
    if (details) {
      details.textContent = JSON.stringify(data.metadata || {}, null, 2);
    }

    preview.hidden = false;
    saveBtn.disabled = false;

    saveBtn.addEventListener('click', function () {
      saveBtn.disabled = true;
      var original = saveBtn.textContent;
      saveBtn.textContent = 'Saving...';

      fetch(box.dataset.saveUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': box.dataset.csrf
        },
        body: JSON.stringify(data)
      })
        .then(function (response) {
          return response.json().then(function (body) {
            return { ok: response.ok && body.ok, body: body };
          });
        })
        .then(function (result) {
          if (!result.ok) {
            throw new Error((result.body && result.body.error) || 'Could not save this product.');
          }
          window.location.href = box.dataset.listUrl;
        })
        .catch(function (err) {
          showError(err.message || 'Could not save this product.');
          saveBtn.disabled = false;
          saveBtn.textContent = original;
        });
    });
  }

  function setupBatch(products) {
    var preview = document.getElementById('batch-preview');
    var rows = document.getElementById('batch-rows');
    var count = document.getElementById('batch-count');
    var saveBtn = document.getElementById('batch-save');
    var progress = document.getElementById('batch-progress');
    var resultBox = document.getElementById('batch-result');
    var errorsBox = document.getElementById('batch-errors');
    var doneLink = document.getElementById('batch-done-link');

    if (!products.length) {
      showError('The batch has no products.');
      return;
    }

    function updateCount() {
      var picked = rows.querySelectorAll('input[type="checkbox"]:checked').length;
      count.textContent = picked + ' of ' + products.length + ' selected';
      saveBtn.textContent = 'Save selected to Meesho List (' + picked + ')';
      saveBtn.disabled = picked === 0;
    }

    products.forEach(function (product, index) {
      var tr = document.createElement('tr');

      var pickTd = document.createElement('td');
      var checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = true;
      checkbox.dataset.index = String(index);
      checkbox.setAttribute('aria-label', 'Pick ' + (product.title || 'product'));
      checkbox.addEventListener('change', updateCount);
      pickTd.appendChild(checkbox);
      tr.appendChild(pickTd);

      var imageTd = document.createElement('td');
      var imageUrl = Array.isArray(product.images) ? product.images[0] : '';
      if (imageUrl && /^https?:\/\//i.test(imageUrl)) {
        var img = document.createElement('img');
        img.src = imageUrl;
        img.alt = '';
        img.width = 56;
        img.height = 56;
        img.style.objectFit = 'cover';
        img.style.borderRadius = '6px';
        imageTd.appendChild(img);
      }
      tr.appendChild(imageTd);

      var infoTd = document.createElement('td');
      var title = document.createElement('strong');
      title.textContent = product.title || product.sku || 'Untitled product';
      infoTd.appendChild(title);
      var meta = document.createElement('div');
      meta.className = 'text-muted';
      var small = document.createElement('small');
      small.textContent = 'SKU: ' + (product.sku || product.meesho_sku || '-');
      meta.appendChild(small);
      infoTd.appendChild(meta);
      tr.appendChild(infoTd);

      var priceTd = document.createElement('td');
      var price = Number(product.price);
      priceTd.textContent = isFinite(price) && price > 0 ? '₹' + price.toLocaleString('en-IN') : '-';
      tr.appendChild(priceTd);

      var stockTd = document.createElement('td');
      var out = String(product.availability || '').toLowerCase().indexOf('outofstock') !== -1;
      var tag = document.createElement('span');
      tag.className = 'stock-tag ' + (out ? 'low-stock' : 'in-stock');
      tag.textContent = out ? 'Out of stock' : 'In stock';
      stockTd.appendChild(tag);
      tr.appendChild(stockTd);

      rows.appendChild(tr);
    });

    updateCount();
    preview.hidden = false;

    saveBtn.addEventListener('click', function () {
      var picked = Array.prototype.map.call(
        rows.querySelectorAll('input[type="checkbox"]:checked'),
        function (input) { return products[Number(input.dataset.index)]; }
      );
      if (!picked.length) return;

      saveBtn.disabled = true;
      resultBox.hidden = true;
      errorsBox.hidden = true;
      doneLink.hidden = true;
      progress.textContent = 'Saving ' + picked.length + ' product(s)...';

      fetch(box.dataset.batchUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': box.dataset.csrf
        },
        body: JSON.stringify({ products: picked })
      })
        .then(function (response) {
          return response.json().then(function (body) {
            return { ok: response.ok && body.ok, body: body };
          });
        })
        .then(function (result) {
          if (!result.ok) {
            throw new Error((result.body && result.body.error) || 'Could not save these products.');
          }
          var body = result.body;
          var failed = body.failed || [];
          progress.textContent = '';
          resultBox.textContent = 'Saved ' + body.saved + ' product(s): ' +
            body.created + ' new, ' + body.updated + ' updated.' +
            (failed.length ? ' ' + failed.length + ' failed.' : '');
          resultBox.hidden = false;
          if (failed.length) {
            errorsBox.textContent = 'Not saved: ' + failed.map(function (item) {
              return (item.title || 'Product') + ' — ' + item.error;
            }).join('; ');
            errorsBox.hidden = false;
          }
          doneLink.hidden = false;
          saveBtn.textContent = 'Save selected to Meesho List';
          updateCount();
        })
        .catch(function (err) {
          progress.textContent = '';
          showError(err.message || 'Could not save these products.');
          saveBtn.disabled = false;
        });
    });
  }
})();
