// The URL hash decides which detail is open; the tiles and the search only dim what does not match.
const panes = [...document.querySelectorAll('.pane')];
const board = document.querySelector('.v-board');
const cards = [...board.querySelectorAll('[data-k]')];
const tiles = [...document.querySelectorAll('button.v-tile')];
const find = document.getElementById('find');
const all = document.getElementById('all');
let filter = '';

function reveal(first) {
  const target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  const pane = target?.closest('.pane');
  panes.forEach(p => { p.hidden = p !== pane; });
  document.body.classList.toggle('open', !!pane);
  document.querySelectorAll('.v-board [aria-current]').forEach(a => a.removeAttribute('aria-current'));
  if (!pane) return;
  const links = [...board.querySelectorAll(`a[href="#${pane.id}"]`)];
  links.forEach(a => a.setAttribute('aria-current', 'true'));
  const folded = links[0]?.closest('details');
  if (folded) folded.open = true;
  links[0]?.scrollIntoView({ block: 'nearest' });
  document.querySelector('.v-detail').scrollTop = 0;
  if (target !== pane) target.scrollIntoView({ block: 'center' });
  else if (first !== true) pane.focus({ preventScroll: true });
}

function close() {
  const y = scrollY;
  const last = board.querySelector('[aria-current]');
  location.hash = '';
  scrollTo(0, y);
  last?.focus({ preventScroll: true });
}

function sift() {
  const text = find.value.trim().toLowerCase();
  const fits = c => (!filter || c.dataset.k.split(' ').includes(filter)) && (!text || (c.dataset.name || '').includes(text));
  cards.forEach(c => {
    const match = fits(c);
    c.classList.toggle('dim', !match);
    if (match && (filter || text)) c.closest('details')?.setAttribute('open', '');
  });
  tiles.forEach(t => t.setAttribute('aria-pressed', String(!!filter && t.dataset.filter === filter)));
  all.hidden = !filter && !text;
}

async function copy(button) {
  let done = 'Copied';
  try {
    await navigator.clipboard.writeText(button.dataset.q);
  } catch {
    done = 'Copy failed';
  }
  button.textContent = done;
  setTimeout(() => { button.textContent = 'Copy question'; }, 2000);
}

document.addEventListener('click', e => {
  const tile = e.target.closest('button.v-tile');
  const question = e.target.closest('button[data-q]');
  if (e.target.closest('.close')) {
    e.preventDefault();
    close();
  } else if (tile) {
    filter = filter === tile.dataset.filter ? '' : tile.dataset.filter;
    sift();
  } else if (question) copy(question);
});
all.addEventListener('click', () => { filter = ''; find.value = ''; sift(); find.focus(); });
find.addEventListener('input', sift);
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && document.body.classList.contains('open')) close();
});
window.addEventListener('hashchange', reveal);
reveal(true);
