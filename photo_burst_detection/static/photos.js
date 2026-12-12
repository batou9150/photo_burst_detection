// burst and folder pages: photo cards, full-screen viewer, trash with undo.
// The page element (.photo-page) gives the trash and restore URLs; data-keep="true" enables keeping photos (bursts).
// The viewer browses the cards of the closest .viewer-scope (a burst, or the whole folder).
const page = document.querySelector('.photo-page');
const keepEnabled = page.dataset.keep === 'true';
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

// card size, remembered in this browser
const cardSize = document.getElementById('card-size');
cardSize.value = localStorage.getItem('cardSize') || cardSize.value;
const applySize = () => page.style.setProperty('--card-width', cardSize.value + 'rem');
cardSize.addEventListener('input', () => { applySize(); localStorage.setItem('cardSize', cardSize.value); });
applySize();

const cardsOf = element => [...element.querySelectorAll('.photo-card')];
const scopeOf = card => card.closest('.viewer-scope');
const isKept = card => card.classList.contains('kept');

function setKept(card, kept) {
  card.classList.toggle('kept', kept);
  const button = card.querySelector('.keep');
  button.setAttribute('aria-pressed', kept);
  button.classList.toggle('btn-success', kept);
  button.classList.toggle('btn-outline-success', !kept);
  updateGroup(card.closest('section'));
}

function updateGroup(section) {
  if (!section) return;
  const cards = cardsOf(section);
  section.querySelectorAll('.group-count').forEach(count => { count.textContent = cards.length; });
  const total = document.getElementById('photo-count');
  if (total) total.textContent = cardsOf(page).length;
  if (!section.classList.contains('burst')) {
    // a day of the folder page: hide it once empty
    section.classList.toggle('d-none', cards.length === 0);
    return;
  }
  const others = cards.filter(card => !isKept(card));
  const kept = cards.length - others.length;
  const button = section.querySelector('.delete-others');
  button.disabled = kept === 0 || others.length === 0;
  section.querySelector('.delete-others-label').textContent =
    kept && others.length ? 'Delete the ' + others.length + ' other' + (others.length > 1 ? 's' : '') : 'Delete the others';
  const done = cards.length <= 1;
  section.querySelector('.burst-done').classList.toggle('d-none', !done);
  section.classList.toggle('burst-is-done', done);
}

// move photos to the trash, then offer to undo
const toast = bootstrap.Toast.getOrCreateInstance(document.getElementById('toast'));
let lastTrashed = [];

async function trash(cards) {
  if (!cards.length) return [];
  const response = await fetch(page.dataset.trashUrl, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrfToken},
    body: JSON.stringify({files: cards.map(card => card.dataset.name)}),
  });
  const result = await response.json().catch(() => ({trashed: [], failed: [{error: response.status}]}));
  const trashed = new Set(result.trashed.map(t => t.name));
  const sections = new Set();
  cards.forEach(card => {
    if (trashed.has(card.dataset.name)) {
      sections.add(card.closest('section'));
      card.remove();
    } else {
      card.classList.add('border-danger');
    }
  });
  sections.forEach(updateGroup);
  const count = document.getElementById('trash-count');
  count.textContent = +count.textContent + result.trashed.length;
  lastTrashed = result.trashed.map(t => t.trashed);
  document.getElementById('toast-text').textContent = result.failed.length
    ? result.failed.length + ' photo(s) could not be moved to the trash'
    : result.trashed.length + ' photo' + (result.trashed.length > 1 ? 's' : '') + ' moved to the trash';
  document.getElementById('toast-undo').classList.toggle('d-none', !lastTrashed.length);
  toast.show();
  return result.trashed.map(t => t.name);
}

document.getElementById('toast-undo').addEventListener('click', async () => {
  await fetch(page.dataset.restoreUrl, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrfToken},
    body: JSON.stringify({files: lastTrashed}),
  });
  location.reload();
});

// "delete the others", after a confirmation
const confirmModal = bootstrap.Modal.getOrCreateInstance(document.getElementById('confirm-modal'));
let pending = [];

