// runs before the page is drawn, so it doesn't flash white
(function () {
  var root = document.documentElement, saved = '';
  try { saved = localStorage.getItem('maxtools-theme') || ''; } catch (e) {}
  root.dataset.theme = saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  document.addEventListener('click', function (e) {
    if (!e.target.closest('#theme')) return;
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    window.dispatchEvent(new Event('theme'));
    try { localStorage.setItem('maxtools-theme', root.dataset.theme); } catch (err) {}
  });
})();
