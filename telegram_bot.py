#!/usr/bin/env python3
import os
import sys
import sqlite3
import json
from datetime import datetime, timedelta
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, MessageHandler, filters, ContextTypes, CommandHandler, CallbackQueryHandler
from telegram.constants import ParseMode
import hashlib
from werkzeug.security import generate_password_hash, check_password_hash

# Configuration du logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Configuration
import os
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')
DATABASE = 'investment_platform.db'

print(f"🔧 Configuration du bot:")
print(f"  - Token: {BOT_TOKEN[:20]}...")
print(f"  - Database: {DATABASE}")
print(f"  - Python path: {sys.executable}")
print("=" * 30)

class TtrustBot:
    def __init__(self):
        self.user_sessions = {}
        self.init_db_connection()

    def init_db_connection(self):
        """Initialiser la connexion à la base de données"""
        try:
            conn = sqlite3.connect(DATABASE)
            conn.row_factory = sqlite3.Row
            conn.close()
            print("✅ Connexion à la base de données établie")
        except Exception as e:
            print(f"❌ Erreur connexion DB: {e}")

    def get_db_connection(self):
        """Obtenir une connexion à la base de données"""
        conn = sqlite3.connect(DATABASE, timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def get_user_by_telegram_id(self, telegram_id):
        """Récupérer un utilisateur par son ID Telegram"""
        try:
            conn = self.get_db_connection()
            user = conn.execute(
                'SELECT * FROM users WHERE telegram_id = ?', 
                (telegram_id,)
            ).fetchone()
            conn.close()
            return dict(user) if user else None
        except Exception as e:
            print(f"❌ Erreur récupération utilisateur: {e}")
            return None

    def get_user_balance(self, user_id):
        """Récupérer le solde d'un utilisateur"""
        try:
            conn = self.get_db_connection()
            result = conn.execute(
                'SELECT balance FROM users WHERE id = ?', 
                (user_id,)
            ).fetchone()
            conn.close()
            return result['balance'] if result else 0.0
        except Exception as e:
            print(f"❌ Erreur récupération solde: {e}")
            return 0.0

    def get_user_investments(self, user_id):
        """Récupérer les investissements d'un utilisateur"""
        try:
            conn = self.get_db_connection()

            # Investissements ROI
            roi_investments = conn.execute('''
                SELECT ui.*, rp.name as plan_name, rp.daily_rate, rp.duration_days
                FROM user_investments ui
                LEFT JOIN roi_plans rp ON ui.plan_id = rp.id
                WHERE ui.user_id = ? AND ui.is_active = 1
                ORDER BY ui.start_date DESC
            ''', (user_id,)).fetchall()

            # Investissements Staking
            staking_investments = conn.execute('''
                SELECT us.*, sp.name as plan_name, sp.annual_rate, sp.duration_days
                FROM user_staking us
                LEFT JOIN staking_plans sp ON us.plan_id = sp.id
                WHERE us.user_id = ? AND us.is_active = 1
                ORDER BY us.start_date DESC
            ''', (user_id,)).fetchall()

            conn.close()

            return {
                'roi': [dict(inv) for inv in roi_investments],
                'staking': [dict(inv) for inv in staking_investments]
            }
        except Exception as e:
            print(f"❌ Erreur récupération investissements: {e}")
            return {'roi': [], 'staking': []}

    def generate_referral_code(self):
        """Générer un code de parrainage unique"""
        import secrets
        return secrets.token_urlsafe(8).upper()

    def register_user(self, telegram_id, email, password, first_name, last_name):
        """Inscrire un nouvel utilisateur"""
        try:
            conn = self.get_db_connection()

            # Vérifier si l'email existe déjà
            existing = conn.execute(
                'SELECT id FROM users WHERE LOWER(email) = ?', 
                (email.lower(),)
            ).fetchone()

            if existing:
                conn.close()
                return {'success': False, 'error': 'Email déjà utilisé'}

            # Créer le compte
            password_hash = generate_password_hash(password)
            referral_code = self.generate_referral_code()

            cursor = conn.execute('''
                INSERT INTO users (email, password_hash, first_name, last_name, 
                                 telegram_id, referral_code, balance, kyc_status)
                VALUES (?, ?, ?, ?, ?, ?, 0.0, 'pending')
            ''', (email, password_hash, first_name, last_name, telegram_id, referral_code))

            user_id = cursor.lastrowid
            conn.commit()
            conn.close()

            return {'success': True, 'user_id': user_id, 'message': 'Compte créé avec succès!'}

        except Exception as e:
            print(f"❌ Erreur inscription: {e}")
            return {'success': False, 'error': 'Erreur lors de la création du compte'}

    def login_user(self, telegram_id, email, password):
        """Connecter un utilisateur"""
        try:
            conn = self.get_db_connection()

            user = conn.execute(
                'SELECT * FROM users WHERE LOWER(email) = ?', 
                (email.lower(),)
            ).fetchone()

            if user and check_password_hash(user['password_hash'], password):
                # Lier le compte Telegram
                conn.execute(
                    'UPDATE users SET telegram_id = ? WHERE id = ?', 
                    (telegram_id, user['id'])
                )
                conn.commit()
                conn.close()

                return {'success': True, 'user': dict(user)}
            else:
                conn.close()
                return {'success': False, 'error': 'Email ou mot de passe incorrect'}

        except Exception as e:
            print(f"❌ Erreur connexion: {e}")
            return {'success': False, 'error': 'Erreur lors de la connexion'}

# Instance globale du bot
ttrust_bot = TtrustBot()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Commande /start - Menu principal"""
    telegram_id = update.effective_user.id
    user = ttrust_bot.get_user_by_telegram_id(telegram_id)

    if user:
        # Utilisateur connecté - Menu principal
        balance = ttrust_bot.get_user_balance(user['id'])

        keyboard = [
            [InlineKeyboardButton("💰 Mon Portefeuille", callback_data="wallet")],
            [InlineKeyboardButton("🚀 Plans ROI", callback_data="roi_plans")],
            [InlineKeyboardButton("📈 Mes Investissements", callback_data="investments")],
            [InlineKeyboardButton("📞 Support", callback_data="support")],
            [InlineKeyboardButton("👤 Mon Profil", callback_data="profile")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        welcome_text = (
            f"🎉 *Bienvenue {user['first_name']}!*\n\n"
            f"💵 **Solde:** {balance:.2f} USDT\n\n"
            "🌟 Que souhaitez-vous faire aujourd'hui?"
        )

        await update.message.reply_text(
            welcome_text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        # Utilisateur non connecté - Options de connexion/inscription
        await show_welcome_screen(update)

async def show_welcome_screen(update):
    """Afficher l'écran d'accueil pour utilisateurs non connectés"""
    keyboard = [
        [InlineKeyboardButton("🔐 Me Connecter", callback_data="login_start")],
        [InlineKeyboardButton("📝 Créer un Compte", callback_data="register_start")],
        [InlineKeyboardButton("ℹ️ À Propos", callback_data="about")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    welcome_text = (
        "🏆 *TTRUST INVESTMENT*\n\n"
        "💎 **Plateforme d'investissement crypto**\n"
        "🚀 **Plans ROI jusqu'à 50% quotidien**\n"
        "💰 **Staking sécurisé**\n"
        "📱 **Gestion via Telegram**\n\n"
        "👆 Choisissez une option pour commencer:"
    )

    if hasattr(update, 'callback_query') and update.callback_query:
        await update.callback_query.edit_message_text(
            welcome_text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        await update.message.reply_text(
            welcome_text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )

async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer les boutons inline"""
    query = update.callback_query
    await query.answer()

    telegram_id = update.effective_user.id
    user = ttrust_bot.get_user_by_telegram_id(telegram_id)

    # Routes pour utilisateurs non connectés
    if query.data == "login_start":
        await start_login_process(update, context)
        return

    elif query.data == "register_start":
        await start_register_process(update, context)
        return

    elif query.data == "about":
        keyboard = [
            [InlineKeyboardButton("🔙 Retour", callback_data="start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "ℹ️ *À Propos de TTRUST*\n\n"
            "🌟 **Plateforme leader d'investissement crypto**\n\n"
            "📋 **Nos Services:**\n"
            "• Plans ROI haute rentabilité\n"
            "• Staking sécurisé\n"
            "• Support 24/7\n"
            "• Retraits instantanés\n\n"
            "🔒 **Sécurité:**\n"
            "• Smart contracts vérifiés\n"
            "• Fonds sécurisés\n"
            "• Chiffrement de bout en bout\n\n"
            "🌐 **Site web:** ttrust-investment.com",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
        return

    elif query.data == "start":
        await start(update, context)
        return

    # Vérifier l'authentification pour les autres actions
    if not user:
        await show_welcome_screen(update)
        return

    # Routes nécessitant une authentification
    if query.data == "wallet":
        await show_wallet_menu(update, user)

    elif query.data == "deposit":
        await show_deposit_options(update, user)

    elif query.data == "deposit_crypto":
        await show_crypto_deposit_info(update, user)

    elif query.data == "deposit_mobile":
        await show_mobile_deposit_info(update, user)

    elif query.data == "withdraw":
        await start_withdrawal_process(update, user)

    elif query.data == "roi_plans":
        await show_roi_plans(update, user)

    elif query.data == "investments":
        await show_user_investments(update, user)

    elif query.data == "support":
        await show_support_menu(update, user)

    elif query.data == "profile":
        await show_user_profile(update, user)

async def start_login_process(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Démarrer le processus de connexion étape par étape"""
    telegram_id = update.effective_user.id
    query = update.callback_query

    ttrust_bot.user_sessions[telegram_id] = {
        'step': 'login_email',
        'data': {}
    }

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "🔐 *Connexion à votre compte*\n\n"
        "📧 **Étape 1/2:** Saisissez votre adresse email\n\n"
        "💡 *Exemple:* john@example.com\n\n"
        "👇 Tapez votre email ci-dessous:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def start_register_process(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Démarrer le processus d'inscription étape par étape"""
    telegram_id = update.effective_user.id
    query = update.callback_query

    ttrust_bot.user_sessions[telegram_id] = {
        'step': 'register_email',
        'data': {}
    }

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "📝 *Création de votre compte*\n\n"
        "📧 **Étape 1/4:** Saisissez votre adresse email\n\n"
        "💡 *Exemple:* john@example.com\n\n"
        "👇 Tapez votre email ci-dessous:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def start_withdrawal_process(update: Update, user):
    """Démarrer le processus de retrait étape par étape"""
    telegram_id = update.effective_user.telegram_id
    query = update.callback_query

    balance = ttrust_bot.get_user_balance(user['id'])

    if balance < 10:
        keyboard = [
            [InlineKeyboardButton("🔙 Retour", callback_data="wallet")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "⚠️ *Solde insuffisant*\n\n"
            f"💰 **Votre solde:** {balance:.2f} USDT\n"
            "📋 **Minimum requis:** 10 USDT\n\n"
            "💡 Effectuez d'abord un dépôt ou attendez vos profits quotidiens.",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
        return

    ttrust_bot.user_sessions[telegram_id] = {
        'step': 'withdraw_method',
        'data': {'user_id': user['id'], 'balance': balance}
    }

    keyboard = [
        [InlineKeyboardButton("💎 Crypto USDT (TRC20)", callback_data="withdraw_crypto")],
        [InlineKeyboardButton("📱 Mobile Money", callback_data="withdraw_mobile")],
        [InlineKeyboardButton("🔙 Retour", callback_data="wallet")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "💰 *Retrait de Fonds*\n\n"
        f"💵 **Solde disponible:** {balance:.2f} USDT\n"
        "📋 **Montant minimum:** 10 USDT\n\n"
        "🔽 **Étape 1/3:** Choisissez votre méthode de retrait:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_wallet_menu(update: Update, user):
    """Afficher le menu portefeuille"""
    query = update.callback_query
    balance = ttrust_bot.get_user_balance(user['id'])

    keyboard = [
        [InlineKeyboardButton("💸 Déposer", callback_data="deposit")],
        [InlineKeyboardButton("💰 Retirer", callback_data="withdraw")],
        [InlineKeyboardButton("🔙 Menu Principal", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"💰 *Mon Portefeuille*\n\n"
        f"💵 **Solde Disponible:** {balance:.2f} USDT\n\n"
        "🔽 Que souhaitez-vous faire?",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_deposit_options(update: Update, user):
    """Afficher les options de dépôt"""
    query = update.callback_query

    keyboard = [
        [InlineKeyboardButton("💎 Crypto USDT (TRC20)", callback_data="deposit_crypto")],
        [InlineKeyboardButton("📱 Mobile Money Togo", callback_data="deposit_mobile")],
        [InlineKeyboardButton("🔙 Retour", callback_data="wallet")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "💸 *Déposer des Fonds*\n\n"
        "🔽 Choisissez votre méthode de dépôt:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_crypto_deposit_info(update: Update, user):
    """Afficher les informations de dépôt crypto"""
    query = update.callback_query

    keyboard = [
        [InlineKeyboardButton("📋 Copier l'adresse", callback_data="copy_crypto_address")],
        [InlineKeyboardButton("✅ J'ai envoyé", callback_data="confirm_crypto_deposit")],
        [InlineKeyboardButton("🔙 Retour", callback_data="deposit")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "💎 *Dépôt Crypto USDT (TRC20)*\n\n"
        "📍 **Adresse de dépôt:**\n"
        "`TAB1oeEKDS5NATwFAaUrTioDU9djX7anyS`\n\n"
        "⚠️ **Important:**\n"
        "• Utilisez uniquement le réseau TRC20\n"
        "• Montant minimum: 10 USDT\n"
        "• Vérifiez l'adresse avant envoi\n\n"
        "⏱️ **Traitement:** 10-30 minutes\n\n"
        "👇 Après avoir envoyé vos USDT:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_mobile_deposit_info(update: Update, user):
    """Afficher les informations de dépôt Mobile Money"""
    query = update.callback_query

    keyboard = [
        [InlineKeyboardButton("📋 Copier le numéro", callback_data="copy_mobile_number")],
        [InlineKeyboardButton("✅ J'ai envoyé", callback_data="confirm_mobile_deposit")],
        [InlineKeyboardButton("🔙 Retour", callback_data="deposit")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "📱 *Dépôt Mobile Money Togo*\n\n"
        "📞 **Numéro de dépôt:**\n"
        "`+228 93 69 61 11`\n\n"
        "👤 **Nom:** TTRUST INVESTMENT\n\n"
        "⚠️ **Important:**\n"
        "• Service disponible au Togo uniquement\n"
        "• Montant minimum: 10 USDT (≈6500 FCFA)\n"
        "• Conservez votre reçu de transaction\n\n"
        "⚡ **Traitement express:** Moins de 10 minutes\n\n"
        "👇 Après avoir envoyé vos fonds:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_roi_plans(update: Update, user):
    """Afficher les plans ROI disponibles"""
    query = update.callback_query

    try:
        conn = ttrust_bot.get_db_connection()
        plans = conn.execute('''
            SELECT * FROM roi_plans 
            WHERE is_active = 1 
            ORDER BY daily_rate DESC
        ''').fetchall()
        conn.close()

        if not plans:
            keyboard = [
                [InlineKeyboardButton("🔙 Menu Principal", callback_data="start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text(
                "⚠️ Aucun plan ROI disponible pour le moment.",
                reply_markup=reply_markup
            )
            return

        text = "🚀 *Plans ROI Disponibles*\n\n"
        keyboard = []

        for plan in plans:
            daily_percent = plan['daily_rate'] * 100
            total_return = daily_percent * plan['duration_days']

            text += (
                f"**{plan['name']}**\n"
                f"📈 {daily_percent:.0f}% quotidien × {plan['duration_days']} jours\n"
                f"💰 Profit total: {total_return:.0f}%\n"
                f"💵 {plan['min_amount']:.0f} - {plan['max_amount']:.0f} USDT\n\n"
            )

            keyboard.append([
                InlineKeyboardButton(
                    f"🚀 {plan['name']} ({daily_percent:.0f}%/jour)", 
                    callback_data=f"invest_roi_{plan['id']}"
                )
            ])

        keyboard.append([InlineKeyboardButton("🔙 Menu Principal", callback_data="start")])
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )

    except Exception as e:
        print(f"❌ Erreur affichage plans ROI: {e}")

async def show_user_investments(update: Update, user):
    """Afficher les investissements de l'utilisateur"""
    query = update.callback_query
    investments = ttrust_bot.get_user_investments(user['id'])

    text = "📈 *Mes Investissements*\n\n"

    if investments['roi']:
        text += "🚀 **Plans ROI Actifs:**\n"
        for inv in investments['roi']:
            daily_percent = (inv['daily_rate'] or 0) * 100
            total_earned = inv['total_earned'] or 0

            text += (
                f"• **{inv['plan_name']}**\n"
                f"  💰 {inv['amount']:.2f} USDT ({daily_percent:.0f}%/jour)\n"
                f"  📊 Gagné: {total_earned:.2f} USDT\n\n"
            )

    if investments['staking']:
        text += "📊 **Staking Actifs:**\n"
        for inv in investments['staking']:
            annual_percent = (inv['annual_rate'] or 0) * 100
            total_earned = inv['total_earned'] or 0

            text += (
                f"• **{inv['plan_name']}**\n"
                f"  💰 {inv['amount']:.2f} USDT ({annual_percent:.0f}%/an)\n"
                f"  📊 Gagné: {total_earned:.2f} USDT\n\n"
            )

    if not investments['roi'] and not investments['staking']:
        text += "📭 Aucun investissement actif.\n\n💡 Explorez nos plans ROI pour commencer à gagner!"

    keyboard = [
        [InlineKeyboardButton("🚀 Voir Plans ROI", callback_data="roi_plans")],
        [InlineKeyboardButton("🔙 Menu Principal", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_support_menu(update: Update, user):
    """Afficher le menu support"""
    query = update.callback_query

    keyboard = [
        [InlineKeyboardButton("💬 Chat Support", url="https://t.me/TtrustSupport")],
        [InlineKeyboardButton("📧 Email Support", callback_data="email_support")],
        [InlineKeyboardButton("❓ FAQ", callback_data="faq")],
        [InlineKeyboardButton("🔙 Menu Principal", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "📞 *Support Client TTRUST*\n\n"
        "🕐 **Disponible 24h/24, 7j/7**\n\n"
        "🔽 Choisissez votre mode de contact:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def show_user_profile(update: Update, user):
    """Afficher le profil utilisateur"""
    query = update.callback_query

    balance = ttrust_bot.get_user_balance(user['id'])
    investments = ttrust_bot.get_user_investments(user['id'])
    total_investments = len(investments['roi']) + len(investments['staking'])

    keyboard = [
        [InlineKeyboardButton("🔄 Actualiser", callback_data="profile")],
        [InlineKeyboardButton("🔙 Menu Principal", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    status_emoji = "✅" if user['kyc_status'] == 'approved' else "⏳" if user['kyc_status'] == 'pending' else "❌"

    await query.edit_message_text(
        f"👤 *Mon Profil*\n\n"
        f"📧 **Email:** {user['email']}\n"
        f"👤 **Nom:** {user['first_name']} {user['last_name']}\n"
        f"💰 **Solde:** {balance:.2f} USDT\n"
        f"📊 **Investissements:** {total_investments}\n"
        f"{status_emoji} **Statut KYC:** {user['kyc_status'].title()}\n"
        f"🎁 **Code parrainage:** `{user['referral_code']}`\n\n"
        f"📅 **Membre depuis:** {user['created_at'][:10]}",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer les messages texte selon l'étape du processus"""
    telegram_id = update.effective_user.id
    message_text = update.message.text.strip()

    # Vérifier si l'utilisateur est dans un processus
    if telegram_id not in ttrust_bot.user_sessions:
        await update.message.reply_text(
            "👋 Utilisez /start pour afficher le menu principal."
        )
        return

    session = ttrust_bot.user_sessions[telegram_id]
    step = session.get('step')

    # Processus de connexion
    if step == 'login_email':
        await handle_login_email(update, context)
    elif step == 'login_password':
        await handle_login_password(update, context)

    # Processus d'inscription
    elif step == 'register_email':
        await handle_register_email(update, context)
    elif step == 'register_password':
        await handle_register_password(update, context)
    elif step == 'register_firstname':
        await handle_register_firstname(update, context)
    elif step == 'register_lastname':
        await handle_register_lastname(update, context)

    # Processus de retrait
    elif step == 'withdraw_amount':
        await handle_withdraw_amount(update, context)
    elif step == 'withdraw_address':
        await handle_withdraw_address(update, context)

async def handle_login_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie de l'email lors de la connexion"""
    telegram_id = update.effective_user.id
    email = update.message.text.strip().lower()

    # Validation email simple
    if '@' not in email or '.' not in email:
        await update.message.reply_text(
            "❌ Adresse email invalide. Veuillez ressaisir:"
        )
        return

    # Sauvegarder l'email et passer à l'étape suivante
    ttrust_bot.user_sessions[telegram_id]['data']['email'] = email
    ttrust_bot.user_sessions[telegram_id]['step'] = 'login_password'

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "🔐 *Connexion à votre compte*\n\n"
        f"📧 **Email:** {email}\n\n"
        "🔑 **Étape 2/2:** Saisissez votre mot de passe\n\n"
        "👇 Tapez votre mot de passe ci-dessous:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def handle_login_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie du mot de passe lors de la connexion"""
    telegram_id = update.effective_user.id
    password = update.message.text.strip()

    session_data = ttrust_bot.user_sessions[telegram_id]['data']
    email = session_data['email']

    # Tenter la connexion
    result = ttrust_bot.login_user(telegram_id, email, password)

    # Nettoyer la session
    del ttrust_bot.user_sessions[telegram_id]

    if result['success']:
        await update.message.reply_text(
            f"✅ *Connexion réussie!*\n\n"
            f"👋 Bienvenue {result['user']['first_name']}!\n\n"
            "🎉 Utilisez /start pour accéder à votre tableau de bord.",
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        keyboard = [
            [InlineKeyboardButton("🔐 Réessayer", callback_data="login_start")],
            [InlineKeyboardButton("📝 Créer un compte", callback_data="register_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"❌ *Connexion échouée*\n\n"
            f"🔴 {result['error']}\n\n"
            "👇 Que souhaitez-vous faire?",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )

async def handle_register_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie de l'email lors de l'inscription"""
    telegram_id = update.effective_user.id
    email = update.message.text.strip().lower()

    # Validation email
    if '@' not in email or '.' not in email:
        await update.message.reply_text(
            "❌ Adresse email invalide. Veuillez ressaisir:"
        )
        return

    ttrust_bot.user_sessions[telegram_id]['data']['email'] = email
    ttrust_bot.user_sessions[telegram_id]['step'] = 'register_password'

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "📝 *Création de votre compte*\n\n"
        f"📧 **Email:** {email}\n\n"
        "🔑 **Étape 2/4:** Choisissez un mot de passe\n\n"
        "📋 **Critères:**\n"
        "• Minimum 6 caractères\n"
        "• Mélange lettres et chiffres recommandé\n\n"
        "👇 Tapez votre mot de passe:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def handle_register_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie du mot de passe lors de l'inscription"""
    telegram_id = update.effective_user.id
    password = update.message.text.strip()

    if len(password) < 6:
        await update.message.reply_text(
            "❌ Mot de passe trop court (minimum 6 caractères). Veuillez ressaisir:"
        )
        return

    ttrust_bot.user_sessions[telegram_id]['data']['password'] = password
    ttrust_bot.user_sessions[telegram_id]['step'] = 'register_firstname'

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "📝 *Création de votre compte*\n\n"
        "✅ Email et mot de passe enregistrés\n\n"
        "👤 **Étape 3/4:** Saisissez votre prénom\n\n"
        "👇 Tapez votre prénom:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def handle_register_firstname(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie du prénom lors de l'inscription"""
    telegram_id = update.effective_user.id
    firstname = update.message.text.strip()

    if len(firstname) < 2:
        await update.message.reply_text(
            "❌ Prénom trop court (minimum 2 caractères). Veuillez ressaisir:"
        )
        return

    ttrust_bot.user_sessions[telegram_id]['data']['firstname'] = firstname
    ttrust_bot.user_sessions[telegram_id]['step'] = 'register_lastname'

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "📝 *Création de votre compte*\n\n"
        f"👤 **Prénom:** {firstname}\n\n"
        "👥 **Étape 4/4:** Saisissez votre nom de famille\n\n"
        "👇 Tapez votre nom:",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

async def handle_register_lastname(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie du nom lors de l'inscription"""
    telegram_id = update.effective_user.id
    lastname = update.message.text.strip()

    if len(lastname) < 2:
        await update.message.reply_text(
            "❌ Nom trop court (minimum 2 caractères). Veuillez ressaisir:"
        )
        return

    session_data = ttrust_bot.user_sessions[telegram_id]['data']

    # Créer le compte
    result = ttrust_bot.register_user(
        telegram_id,
        session_data['email'],
        session_data['password'],
        session_data['firstname'],
        lastname
    )

    # Nettoyer la session
    del ttrust_bot.user_sessions[telegram_id]

    if result['success']:
        keyboard = [
            [InlineKeyboardButton("🎉 Accéder à mon compte", callback_data="start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "🎉 *Compte créé avec succès!*\n\n"
            f"👤 **{session_data['firstname']} {lastname}**\n"
            f"📧 **{session_data['email']}**\n\n"
            "✅ Votre compte Telegram est maintenant lié\n"
            "🎁 Bonus de bienvenue: 0 USDT\n\n"
            "👇 Accédez à votre tableau de bord:",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        keyboard = [
            [InlineKeyboardButton("🔄 Réessayer", callback_data="register_start")],
            [InlineKeyboardButton("🔐 Se connecter", callback_data="login_start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"❌ *Inscription échouée*\n\n"
            f"🔴 {result['error']}\n\n"
            "👇 Que souhaitez-vous faire?",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )

async def handle_withdraw_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie du montant de retrait"""
    telegram_id = update.effective_user.id
    amount_text = update.message.text.strip()

    try:
        amount = float(amount_text)
        session_data = ttrust_bot.user_sessions[telegram_id]['data']

        if amount < 10:
            await update.message.reply_text(
                "❌ Montant minimum: 10 USDT. Veuillez ressaisir:"
            )
            return

        if amount > session_data['balance']:
            await update.message.reply_text(
                f"❌ Montant supérieur à votre solde ({session_data['balance']:.2f} USDT). Veuillez ressaisir:"
            )
            return

        session_data['amount'] = amount
        ttrust_bot.user_sessions[telegram_id]['step'] = 'withdraw_address'

        method = session_data['method']
        if method == 'crypto':
            address_type = "adresse USDT (TRC20)"
            example = "TXxxx...xxxxx"
        else:
            address_type = "numéro Mobile Money"
            example = "+228 XX XX XX XX"

        keyboard = [
            [InlineKeyboardButton("❌ Annuler", callback_data="start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"💰 *Retrait de {amount:.2f} USDT*\n\n"
            f"🔽 **Étape 3/3:** Saisissez votre {address_type}\n\n"
            f"💡 *Exemple:* {example}\n\n"
            "👇 Tapez votre adresse de destination:",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )

    except ValueError:
        await update.message.reply_text(
            "❌ Montant invalide. Veuillez saisir un nombre (ex: 50.5):"
        )

async def handle_withdraw_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer la saisie de l'adresse de retrait"""
    telegram_id = update.effective_user.id
    address = update.message.text.strip()

    session_data = ttrust_bot.user_sessions[telegram_id]['data']

    # Validation de base de l'adresse
    if len(address) < 10:
        await update.message.reply_text(
            "❌ Adresse trop courte. Veuillez vérifier et ressaisir:"
        )
        return

    # Traitement du retrait (simulation)
    try:
        conn = ttrust_bot.get_db_connection()

        # Créer la transaction de retrait
        method = session_data['method']
        transaction_type = 'withdraw_mobile' if method == 'mobile' else 'withdraw'

        cursor = conn.execute('''
            INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
            VALUES (?, ?, ?, 'pending', ?)
        ''', (session_data['user_id'], transaction_type, session_data['amount'], address))

        # Déduire du solde utilisateur
        conn.execute('''
            UPDATE users SET balance = balance - ? WHERE id = ?
        ''', (session_data['amount'], session_data['user_id']))

        conn.commit()
        conn.close()

        # Nettoyer la session
        del ttrust_bot.user_sessions[telegram_id]

        method_text = "Mobile Money" if method == 'mobile' else "Crypto"

        keyboard = [
            [InlineKeyboardButton("💰 Mon Portefeuille", callback_data="wallet")],
            [InlineKeyboardButton("🏠 Menu Principal", callback_data="start")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ *Retrait {method_text} confirmé!*\n\n"
            f"💰 **Montant:** {session_data['amount']:.2f} USDT\n"
            f"📍 **Destination:** {address[:20]}...\n\n"
            f"⏱️ **Traitement:** {'24h maximum' if method == 'mobile' else '1-3 heures'}\n\n"
            "📧 Vous recevrez une confirmation par email.",
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN
        )

    except Exception as e:
        print(f"❌ Erreur retrait: {e}")
        await update.message.reply_text(
            "❌ Erreur lors du traitement. Contactez le support."
        )

# Gestionnaires de boutons spéciaux pour les retraits
async def handle_withdraw_method(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gérer le choix de méthode de retrait"""
    query = update.callback_query
    await query.answer()

    telegram_id = update.effective_user.id
    method = query.data.split('_')[1]  # withdraw_crypto ou withdraw_mobile

    if telegram_id not in ttrust_bot.user_sessions:
        await show_welcome_screen(update)
        return

    session_data = ttrust_bot.user_sessions[telegram_id]['data']
    session_data['method'] = method
    ttrust_bot.user_sessions[telegram_id]['step'] = 'withdraw_amount'

    method_text = "Mobile Money" if method == 'mobile' else "Crypto USDT (TRC20)"

    keyboard = [
        [InlineKeyboardButton("❌ Annuler", callback_data="start")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"💰 *Retrait via {method_text}*\n\n"
        f"💵 **Solde disponible:** {session_data['balance']:.2f} USDT\n\n"
        "💰 **Étape 2/3:** Saisissez le montant à retirer\n\n"
        "📋 **Critères:**\n"
        "• Minimum: 10 USDT\n"
        f"• Maximum: {session_data['balance']:.2f} USDT\n\n"
        "👇 Tapez le montant (ex: 50.5):",
        reply_markup=reply_markup,
        parse_mode=ParseMode.MARKDOWN
    )

def main():
    """Fonction principale"""
    try:
        print("=" * 50)
        print("🤖 DÉMARRAGE DU BOT TELEGRAM TTRUST")
        print("=" * 50)
        
        # Vérifier le token
        if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
            print("❌ ERREUR: Token bot invalide!")
            print("💡 Vérifiez le BOT_TOKEN dans telegram_bot.py")
            return
            
        print(f"🔍 Validation du token: {BOT_TOKEN[:20]}...")
        print("⏳ Démarrage du bot (validation en cours)...")
        
        # Tester la connexion à la base de données
        try:
            conn = sqlite3.connect(DATABASE)
            user_count = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
            conn.close()
            print(f"✅ Base de données connectée: {user_count} utilisateurs")
        except Exception as e:
            print(f"❌ Erreur base de données: {e}")
            return

        print("🔧 Création de l'application bot...")
        # Créer l'application
        application = Application.builder().token(BOT_TOKEN).build()

        print("📝 Ajout des gestionnaires de commandes...")
        # Ajouter les gestionnaires
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CallbackQueryHandler(handle_callback_query))
        application.add_handler(CallbackQueryHandler(handle_withdraw_method, pattern="^withdraw_(crypto|mobile)$"))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

        print("🚀 Démarrage du polling...")
        print("🤖 BOT TELEGRAM TTRUST DÉMARRÉ AVEC SUCCÈS!")
        print("📱 Prêt à recevoir des messages...")
        print("=" * 50)
        
        # Démarrer le bot avec validation intégrée
        try:
            application.run_polling(
                allowed_updates=Update.ALL_TYPES, 
                drop_pending_updates=True,
                close_loop=False
            )
        except Exception as polling_error:
            print(f"❌ Erreur de polling: {polling_error}")
            if "401" in str(polling_error) or "Unauthorized" in str(polling_error):
                print("🔑 Token invalide! Vérifiez votre token avec @BotFather")
            raise

    except KeyboardInterrupt:
        print("\n🛑 Arrêt du bot par l'utilisateur")
    except Exception as e:
        print("=" * 50)
        print(f"❌ ERREUR CRITIQUE DU BOT: {e}")
        print("🔍 Vérifiez:")
        print("  - Token bot valide")
        print("  - Connexion Internet") 
        print("  - Permissions bot")
        print("  - Modules python-telegram-bot installés")
        print("=" * 50)
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()