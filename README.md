# 🛍️ Boutique En Ligne – Documentation Complète

Application e-commerce complète en **Python / Flask / SQLite**, adaptée aux smartphones, simple à déployer sur un PC.

---

## 📁 Structure du projet

```
boutique/
├── app.py                   # Application principale Flask
├── config.py                # ⚙️ TOUTES LES VARIABLES À CONFIGURER ICI
├── requirements.txt         # Dépendances Python
├── instance/
│   └── boutique.db          # Base de données SQLite (créée automatiquement)
├── static/
│   ├── css/style.css        # Styles de l'application
│   ├── js/app.js            # JavaScript (recherche, panier, galerie)
│   └── images/products/     # Répertoire des images produits
└── templates/
    ├── base.html            # Template de base public
    ├── public/              # Pages visiteurs
    │   ├── index.html       # Accueil
    │   ├── produits.html    # Liste produits avec filtres
    │   ├── detail.html      # Détail produit
    │   ├── panier.html      # Panier
    │   ├── commander.html   # Formulaire commande
    │   ├── confirmation.html# Confirmation + lien WhatsApp
    │   ├── _card.html       # Carte produit (partial)
    │   └── 404.html         # Page 404
    └── admin/               # Interface administration
        ├── base_admin.html  # Template admin
        ├── login.html       # Connexion admin
        ├── dashboard.html   # Tableau de bord
        ├── categories.html  # Gestion catégories
        ├── produits.html    # Liste produits admin
        ├── form_produit.html# Ajouter / Modifier produit
        ├── commandes.html   # Liste commandes
        └── detail_commande.html # Détail commande
```

---

## ⚙️ Configuration (config.py)

Ouvrez le fichier `config.py` et modifiez ces variables **avant** de lancer l'app :

| Variable | Description | Exemple |
|---|---|---|
| `WHATSAPP_NUMBER` | Numéro WhatsApp admin (sans +) | `"21655123456"` |
| `APP_NAME` | Nom de votre boutique | `"TechShop Tunis"` |
| `APP_SLOGAN` | Slogan affiché sur l'accueil | `"Les meilleurs prix !"` |
| `APP_CURRENCY_SYMBOL` | Symbole monnaie | `"DT"` |
| `ADMIN_USERNAME` | Identifiant admin | `"admin"` |
| `ADMIN_PASSWORD` | Mot de passe admin | `"motdepasse123"` |
| `SECRET_KEY` | Clé secrète Flask (changez !) | `"une-cle-aleatoire"` |
| `DELIVERY_FEE` | Frais de livraison en DT | `7.0` |
| `FREE_DELIVERY_THRESHOLD` | Montant min pour livraison gratuite | `100.0` |
| `PRODUCTS_PER_PAGE` | Produits par page | `12` |

---

## 🚀 Installation et lancement

### 1. Prérequis
- Python 3.9 ou plus récent
- pip (gestionnaire de paquets Python)

### 2. Installer les dépendances

```bash
cd boutique
pip install -r requirements.txt
```

### 3. Lancer l'application (développement)

```bash
python app.py
```

Ouvrez votre navigateur sur : **http://localhost:5000**

### 4. Accès administration

URL : **http://localhost:5000/admin**

Identifiants par défaut :
- Identifiant : `admin`
- Mot de passe : `admin123`

> ⚠️ **IMPORTANT** : Changez ces identifiants dans `config.py` avant de mettre en ligne !

---

## 🌐 Déploiement en production (PC simple)

### Option A – Gunicorn (Linux/Mac)

```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

### Option B – Waitress (Windows)

```bash
pip install waitress
python -c "from waitress import serve; from app import app; serve(app, host='0.0.0.0', port=5000)"
```

### Option C – Script de démarrage automatique (Windows)

Créez un fichier `start.bat` :
```bat
@echo off
cd /d %~dp0
pip install -r requirements.txt
python app.py
pause
```

### Accès réseau local
Pour accéder depuis d'autres appareils du même réseau Wi-Fi :
1. Trouvez l'IP de votre PC : `ipconfig` (Windows) ou `ifconfig` (Linux)
2. Accédez via : `http://192.168.X.X:5000`

