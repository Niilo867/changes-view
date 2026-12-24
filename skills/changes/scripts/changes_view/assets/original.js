const panel = document.getElementById('panel');

function show(id) {
  document.querySelectorAll('.view').forEach(v => { v.hidden = v.id !== id; });
  panel.hidden = true;
}

function openFile(id) {
  const copy = document.getElementById('file-' + id).cloneNode(true);
  copy.removeAttribute('id');
  copy.querySelectorAll('[id]').forEach(e => e.removeAttribute('id'));
  copy.querySelectorAll('a[href]').forEach(a => a.replaceWith(...a.childNodes));
  if (copy.tagName === 'DETAILS') copy.open = true;
  panel.replaceChildren(copy);
  panel.hidden = false;
  panel.scrollIntoView({ block: 'nearest' });
}

function reveal() {
  const target = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (!target) return;
  for (let e = target; e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
  target.scrollIntoView({ block: 'center' });
}

async function copy(button) {
  const text = button.dataset.q;
  let ok = true;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement('textarea');
    area.value = text;
    document.body.append(area);
    area.select();
    ok = document.execCommand('copy');
    area.remove();
  }
  button.textContent = ok ? 'Copied' : 'Copy failed';
  setTimeout(() => { button.textContent = 'Copy question'; }, 2000);
}

function act(e) {
  const go = e.target.closest('[data-go]');
  const file = e.target.closest('[data-file]');
  const question = e.target.closest('button[data-q]');
  if (go) show(go.dataset.go);
  else if (file) openFile(file.dataset.file);
  else if (question) copy(question);
  else return false;
  return true;
}

document.addEventListener('click', act);
document.addEventListener('keydown', e => {
  if ((e.key === 'Enter' || e.key === ' ') && e.target.closest('g[role=button]') && act(e)) e.preventDefault();
});
document.addEventListener('pointerover', e => {
  const card = e.target.closest('.view .card');
  document.querySelectorAll('.line.lit').forEach(l => l.classList.remove('lit'));
  if (!card) return;
  const key = card.dataset.key;
  card.closest('svg').querySelectorAll('.line').forEach(l => {
    l.classList.toggle('lit', l.dataset.a === key || l.dataset.b === key);
  });
});
window.addEventListener('hashchange', reveal);
reveal();
