// runs before the page is drawn, so it doesn't flash white
(function () {
  var root = document.documentElement, saved = '';
  try { saved = localStorage.getItem('maxtools-theme') || ''; } catch (e) {}
  function show(theme) {
    root.dataset.theme = theme;
    document.getElementById('dark-css').media = theme === 'dark' ? 'all' : 'not all';
    window.dispatchEvent(new Event('theme'));
  }
  show(saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  document.addEventListener('click', function (e) {
    if (!e.target.closest('#theme')) return;
    show(root.dataset.theme === 'dark' ? 'light' : 'dark');
    try { localStorage.setItem('maxtools-theme', root.dataset.theme); } catch (err) {}
  });
})();
