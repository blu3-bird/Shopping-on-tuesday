(function () {
  var box = document.getElementById('meesho-clip');
  if (!box) return;

  var errorBox = document.getElementById('clip-error');
  var preview = document.getElementById('clip-preview');
  var saveBtn = document.getElementById('clip-save');

  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function setText(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = value === null || value === undefined || value === '' ? '-' : String(value);
  }

  var raw = window.location.hash.replace(/^#/, '');
  var data = null;
  if (raw.indexOf('data=') === 0) {
    try {
      data = JSON.parse(decodeURIComponent(raw.slice(5)));
    } catch (e) {
      showError('The clip data is broken. Go back to Meesho and click the bookmark again.');
    }
  }

  if (!data) {
    if (errorBox.hidden) showError('No Meesho data in this link. Open a Meesho product page and click the Clip to Shop bookmark.');
    return;
  }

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
})();
