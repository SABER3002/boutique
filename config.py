# ============================================================
#  FICHIER DE CONFIGURATION - MODIFIEZ CES VARIABLES
# ============================================================

# --- WhatsApp ---
WHATSAPP_NUMBER = "21621335113"   # Numéro WhatsApp admin (avec indicatif pays, sans +)
WHATSAPP_MESSAGE_TEMPLATE = "🛍️ *Nouvelle Commande*\n\n*Nom:* {nom}\n*Téléphone:* {telephone}\n*Adresse:* {adresse}\n\n*Articles:*\n{articles}\n\n*Total:* {total} TND"

# --- Application ---
APP_NAME = "Ma Boutique"          # Nom de votre boutique (affiché partout)
APP_SLOGAN = "Votre boutique en ligne"  # Slogan affiché sur la page d'accueil
APP_CURRENCY = "TND"              # Devise (TND, EUR, USD, ...)
APP_CURRENCY_SYMBOL = "DT"       # Symbole affiché (DT, €, $, ...)

# --- Contact Admin ---
ADMIN_EMAIL = "admin@boutique.com"
ADMIN_PHONE = "21600000000"

# --- Pagination ---
PRODUCTS_PER_PAGE = 12            # Nombre de produits par page

# --- Upload Images ---
MAX_IMAGE_SIZE_MB = 5             # Taille max image en MB
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}

import os

# --- Sécurité ---
# Use os.getenv to fetch values from the environment, with a fallback for local testing
SECRET_KEY = os.getenv("SECRET_KEY", "dev-key-for-local-only") 
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin_default")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "password_default")

# --- Livraison ---
DELIVERY_FEE = 7.0                # Frais de livraison en TND (0 = gratuit)
FREE_DELIVERY_THRESHOLD = 100.0   # Montant minimum pour livraison gratuite (0 = jamais gratuit)

# --- Réseaux Sociaux (optionnel, laisser vide si non utilisé) ---
FACEBOOK_URL = ""
INSTAGRAM_URL = ""
TIKTOK_URL = ""
