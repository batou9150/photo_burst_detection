// burst, folder and favorites pages: photo cards, favorites, full-screen viewer, trash with undo.
// The closest element with data-trash-url (the page, or a folder of the favorites page) gives the trash, restore
// and favorite URLs of a card; data-keep="true" on the page enables keeping photos (bursts).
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
const urlsOf = card => card.closest('[data-trash-url]').dataset;
const isKept = card => card.classList.contains('kept');
const isFavorite = card => card.classList.contains('favorite');
// favorites are never deleted by "delete the others"
const isSafe = card => isKept(card) || isFavorite(card);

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
    // a day of the folder page: hide it once empty, or without favorite when only the favorites are shown
    section.classList.toggle('d-none', cards.length === 0 || (favoritesOnly() && !cards.some(isFavorite)));
    return;
  }
  const others = cards.filter(card => !isSafe(card));
  const kept = cards.length - others.length;
  const button = section.querySelector('.delete-others');
  button.disabled = kept === 0 || others.length === 0;
  section.querySelector('.delete-others-label').textContent =
    kept && others.length ? I18N.plural(I18N.deleteOther, others.length) : I18N.deleteOthers;
  const done = cards.length <= 1;
  section.querySelector('.burst-done').classList.toggle('d-none', !done);
  section.classList.toggle('burst-is-done', done);
}

const toast = bootstrap.Toast.getOrCreateInstance(document.getElementById('toast'));

function notify(text, undo = false) {
  document.getElementById('toast-text').textContent = text;
  document.getElementById('toast-undo').classList.toggle('d-none', !undo);
  toast.show();
}

// favorites: shown at once, undone when the server refuses
const favoritesOnlyButton = document.getElementById('favorites-only');
const favoritesOnly = () => page.classList.contains('only-favorites');

function showFavorite(card, favorite) {
  card.classList.toggle('favorite', favorite);
  const button = card.querySelector('.favorite-toggle');
  button.setAttribute('aria-pressed', favorite);
  button.classList.toggle('btn-warning', favorite);
  button.classList.toggle('btn-outline-warning', !favorite);
  button.querySelector('i').className = favorite ? 'bi bi-star-fill' : 'bi bi-star';
}

function updateFavorites() {
  const count = document.getElementById('favorite-count');
  if (count) count.textContent = cardsOf(page).filter(isFavorite).length;
  document.querySelectorAll('section').forEach(updateGroup);
}

async function setFavorite(cards, favorite) {
  if (!cards.length) return;
  cards.forEach(card => showFavorite(card, favorite));
  updateFavorites();
  let done = [];
  try {
    const response = await fetch(urlsOf(cards[0]).favoriteUrl, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrfToken},
      body: JSON.stringify({files: cards.map(card => card.dataset.name), favorite}),
    });
    done = (await response.json()).done;
  } catch (e) {
    done = [];
  }
  const failed = cards.filter(card => !done.includes(card.dataset.name));
  if (failed.length) {
    failed.forEach(card => showFavorite(card, !favorite));
    updateFavorites();
    notify(I18N.plural(I18N.favoriteFailed, failed.length));
  }
}

const toggleFavorite = card => setFavorite([card], !isFavorite(card));

if (favoritesOnlyButton) favoritesOnlyButton.addEventListener('click', () => {
  const only = !favoritesOnly();
  page.classList.toggle('only-favorites', only);
  favoritesOnlyButton.setAttribute('aria-pressed', only);
  favoritesOnlyButton.classList.toggle('active', only);
  updateFavorites();
});

