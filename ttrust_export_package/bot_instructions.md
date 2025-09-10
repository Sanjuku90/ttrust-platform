
# 🤖 Bot Telegram TTRUST - Guide d'Installation

## 📋 Prérequis

1. **Créer un bot Telegram:**
   - Contactez [@BotFather](https://t.me/BotFather) sur Telegram
   - Utilisez `/newbot` et suivez les instructions
   - Récupérez votre token bot

2. **Installer les dépendances:**
   ```bash
   pip install python-telegram-bot[webhooks]==20.7
   ```

## ⚙️ Configuration

1. **Modifier le token:**
   - Ouvrez `telegram_bot.py`
   - Remplacez `YOUR_BOT_TOKEN_HERE` par votre token

2. **Base de données:**
   - Le bot utilise automatiquement la même DB que votre site (`investment_platform.db`)
   - Aucune configuration supplémentaire nécessaire

## 🚀 Démarrage du Bot

```bash
python telegram_bot.py
```

## 🎯 Fonctionnalités Disponibles

### 👤 Pour les Utilisateurs

1. **Connexion:**
   - `/start` - Menu principal
   - `/login email password` - Se connecter avec identifiants web

2. **Portefeuille:**
   - `/balance` - Voir le solde
   - Bouton "💰 Mon Portefeuille" - Gestion complète

3. **Investissements:**
   - Voir tous les investissements actifs
   - Créer de nouveaux investissements ROI
   - Historique des transactions

4. **Dépôts/Retraits:**
   - Instructions pour dépôts crypto et Mobile Money
   - Processus de retrait guidé

5. **Support:**
   - Accès direct au support
   - Contact prioritaire

### 🔐 Sécurité

- **Authentification:** Utilise les mêmes identifiants que le site web
- **Liaison de compte:** ID Telegram lié automatiquement
- **Sessions:** Gestion sécurisée des sessions utilisateur
- **Validation:** Toutes les actions sont validées côté serveur

## 📱 Utilisation

### Première Connexion
1. Démarrez une conversation avec votre bot
2. Utilisez `/start`
3. Cliquez sur "🔐 Me Connecter"
4. Envoyez `/login votre@email.com motdepasse`

### Navigation
- **Menu principal:** Toujours accessible avec `/start`
- **Boutons interactifs:** Navigation intuitive
- **Commandes rapides:** `/balance` pour le solde

### Investir
1. Menu principal → "🚀 Plans ROI"
2. Choisir un plan
3. Entrer le montant souhaité
4. Confirmation automatique

### Dépôt
1. Menu principal → "💰 Mon Portefeuille" → "💸 Déposer"
2. Copier l'adresse crypto ou numéro Mobile Money
3. Effectuer le paiement
4. Contacter le support pour validation

## 🔧 Déploiement sur Replit

1. **Créer un nouveau workflow:**
   - Nom: "Telegram Bot"
   - Commande: `python telegram_bot.py`

2. **Variables d'environnement:**
   - Créer un secret `TELEGRAM_BOT_TOKEN` avec votre token

3. **Modification du code:**
   ```python
   # Remplacer dans telegram_bot.py
   BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')
   ```

## 🌟 Avantages du Bot

### Pour les Utilisateurs
- **Accès instantané:** Pas besoin d'ouvrir un navigateur
- **Notifications:** Alertes en temps réel
- **Simplicité:** Interface intuitive avec boutons
- **Rapidité:** Actions en quelques clics

### Pour l'Administration
- **Même base de données:** Synchronisation parfaite
- **Sécurité:** Authentification web existante
- **Maintenance:** Code Python unifié
- **Analytics:** Suivi d'utilisation intégré

## 📊 Statistiques d'Usage

Le bot peut être étendu pour inclure:
- Nombre d'utilisateurs actifs
- Investissements créés via Telegram
- Support tickets depuis le bot
- Conversion web → Telegram

## 🚀 Évolutions Futures

1. **Notifications automatiques:**
   - Profits quotidiens reçus
   - Fins d'investissement
   - Nouveaux plans disponibles

2. **Commandes avancées:**
   - `/invest [plan] [montant]` - Investissement direct
   - `/withdraw [montant] [adresse]` - Retrait rapide
   - `/stats` - Statistiques détaillées

3. **Fonctionnalités sociales:**
   - Partage de code de parrainage
   - Classements d'investisseurs
   - Groupes VIP

## 🔒 Sécurité Avancée

- **Rate limiting:** Prévention du spam
- **Logs complets:** Traçabilité des actions
- **Validation stricte:** Vérification de tous les inputs
- **Sessions temporaires:** Expiration automatique

Votre bot Telegram TTRUST est maintenant prêt à offrir une expérience utilisateur exceptionnelle! 🎉
