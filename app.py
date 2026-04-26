import os
import sys
import uuid
import json
import math
import hashlib
import functools
from datetime import datetime
from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, jsonify, send_from_directory, abort)
from werkzeug.utils import secure_filename
import sqlite3

# ── Config ──────────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(__file__))
import config as cfg

app = Flask(__name__)
app.secret_key = cfg.SECRET_KEY
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'static', 'images', 'products')
app.config['MAX_CONTENT_LENGTH'] = cfg.MAX_IMAGE_SIZE_MB * 1024 * 1024
DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'boutique.db')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join(os.path.dirname(__file__), 'instance'), exist_ok=True)

# ── DB helpers ───────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS categories (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            nom     TEXT NOT NULL UNIQUE,
            icone   TEXT DEFAULT '🛍️',
            ordre   INTEGER DEFAULT 0,
            active  INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS produits (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nom         TEXT NOT NULL,
            description TEXT,
            prix        REAL NOT NULL,
            prix_solde  REAL,
            categorie_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
            etat        TEXT DEFAULT 'en_stock' CHECK(etat IN ('en_stock','en_arrivage','hors_stock')),
            image       TEXT,
            images_sup  TEXT DEFAULT '[]',
            tags        TEXT DEFAULT '',
            vues        INTEGER DEFAULT 0,
            ventes      INTEGER DEFAULT 0,
            note        REAL DEFAULT 0,
            created_at  TEXT DEFAULT (datetime('now')),
            actif       INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS commandes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            ref         TEXT NOT NULL UNIQUE,
            nom         TEXT NOT NULL,
            telephone   TEXT NOT NULL,
            adresse     TEXT NOT NULL,
            articles    TEXT NOT NULL,
            total       REAL NOT NULL,
            frais_livraison REAL DEFAULT 0,
            etat        TEXT DEFAULT 'nouvelle' CHECK(etat IN ('nouvelle','confirmee','en_cours','livree','annulee')),
            notes       TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS avis (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            produit_id  INTEGER REFERENCES produits(id) ON DELETE CASCADE,
            note        INTEGER CHECK(note BETWEEN 1 AND 5),
            commentaire TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );
        """)
        # Seed categories demo
        existing = db.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if existing == 0:
            db.executemany("INSERT OR IGNORE INTO categories(nom,icone,ordre) VALUES(?,?,?)", [
                ("Électronique","📱",1),("Électroménager","🏠",2),("Quincaillerie","🔧",3),
            ])

init_db()

# ── Auth helpers ─────────────────────────────────────────────────────────────
def admin_required(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in cfg.ALLOWED_IMAGE_EXTENSIONS

def save_image(file):
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.',1)[1].lower()
        fname = f"{uuid.uuid4().hex}.{ext}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
        return fname
    return None

# ── Context processor ────────────────────────────────────────────────────────
@app.context_processor
def inject_globals():
    db = get_db()
    categories = db.execute("SELECT * FROM categories WHERE active=1 ORDER BY ordre,nom").fetchall()
    panier = session.get('panier', {})
    nb_panier = sum(item['qty'] for item in panier.values())
    db.close()
    return dict(
        cfg=cfg,
        categories=categories,
        nb_panier=nb_panier,
        app_name=cfg.APP_NAME,
        currency=cfg.APP_CURRENCY_SYMBOL,
    )

# ════════════════════════════════════════════════════════════════════════════
#  PUBLIC ROUTES
# ════════════════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    db = get_db()
    # Produits vedettes (les plus vendus)
    vedettes = db.execute(
        "SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
        "WHERE p.actif=1 AND p.etat != 'hors_stock' ORDER BY p.ventes DESC, p.vues DESC LIMIT 8"
    ).fetchall()
    # Nouveautés
    nouveautes = db.execute(
        "SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
        "WHERE p.actif=1 AND p.etat != 'hors_stock' ORDER BY p.created_at DESC LIMIT 8"
    ).fetchall()
    # Soldes
    soldes = db.execute(
        "SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
        "WHERE p.actif=1 AND p.prix_solde IS NOT NULL AND p.etat != 'hors_stock' LIMIT 8"
    ).fetchall()
    db.close()
    return render_template('public/index.html', vedettes=vedettes, nouveautes=nouveautes, soldes=soldes)

@app.route('/produits')
def produits():
    db = get_db()
    page      = max(1, request.args.get('page', 1, type=int))
    cat_id    = request.args.get('cat', type=int)
    q         = request.args.get('q', '').strip()
    tri       = request.args.get('tri', 'recent')
    etat_filtre = request.args.get('etat', '')
    prix_min  = request.args.get('prix_min', type=float)
    prix_max  = request.args.get('prix_max', type=float)
    per_page  = cfg.PRODUCTS_PER_PAGE

    sql_where = ["p.actif=1", "p.etat != 'hors_stock'"]
    params = []

    if cat_id:
        sql_where.append("p.categorie_id=?"); params.append(cat_id)
    if q:
        sql_where.append("(p.nom LIKE ? OR p.description LIKE ? OR p.tags LIKE ?)")
        params += [f"%{q}%", f"%{q}%", f"%{q}%"]
    if etat_filtre in ('en_stock','en_arrivage'):
        sql_where.append("p.etat=?"); params.append(etat_filtre)
    if prix_min is not None:
        sql_where.append("COALESCE(p.prix_solde,p.prix)>=?"); params.append(prix_min)
    if prix_max is not None:
        sql_where.append("COALESCE(p.prix_solde,p.prix)<=?"); params.append(prix_max)

    where_clause = " AND ".join(sql_where)
    order_map = {
        'recent':  'p.created_at DESC',
        'prix_asc': 'COALESCE(p.prix_solde,p.prix) ASC',
        'prix_desc':'COALESCE(p.prix_solde,p.prix) DESC',
        'populaire':'p.ventes DESC',
        'note':    'p.note DESC',
    }
    order = order_map.get(tri, 'p.created_at DESC')

    total = db.execute(f"SELECT COUNT(*) FROM produits p WHERE {where_clause}", params).fetchone()[0]
    nb_pages = max(1, math.ceil(total / per_page))
    page = min(page, nb_pages)
    offset = (page - 1) * per_page

    produits_list = db.execute(
        f"SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
        f"WHERE {where_clause} ORDER BY {order} LIMIT ? OFFSET ?",
        params + [per_page, offset]
    ).fetchall()

    categories = db.execute("SELECT * FROM categories WHERE active=1 ORDER BY ordre,nom").fetchall()
    db.close()
    return render_template('public/produits.html',
        produits=produits_list, categories=categories, page=page, nb_pages=nb_pages,
        total=total, cat_id=cat_id, q=q, tri=tri, etat_filtre=etat_filtre,
        prix_min=prix_min, prix_max=prix_max)

@app.route('/produit/<int:pid>')
def detail_produit(pid):
    db = get_db()
    produit = db.execute(
        "SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
        "WHERE p.id=? AND p.actif=1", (pid,)
    ).fetchone()
    if not produit or produit['etat'] == 'hors_stock':
        abort(404)
    # Incrémenter vues
    db.execute("UPDATE produits SET vues=vues+1 WHERE id=?", (pid,))
    db.commit()
    # Recommandations: même catégorie, mêmes tags
    tags = [t.strip() for t in (produit['tags'] or '').split(',') if t.strip()]
    reco = []
    if tags:
        placeholders = ','.join('?' * len(tags))
        like_clauses = ' OR '.join([f"p.tags LIKE ?" for _ in tags])
        like_params  = [f"%{t}%" for t in tags]
        reco = db.execute(
            f"SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
            f"WHERE p.id!=? AND p.actif=1 AND p.etat!='hors_stock' AND ({like_clauses}) LIMIT 6",
            [pid] + like_params
        ).fetchall()
    if len(reco) < 4:
        ids_excl = [pid] + [r['id'] for r in reco]
        ph = ','.join('?'*len(ids_excl))
        more = db.execute(
            f"SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
            f"WHERE p.id NOT IN ({ph}) AND p.actif=1 AND p.etat!='hors_stock' AND p.categorie_id=? "
            "ORDER BY p.ventes DESC LIMIT ?",
            ids_excl + [produit['categorie_id'], 6-len(reco)]
        ).fetchall()
        reco += more
    images_sup = json.loads(produit['images_sup'] or '[]')
    avis_list  = db.execute("SELECT * FROM avis WHERE produit_id=? ORDER BY created_at DESC LIMIT 10", (pid,)).fetchall()
    db.close()
    return render_template('public/detail.html', produit=produit, reco=reco, images_sup=images_sup, avis_list=avis_list)

# ── Panier ───────────────────────────────────────────────────────────────────
@app.route('/panier')
def panier():
    panier_data = session.get('panier', {})
    db = get_db()
    items = []
    total = 0
    for pid_str, item in panier_data.items():
        p = db.execute("SELECT * FROM produits WHERE id=? AND actif=1", (int(pid_str),)).fetchone()
        if p:
            prix = p['prix_solde'] if p['prix_solde'] else p['prix']
            sous_total = prix * item['qty']
            total += sous_total
            items.append({'produit': p, 'qty': item['qty'], 'prix': prix, 'sous_total': sous_total})
    db.close()
    frais = cfg.DELIVERY_FEE if (cfg.FREE_DELIVERY_THRESHOLD == 0 or total < cfg.FREE_DELIVERY_THRESHOLD) else 0
    return render_template('public/panier.html', items=items, total=total, frais=frais, grand_total=total+frais)

@app.route('/panier/ajouter', methods=['POST'])
def ajouter_panier():
    pid = str(request.form.get('produit_id', ''))
    qty = max(1, int(request.form.get('qty', 1)))
    if not pid:
        return jsonify({'success': False})
    panier = session.get('panier', {})
    if pid in panier:
        panier[pid]['qty'] += qty
    else:
        panier[pid] = {'qty': qty}
    session['panier'] = panier
    session.modified = True
    nb = sum(i['qty'] for i in panier.values())
    return jsonify({'success': True, 'nb_panier': nb})

@app.route('/panier/modifier', methods=['POST'])
def modifier_panier():
    pid = str(request.form.get('produit_id', ''))
    qty = int(request.form.get('qty', 0))
    panier = session.get('panier', {})
    if qty <= 0:
        panier.pop(pid, None)
    else:
        panier[pid] = {'qty': qty}
    session['panier'] = panier
    session.modified = True
    return redirect(url_for('panier'))

@app.route('/panier/vider')
def vider_panier():
    session.pop('panier', None)
    return redirect(url_for('panier'))

# ── Commande ─────────────────────────────────────────────────────────────────
@app.route('/commander', methods=['GET', 'POST'])
def commander():
    panier_data = session.get('panier', {})
    if not panier_data:
        flash("Votre panier est vide.", "warning")
        return redirect(url_for('panier'))

    db = get_db()
    items = []
    total = 0
    for pid_str, item in panier_data.items():
        p = db.execute("SELECT * FROM produits WHERE id=? AND actif=1 AND etat!='hors_stock'", (int(pid_str),)).fetchone()
        if p:
            prix = p['prix_solde'] if p['prix_solde'] else p['prix']
            sous_total = prix * item['qty']
            total += sous_total
            items.append({'produit': p, 'qty': item['qty'], 'prix': prix, 'sous_total': sous_total})

    frais = cfg.DELIVERY_FEE if (cfg.FREE_DELIVERY_THRESHOLD == 0 or total < cfg.FREE_DELIVERY_THRESHOLD) else 0
    grand_total = total + frais

    if request.method == 'POST':
        nom       = request.form.get('nom', '').strip()
        telephone = request.form.get('telephone', '').strip()
        adresse   = request.form.get('adresse', '').strip()
        notes     = request.form.get('notes', '').strip()

        errors = []
        if not nom:      errors.append("Le nom est obligatoire.")
        if not adresse:  errors.append("L'adresse est obligatoire.")
        tel_clean = telephone.replace(' ', '').replace('-', '')
        if not (tel_clean.isdigit() and len(tel_clean) == 8):
            errors.append("Le numéro de téléphone doit contenir exactement 8 chiffres.")

        if errors:
            for e in errors: flash(e, 'danger')
            db.close()
            return render_template('public/commander.html', items=items, total=total, frais=frais, grand_total=grand_total)

        # Build articles text
        articles_txt = "\n".join(
            f"• {it['produit']['nom']} x{it['qty']} = {it['sous_total']:.2f} {cfg.APP_CURRENCY_SYMBOL}"
            for it in items
        )
        articles_json = json.dumps([
            {'nom': it['produit']['nom'], 'qty': it['qty'], 'prix': it['prix'], 'sous_total': it['sous_total']}
            for it in items
        ], ensure_ascii=False)

        ref = f"CMD-{datetime.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        db.execute(
            "INSERT INTO commandes(ref,nom,telephone,adresse,articles,total,frais_livraison,notes) VALUES(?,?,?,?,?,?,?,?)",
            (ref, nom, tel_clean, adresse, articles_json, total, frais, notes)
        )
        # Incrémenter ventes
        for pid_str in panier_data:
            db.execute("UPDATE produits SET ventes=ventes+1 WHERE id=?", (int(pid_str),))
        db.commit()
        db.close()
        session.pop('panier', None)

        # Build WhatsApp URL
        msg = cfg.WHATSAPP_MESSAGE_TEMPLATE.format(
            nom=nom, telephone=tel_clean, adresse=adresse,
            articles=articles_txt, total=f"{grand_total:.2f}"
        )
        import urllib.parse
        wa_url = f"https://wa.me/{cfg.WHATSAPP_NUMBER}?text={urllib.parse.quote(msg)}"

        return render_template('public/confirmation.html', ref=ref, wa_url=wa_url,
                               nom=nom, grand_total=grand_total)

    db.close()
    return render_template('public/commander.html', items=items, total=total, frais=frais, grand_total=grand_total)

# ── Recherche AJAX ───────────────────────────────────────────────────────────
@app.route('/api/recherche')
def api_recherche():
    q = request.args.get('q', '').strip()
    if len(q) < 2:
        return jsonify([])
    db = get_db()
    results = db.execute(
        "SELECT id,nom,prix,prix_solde,image,etat FROM produits "
        "WHERE actif=1 AND etat!='hors_stock' AND (nom LIKE ? OR tags LIKE ? OR description LIKE ?) LIMIT 8",
        [f"%{q}%", f"%{q}%", f"%{q}%"]
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in results])

# ── Static image serve ───────────────────────────────────────────────────────
@app.route('/images/products/<path:filename>')
def product_image(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ════════════════════════════════════════════════════════════════════════════
#  ADMIN ROUTES
# ════════════════════════════════════════════════════════════════════════════

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))
    if request.method == 'POST':
        if (request.form.get('username') == cfg.ADMIN_USERNAME and
                request.form.get('password') == cfg.ADMIN_PASSWORD):
            session['admin_logged_in'] = True
            session.permanent = True
            return redirect(url_for('admin_dashboard'))
        flash("Identifiants incorrects.", "danger")
    return render_template('admin/login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin')
@admin_required
def admin_dashboard():
    db = get_db()
    stats = {
        'nb_produits':   db.execute("SELECT COUNT(*) FROM produits WHERE actif=1").fetchone()[0],
        'nb_categories': db.execute("SELECT COUNT(*) FROM categories WHERE active=1").fetchone()[0],
        'nb_commandes':  db.execute("SELECT COUNT(*) FROM commandes").fetchone()[0],
        'nouvelles':     db.execute("SELECT COUNT(*) FROM commandes WHERE etat='nouvelle'").fetchone()[0],
        'ca_total':      db.execute("SELECT COALESCE(SUM(total+frais_livraison),0) FROM commandes WHERE etat!='annulee'").fetchone()[0],
        'hors_stock':    db.execute("SELECT COUNT(*) FROM produits WHERE etat='hors_stock' AND actif=1").fetchone()[0],
    }
    derniers_cmds = db.execute(
        "SELECT * FROM commandes ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    db.close()
    return render_template('admin/dashboard.html', stats=stats, derniers_cmds=derniers_cmds)

# ── Admin Catégories ─────────────────────────────────────────────────────────
@app.route('/admin/categories')
@admin_required
def admin_categories():
    db = get_db()
    cats = db.execute("SELECT c.*,(SELECT COUNT(*) FROM produits WHERE categorie_id=c.id AND actif=1) as nb FROM categories c ORDER BY c.ordre,c.nom").fetchall()
    db.close()
    return render_template('admin/categories.html', cats=cats)

@app.route('/admin/categories/ajouter', methods=['POST'])
@admin_required
def admin_ajouter_categorie():
    nom   = request.form.get('nom', '').strip()
    icone = request.form.get('icone', '🛍️').strip()
    ordre = request.form.get('ordre', 0, type=int)
    if nom:
        db = get_db()
        try:
            db.execute("INSERT INTO categories(nom,icone,ordre) VALUES(?,?,?)", (nom, icone, ordre))
            db.commit()
            flash(f"Catégorie '{nom}' ajoutée.", "success")
        except sqlite3.IntegrityError:
            flash("Cette catégorie existe déjà.", "danger")
        db.close()
    return redirect(url_for('admin_categories'))

@app.route('/admin/categories/modifier/<int:cid>', methods=['POST'])
@admin_required
def admin_modifier_categorie(cid):
    db = get_db()
    db.execute("UPDATE categories SET nom=?,icone=?,ordre=?,active=? WHERE id=?",
               (request.form['nom'], request.form.get('icone','🛍️'),
                request.form.get('ordre',0,type=int),
                1 if request.form.get('active') else 0, cid))
    db.commit(); db.close()
    flash("Catégorie mise à jour.", "success")
    return redirect(url_for('admin_categories'))

@app.route('/admin/categories/supprimer/<int:cid>', methods=['POST'])
@admin_required
def admin_supprimer_categorie(cid):
    db = get_db()
    db.execute("DELETE FROM categories WHERE id=?", (cid,))
    db.commit(); db.close()
    flash("Catégorie supprimée.", "success")
    return redirect(url_for('admin_categories'))

# ── Admin Produits ───────────────────────────────────────────────────────────
@app.route('/admin/produits')
@admin_required
def admin_produits():
    db   = get_db()
    page = max(1, request.args.get('page', 1, type=int))
    q    = request.args.get('q', '').strip()
    cat  = request.args.get('cat', type=int)
    etat = request.args.get('etat', '')
    per  = 20
    where = ["p.actif=1"]; params = []
    if q:
        where.append("(p.nom LIKE ? OR p.tags LIKE ?)"); params += [f"%{q}%", f"%{q}%"]
    if cat:
        where.append("p.categorie_id=?"); params.append(cat)
    if etat:
        where.append("p.etat=?"); params.append(etat)
    wc = " AND ".join(where)
    total = db.execute(f"SELECT COUNT(*) FROM produits p WHERE {wc}", params).fetchone()[0]
    nb_pages = max(1, math.ceil(total/per))
    page = min(page, nb_pages)
    prods = db.execute(
        f"SELECT p.*,c.nom as cat_nom FROM produits p LEFT JOIN categories c ON p.categorie_id=c.id "
        f"WHERE {wc} ORDER BY p.created_at DESC LIMIT ? OFFSET ?",
        params+[per,(page-1)*per]
    ).fetchall()
    cats = db.execute("SELECT * FROM categories WHERE active=1 ORDER BY nom").fetchall()
    db.close()
    return render_template('admin/produits.html', prods=prods, cats=cats, page=page,
                           nb_pages=nb_pages, total=total, q=q, cat=cat, etat=etat)

@app.route('/admin/produits/ajouter', methods=['GET', 'POST'])
@admin_required
def admin_ajouter_produit():
    db = get_db()
    cats = db.execute("SELECT * FROM categories WHERE active=1 ORDER BY nom").fetchall()
    if request.method == 'POST':
        nom   = request.form.get('nom','').strip()
        prix  = request.form.get('prix', 0, type=float)
        if not nom or prix <= 0:
            flash("Nom et prix obligatoires.", "danger")
            db.close()
            return render_template('admin/form_produit.html', cats=cats, p=None)

        prix_solde = request.form.get('prix_solde', type=float) or None
        image = save_image(request.files.get('image'))

        # Images supplémentaires
        images_sup = []
        for f in request.files.getlist('images_sup'):
            img = save_image(f)
            if img: images_sup.append(img)

        db.execute(
            "INSERT INTO produits(nom,description,prix,prix_solde,categorie_id,etat,image,images_sup,tags) VALUES(?,?,?,?,?,?,?,?,?)",
            (nom, request.form.get('description',''), prix, prix_solde,
             request.form.get('categorie_id') or None,
             request.form.get('etat','en_stock'),
             image, json.dumps(images_sup),
             request.form.get('tags',''))
        )
        db.commit(); db.close()
        flash(f"Produit '{nom}' ajouté.", "success")
        return redirect(url_for('admin_produits'))
    db.close()
    return render_template('admin/form_produit.html', cats=cats, p=None)

@app.route('/admin/produits/modifier/<int:pid>', methods=['GET', 'POST'])
@admin_required
def admin_modifier_produit(pid):
    db   = get_db()
    prod = db.execute("SELECT * FROM produits WHERE id=?", (pid,)).fetchone()
    cats = db.execute("SELECT * FROM categories WHERE active=1 ORDER BY nom").fetchall()
    if not prod:
        db.close(); abort(404)
    if request.method == 'POST':
        nom        = request.form.get('nom','').strip()
        prix       = request.form.get('prix', 0, type=float)
        prix_solde = request.form.get('prix_solde', type=float) or None
        image      = prod['image']
        new_img    = save_image(request.files.get('image'))
        if new_img:
            image = new_img
        images_sup = json.loads(prod['images_sup'] or '[]')
        for f in request.files.getlist('images_sup'):
            img = save_image(f)
            if img: images_sup.append(img)
        # Supprimer images sélectionnées
        del_imgs = request.form.getlist('del_img')
        images_sup = [i for i in images_sup if i not in del_imgs]

        db.execute(
            "UPDATE produits SET nom=?,description=?,prix=?,prix_solde=?,categorie_id=?,etat=?,image=?,images_sup=?,tags=? WHERE id=?",
            (nom, request.form.get('description',''), prix, prix_solde,
             request.form.get('categorie_id') or None,
             request.form.get('etat','en_stock'),
             image, json.dumps(images_sup),
             request.form.get('tags',''), pid)
        )
        db.commit(); db.close()
        flash("Produit mis à jour.", "success")
        return redirect(url_for('admin_produits'))
    images_sup = json.loads(prod['images_sup'] or '[]')
    db.close()
    return render_template('admin/form_produit.html', cats=cats, p=prod, images_sup=images_sup)

@app.route('/admin/produits/supprimer/<int:pid>', methods=['POST'])
@admin_required
def admin_supprimer_produit(pid):
    db = get_db()
    db.execute("UPDATE produits SET actif=0 WHERE id=?", (pid,))
    db.commit(); db.close()
    flash("Produit supprimé.", "success")
    return redirect(url_for('admin_produits'))

@app.route('/admin/produits/etat/<int:pid>', methods=['POST'])
@admin_required
def admin_changer_etat(pid):
    etat = request.form.get('etat')
    if etat in ('en_stock','en_arrivage','hors_stock'):
        db = get_db()
        db.execute("UPDATE produits SET etat=? WHERE id=?", (etat, pid))
        db.commit(); db.close()
    return redirect(request.referrer or url_for('admin_produits'))

# ── Admin Commandes ──────────────────────────────────────────────────────────
@app.route('/admin/commandes')
@admin_required
def admin_commandes():
    db   = get_db()
    page = max(1, request.args.get('page',1,type=int))
    etat = request.args.get('etat','')
    per  = 20
    where = []; params = []
    if etat:
        where.append("etat=?"); params.append(etat)
    wc = ("WHERE " + " AND ".join(where)) if where else ""
    total    = db.execute(f"SELECT COUNT(*) FROM commandes {wc}", params).fetchone()[0]
    nb_pages = max(1, math.ceil(total/per))
    page = min(page, nb_pages)
    cmds = db.execute(
        f"SELECT * FROM commandes {wc} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params+[per,(page-1)*per]
    ).fetchall()
    db.close()
    return render_template('admin/commandes.html', cmds=cmds, page=page, nb_pages=nb_pages,
                           total=total, etat=etat)

@app.route('/admin/commandes/<int:cid>')
@admin_required
def admin_detail_commande(cid):
    db  = get_db()
    cmd = db.execute("SELECT * FROM commandes WHERE id=?", (cid,)).fetchone()
    db.close()
    if not cmd: abort(404)
    articles = json.loads(cmd['articles'])
    return render_template('admin/detail_commande.html', cmd=cmd, articles=articles)

@app.route('/admin/commandes/etat/<int:cid>', methods=['POST'])
@admin_required
def admin_changer_etat_commande(cid):
    etat = request.form.get('etat')
    etats_valides = ('nouvelle','confirmee','en_cours','livree','annulee')
    if etat in etats_valides:
        db = get_db()
        db.execute("UPDATE commandes SET etat=? WHERE id=?", (etat, cid))
        db.commit(); db.close()
        flash("État de la commande mis à jour.", "success")
    return redirect(url_for('admin_detail_commande', cid=cid))

# ── Error handlers ───────────────────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return render_template('public/404.html'), 404

@app.errorhandler(413)
def too_large(e):
    flash(f"Image trop grande. Maximum {cfg.MAX_IMAGE_SIZE_MB} MB.", "danger")
    return redirect(request.referrer or url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