// download the favorites, one file each: a zip of hundreds of photos would be huge
document.querySelectorAll('.download').forEach(button => button.addEventListener('click', async () => {
  const cards = cardsOf(button.closest('.download-scope')).filter(isFavorite);
  button.disabled = true;
  notify(I18N.plural(I18N.downloading, cards.length));
  for (const card of cards) {
    const link = document.createElement('a');
    link.href = card.dataset.link;
    link.download = card.dataset.name;
    document.body.append(link);
    link.click();
    link.remove();
    // browsers drop downloads started too close together
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  button.disabled = false;
}));

// move photos (of one folder) to the trash, then offer to undo
let lastTrashed = null;

async function trash(cards) {
  if (!cards.length) return [];
  const urls = urlsOf(cards[0]);
  const response = await fetch(urls.trashUrl, {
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
  updateFavorites();
  const count = document.getElementById('trash-count');
  if (count) count.textContent = +count.textContent + result.trashed.length;
  lastTrashed = {url: urls.restoreUrl, files: result.trashed.map(t => t.trashed)};
  notify(result.failed.length
    ? I18N.plural(I18N.trashFailed, result.failed.length)
    : I18N.plural(I18N.trashed, result.trashed.length), lastTrashed.files.length > 0);
  return result.trashed.map(t => t.name);
}

document.getElementById('toast-undo').addEventListener('click', async () => {
  await fetch(lastTrashed.url, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrfToken},
    body: JSON.stringify({files: lastTrashed.files}),
  });
  location.reload();
});

// "delete the others", after a confirmation
const confirmModal = bootstrap.Modal.getOrCreateInstance(document.getElementById('confirm-modal'));
let pending = [];

document.querySelectorAll('.delete-others').forEach(button => button.addEventListener('click', () => {
  const cards = cardsOf(button.closest('.burst'));
  pending = cards.filter(card => !isSafe(card));
  document.getElementById('confirm-keep').textContent = cards.filter(isSafe).map(card => card.dataset.name).join(', ');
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

// the photos the viewer browses: the shown ones, and the current one even when just unstarred
const browsable = scope => cardsOf(scope).filter(card => card === current || !favoritesOnly() || isFavorite(card));

function show(card) {
  current = card;
  const cards = browsable(scopeOf(card));
  const index = cards.indexOf(card);
  viewerImg.src = card.dataset.link;
  viewerImg.alt = card.dataset.name;
  document.getElementById('viewer-title').textContent =
    [card.closest('section').querySelector('h2').textContent.trim(), (index + 1) + ' / ' + cards.length,
     card.dataset.time, card.dataset.name].filter(Boolean).join(' · ');
  document.getElementById('viewer-kept').classList.toggle('d-none', !isKept(card));
  document.getElementById('viewer-favorite-badge').classList.toggle('d-none', !isFavorite(card));
  const favorite = document.getElementById('viewer-favorite');
  favorite.classList.toggle('btn-warning', isFavorite(card));
  favorite.classList.toggle('btn-outline-warning', !isFavorite(card));
  favorite.querySelector('i').className = isFavorite(card) ? 'bi bi-star-fill' : 'bi bi-star';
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
  const cards = browsable(scopeOf(current));
  const next = cards[cards.indexOf(current) + step];
  if (next) show(next);
}

async function trashCurrent() {
  if (!current) return;
  const cards = browsable(scopeOf(current));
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

async function toggleFavoriteCurrent() {
  if (!current) return;
  const card = current;
  const saving = toggleFavorite(card);
  show(card);
  // again once saved: the star is put back if the server refused it
  await saving;
  if (current === card) show(card);
}

document.getElementById('viewer-keep').addEventListener('click', toggleKeepCurrent);
document.getElementById('viewer-favorite').addEventListener('click', toggleFavoriteCurrent);
document.getElementById('viewer-trash').addEventListener('click', trashCurrent);
viewerElement.addEventListener('hidden.bs.modal', () => { current = null; viewerImg.removeAttribute('src'); });
document.addEventListener('keydown', event => {
  if (!current || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === 'ArrowLeft') move(-1);
  else if (event.key === 'ArrowRight') move(1);
  else if (event.key === 'k' || event.key === 'K') toggleKeepCurrent();
  else if (event.key === 'f' || event.key === 'F') toggleFavoriteCurrent();
  else if (event.key === 'Delete' || event.key === 'Backspace') { event.preventDefault(); trashCurrent(); }
});

// cards
page.addEventListener('click', event => {
  const card = event.target.closest('.photo-card');
  if (!card) return;
  if (event.target.closest('.favorite-toggle')) toggleFavorite(card);
  else if (event.target.closest('.keep')) setKept(card, !isKept(card));
  else if (event.target.closest('.trash')) trash([card]);
  else if (event.target.closest('.photo-open')) { show(card); viewer.show(); }
});

if (!keepEnabled) {
  document.getElementById('viewer-keep').classList.add('d-none');
  document.getElementById('viewer-help').textContent = I18N.helpNoKeep;
}
document.querySelectorAll('.burst').forEach(updateGroup);
