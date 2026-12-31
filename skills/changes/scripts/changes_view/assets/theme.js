// Runs in <head>, so the page never flashes in the wrong colours. Without a choice the system decides.
(() => {
  const root = document.documentElement;
  const system = () => matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light';
  try {
    const saved = localStorage.getItem('changes-view-theme');
    if (saved === 'dark' || saved === 'light') root.dataset.theme = saved;
  } catch { /* storage may be blocked for local files */ }
  document.addEventListener('click', e => {
    if (!e.target.closest('.theme')) return;
    const next = (root.dataset.theme || system()) === 'dark' ? 'light' : 'dark';
    const follow = next === system();
    if (follow) delete root.dataset.theme;
    else root.dataset.theme = next;
    try {
      if (follow) localStorage.removeItem('changes-view-theme');
      else localStorage.setItem('changes-view-theme', next);
    } catch { /* the choice then only lasts for this page */ }
  });
})();