document.querySelectorAll('.delete-others').forEach(button => button.addEventListener('click', () => {
  const cards = cardsOf(button.closest('.burst'));
  pending = cards.filter(card => !isKept(card));
  document.getElementById('confirm-keep').textContent = cards.filter(isKept).map(card => card.dataset.name).join(', ');
  const list = document.getElementById('confirm-list');
  list.replaceChildren(...pending.map(card => {
    const item = document.createElement('li');
    item.textContent = card.dataset.name;
    return item;
  }));
  confirmModal.show();
}));

document.getElementById('confirm-ok').addEventListener('click', async () => {
  confirmModal.hide();
  await trash(pending);
  pending = [];
});

// full-screen viewer
const viewerElement = document.getElementById('viewer');
const viewer = bootstrap.Modal.getOrCreateInstance(viewerElement);
const viewerImg = document.getElementById('viewer-img');
let current = null;

function show(card) {
  current = card;
  const cards = cardsOf(scopeOf(card));
  const index = cards.indexOf(card);
  viewerImg.src = card.dataset.link;
  viewerImg.alt = card.dataset.name;
  document.getElementById('viewer-title').textContent =
    [card.closest('section').querySelector('h2').textContent.trim(), (index + 1) + ' / ' + cards.length,
     card.dataset.time, card.dataset.name].filter(Boolean).join(' · ');
  document.getElementById('viewer-kept').classList.toggle('d-none', !isKept(card));
  const keep = document.getElementById('viewer-keep');
  keep.classList.toggle('btn-success', isKept(card));
  keep.classList.toggle('btn-outline-success', !isKept(card));
  document.getElementById('viewer-prev').disabled = index === 0;
  document.getElementById('viewer-next').disabled = index === cards.length - 1;
  // preload the neighbours: the originals are big
  [cards[index - 1], cards[index + 1]].forEach(next => { if (next) new Image().src = next.dataset.link; });
}

function move(step) {
  if (!current) return;
  const cards = cardsOf(scopeOf(current));
  const next = cards[cards.indexOf(current) + step];
  if (next) show(next);
}

async function trashCurrent() {
  if (!current) return;
  const cards = cardsOf(scopeOf(current));
  const index = cards.indexOf(current);
  const next = cards[index + 1] || cards[index - 1];
  const trashed = await trash([current]);
  if (!trashed.length) return;
  if (next) show(next); else viewer.hide();
}

function toggleKeepCurrent() {
  if (!current || !keepEnabled) return;
  setKept(current, !isKept(current));
  show(current);
}

document.getElementById('viewer-prev').addEventListener('click', () => move(-1));
document.getElementById('viewer-next').addEventListener('click', () => move(1));
document.getElementById('viewer-keep').addEventListener('click', toggleKeepCurrent);
document.getElementById('viewer-trash').addEventListener('click', trashCurrent);
viewerElement.addEventListener('hidden.bs.modal', () => { current = null; viewerImg.removeAttribute('src'); });
document.addEventListener('keydown', event => {
  if (!current || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === 'ArrowLeft') move(-1);
  else if (event.key === 'ArrowRight') move(1);
  else if (event.key === 'k' || event.key === 'K') toggleKeepCurrent();
  else if (event.key === 'Delete' || event.key === 'Backspace') { event.preventDefault(); trashCurrent(); }
});

// cards
page.addEventListener('click', event => {
  const card = event.target.closest('.photo-card');
  if (!card) return;
  if (event.target.closest('.keep')) setKept(card, !isKept(card));
  else if (event.target.closest('.trash')) trash([card]);
  else if (event.target.closest('.photo-open')) { show(card); viewer.show(); }
});

if (!keepEnabled) {
  document.getElementById('viewer-keep').classList.add('d-none');
  document.getElementById('viewer-help').textContent = '← → browse · Delete trash · Esc close';
}
document.querySelectorAll('.burst').forEach(updateGroup);
