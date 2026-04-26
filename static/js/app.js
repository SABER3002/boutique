/* ══════════════ app.js ══════════════ */

// ── Recherche intelligente ──────────────────────────────────
const searchInput   = document.getElementById('searchInput');
const searchResults = document.getElementById('searchResults');
let searchTimer;

if (searchInput) {
  searchInput.addEventListener('input', () => {
    clearTimeout(searchTimer);
    const q = searchInput.value.trim();
    if (q.length < 2) { searchResults.classList.add('hidden'); return; }
    searchTimer = setTimeout(() => fetchSearch(q), 300);
  });
  document.addEventListener('click', e => {
    if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
      searchResults.classList.add('hidden');
    }
  });
}

async function fetchSearch(q) {
  try {
    const r = await fetch(`/api/recherche?q=${encodeURIComponent(q)}`);
    const data = await r.json();
    if (!data.length) { searchResults.classList.add('hidden'); return; }
    searchResults.innerHTML = data.map(p => {
      const prix = p.prix_solde || p.prix;
      const imgSrc = p.image ? `/images/products/${p.image}` : '/static/images/no-image.png';
      return `<a class="search-item" href="/produit/${p.id}">
        <img src="${imgSrc}" alt="${p.nom}" onerror="this.src='/static/images/no-image.png'">
        <div class="search-item-info">
          <strong>${p.nom}</strong>
          <span>${prix.toFixed(2)} DT</span>
        </div>
      </a>`;
    }).join('');
    searchResults.classList.remove('hidden');
  } catch(e) { console.error(e); }
}

// ── Ajouter au panier (AJAX) ────────────────────────────────
document.addEventListener('click', async e => {
  const btn = e.target.closest('.btn-add[data-pid]');
  if (!btn) return;
  e.preventDefault();
  const pid = btn.dataset.pid;
  const qty = parseInt(document.getElementById('qtyInput')?.value || 1);

  const fd = new FormData();
  fd.append('produit_id', pid);
  fd.append('qty', qty);

  try {
    const r = await fetch('/panier/ajouter', { method: 'POST', body: fd });
    const data = await r.json();
    if (data.success) {
      // Update badges
      document.querySelectorAll('#cartBadge, #cartBadgeMobile').forEach(el => {
        el.textContent = data.nb_panier;
      });
      btn.textContent = '✓ Ajouté !';
      btn.classList.add('added');
      setTimeout(() => {
        btn.textContent = '🛒 Ajouter';
        btn.classList.remove('added');
      }, 1800);
    }
  } catch(e) { console.error(e); }
});

// ── Gestion quantité ────────────────────────────────────────
const qtyInput = document.getElementById('qtyInput');
document.addEventListener('click', e => {
  if (e.target.closest('#btnQtyMinus') && qtyInput) {
    qtyInput.value = Math.max(1, parseInt(qtyInput.value) - 1);
  }
  if (e.target.closest('#btnQtyPlus') && qtyInput) {
    qtyInput.value = parseInt(qtyInput.value) + 1;
  }
});

// ── Galerie images détail ───────────────────────────────────
document.addEventListener('click', e => {
  const thumb = e.target.closest('.detail-thumb');
  if (!thumb) return;
  const mainImg = document.getElementById('mainImg');
  if (mainImg) mainImg.src = thumb.dataset.src;
  document.querySelectorAll('.detail-thumb').forEach(t => t.classList.remove('active'));
  thumb.classList.add('active');
});

// ── Flash auto-dismiss ──────────────────────────────────────
setTimeout(() => {
  document.querySelectorAll('.alert').forEach(el => el.remove());
}, 5000);
