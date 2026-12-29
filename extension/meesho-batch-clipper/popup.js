var DEFAULT_CLIP_URL = 'https://shopping-on-tuesday.onrender.com/admin/meesho/clip';
var MAX_URL_LENGTH = 1500000;

var clipButton = document.getElementById('clip-button');
var pageStatus = document.getElementById('page-status');
var result = document.getElementById('result');
var storeUrlInput = document.getElementById('store-url');
var saveUrlButton = document.getElementById('save-url');

var currentTab = null;

function setResult(message, kind) {
  result.textContent = message;
  result.className = 'pop-result' + (kind ? ' ' + kind : '');
}

function isMeeshoPage(url) {
  try {
    var host = new URL(url).hostname.toLowerCase();
    return host === 'meesho.com' || host.slice(-'.meesho.com'.length) === '.meesho.com';
  } catch (e) {
    return false;
  }
}

function getClipUrl() {
  var value = (storeUrlInput.value || '').trim();
  return value || DEFAULT_CLIP_URL;
}

function loadSettings() {
  chrome.storage.local.get({ clipUrl: DEFAULT_CLIP_URL }, function (items) {
    storeUrlInput.value = items.clipUrl || DEFAULT_CLIP_URL;
  });
}

function saveSettings() {
  var value = getClipUrl();
  if (!/^https?:\/\//i.test(value)) {
    setResult('The clip page URL must start with http:// or https://', 'error');
    return;
  }
  chrome.storage.local.set({ clipUrl: value }, function () {
    setResult('Clip page URL saved.', 'success');
  });
}

saveUrlButton.addEventListener('click', saveSettings);

document.addEventListener('DOMContentLoaded', function () {
  loadSettings();

  chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
    currentTab = tabs && tabs[0];
    if (!currentTab || !isMeeshoPage(currentTab.url || '')) {
      pageStatus.textContent = 'Open a Meesho.com search or category page first.';
      clipButton.disabled = true;
      return;
    }
    pageStatus.textContent = 'Ready: ' + (currentTab.title || 'Meesho page');
    clipButton.disabled = false;
  });
});

clipButton.addEventListener('click', function () {
  if (!currentTab) return;

  clipButton.disabled = true;
  setResult('Reading products from this page...', '');

  chrome.scripting.executeScript(
    { target: { tabId: currentTab.id }, files: ['extractor.js'] },
    function (injectionResults) {
      if (chrome.runtime.lastError) {
        setResult('Could not read this page: ' + chrome.runtime.lastError.message, 'error');
        clipButton.disabled = false;
        return;
      }

      var products = injectionResults && injectionResults[0] ? injectionResults[0].result : null;
      if (!Array.isArray(products)) {
        setResult('The page reader did not return a product list. Try reloading the Meesho page.', 'error');
        clipButton.disabled = false;
        return;
      }

      if (products.length === 0) {
        setResult('No products found. Scroll down to load products, then click again.', 'error');
        clipButton.disabled = false;
        return;
      }

      if (products.length > 200) {
        products = products.slice(0, 200);
      }

      var payload = {
        source_url: currentTab.url,
        title: currentTab.title || '',
        products: products
      };
      var clipUrl = getClipUrl();
      var targetUrl = clipUrl + '#batch=' + encodeURIComponent(JSON.stringify(payload));

      if (targetUrl.length > MAX_URL_LENGTH) {
        setResult('Found ' + products.length + ' products, but the batch link is too long. Narrow the search or open fewer products.', 'error');
        clipButton.disabled = false;
        return;
      }

      chrome.tabs.create({ url: targetUrl }, function () {
        setResult('Opened the clip page with ' + products.length + ' product(s).', 'success');
      });
    }
  );
});
