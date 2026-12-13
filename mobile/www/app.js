// Start-page logic for the Football Intelligence mobile shell / PWA.
// The heavy app is the Streamlit service; this page just stores its URL
// on-device and opens it. Nothing is sent anywhere except to that URL.
(function () {
  var KEY = 'fi_server_url';
  var input = document.getElementById('url');
  var err = document.getElementById('err');
  var status = document.getElementById('status');

  try { input.value = localStorage.getItem(KEY) || ''; } catch (e) { /* private mode */ }
  if (input.value) status.innerHTML = '<p>Saved server found on this device.</p>';

  function normalise(raw) {
    var v = (raw || '').trim();
    if (!v) return null;
    if (!/^https?:\/\//i.test(v)) v = 'https://' + v;
    try { return new URL(v).toString(); } catch (e) { return null; }
  }

  function open(url) {
    var u = normalise(url);
    if (!u) { err.textContent = 'Please enter a valid URL, e.g. https://your-app.streamlit.app'; return; }
    err.textContent = '';
    try { localStorage.setItem(KEY, u); } catch (e) { /* ignore */ }
    // Inside Capacitor this navigates the webview; in a browser it opens a tab.
    window.location.href = u;
  }

  document.getElementById('open').addEventListener('click', function () { open(input.value); });
  document.getElementById('demo').addEventListener('click', function () {
    open('http://192.168.1.10:8501'); // example LAN address of a PC running the server
  });
  input.addEventListener('keydown', function (e) { if (e.key === 'Enter') open(input.value); });
})();
