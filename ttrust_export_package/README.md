# TTRUST - Plateforme d'Investissement Crypto

## Installation Rapide

1. **Installer Python 3.11+**
2. **Installer les dépendances :**
   ```bash
   pip install flask werkzeug python-telegram-bot qrcode pillow apscheduler pyotp
   ```

3. **Lancer l'application :**
   ```bash
   python main.py
   ```

4. **Accéder au site :** http://localhost:5000

## Comptes de Test

- **Admin :** admin@ttrust.com / admin123
- **Utilisateur :** user@example.com / user123

## Structure

- `main.py` - Serveur Flask principal
- `telegram_bot.py` - Bot Telegram (optionnel)
- `templates/` - Pages HTML
- `static/` - Assets (CSS, JS, images)

## Fonctionnalités

✅ Système d'investissement ROI
✅ Gestion portefeuille USDT
✅ Dashboard administrateur
✅ Bot Telegram intégré
✅ PWA (application mobile)
✅ Support client

## Bot Telegram (Optionnel)

1. Créer un bot via @BotFather
2. Modifier le token dans `telegram_bot.py`
3. Lancer : `python telegram_bot.py`

## Production

Pour la production, utiliser un serveur WSGI comme Gunicorn :
```bash
pip install gunicorn
gunicorn --bind 0.0.0.0:5000 main:app
```