---

## 📱 Fonctionnalités

### Pour les visiteurs
- ✅ Accueil avec produits populaires, nouveautés, promotions
- ✅ Catalogue avec filtres (catégorie, état, prix min/max, tri)
- ✅ Pagination (ex: page 1 sur 5)
- ✅ Recherche intelligente (nom, description, tags)
- ✅ Système de recommandations par tags et catégorie
- ✅ Panier géré en session (sans compte requis)
- ✅ Formulaire de commande avec validation numéro tunisien (8 chiffres)
- ✅ Envoi de commande par WhatsApp
- ✅ Interface mobile-first avec navigation en bas de l'écran
- ✅ Mode clair uniquement

### Pour l'administrateur
- ✅ Tableau de bord avec statistiques
- ✅ Gestion des catégories (ajout, modification, suppression, ordre, icône)
- ✅ Gestion des produits (nom, description, prix, solde, photo, photos multiples, tags)
- ✅ Changement d'état produit : En stock / En arrivage / Hors stock
- ✅ Gestion des commandes (voir, changer état : nouvelle → confirmée → en cours → livrée)
- ✅ Accès rapide WhatsApp du client depuis chaque commande
- ✅ Alertes produits hors stock sur le dashboard

---

## 🔒 Sécurité

- Authentification admin par session Flask (cookie signé)
- Protection CSRF basique via referer check
- Validation côté serveur de tous les formulaires
- Images : extension vérifiée, taille limitée (configurable)
- SQLite avec paramètres préparés (protection injection SQL)
- Journalisation WAL pour la fiabilité de la DB

---

## 📦 Base de données

La base SQLite est créée automatiquement dans `instance/boutique.db` au premier lancement.

### Tables
| Table | Description |
|---|---|
| `categories` | Catégories de produits |
| `produits` | Catalogue produits avec images, prix, état |
| `commandes` | Commandes clients avec articles en JSON |
| `avis` | (Prévu) Avis clients |

### Sauvegarde
Pour sauvegarder vos données, copiez simplement le fichier :
```
instance/boutique.db
```

---

## 🔄 Adapter pour un autre domaine

Pour changer de domaine commercial (ex: passer de "Électronique" à "Quincaillerie") :
1. Modifiez `APP_NAME` et `APP_SLOGAN` dans `config.py`
2. Supprimez les catégories par défaut dans l'admin
3. Ajoutez vos propres catégories
4. Ajoutez vos produits

---

## 🛠️ Commandes utiles

```bash
# Réinitialiser la base de données
rm instance/boutique.db && python app.py

# Voir les logs en temps réel
python app.py 2>&1 | tee boutique.log

# Vérifier que Flask est installé
python -c "import flask; print(flask.__version__)"

# Tester la connexion à la DB
python -c "import sqlite3; sqlite3.connect('instance/boutique.db')"
```

---

## ❓ Dépannage

| Problème | Solution |
|---|---|
| `ModuleNotFoundError: flask` | Exécutez `pip install -r requirements.txt` |
| Port 5000 déjà utilisé | Changez le port : `python app.py --port 5001` ou modifiez dans `app.py` la dernière ligne |
| Images non affichées | Vérifiez que le dossier `static/images/products/` existe et est accessible en écriture |
| Admin introuvable | URL exacte : `http://localhost:5000/admin/login` |
| Base de données corrompue | Supprimez `instance/boutique.db` et relancez (données perdues) |

---

## 📞 Support

Modifiez ce fichier pour ajouter vos propres notes de déploiement.

> Développé avec Flask + SQLite + Jinja2 | Compatible Python 3.9+
