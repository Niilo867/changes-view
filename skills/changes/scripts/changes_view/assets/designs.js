// The URL hash decides what is open, so the browser's back button works.
const isTree = document.body.classList.contains('design-tree');
const panes = [...document.querySelectorAll('.pane')];
const nav = document.querySelector('.ideas, .metro');

function reveal(first) {
  const target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  const pane = target?.closest('.pane') || (isTree ? null : panes[0]);
  panes.forEach(p => { p.hidden = p !== pane; });
  document.body.classList.toggle('open', isTree && !!pane);
  nav.querySelectorAll('[aria-current]').forEach(a => a.removeAttribute('aria-current'));
  const link = pane && nav.querySelector(`a[href="#${pane.id}"]`);
  link?.setAttribute('aria-current', 'true');
  nav.querySelectorAll('.branch').forEach(b => b.classList.toggle('unfolded', !!link && b.contains(link)));
  link?.scrollIntoView({ block: 'nearest', inline: 'center' });
  if (!pane) return;
  if (target && target !== pane) {
    for (let e = target; e && e !== pane; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
    target.scrollIntoView({ block: 'center' });
  } else if (first !== true) {
    pane.focus({ preventScroll: true });
    if (isTree && matchMedia('(max-width:900px)').matches) pane.scrollIntoView({ block: 'start' });
    else scrollTo(0, 0);
  }
}

async function copy(button) {
  let ok = true;
  try {
    await navigator.clipboard.writeText(button.dataset.q);
  } catch {
    const area = document.createElement('textarea');
    area.value = button.dataset.q;
    document.body.append(area);
    area.select();
    ok = document.execCommand('copy');
    area.remove();
  }
  button.textContent = ok ? 'Copied' : 'Copy failed';
  setTimeout(() => { button.textContent = 'Copy question'; }, 2000);
}

document.addEventListener('click', e => {
  const button = e.target.closest('button[data-q]');
  if (button) copy(button);
});
document.addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.target.closest('.diff')) return;
  if (isTree && e.key === 'Escape') location.hash = '';
  const way = { ArrowLeft: 'prev', ArrowRight: 'next' }[e.key];
  if (!isTree && way) document.querySelector(`.pane:not([hidden]) a[rel=${way}]`)?.click();
});
window.addEventListener('hashchange', reveal);
reveal(true);
