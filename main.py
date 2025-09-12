from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import datetime, timedelta
import hashlib
import secrets
import json
from functools import wraps
import threading
import time
import sqlite3
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

# Utilisation de SQLite pour la persistance
REPLIT_DB_AVAILABLE = False
print("✅ Utilisation de SQLite pour la persistance des données")

# Import du bot Telegram utilisateur uniquement
TELEGRAM_ENABLED = False
TELEGRAM_USER_BOT_ENABLED = False


app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

# Configuration PWA
@app.route('/static/sw.js')
def service_worker():
    return app.send_static_file('sw.js'), 200, {'Content-Type': 'application/javascript'}

@app.route('/static/manifest.json')
def manifest():
    return app.send_static_file('manifest.json'), 200, {'Content-Type': 'application/json'}

@app.route('/static/offline.html')
def offline():
    return app.send_static_file('offline.html')

# Configuration avec persistance
if REPLIT_DB_AVAILABLE:
    # Utiliser un répertoire persistant pour la base de données
    DATABASE = '/home/runner/.local/share/investment_platform.db'
    # S'assurer que le répertoire existe
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)
    print(f"📂 Base de données persistante: {DATABASE}")
else:
    DATABASE = 'investment_platform.db'

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Database initialization
def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            wallet_address TEXT,
            balance REAL DEFAULT 0.0,
            pending_balance REAL DEFAULT 0.0,
            kyc_status TEXT DEFAULT 'pending',
            referral_code TEXT UNIQUE,
            referred_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            two_fa_enabled BOOLEAN DEFAULT 0,
            two_fa_secret TEXT,
            telegram_id INTEGER UNIQUE,
            last_login TIMESTAMP,
            failed_login_attempts INTEGER DEFAULT 0,
            account_locked BOOLEAN DEFAULT 0,
            locked_until TIMESTAMP
        )
    ''')



    # User Investments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_investments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            plan_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_date TIMESTAMP,
            daily_profit REAL NOT NULL,
            total_earned REAL DEFAULT 0.0,
            is_active BOOLEAN DEFAULT 1,
            transaction_hash TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (plan_id) REFERENCES roi_plans (id)
        )
    ''')

    # Crowdfunding Projects table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            target_amount REAL NOT NULL,
            raised_amount REAL DEFAULT 0.0,
            expected_return REAL NOT NULL,
            duration_months INTEGER NOT NULL,
            min_investment REAL NOT NULL,
            max_investment REAL NOT NULL,
            status TEXT DEFAULT 'collecting',
            image_url TEXT,
            video_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            deadline TIMESTAMP
        )
    ''')

    # Project Investments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS project_investments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            investment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            transaction_hash TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (project_id) REFERENCES projects (id)
        )
    ''')

    # Transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT DEFAULT 'pending',
            transaction_hash TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # ROI Plans table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS roi_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            daily_rate REAL NOT NULL,
            min_amount REAL NOT NULL,
            max_amount REAL NOT NULL,
            duration_days INTEGER NOT NULL,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Notifications table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT NOT NULL,
            is_read BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Staking Plans table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS staking_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            duration_days INTEGER NOT NULL,
            annual_rate REAL NOT NULL,
            min_amount REAL NOT NULL,
            max_amount REAL NOT NULL,
            penalty_rate REAL DEFAULT 0.05,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # User Staking table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_staking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            plan_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_date TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            is_withdrawn BOOLEAN DEFAULT 0,
            total_earned REAL DEFAULT 0.0,
            transaction_hash TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (plan_id) REFERENCES staking_plans (id)
        )
    ''')

    # Support Tickets table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS support_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            status TEXT DEFAULT 'open',
            priority TEXT DEFAULT 'normal',
            category TEXT DEFAULT 'general',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            assigned_to TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Support Messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS support_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            is_admin BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ticket_id) REFERENCES support_tickets (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Security Logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS security_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Add missing columns to existing tables
    try:
        # Vérifier et ajouter les colonnes manquantes à transactions
        columns = cursor.execute("PRAGMA table_info(transactions)").fetchall()
        column_names = [column[1] for column in columns]

        if 'updated_at' not in column_names:
            # Ajouter la colonne sans valeur par défaut d'abord
            cursor.execute('ALTER TABLE transactions ADD COLUMN updated_at TIMESTAMP')
            # Puis mettre à jour les enregistrements existants avec la date actuelle
            cursor.execute('UPDATE transactions SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL')
            print("✅ Colonne updated_at ajoutée à la table transactions")
    except sqlite3.OperationalError as e:
        print(f"⚠️ Erreur ajout colonne updated_at: {e}")

    # Vérifier et ajouter les colonnes 2FA manquantes à users
    try:
        users_columns = cursor.execute("PRAGMA table_info(users)").fetchall()
        users_column_names = [column[1] for column in users_columns]

        if 'two_fa_enabled' not in users_column_names:
            cursor.execute('ALTER TABLE users ADD COLUMN two_fa_enabled BOOLEAN DEFAULT 0')
            print("✅ Colonne two_fa_enabled ajoutée à la table users")

        if 'two_fa_secret' not in users_column_names:
            cursor.execute('ALTER TABLE users ADD COLUMN two_fa_secret TEXT')
            print("✅ Colonne two_fa_secret ajoutée à la table users")

    except sqlite3.OperationalError as e:
        print(f"⚠️ Erreur ajout colonnes 2FA: {e}")

    # Insert default ROI plans
    if cursor.execute('SELECT COUNT(*) FROM roi_plans').fetchone()[0] == 0:
        default_plans = [
            ('Plan Starter', 'Plan d\'entrée pour débuter', 0.05, 100, 1000, 30, 1),
            ('Plan Standard', 'Plan standard avec rendement modéré', 0.08, 1000, 5000, 30, 1),
            ('Plan Premium', 'Plan premium avec rendement élevé', 0.12, 5000, 20000, 30, 1),
            ('Plan Ultra', 'Plan ultra avec rendement maximum', 0.20, 20000, 100000, 30, 1),
            ('Plan Turbo', 'Plan turbo avec rendement exceptionnel', 0.25, 50000, 500000, 30, 1)
        ]
        
        for plan in default_plans:
            cursor.execute('''
                INSERT INTO roi_plans (name, description, daily_rate, min_amount, max_amount, duration_days, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', plan)
        print("✅ Plans ROI par défaut créés")

    # Insert default staking plans
    if cursor.execute('SELECT COUNT(*) FROM staking_plans').fetchone()[0] == 0:
        default_staking_plans = [
            ('Staking 30 jours', 'Staking court terme', 30, 0.15, 1000, 100000, 0.05, 1),
            ('Staking 90 jours', 'Staking moyen terme', 90, 0.20, 5000, 500000, 0.03, 1),
            ('Staking 180 jours', 'Staking long terme', 180, 0.25, 10000, 1000000, 0.02, 1),
            ('Staking 365 jours', 'Staking annuel', 365, 0.30, 50000, 5000000, 0.01, 1)
        ]
        
        for plan in default_staking_plans:
            cursor.execute('''
                INSERT INTO staking_plans (name, description, duration_days, annual_rate, min_amount, max_amount, penalty_rate, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', plan)
        print("✅ Plans de staking par défaut créés")

    conn.commit()
    conn.close()

def backup_critical_data():
    """Sauvegarder les données critiques dans Replit DB"""
    if not REPLIT_DB_AVAILABLE:
        return

    try:
        conn = get_db_connection()

        # Sauvegarder TOUS les investissements ROI (actifs et terminés)
        all_investments = conn.execute('''
            SELECT * FROM user_investments ORDER BY start_date DESC
        ''').fetchall()

        investments_data = []
        for inv in all_investments:
            investments_data.append(dict(inv))

        replit_db['all_investments_history'] = json.dumps(investments_data, default=str)

        # Sauvegarder TOUS les investissements staking (actifs et terminés)
        all_staking = conn.execute('''
            SELECT * FROM user_staking ORDER BY start_date DESC
        ''').fetchall()

        staking_data = []
        for stake in all_staking:
            staking_data.append(dict(stake))

        replit_db['all_staking_history'] = json.dumps(staking_data, default=str)

        # Sauvegarder TOUS les investissements projets
        all_projects = conn.execute('''
            SELECT * FROM project_investments ORDER BY investment_date DESC
        ''').fetchall()

        projects_data = []
        for proj in all_projects:
            projects_data.append(dict(proj))

        replit_db['all_projects_history'] = json.dumps(projects_data, default=str)

        # Sauvegarder TOUTES les transactions
        all_transactions = conn.execute('''
            SELECT * FROM transactions ORDER BY created_at DESC
        ''').fetchall()

        transactions_data = []
        for trans in all_transactions:
            transactions_data.append(dict(trans))

        replit_db['all_transactions_history'] = json.dumps(transactions_data, default=str)

        # Sauvegarder les soldes utilisateurs
        users = conn.execute('SELECT id, email, balance, first_name, last_name FROM users').fetchall()
        users_data = []
        for user in users:
            users_data.append(dict(user))

        replit_db['user_balances'] = json.dumps(users_data, default=str)

        # Sauvegarder les plans pour restauration
        roi_plans = conn.execute('SELECT * FROM roi_plans').fetchall()
        roi_plans_data = []
        for plan in roi_plans:
            roi_plans_data.append(dict(plan))
        replit_db['roi_plans_backup'] = json.dumps(roi_plans_data, default=str)

        replit_db['last_backup'] = datetime.now().isoformat()
        conn.close()

        print("✅ Sauvegarde complète de l'historique effectuée")

    except Exception as e:
        print(f"❌ Erreur sauvegarde: {e}")

def restore_critical_data():
    """Restaurer les données critiques depuis Replit DB"""
    if not REPLIT_DB_AVAILABLE:
        return False

    try:
        # Vérifier s'il y a une sauvegarde disponible
        if 'last_backup' not in replit_db:
            return False

        conn = get_db_connection()

        print("🔄 Restauration de l'historique complet depuis la sauvegarde...")

        # Restaurer TOUS les investissements ROI
        if 'all_investments_history' in replit_db:
            investments_data = json.loads(replit_db['all_investments_history'])
            for inv in investments_data:
                try:
                    conn.execute('''
                        INSERT OR REPLACE INTO user_investments 
                        (id, user_id, plan_id, amount, start_date, end_date, daily_profit, total_earned, is_active, transaction_hash)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        inv.get('id'), inv.get('user_id'), inv.get('plan_id'), 
                        inv.get('amount'), inv.get('start_date'), inv.get('end_date'),
                        inv.get('daily_profit'), inv.get('total_earned', 0), 
                        inv.get('is_active', 1), inv.get('transaction_hash')
                    ))
                except Exception as e:
                    print(f"⚠️ Erreur restauration investissement {inv.get('id')}: {e}")

        # Restaurer TOUS les investissements staking
        if 'all_staking_history' in replit_db:
            staking_data = json.loads(replit_db['all_staking_history'])
            for stake in staking_data:
                try:
                    conn.execute('''
                        INSERT OR REPLACE INTO user_staking 
                        (id, user_id, plan_id, amount, start_date, end_date, is_active, is_withdrawn, total_earned, transaction_hash)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        stake.get('id'), stake.get('user_id'), stake.get('plan_id'),
                        stake.get('amount'), stake.get('start_date'), stake.get('end_date'),
                        stake.get('is_active', 1), stake.get('is_withdrawn', 0),
                        stake.get('total_earned', 0), stake.get('transaction_hash')
                    ))
                except Exception as e:
                    print(f"⚠️ Erreur restauration staking {stake.get('id')}: {e}")

        # Restaurer TOUS les investissements projets
        if 'all_projects_history' in replit_db:
            projects_data = json.loads(replit_db['all_projects_history'])
            for proj in projects_data:
                try:
                    conn.execute('''
                        INSERT OR REPLACE INTO project_investments 
                        (id, user_id, project_id, amount, investment_date, transaction_hash)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        proj.get('id'), proj.get('user_id'), proj.get('project_id'),
                        proj.get('amount'), proj.get('investment_date'), proj.get('transaction_hash')
                    ))
                except Exception as e:
                    print(f"⚠️ Erreur restauration projet {proj.get('id')}: {e}")

        # Restaurer TOUTES les transactions
        if 'all_transactions_history' in replit_db:
            transactions_data = json.loads(replit_db['all_transactions_history'])
            for trans in transactions_data:
                try:
                    conn.execute('''
                        INSERT OR REPLACE INTO transactions 
                        (id, user_id, type, amount, status, transaction_hash, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        trans.get('id'), trans.get('user_id'), trans.get('type'),
                        trans.get('amount'), trans.get('status'), trans.get('transaction_hash'),
                        trans.get('created_at'), trans.get('updated_at')
                    ))
                except Exception as e:
                    print(f"⚠️ Erreur restauration transaction {trans.get('id')}: {e}")

        # Restaurer les soldes utilisateurs
        if 'user_balances' in replit_db:
            users_data = json.loads(replit_db['user_balances'])
            for user in users_data:
                try:
                    conn.execute('''
                        UPDATE users SET balance = ? WHERE id = ?
                    ''', (user.get('balance', 0), user.get('id')))
                except Exception as e:
                    print(f"⚠️ Erreur restauration solde utilisateur {user.get('id')}: {e}")

        conn.commit()
        conn.close()

        last_backup = replit_db.get('last_backup', 'Inconnue')
        print(f"✅ Historique complet restauré depuis la sauvegarde du {last_backup}")
        return True

    except Exception as e:
        print(f"❌ Erreur restauration: {e}")
        return False

    # Transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT DEFAULT 'pending',
            transaction_hash TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Add missing columns to existing tables
    try:
        # Vérifier et ajouter les colonnes manquantes à transactions
        columns = cursor.execute("PRAGMA table_info(transactions)").fetchall()
        column_names = [column[1] for column in columns]

        if 'updated_at' not in column_names:
            # Ajouter la colonne sans valeur par défaut d'abord
            cursor.execute('ALTER TABLE transactions ADD COLUMN updated_at TIMESTAMP')
            # Puis mettre à jour les enregistrements existants avec la date actuelle
            cursor.execute('UPDATE transactions SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL')
            print("✅ Colonne updated_at ajoutée à la table transactions")
    except sqlite3.OperationalError as e:
        print(f"⚠️ Erreur ajout colonne updated_at: {e}")

    # Vérifier et ajouter les colonnes 2FA manquantes à users
    try:
        users_columns = cursor.execute("PRAGMA table_info(users)").fetchall()
        users_column_names = [column[1] for column in users_columns]

        if 'two_fa_enabled' not in users_column_names:
            cursor.execute('ALTER TABLE users ADD COLUMN two_fa_enabled BOOLEAN DEFAULT 0')
            print("✅ Colonne two_fa_enabled ajoutée à la table users")

        if 'two_fa_secret' not in users_column_names:
            cursor.execute('ALTER TABLE users ADD COLUMN two_fa_secret TEXT')
            print("✅ Colonne two_fa_secret ajoutée à la table users")

    except sqlite3.OperationalError as e:
        print(f"⚠️ Erreur ajout colonnes 2FA: {e}")

    # Notifications table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT NOT NULL,
            is_read BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Staking Plans table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS staking_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            duration_days INTEGER NOT NULL,
            annual_rate REAL NOT NULL,
            min_amount REAL NOT NULL,
            max_amount REAL NOT NULL,
            penalty_rate REAL DEFAULT 0.05,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # User Staking table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_staking (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            plan_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_date TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            is_withdrawn BOOLEAN DEFAULT 0,
            total_earned REAL DEFAULT 0.0,
            transaction_hash TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (plan_id) REFERENCES staking_plans (id)
        )
    ''')

    # Support Tickets table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS support_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            status TEXT DEFAULT 'open',
            priority TEXT DEFAULT 'normal',
            category TEXT DEFAULT 'general',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            assigned_to TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Support Messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS support_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            user_id INTEGER,
            message TEXT NOT NULL,
            is_admin BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ticket_id) REFERENCES support_tickets (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # FAQ table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS faq (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Security Logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS security_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Insert default FAQ entries
    cursor.execute('''
        INSERT OR IGNORE INTO faq (question, answer, category) VALUES 
        ('Comment déposer des fonds ?', 'Rendez-vous dans votre portefeuille et cliquez sur "Déposer". Suivez les instructions pour transférer vos USDT.', 'wallet'),
        ('Quand puis-je retirer mes gains ?', 'Vos gains quotidiens sont disponibles immédiatement pour retrait. Le capital initial est libéré à la fin du plan.', 'investment'),
        ('Les investissements sont-ils sécurisés ?', 'Oui, nous utilisons des smart contracts et un système de sécurité multicouche pour protéger vos investissements.', 'security'),
        ('Comment fonctionne le parrainage ?', 'Partagez votre code de parrainage unique et recevez 5% sur tous les investissements de vos filleuls.', 'referral'),
        ('Quel est le montant minimum d investissement ?', 'Le montant minimum est de 20 USDT pour tous nos plans d investissement.', 'investment')
    ''')



    # ROI Plans table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS roi_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            daily_rate REAL NOT NULL,
            duration_days INTEGER NOT NULL,
            min_amount REAL NOT NULL,
            max_amount REAL NOT NULL,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Insert ultra-premium ROI plans (only if not exist)
    roi_count = cursor.execute('SELECT COUNT(*) as count FROM roi_plans').fetchone()['count']

    if roi_count == 0:
        cursor.execute('''
            INSERT INTO roi_plans (name, description, daily_rate, duration_days, min_amount, max_amount)
        VALUES 
        ('Rocket Launch', '🚀 Plan meteore ultra-rentable ! 50% quotidien pendant 3 jours.', 0.50, 3, 20, 2000),
        ('Mega Booster', '💥 Plan mega booster ! 40% quotidien pendant 5 jours.', 0.40, 5, 20, 3000),
        ('Super Express', '⚡ Plan super express ! 35% quotidien pendant 7 jours.', 0.35, 7, 20, 4000),
        ('Lightning Pro', '⚡ Plan lightning pro ! 30% quotidien pendant 10 jours.', 0.30, 10, 20, 5000),
        ('Turbo Flash', '🔥 Plan turbo flash ! 25% quotidien pendant 14 jours.', 0.25, 14, 20, 8000)
    ''')

    # Insert top 10 staking plans - Starting from 20 USDT (only if not exist)
    staking_count = cursor.execute('SELECT COUNT(*) as count FROM staking_plans').fetchone()['count']

    if staking_count == 0:
        cursor.execute('''
            INSERT INTO staking_plans (name, description, duration_days, annual_rate, min_amount, max_amount, penalty_rate)
        VALUES 
        ('Quick Stake', '⚡ Staking rapide 7 jours ! 8% annuel. Parfait pour tester le staking.', 7, 0.08, 20, 300, 0.02),
        ('Flex Stake', '🔄 Staking flexible 15 jours ! 12% annuel. Idéal pour débutants.', 15, 0.12, 20, 500, 0.03),
        ('Standard Stake', '📊 Staking standard 30 jours ! 18% annuel. Notre choix populaire.', 30, 0.18, 20, 1000, 0.04),
        ('Power Stake', '💪 Staking puissant 45 jours ! 22% annuel. Excellent rendement.', 45, 0.22, 20, 2000, 0.05),
        ('Premium Stake', '💎 Staking premium 60 jours ! 28% annuel. Pour investisseurs sérieux.', 60, 0.28, 20, 3000, 0.06),
        ('Elite Stake', '🏆 Staking elite 90 jours ! 35% annuel. Performance exceptionnelle.', 90, 0.35, 20, 5000, 0.07),
        ('Master Stake', '👑 Staking master 120 jours ! 42% annuel. Retour impressionnant.', 120, 0.42, 20, 8000, 0.08),
        ('Royal Stake', '🎖️ Staking royal 150 jours ! 50% annuel. Rendement royal.', 150, 0.50, 20, 12000, 0.09),
        ('Supreme Stake', '⭐ Staking suprême 180 jours ! 60% annuel. Le top du staking.', 180, 0.60, 20, 20000, 0.10),
        ('Ultimate Stake', '🚀 Staking ultimate 365 jours ! 80% annuel. Performance ultime.', 365, 0.80, 20, 50000, 0.12)
    ''')

    # Insert top 10 projects - Starting from 20 USDT (only if not exist)
    projects_count = cursor.execute('SELECT COUNT(*) as count FROM projects').fetchone()['count']

    if projects_count == 0:
        cursor.execute('''
            INSERT INTO projects (title, description, category, target_amount, expected_return, duration_months, min_investment, max_investment, deadline)
        VALUES 
        ('Crypto Mining Farm', '⛏️ Ferme de minage crypto moderne ! 15% de retour en 6 mois.', 'Mining', 10000, 0.15, 6, 20, 1000, datetime("now", "+30 days")),
        ('E-commerce Platform', '🛒 Plateforme e-commerce innovante ! 18% de retour en 8 mois.', 'Tech', 15000, 0.18, 8, 20, 1500, datetime("now", "+45 days")),
        ('Green Energy Solar', '☀️ Énergie solaire verte ! 20% de retour en 12 mois.', 'Énergie', 25000, 0.20, 12, 20, 2500, datetime("now", "+60 days")),
        ('FinTech Startup', '💳 Startup fintech prometteuse ! 22% de retour en 10 mois.', 'Finance', 20000, 0.22, 10, 20, 2000, datetime("now", "+40 days")),
        ('Real Estate Fund', '🏠 Fonds immobilier diversifié ! 25% de retour en 18 mois.', 'Immobilier', 50000, 0.25, 18, 20, 5000, datetime("now", "+75 days")),
        ('AI Tech Company', '🤖 Entreprise tech IA ! 28% de retour en 14 mois.', 'Intelligence Artificielle', 35000, 0.28, 14, 20, 3500, datetime("now", "+50 days")),
        ('Renewable Energy', '🌱 Énergies renouvelables ! 30% de retour en 20 mois.', 'Écologie', 40000, 0.30, 20, 20, 4000, datetime("now", "+65 days")),
        ('Biotech Innovation', '🧬 Innovation biotechnologique ! 35% de retour en 24 mois.', 'Biotechnologie', 60000, 0.35, 24, 20, 6000, datetime("now", "+80 days")),
        ('Space Technology', '🚀 Technologie spatiale ! 40% de retour en 30 mois.', 'Espace', 80000, 0.40, 30, 20, 8000, datetime("now", "+90 days")),
        ('Quantum Computing', '⚛️ Informatique quantique ! 50% de retour en 36 mois.', 'Quantique', 100000, 0.50, 36, 20, 10000, datetime("now", "+120 days"))
    ''')

    conn.commit()
    conn.close()

# État global pour l'activation admin
ADMIN_ACCESS_ENABLED = False
ADMIN_ACCESS_EXPIRY = None

# Authentication decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Admin decorator avec vérification d'activation
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        global ADMIN_ACCESS_ENABLED, ADMIN_ACCESS_EXPIRY

        # Vérifier si l'accès admin est expiré
        if ADMIN_ACCESS_EXPIRY and datetime.now() > ADMIN_ACCESS_EXPIRY:
            ADMIN_ACCESS_ENABLED = False
            ADMIN_ACCESS_EXPIRY = None

        if 'user_id' not in session or session.get('is_admin') != True:
            flash('Accès refusé. Privilèges administrateur requis.', 'error')
            return redirect(url_for('dashboard'))

        if not ADMIN_ACCESS_ENABLED:
            flash('Accès administrateur désactivé. Activez d\'abord l\'accès avec la commande appropriée.', 'warning')
            return redirect(url_for('admin_activation_required'))

        return f(*args, **kwargs)
    return decorated_function

def enable_admin_access(duration_minutes=30):
    """Active l'accès admin pour une durée limitée"""
    global ADMIN_ACCESS_ENABLED, ADMIN_ACCESS_EXPIRY
    ADMIN_ACCESS_ENABLED = True
    ADMIN_ACCESS_EXPIRY = datetime.now() + timedelta(minutes=duration_minutes)
    print(f"🔓 Accès admin activé pour {duration_minutes} minutes jusqu'à {ADMIN_ACCESS_EXPIRY.strftime('%H:%M:%S')}")

def disable_admin_access():
    """Désactive immédiatement l'accès admin"""
    global ADMIN_ACCESS_ENABLED, ADMIN_ACCESS_EXPIRY
    ADMIN_ACCESS_ENABLED = False
    ADMIN_ACCESS_EXPIRY = None
    print("🔒 Accès admin désactivé")

def get_admin_status():
    """Retourne le statut de l'accès admin"""
    global ADMIN_ACCESS_ENABLED, ADMIN_ACCESS_EXPIRY

    if ADMIN_ACCESS_EXPIRY and datetime.now() > ADMIN_ACCESS_EXPIRY:
        ADMIN_ACCESS_ENABLED = False
        ADMIN_ACCESS_EXPIRY = None

    return {
        'enabled': ADMIN_ACCESS_ENABLED,
        'expiry': ADMIN_ACCESS_EXPIRY,
        'remaining_minutes': (ADMIN_ACCESS_EXPIRY - datetime.now()).total_seconds() / 60 if ADMIN_ACCESS_EXPIRY else 0
    }

# Utility functions
def get_db_connection():
    import time
    max_retries = 3  # Reduced retries for better performance
    
    for attempt in range(max_retries):
        try:
            conn = sqlite3.connect(DATABASE, timeout=10.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            
            # Optimize database settings in a single transaction for better performance
            conn.execute('BEGIN IMMEDIATE')
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA busy_timeout=10000')  # Reduced timeout
            conn.execute('PRAGMA synchronous=NORMAL')
            conn.execute('PRAGMA cache_size=20000')     # Increased cache
            conn.execute('PRAGMA temp_store=memory')
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA optimize')  # Optimize the database
            conn.commit()
            
            return conn
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e) and attempt < max_retries - 1:
                time.sleep(0.05 * (attempt + 1))  # Shorter backoff
                continue
            else:
                print(f"❌ Database connection failed after {max_retries} attempts: {e}")
                # Return a minimal working connection
                try:
                    conn = sqlite3.connect(DATABASE, timeout=5.0)
                    conn.row_factory = sqlite3.Row
                    return conn
                except:
                    raise e
        except Exception as e:
            print(f"❌ Unexpected database error: {e}")
            if attempt == max_retries - 1:
                raise e
            time.sleep(0.05)  # Shorter sleep
    return None

def generate_transaction_hash():
    return hashlib.sha256(f"{datetime.now().isoformat()}{secrets.token_hex(16)}".encode()).hexdigest()

def generate_referral_code():
    return secrets.token_urlsafe(8).upper()

def add_notification(user_id, title, message, type='info'):
    import time
    max_retries = 3
    for attempt in range(max_retries):
        try:
            conn = get_db_connection()
            conn.execute('''
                INSERT INTO notifications (user_id, title, message, type)
                VALUES (?, ?, ?, ?)
            ''', (user_id, title, message, type))
            conn.commit()
            conn.close()
            return
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e) and attempt < max_retries - 1:
                time.sleep(0.1 * (attempt + 1))  # Progressive backoff
                continue
            else:
                print(f"❌ Erreur ajout notification après {attempt + 1} tentatives: {e}")
                break
        except Exception as e:
            print(f"❌ Erreur ajout notification: {e}")
            break

# Scheduled tasks
def calculate_daily_profits():
    # Sauvegarder les données importantes si Replit DB est disponible
    if REPLIT_DB_AVAILABLE:
        backup_critical_data()

    conn = get_db_connection()

    # Récupérer les investissements ROI actifs
    active_investments = conn.execute('''
        SELECT ui.*, rp.name as plan_name, rp.daily_rate
        FROM user_investments ui
        LEFT JOIN roi_plans rp ON ui.plan_id = rp.id
        WHERE ui.is_active = 1
        ORDER BY ui.start_date DESC
    ''').fetchall()

    print(f"🔄 Calcul des profits pour {len(active_investments)} investissements")

    # Traiter les investissements ROI classiques
    for investment in active_investments:
        try:
            # Vérifier si l'investissement est vraiment actif (pas expiré)
            from datetime import datetime
            if investment['end_date']:
                end_date = datetime.fromisoformat(investment['end_date'].replace('Z', ''))
                if datetime.now() > end_date:
                    # Marquer comme terminé
                    conn.execute('''
                        UPDATE user_investments 
                        SET is_active = 0 
                        WHERE id = ?
                    ''', (investment['id'],))

                    add_notification(
                        investment['user_id'],
                        'Plan d\'investissement terminé',
                        f'Votre plan {investment["plan_name"]} est arrivé à terme. Total gagné: {investment["total_earned"]:.2f} USDT',
                        'info'
                    )
                    continue

            # Calculate daily profit based on current amount and daily rate
            daily_profit = investment['amount'] * investment['daily_rate']

            if daily_profit > 0:
                print(f"💰 Ajout de {daily_profit:.2f} USDT pour l'utilisateur {investment['user_id']} - Plan: {investment['plan_name']}")

                # Update user balance
                conn.execute('''
                    UPDATE users 
                    SET balance = balance + ? 
                    WHERE id = ?
                ''', (daily_profit, investment['user_id']))

                # Update total earned
                current_earned = investment.get('total_earned', 0) or 0
                new_total_earned = current_earned + daily_profit
                conn.execute('''
                    UPDATE user_investments 
                    SET total_earned = ? 
                    WHERE id = ?
                ''', (new_total_earned, investment['id']))

                # Add transaction record
                conn.execute('''
                    INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
                    VALUES (?, 'daily_profit', ?, 'completed', ?)
                ''', (investment['user_id'], daily_profit, generate_transaction_hash()))

                # Add notification
                add_notification(
                    investment['user_id'],
                    'Profit journalier reçu',
                    f'Vous avez reçu {daily_profit:.2f} USDT de votre plan {investment["plan_name"]}',
                    'success'
                )

        except Exception as e:
            print(f"❌ Erreur calcul profit pour investissement {investment['id']}: {e}")
            continue

    conn.commit()
    conn.close()
    print("✅ Calcul des profits quotidiens terminé")

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/health')
def health_check():
    """Route de vérification de santé"""
    return {'status': 'OK', 'message': 'Application fonctionne correctement'}

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            # Récupérer les données
            data = request.get_json() if request.is_json else request.form
            print(f"DEBUG: Données d'inscription reçues: {data}")

            email = data.get('email', '').strip().lower()
            password = data.get('password', '')
            first_name = data.get('first_name', '').strip()
            last_name = data.get('last_name', '').strip()
            referral_code = data.get('referral_code', '').strip()

            # Validations
            if not all([email, password, first_name, last_name]):
                return jsonify({'error': 'Tous les champs obligatoires sont requis'}), 400

            if len(password) < 6:
                return jsonify({'error': 'Le mot de passe doit contenir au moins 6 caractères'}), 400

            if len(first_name) < 2 or len(last_name) < 2:
                return jsonify({'error': 'Le prénom et nom doivent contenir au moins 2 caractères'}), 400

            # Validation email simple
            import re
            email_regex = r'^[^\s@]+@[^\s@]+\.[^\s@]+$'
            if not re.match(email_regex, email):
                return jsonify({'error': 'Adresse email invalide'}), 400

            conn = get_db_connection()
            if not conn:
                return jsonify({'error': 'Erreur de base de données'}), 500

            try:
                # Vérifier si l'utilisateur existe déjà
                existing_user = conn.execute('SELECT id FROM users WHERE LOWER(email) = ?', (email,)).fetchone()
                if existing_user:
                    conn.close()
                    return jsonify({'error': 'Cette adresse email est déjà utilisée'}), 400

                # Vérifier le code de parrainage s'il est fourni
                referrer_id = None
                if referral_code:
                    referrer = conn.execute('SELECT id FROM users WHERE referral_code = ?', (referral_code,)).fetchone()
                    if not referrer:
                        conn.close()
                        return jsonify({'error': 'Code de parrainage invalide'}), 400
                    referrer_id = referrer['id']

                # Créer le nouveau compte
                password_hash = generate_password_hash(password)
                user_referral_code = generate_referral_code()

                cursor = conn.execute('''
                    INSERT INTO users (email, password_hash, first_name, last_name, referral_code, referred_by, balance, kyc_status)
                    VALUES (?, ?, ?, ?, ?, ?, 0.0, 'pending')
                ''', (email, password_hash, first_name, last_name, user_referral_code, referral_code))

                user_id = cursor.lastrowid
                conn.commit()

                print(f"✅ Nouveau compte créé: ID {user_id}, Email: {email}")

                # Ajouter notification de bienvenue
                add_notification(
                    user_id,
                    'Bienvenue sur Ttrust! 🎉',
                    'Votre compte a été créé avec succès. Explorez nos plans d\'investissement et commencez à gagner dès maintenant!',
                    'success'
                )

                # Bonus de parrainage si applicable
                if referrer_id:
                    try:
                        # Bonus de 5 USDT pour le parrain
                        conn.execute('UPDATE users SET balance = balance + 5.0 WHERE id = ?', (referrer_id,))
                        
                        # Notification au parrain
                        add_notification(
                            referrer_id,
                            'Bonus de parrainage! 💰',
                            f'Vous avez reçu 5 USDT pour avoir parrainé {first_name} {last_name}',
                            'success'
                        )
                        
                        # Transaction pour le bonus
                        conn.execute('''
                            INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
                            VALUES (?, 'referral_bonus', 5.0, 'completed', ?)
                        ''', (referrer_id, generate_transaction_hash()))
                        
                        conn.commit()
                        print(f"✅ Bonus de parrainage accordé à l'utilisateur {referrer_id}")
                        
                    except Exception as e:
                        print(f"⚠️ Erreur bonus parrainage: {e}")
                        # Ne pas faire échouer l'inscription pour ça

                conn.close()

                # Connexion automatique
                session['user_id'] = user_id
                session['email'] = email
                session['first_name'] = first_name
                session['last_name'] = last_name
                session['is_admin'] = False

                # Log de sécurité
                log_security_action(user_id, 'account_created', f'Nouveau compte créé depuis {request.remote_addr}')

                return jsonify({
                    'success': True, 
                    'message': 'Compte créé avec succès!',
                    'redirect': url_for('dashboard')
                })

            except Exception as e:
                conn.rollback()
                conn.close()
                print(f"❌ Erreur lors de l'insertion: {e}")
                return jsonify({'error': f'Erreur lors de la création du compte: {str(e)}'}), 500

        except Exception as e:
            print(f"❌ Erreur générale inscription: {e}")
            return jsonify({'error': 'Erreur serveur lors de l\'inscription'}), 500

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            data = request.get_json() if request.is_json else request.form

            email = data.get('email', '').strip().lower()
            password = data.get('password', '')

            if not email or not password:
                return jsonify({'error': 'Email et mot de passe requis'}), 400

            if len(password) < 6:
                return jsonify({'error': 'Mot de passe trop court'}), 400

            conn = get_db_connection()
            if not conn:
                return jsonify({'error': 'Erreur de base de données'}), 500

            try:
                user = conn.execute('SELECT * FROM users WHERE LOWER(email) = ?', (email,)).fetchone()
            except Exception as e:
                print(f"❌ Erreur requête utilisateur: {e}")
                return jsonify({'error': 'Erreur lors de la connexion'}), 500
            finally:
                conn.close()

            if user and check_password_hash(user['password_hash'], password):
                session['user_id'] = user['id']
                session['email'] = user['email']
                session['first_name'] = user['first_name']

                # Liste blanche des administrateurs autorisés
                ADMIN_EMAILS = [
                    'admin@ttrust.com',
                    'support@ttrust.com',
                    'security@ttrust.com',
                    'a@gmail.com'
                ]

                # Vérification admin sécurisée
                is_potential_admin = email in ADMIN_EMAILS
                session['is_admin'] = False  # Toujours False par défaut
                session['is_potential_admin'] = is_potential_admin

                # Log de connexion admin potentiel
                if is_potential_admin:
                    try:
                        log_security_action(user['id'], 'potential_admin_login', f'Connexion admin potentiel depuis {request.remote_addr}')
                    except:
                        pass  # Don't fail login if logging fails

                # Log de connexion normale
                try:
                    log_security_action(user['id'], 'user_login', f'Connexion réussie depuis {request.remote_addr}')
                except:
                    pass

                return jsonify({'success': True, 'redirect': url_for('dashboard')})

            # Log failed login attempt
            try:
                if user:
                    log_security_action(user['id'], 'login_failed', f'Tentative de connexion échouée depuis {request.remote_addr}')
            except:
                pass

            return jsonify({'error': 'Email ou mot de passe incorrect'}), 401

        except Exception as e:
            print(f"❌ Erreur lors de la connexion: {e}")
            return jsonify({'error': 'Erreur serveur lors de la connexion'}), 500

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()

    # Get user info
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    # Get active investments (sans les plans ROI)
    investments = []

    # Get project investments
    project_investments = conn.execute('''
        SELECT pi.*, p.title, p.status, p.expected_return
        FROM project_investments pi
        JOIN projects p ON pi.project_id = p.id
        WHERE pi.user_id = ?
        ORDER BY pi.investment_date DESC
    ''', (session['user_id'],)).fetchall()

    # Get notifications
    notifications_raw = conn.execute('''
        SELECT * FROM notifications 
        WHERE user_id = ? AND is_read = 0
        ORDER BY created_at DESC
        LIMIT 5
    ''', (session['user_id'],)).fetchall()

    # Convert notifications to dict and parse datetime safely
    notifications = []
    for notif in notifications_raw:
        notif_dict = dict(notif)
        try:
            if notif_dict.get('created_at'):
                if isinstance(notif_dict['created_at'], str):
                    # Remove timezone suffix if present and parse
                    date_str = notif_dict['created_at'].replace('Z', '').replace('+00:00', '')
                    notif_dict['created_at'] = datetime.fromisoformat(date_str)
                elif hasattr(notif_dict['created_at'], 'strftime'):
                    # Already a datetime object
                    pass
                else:
                    notif_dict['created_at'] = datetime.now()
            else:
                notif_dict['created_at'] = datetime.now()
        except Exception as e:
            print(f"⚠️ Erreur parsing date notification: {e}")
            notif_dict['created_at'] = datetime.now()
        notifications.append(notif_dict)

    conn.close()

    # Debug info
    print(f"DEBUG: User {session['user_id']} has {len(investments)} active investments")
    for inv in investments:
        print(f"DEBUG: Investment {inv['id']}: {inv['plan_name']}, amount: {inv['amount']}, active: {inv['is_active']}")

    return render_template('dashboard_modern.html', 
                         user=user, 
                         investments=investments, 
                         project_investments=project_investments,
                         notifications=notifications)





@app.route('/ultra-plans')
@login_required
def ultra_plans():
    """Page dédiée aux plans turbo (20%+ quotidien)"""
    conn = get_db_connection()

    # Récupérer seulement les plans ultra-rentables (20%+ quotidien)
    ultra_plans = conn.execute('''
        SELECT * FROM roi_plans 
        WHERE is_active = 1 AND daily_rate >= 0.20
        ORDER BY daily_rate DESC, duration_days ASC
    ''').fetchall()

    conn.close()

    return render_template('ultra_plans_modern.html', ultra_plans=ultra_plans)

@app.route('/invest-roi', methods=['POST'])
@login_required
def invest_roi():
    """Investir dans un plan ROI turbo"""
    data = request.get_json()
    plan_id = data.get('plan_id')
    amount = float(data.get('amount', 0))

    conn = get_db_connection()

    # Récupérer les détails du plan
    plan = conn.execute('SELECT * FROM roi_plans WHERE id = ?', (plan_id,)).fetchone()
    if not plan:
        conn.close()
        return jsonify({'error': 'Plan non trouvé'}), 404

    # Vérifier les limites de montant
    if amount < plan['min_amount'] or amount > plan['max_amount']:
        conn.close()
        return jsonify({'error': f'Montant doit être entre {plan["min_amount"]} et {plan["max_amount"]} USDT'}), 400

    # Vérifier le solde utilisateur avec verrouillage pour éviter les race conditions
    try:
        conn.execute('BEGIN IMMEDIATE')
        
        user = conn.execute('SELECT balance FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        if user['balance'] < amount:
            conn.rollback()
            conn.close()
            return jsonify({'error': 'Solde insuffisant'}), 400

        # Calculer les dates et profits
        start_date = datetime.now()
        end_date = start_date + timedelta(days=plan['duration_days'])
        daily_profit = amount * plan['daily_rate']

        # Créer l'investissement
        cursor = conn.execute('''
            INSERT INTO user_investments (user_id, plan_id, amount, start_date, end_date, daily_profit, transaction_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], plan_id, amount, start_date, end_date, daily_profit, generate_transaction_hash()))

        # Mettre à jour le solde utilisateur de manière atomique
        conn.execute('UPDATE users SET balance = balance - ? WHERE id = ? AND balance >= ?', 
                    (amount, session['user_id'], amount))
        
        # Vérifier que la mise à jour a réussi
        if conn.total_changes == 0:
            conn.rollback()
            conn.close()
            return jsonify({'error': 'Solde insuffisant'}), 400

        # Ajouter transaction
        conn.execute('''
            INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
            VALUES (?, 'roi_investment', ?, 'completed', ?)
        ''', (session['user_id'], amount, generate_transaction_hash()))
        
    except Exception as e:
        conn.rollback()
        raise e

    conn.commit()
    conn.close()

    # Ajouter notification
    add_notification(
        session['user_id'],
        'Investissement turbo activé',
        f'Votre investissement de {amount} USDT dans {plan["name"]} a été activé avec succès!',
        'success'
    )

    return jsonify({'success': True, 'message': f'Investissement dans {plan["name"]} réalisé avec succès!'})



@app.route('/investment-history')
@login_required
def investment_history():
    """Page d'historique complet des investissements"""
    conn = get_db_connection()

    # Récupérer tous les investissements ROI de l'utilisateur
    roi_investments = conn.execute('''
        SELECT ui.*, rp.name as plan_name
        FROM user_investments ui
        LEFT JOIN roi_plans rp ON ui.plan_id = rp.id
        WHERE ui.user_id = ?
        ORDER BY ui.start_date DESC
    ''', (session['user_id'],)).fetchall()

    # Récupérer tous les investissements staking
    staking_investments = conn.execute('''
        SELECT us.*, sp.name as plan_name, sp.duration_days, sp.annual_rate
        FROM user_staking us
        LEFT JOIN staking_plans sp ON us.plan_id = sp.id
        WHERE us.user_id = ?
        ORDER BY us.start_date DESC
    ''', (session['user_id'],)).fetchall()

    # Récupérer les investissements dans les projets
    project_investments = conn.execute('''
        SELECT pi.*, p.title, p.status, p.expected_return
        FROM project_investments pi
        JOIN projects p ON pi.project_id = p.id
        WHERE pi.user_id = ?
        ORDER BY pi.investment_date DESC
    ''', (session['user_id'],)).fetchall()

    conn.close()

    # Calculer les statistiques globales
    total_invested = 0
    total_profits = 0
    active_count = 0
    completed_count = 0

    # Traiter les investissements ROI
    for inv in roi_investments:
        total_invested += inv['amount'] if inv['amount'] else 0
        total_profits += inv['total_earned'] if inv['total_earned'] else 0
        if inv['is_active']:
            active_count += 1
        else:
            completed_count += 1

    # Traiter les investissements staking
    for inv in staking_investments:
        total_invested += inv['amount'] if inv['amount'] else 0
        total_profits += inv['total_earned'] if inv['total_earned'] else 0
        if inv['is_active']:
            active_count += 1
        else:
            completed_count += 1

    # Traiter les investissements projets
    for proj in project_investments:
        total_invested += proj['amount'] if proj['amount'] else 0
        # Les projets sont considérés comme actifs
        active_count += 1

    # Créer un dictionnaire de statistiques
    stats = {
        'total_invested': total_invested,
        'total_profits': total_profits,
        'active_count': active_count,
        'completed_count': completed_count,
        'total_count': len(roi_investments) + len(staking_investments) + len(project_investments)
    }

    # Combiner tous les investissements pour les filtres
    all_investments = []

    # Ajouter les investissements ROI
    for inv in roi_investments:
        all_investments.append({
            'id': inv['id'],
            'type': 'roi',
            'amount': inv['amount'],
            'total_earned': inv['total_earned'] if inv['total_earned'] else 0,
            'is_active': inv['is_active'],
            'start_date': inv['start_date']
        })

    # Ajouter les autres types d'investissements
    for inv in staking_investments:
        all_investments.append({
            'id': inv['id'],
            'type': 'staking',
            'amount': inv['amount'],
            'total_earned': inv['total_earned'] if inv['total_earned'] else 0,
            'is_active': inv['is_active'],
            'start_date': inv['start_date']
        })

    for proj in project_investments:
        all_investments.append({
            'id': proj['id'],
            'type': 'project',
            'amount': proj['amount'],
            'total_earned': 0,  # Les projets n'ont pas encore de gains
            'is_active': True,
            'start_date': proj['investment_date']
        })

    return render_template('investment_history.html',
                         roi_investments=roi_investments,
                         staking_investments=staking_investments,
                         project_investments=project_investments,
                         all_investments=all_investments,
                         stats=stats)

@app.route('/projects')
@login_required
def projects():
    conn = get_db_connection()
    projects = conn.execute('''
        SELECT *, 
               (raised_amount * 100.0 / target_amount) as progress_percent
        FROM projects 
        WHERE status = 'collecting' AND deadline > datetime('now')
        ORDER BY created_at DESC
    ''').fetchall()
    conn.close()

    return render_template('projects.html', projects=projects)

@app.route('/project/<int:project_id>')
@login_required
def project_detail(project_id):
    conn = get_db_connection()
    project = conn.execute('''
        SELECT *, 
               (raised_amount * 100.0 / target_amount) as progress_percent
        FROM projects 
        WHERE id = ?
    ''', (project_id,)).fetchone()

    if not project:
        flash('Projet non trouvé', 'error')
        return redirect(url_for('projects'))

    # Get project investments
    investments = conn.execute('''
        SELECT pi.*, u.first_name, u.last_name
        FROM project_investments pi
        JOIN users u ON pi.user_id = u.id
        WHERE pi.project_id = ?
        ORDER BY pi.investment_date DESC
    ''', (project_id,)).fetchall()

    conn.close()

    return render_template('project_detail.html', project=project, investments=investments)



@app.route('/invest-project', methods=['POST'])
@login_required
def invest_project():
    data = request.get_json()
    project_id = data.get('project_id')
    amount = float(data.get('amount', 0))

    conn = get_db_connection()

    # Get project details
    project = conn.execute('SELECT * FROM projects WHERE id = ?', (project_id,)).fetchone()
    if not project:
        return jsonify({'error': 'Projet non trouvé'}), 404

    # Check amount limits
    if amount < project['min_investment'] or amount > project['max_investment']:
        return jsonify({'error': f'Montant doit être entre {project["min_investment"]} et {project["max_investment"]} USDT'}), 400

    # Check user balance with locking to prevent race conditions
    try:
        conn.execute('BEGIN IMMEDIATE')
        
        user = conn.execute('SELECT balance FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        if user['balance'] < amount:
            conn.rollback()
            return jsonify({'error': 'Solde insuffisant'}), 400

        # Create investment
        conn.execute('''
            INSERT INTO project_investments (user_id, project_id, amount, transaction_hash)
            VALUES (?, ?, ?, ?)
        ''', (session['user_id'], project_id, amount, generate_transaction_hash()))

        # Update user balance and project raised amount atomically
        conn.execute('UPDATE users SET balance = balance - ? WHERE id = ? AND balance >= ?', 
                    (amount, session['user_id'], amount))
        
        # Vérifier que la mise à jour a réussi
        if conn.total_changes == 0:
            conn.rollback()
            return jsonify({'error': 'Solde insuffisant'}), 400
            
        conn.execute('UPDATE projects SET raised_amount = raised_amount + ? WHERE id = ?', (amount, project_id))

        # Add transaction record
        conn.execute('''
            INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
            VALUES (?, 'project_investment', ?, 'completed', ?)
        ''', (session['user_id'], amount, generate_transaction_hash()))
        
    except Exception as e:
        conn.rollback()
        raise e

    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': 'Investissement dans le projet réalisé avec succès!'})

@app.route('/profile')
@login_required
def profile():
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    # Get referral stats
    referrals = conn.execute('''
        SELECT COUNT(*) as count, COALESCE(SUM(balance), 0) as total_balance
        FROM users 
        WHERE referred_by = ?
    ''', (user['referral_code'],)).fetchone()

    # Get user balance for navbar
    user_balance = user['balance'] if user['balance'] else 0.0

    conn.close()

    return render_template('profile.html', user=user, referrals=referrals, user_balance=user_balance)

@app.route('/staking-plans')
@login_required
def staking_plans():
    conn = get_db_connection()
    plans = conn.execute('SELECT * FROM staking_plans WHERE is_active = 1').fetchall()
    conn.close()

    return render_template('staking_plans.html', plans=plans)

@app.route('/invest-staking', methods=['POST'])
@login_required
def invest_staking():
    data = request.get_json()
    plan_id = data.get('plan_id')
    amount = float(data.get('amount', 0))

    conn = get_db_connection()

    # Get plan details
    plan = conn.execute('SELECT * FROM staking_plans WHERE id = ?', (plan_id,)).fetchone()
    if not plan:
        return jsonify({'error': 'Plan de staking non trouvé'}), 404

    # Check amount limits
    if amount < plan['min_amount'] or amount > plan['max_amount']:
        return jsonify({'error': f'Montant doit être entre {plan["min_amount"]} et {plan["max_amount"]} USDT'}), 400

    # Check user balance with locking to prevent race conditions
    try:
        conn.execute('BEGIN IMMEDIATE')
        
        user = conn.execute('SELECT balance FROM users WHERE id = ?', (session['user_id'],)).fetchone()
        if user['balance'] < amount:
            conn.rollback()
            return jsonify({'error': 'Solde insuffisant'}), 400

        # Calculate dates
        start_date = datetime.now()
        end_date = start_date + timedelta(days=plan['duration_days'])

        # Create staking
        conn.execute('''
            INSERT INTO user_staking (user_id, plan_id, amount, start_date, end_date, transaction_hash)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], plan_id, amount, start_date, end_date, generate_transaction_hash()))

        # Update user balance atomically
        conn.execute('UPDATE users SET balance = balance - ? WHERE id = ? AND balance >= ?', 
                    (amount, session['user_id'], amount))
        
        # Vérifier que la mise à jour a réussi
        if conn.total_changes == 0:
            conn.rollback()
            return jsonify({'error': 'Solde insuffisant'}), 400
            
    except Exception as e:
        conn.rollback()
        raise e

    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': 'Staking activé avec succès!'})

@app.route('/deposit', methods=['POST'])
@login_required
def submit_deposit():
    """Soumettre une demande de dépôt"""
    data = request.get_json()
    amount = float(data.get('amount', 0))
    transaction_hash = data.get('transaction_hash', '')
    deposit_method = data.get('deposit_method', 'crypto')

    if not amount or not transaction_hash:
        return jsonify({'error': 'Montant et référence de transaction requis'}), 400

    if amount < 10:
        return jsonify({'error': 'Montant minimum de dépôt: 10 USDT'}), 400

    conn = get_db_connection()

    # Créer un type de transaction plus spécifique
    transaction_type = 'deposit_mobile' if deposit_method == 'mobile' else 'deposit_crypto'

    # Créer la transaction en attente
    cursor = conn.execute('''
        INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
        VALUES (?, ?, ?, 'pending', ?)
    ''', (session['user_id'], transaction_type, amount, transaction_hash))

    deposit_id = cursor.lastrowid
    conn.commit()
    conn.close()

    # Message personnalisé selon la méthode
    if deposit_method == 'mobile':
        method_text = 'Mobile Money Togo'
        admin_message = f'🚨 URGENT - Nouveau dépôt Mobile Money: {amount} USDT de {session.get("email", "Utilisateur")} - Ref: {transaction_hash}'
        user_message = f'Votre dépôt Mobile Money de {amount} USDT est en cours de validation express. ⚡ Traitement sous 10 minutes maximum.'
    else:
        method_text = 'Crypto USDT'
        admin_message = f'Nouveau dépôt crypto: {amount} USDT de {session.get("email", "Utilisateur")} - Hash: {transaction_hash[:16]}...'
        user_message = f'Votre dépôt crypto de {amount} USDT est en cours de vérification par notre équipe.'

    # Notification admin pour nouveau dépôt
    add_notification(
        1,  # ID admin par défaut
        f'Nouveau dépôt {method_text}',
        admin_message,
        'info'
    )

    # Ajouter une notification à l'utilisateur
    add_notification(
        session['user_id'],
        'Dépôt en cours de traitement',
        user_message,
        'info'
    )

    return jsonify({'success': True, 'message': f'Dépôt {method_text} soumis avec succès'})

@app.route('/withdraw', methods=['POST'])
def withdraw():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Non connecté'})

    conn = None
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'Données invalides'})

        amount = float(data.get('amount', 0))
        withdrawal_address = data.get('withdrawal_address', '').strip()
        withdrawal_method = data.get('withdrawal_method', 'crypto')

        if amount < 10:
            return jsonify({'success': False, 'error': 'Montant minimum: 10 USDT'})

        if amount > 100000:
            return jsonify({'success': False, 'error': 'Montant maximum: 100,000 USDT'})

        if not withdrawal_address:
            return jsonify({'success': False, 'error': 'Destination de retrait requise'})

        if len(withdrawal_address) < 5:
            return jsonify({'success': False, 'error': 'Adresse de retrait invalide'})

        # Vérifier le solde avec verrouillage pour éviter les race conditions
        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'error': 'Erreur de base de données'})

        try:
            # Utiliser une transaction avec verrouillage pour éviter les race conditions
            conn.execute('BEGIN IMMEDIATE')
            
            user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

            if not user:
                conn.rollback()
                return jsonify({'success': False, 'error': 'Utilisateur non trouvé'})

            current_balance = user['balance'] if user['balance'] else 0.0
            if current_balance < amount:
                conn.rollback()
                return jsonify({'success': False, 'error': f'Solde insuffisant. Disponible: {current_balance:.2f} USDT'})

            # Déduire le montant du solde de manière atomique
            conn.execute('UPDATE users SET balance = balance - ? WHERE id = ? AND balance >= ?', 
                        (amount, session['user_id'], amount))
            
            # Vérifier que la mise à jour a réussi
            if conn.total_changes == 0:
                conn.rollback()
                return jsonify({'success': False, 'error': f'Solde insuffisant. Disponible: {current_balance:.2f} USDT'})
            
            new_balance = current_balance - amount

            # Enregistrer la transaction avec la méthode
            transaction_type = 'withdraw_mobile' if withdrawal_method == 'mobile' else 'withdraw'
            cursor = conn.execute('''
                INSERT INTO transactions (user_id, type, amount, status, transaction_hash)
                VALUES (?, ?, ?, 'pending', ?)
            ''', (session['user_id'], transaction_type, amount, withdrawal_address))

            transaction_id = cursor.lastrowid
            conn.commit()
            
        except Exception as e:
            conn.rollback()
            raise e

        # Messages personnalisés selon la méthode
        if withdrawal_method == 'mobile':
            method_text = 'Mobile Money (Mixx by Yas)'
            admin_message = f'🚨 URGENT - Nouveau retrait Mobile Money: {amount} USDT vers {withdrawal_address} pour {session.get("email", "Utilisateur")}'
            user_message = f'Votre retrait Mobile Money de {amount} USDT sera traité sous 24h. Réception directe sur votre compte {withdrawal_address}.'
        else:
            method_text = 'Crypto USDT'
            admin_message = f'Nouveau retrait crypto: {amount} USDT vers {withdrawal_address[:20]}... pour {session.get("email", "Utilisateur")}'
            user_message = f'Votre retrait crypto de {amount} USDT est en cours de traitement. Transaction envoyée vers {withdrawal_address[:20]}...'

        # Notification pour l'admin
        try:
            add_notification(
                1,  # ID admin
                f'Nouveau retrait {method_text}',
                admin_message,
                'warning'
            )
        except Exception as e:
            print(f"⚠️ Erreur notification admin: {e}")

        # Log de sécurité
        try:
            log_security_action(session['user_id'], 'withdrawal_request', f'Demande de retrait: {amount} USDT vers {withdrawal_address[:10]}...')
        except Exception as e:
            print(f"⚠️ Erreur log sécurité: {e}")

        return jsonify({
            'success': True, 
            'message': user_message,
            'transaction_id': transaction_id,
            'new_balance': new_balance
        })

    except ValueError as e:
        if conn:
            conn.rollback()
        return jsonify({'success': False, 'error': 'Montant invalide'})
    except Exception as e:
        print(f"❌ Erreur retrait: {str(e)}")
        if conn:
            try:
                conn.rollback()
            except:
                pass
        return jsonify({'success': False, 'error': 'Erreur lors du retrait'})
    finally:
        if conn:
            try:
                conn.close()
            except:
                pass

# Support routes
@app.route('/support')
@login_required
def support():
    conn = get_db_connection()

    # Get user's tickets
    tickets = conn.execute('''
        SELECT st.*, 
               (SELECT COUNT(*) FROM support_messages sm WHERE sm.ticket_id = st.id) as message_count,
               (SELECT sm.created_at FROM support_messages sm WHERE sm.ticket_id = st.id ORDER BY sm.created_at DESC LIMIT 1) as last_message_at
        FROM support_tickets st
        WHERE st.user_id = ?
        ORDER BY st.created_at DESC
    ''', (session['user_id'],)).fetchall()

    # Get FAQ
    faq_items = conn.execute('''
        SELECT * FROM faq WHERE is_active = 1 ORDER BY category, id
    ''').fetchall()

    conn.close()

    return render_template('support.html', tickets=tickets, faq_items=faq_items)

@app.route('/support/ticket/<int:ticket_id>')
@login_required
def support_ticket(ticket_id):
    conn = get_db_connection()

    # Get ticket details
    ticket = conn.execute('''
        SELECT st.*, u.first_name, u.last_name, u.email
        FROM support_tickets st
        JOIN users u ON st.user_id = u.id
        WHERE st.id = ? AND st.user_id = ?
    ''', (ticket_id, session['user_id'])).fetchone()

    if not ticket:
        flash('Ticket non trouvé', 'error')
        return redirect(url_for('support'))

    # Get messages
    messages = conn.execute('''
        SELECT sm.*, u.first_name, u.last_name
        FROM support_messages sm
        LEFT JOIN users u ON sm.user_id = u.id
        WHERE sm.ticket_id = ?
        ORDER BY sm.created_at ASC
    ''', (ticket_id,)).fetchall()

    conn.close()

    return render_template('support_ticket.html', ticket=ticket, messages=messages)

@app.route('/support/create-ticket', methods=['POST'])
@login_required
def create_support_ticket():
    data = request.get_json()
    subject = data.get('subject', '').strip()
    message = data.get('message', '').strip()
    category = data.get('category', 'general')
    priority = data.get('priority', 'normal')

    # Informations supplémentaires optionnelles
    amount = data.get('amount', '')
    tx_hash = data.get('tx_hash', '')

    if not subject or not message:
        return jsonify({'error': 'Sujet et message requis'}), 400

    # Enrichir le message avec les informations supplémentaires
    enriched_message = message
    if amount or tx_hash:
        enriched_message += "\n\n--- Informations supplémentaires ---"
        if amount:
            enriched_message += f"\n💰 Montant concerné: {amount} USDT"
        if tx_hash:
            enriched_message += f"\n🔗 Hash de transaction: {tx_hash}"

    conn = get_db_connection()

    try:
        # Create ticket
        cursor = conn.execute('''
            INSERT INTO support_tickets (user_id, subject, category, priority)
            VALUES (?, ?, ?, ?)
        ''', (session['user_id'], subject, category, priority))

        ticket_id = cursor.lastrowid

        # Add first message
        conn.execute('''
            INSERT INTO support_messages (ticket_id, user_id, message, is_admin)
            VALUES (?, ?, ?, 0)
        ''', (ticket_id, session['user_id'], enriched_message))

        conn.commit()

        # Notification utilisateur
        add_notification(
            session['user_id'],
            'Ticket de support créé',
            f'Votre ticket #{ticket_id} a été créé avec succès. Notre équipe va vous répondre rapidement.',
            'success'
        )

        # Notification admin
        add_notification(
            1,  # Admin user ID
            'Nouveau ticket de support',
            f'Nouveau ticket #{ticket_id} - {category.upper()} - Priorité: {priority}',
            'info'
        )

        # Notifier l'admin via Telegram si disponible


        return jsonify({
            'success': True, 
            'ticket_id': ticket_id,
            'message': f'Ticket #{ticket_id} créé avec succès!'
        })

    except Exception as e:
        conn.rollback()
        print(f"Erreur création ticket: {e}")
        return jsonify({'error': 'Erreur lors de la création du ticket'}), 500
    finally:
        conn.close()

@app.route('/support/send-message', methods=['POST'])
@login_required
def send_support_message():
    data = request.get_json()
    ticket_id = data.get('ticket_id')
    message = data.get('message', '').strip()

    if not message:
        return jsonify({'error': 'Message requis'}), 400

    conn = get_db_connection()

    # Verify ticket belongs to user
    ticket = conn.execute('''
        SELECT id FROM support_tickets 
        WHERE id = ? AND user_id = ?
    ''', (ticket_id, session['user_id'])).fetchone()

    if not ticket:
        return jsonify({'error': 'Ticket non trouvé'}), 404

    # Add message
    conn.execute('''
        INSERT INTO support_messages (ticket_id, user_id, message, is_admin)
        VALUES (?, ?, ?, 0)
    ''', (ticket_id, session['user_id'], message))

    # Update ticket timestamp
    conn.execute('''
        UPDATE support_tickets 
        SET updated_at = CURRENT_TIMESTAMP, status = 'user_reply'
        WHERE id = ?
    ''', (ticket_id,))

    conn.commit()
    conn.close()

    return jsonify({'success': True})

@app.route('/support/get-messages/<int:ticket_id>')
@login_required
def get_support_messages(ticket_id):
    try:
        conn = get_db_connection()

        # Verify ticket belongs to user
        ticket = conn.execute('''
            SELECT id FROM support_tickets 
            WHERE id = ? AND user_id = ?
        ''', (ticket_id, session['user_id'])).fetchone()

        if not ticket:
            conn.close()
            return jsonify({'error': 'Ticket non trouvé'}), 404

        # Get messages
        messages = conn.execute('''
            SELECT sm.*, u.first_name, u.last_name
            FROM support_messages sm
            LEFT JOIN users u ON sm.user_id = u.id
            WHERE sm.ticket_id = ?
            ORDER BY sm.created_at ASC
        ''', (ticket_id,)).fetchall()

        conn.close()

        messages_list = []
        for msg in messages:
            # Gérer les valeurs NULL proprement
            first_name = msg['first_name'] if msg['first_name'] else ''
            last_name = msg['last_name'] if msg['last_name'] else ''

            sender_name = 'Support' if msg['is_admin'] else f"{first_name} {last_name}".strip()
            if not sender_name or sender_name.isspace():
                sender_name = 'Utilisateur'

            messages_list.append({
                'id': msg['id'],
                'message': msg['message'] if msg['message'] else '',
                'is_admin': bool(msg['is_admin']),
                'created_at': msg['created_at'] if msg['created_at'] else '',
                'sender_name': sender_name
            })

        return jsonify({
            'success': True,
            'messages': messages_list,
            'ticket_id': ticket_id
        })

    except Exception as e:
        print(f"Erreur get_support_messages: {e}")
        return jsonify({'error': 'Erreur serveur'}), 500

@app.route('/admin')
def admin_panel():
    """Panneau d'administration principal - ACCÈS LIBRE"""
    # Créer une session temporaire admin si elle n'existe pas
    if 'user_id' not in session:
        session['user_id'] = 1  # ID admin temporaire
        session['email'] = 'admin@temp.local'
        session['first_name'] = 'Admin'
        session['is_potential_admin'] = True
        session['is_admin'] = False

    # Vérifier si l'accès admin est activé
    admin_status = get_admin_status()
    if not admin_status['enabled'] or not session.get('is_admin'):
        return redirect(url_for('admin_activation_required'))

    # Accès admin confirmé - afficher le dashboard admin
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """Dashboard administrateur avec statistiques"""
    conn = get_db_connection()

    # Statistiques générales
    stats = {}
    stats['total_users'] = conn.execute('SELECT COUNT(*) as count FROM users').fetchone()['count']
    stats['total_investments'] = conn.execute('SELECT COALESCE(SUM(amount), 0) as total FROM user_investments').fetchone()['total']
    stats['total_projects'] = conn.execute('SELECT COUNT(*) as count FROM projects').fetchone()['count']
    stats['pending_kyc'] = conn.execute('SELECT COUNT(*) as count FROM users WHERE kyc_status = "pending"').fetchone()['count']

    # Transactions récentes
    transactions = conn.execute('''
        SELECT t.*, u.first_name, u.last_name, u.email
        FROM transactions t
        JOIN users u ON t.user_id = u.id
        ORDER BY t.created_at DESC
        LIMIT 10
    ''').fetchall()

    # Tickets de support ouverts
    try:
        stats['open_tickets'] = conn.execute('SELECT COUNT(*) as count FROM support_tickets WHERE status != "closed"').fetchone()['count']
    except:
        stats['open_tickets'] = 0

    conn.close()

    return render_template('admin_dashboard.html', stats=stats, transactions=transactions)

@app.route('/admin-activation-required')
def admin_activation_required():
    """Page d'activation admin requis - ACCÈS LIBRE"""
    # Créer une session temporaire admin si elle n'existe pas
    if 'user_id' not in session:
        session['user_id'] = 1  # ID admin temporaire
        session['email'] = 'admin@temp.local'
        session['first_name'] = 'Admin'
        session['is_potential_admin'] = True
        session['is_admin'] = False

    admin_status = get_admin_status()
    return render_template('admin_activation.html', admin_status=admin_status)

@app.route('/admin/activate', methods=['POST'])
def activate_admin_access():
    """Active l'accès admin avec code de sécurité - ACCÈS LIBRE"""
    # Créer une session temporaire admin si elle n'existe pas
    if 'user_id' not in session:
        session['user_id'] = 1  # ID admin temporaire
        session['email'] = 'admin@temp.local'
        session['first_name'] = 'Admin'
        session['is_potential_admin'] = True
        session['is_admin'] = False

    data = request.get_json()
    activation_code = data.get('activation_code')
    duration = int(data.get('duration', 30))  # Durée en minutes

    # Vérification sécurisée du code d'activation
    # Le code doit être généré de manière sécurisée et non prévisible
    import hashlib
    import os
    
    # Récupérer le secret admin depuis les variables d'environnement
    admin_secret = os.environ.get('ADMIN_SECRET', 'default_secret_change_me')
    
    # Générer un code basé sur le secret et la date/heure actuelle (changement toutes les heures)
    current_hour = datetime.now().strftime('%Y%m%d%H')
    expected_code = hashlib.sha256(f"{admin_secret}_{current_hour}".encode()).hexdigest()[:12].upper()
    
    # Vérifier le code d'activation
    if activation_code != expected_code:
        log_security_action(session['user_id'], 'admin_activation_failed', f'Tentative d\'activation admin avec code invalide depuis {request.remote_addr}')
        return jsonify({'error': 'Code d\'activation invalide'}), 401

    # Activer l'accès admin
    enable_admin_access(duration)
    session['is_admin'] = True
    session['admin_activated_at'] = datetime.now().isoformat()

    log_security_action(session['user_id'], 'admin_access_activated', f'Accès admin activé pour {duration} minutes')

    return jsonify({
        'success': True, 
        'message': f'Accès admin activé pour {duration} minutes',
        'expiry': ADMIN_ACCESS_EXPIRY.isoformat() if ADMIN_ACCESS_EXPIRY else None
    })

@app.route('/admin/deactivate', methods=['POST'])
def deactivate_admin_access():
    """Désactive immédiatement l'accès admin - ACCÈS LIBRE"""
    # Créer une session temporaire si elle n'existe pas
    if 'user_id' not in session:
        session['user_id'] = 1

    # Permettre la désactivation même si is_admin est False
    # car l'utilisateur peut vouloir désactiver un accès expiré

    disable_admin_access()
    session['is_admin'] = False

    log_security_action(session['user_id'], 'admin_access_deactivated', 'Accès admin désactivé manuellement')

    return jsonify({'success': True, 'message': 'Accès admin désactivé'})

@app.route('/admin/status')
def admin_status():
    """Retourne le statut de l'accès admin - ACCÈS LIBRE"""
    # Créer une session temporaire si elle n'existe pas
    if 'user_id' not in session:
        session['user_id'] = 1
        session['is_potential_admin'] = True
        session['is_admin'] = False

    status = get_admin_status()
    return jsonify({
        'is_potential_admin': session.get('is_potential_admin', True),
        'is_admin_active': session.get('is_admin', False),
        'access_enabled': status['enabled'],
        'expiry': status['expiry'].isoformat() if status['expiry'] else None,
        'remaining_minutes': round(status['remaining_minutes'], 1)
    })

# Commande console pour activer admin (pour les développeurs)
def admin_console_activate(duration=30):
    """Fonction console pour activer l'accès admin"""
    enable_admin_access(duration)
    return f"Accès admin activé pour {duration} minutes"

def admin_console_deactivate():
    """Fonction console pour désactiver l'accès admin"""
    disable_admin_access()
    return "Accès admin désactivé"

def admin_console_status():
    """Fonction console pour voir le statut admin"""
    status = get_admin_status()
    if status['enabled']:
        return f"Admin ACTIVÉ - Expire dans {status['remaining_minutes']:.1f} minutes ({status['expiry']})"
    else:
        return "Admin DÉSACTIVÉ"

def restore_user_investments(user_id, investments_data=None):
    """Restaurer les investissements d'un utilisateur"""
    conn = get_db_connection()

    if investments_data is None:
        # Données d'exemple pour restauration d'urgence
        investments_data = [
            {
                'plan_id': 1, 'amount': 100, 'days_remaining': 25,
                'daily_profit': 3.0, 'total_earned': 15.0
            },
            {
                'plan_id': 5, 'amount': 500, 'days_remaining': 35,
                'daily_profit': 60.0, 'total_earned': 150.0
            }
        ]

    try:
        for inv_data in investments_data:
            start_date = datetime.now() - timedelta(days=(30 - inv_data.get('days_remaining', 30)))
            end_date = datetime.now() + timedelta(days=inv_data.get('days_remaining', 30))

            conn.execute('''
                INSERT INTO user_investments (user_id, plan_id, amount, start_date, end_date, daily_profit, total_earned, is_active, transaction_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            ''', (
                user_id, 
                inv_data['plan_id'], 
                inv_data['amount'], 
                start_date, 
                end_date, 
                inv_data['daily_profit'], 
                inv_data.get('total_earned', 0),
                generate_transaction_hash()
            ))

        conn.commit()
        conn.close()

        # Notification
        add_notification(
            user_id,
            'Investissements restaurés',
            f'{len(investments_data)} investissement(s) ont été restaurés avec succès.',
            'success'
        )

        print(f"✅ {len(investments_data)} investissements restaurés pour l'utilisateur {user_id}")
        return True

    except Exception as e:
        conn.rollback()
        conn.close()
        print(f"❌ Erreur restauration investissements: {e}")
        return False

@app.route('/admin/transactions')
@admin_required
def admin_transactions():
    """Gestion des transactions (dépôts/retraits)"""
    conn = get_db_connection()

    # Récupérer toutes les transactions en attente
    pending_transactions = conn.execute('''
        SELECT t.*, u.first_name, u.last_name, u.email
        FROM transactions t
        JOIN users u ON t.user_id = u.id
        WHERE t.status = 'pending'
        ORDER BY t.created_at DESC
    ''').fetchall()

    conn.close()

    return render_template('admin_transactions.html', transactions=pending_transactions)

@app.route('/restore-from-backup', methods=['POST'])
@login_required
def restore_from_backup():
    """Restaurer manuellement depuis la sauvegarde"""
    try:
        if not REPLIT_DB_AVAILABLE:
            return jsonify({
                'error': 'Sauvegarde Replit non disponible'
            }), 400

        success = restore_critical_data()

        if success:
            return jsonify({
                'success': True,
                'message': 'Données restaurées depuis la sauvegarde!'
            })
        else:
            return jsonify({
                'error': 'Aucune sauvegarde disponible ou données déjà présentes'
            }), 400

    except Exception as e:
        return jsonify({
            'error': f'Erreur: {str(e)}'
        }), 500

@app.route('/force-backup', methods=['POST'])
@login_required
def force_backup():
    """Forcer une sauvegarde manuelle"""
    try:
        if not REPLIT_DB_AVAILABLE:
            return jsonify({
                'error': 'Sauvegarde Replit non disponible'
            }), 400

        backup_critical_data()

        return jsonify({
            'success': True,
            'message': 'Sauvegarde effectuée avec succès!'
        })

    except Exception as e:
        return jsonify({
            'error': f'Erreur: {str(e)}'
        }), 500


    conn.close()

    return render_template('admin_transactions.html', transactions=pending_transactions)

@app.route('/admin/approve-transaction/<int:transaction_id>', methods=['POST'])
@admin_required
def approve_transaction(transaction_id):
    """Approuver une transaction"""
    try:
        conn = get_db_connection()

        # Récupérer la transaction
        transaction = conn.execute('''
            SELECT t.*, u.email, u.first_name, u.balance
            FROM transactions t
            JOIN users u ON t.user_id = u.id
            WHERE t.id = ? AND t.status = 'pending'
        ''', (transaction_id,)).fetchone()

        if not transaction:
            conn.close()
            return jsonify({'error': 'Transaction non trouvée ou déjà traitée'}), 404

        # Validation des données
        if not transaction['amount'] or transaction['amount'] <= 0:
            conn.close()
            return jsonify({'error': 'Montant de transaction invalide'}), 400

        # Traiter selon le type de transaction
        if transaction['type'] == 'deposit':
            # Approuver le dépôt - créditer le compte
            new_balance = transaction['balance'] + transaction['amount']
            conn.execute('''
                UPDATE users 
                SET balance = ?
                WHERE id = ?
            ''', (new_balance, transaction['user_id']))

            # Message de notification pour dépôt
            notification_msg = f'Votre dépôt de {transaction["amount"]:.2f} USDT a été approuvé et crédité à votre compte. Nouveau solde: {new_balance:.2f} USDT'

        elif transaction['type'] == 'withdrawal':
            # Le montant a déjà été débité lors de la demande
            # Message de notification pour retrait
            notification_msg = f'Votre retrait de {transaction["amount"]:.2f} USDT a été traité avec succès et sera envoyé à votre adresse.'

        else:
            conn.close()
            return jsonify({'error': 'Type de transaction non supporté'}), 400

        # Marquer la transaction comme complétée avec updated_at
        conn.execute('''
            UPDATE transactions 
            SET status = 'completed', updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (transaction_id,))

        # Valider toutes les modifications
        conn.commit()
        conn.close()

        # Ajouter notification après fermeture de la connexion
        add_notification(
            transaction['user_id'],
            f'{transaction["type"].title()} approuvé ✅',
            notification_msg,
            'success'
        )

        # Log de sécurité
        log_security_action(
            session.get('user_id', 1), 
            f'{transaction["type"]}_approved', 
            f'{transaction["type"].title()} #{transaction_id} approuvé: {transaction["amount"]} USDT pour {transaction["email"]}'
        )

        print(f"✅ Transaction #{transaction_id} ({transaction['type']}) approuvée avec succès")

        return jsonify({
            'success': True, 
            'message': f'{transaction["type"].title()} #{transaction_id} approuvé avec succès'
        })

    except Exception as e:
        print(f"❌ Erreur lors de l'approbation: {e}")
        if 'conn' in locals():
            try:
                conn.rollback()
                conn.close()
            except:
                pass

        return jsonify({
            'error': f'Erreur lors de l\'approbation: {str(e)}'
        }), 500

@app.route('/admin/reject-transaction/<int:transaction_id>', methods=['POST'])
@admin_required
def reject_transaction(transaction_id):
    """Rejeter une transaction"""
    data = request.get_json()
    reason = data.get('reason', 'Transaction rejetée par l\'administrateur')

    conn = get_db_connection()

    try:
        # Récupérer la transaction
        transaction = conn.execute('''
            SELECT t.*, u.email, u.first_name
            FROM transactions t
            JOIN users u ON t.user_id = u.id
            WHERE t.id = ?
        ''', (transaction_id,)).fetchone()

        if not transaction:
            return jsonify({'error': 'Transaction non trouvée'}), 404

        if transaction['type'] == 'withdrawal':
            # Rembourser le montant au solde utilisateur
            conn.execute('''
                UPDATE users 
                SET balance = balance + ? 
                WHERE id = ?
            ''', (transaction['amount'], transaction['user_id']))

        # Marquer comme rejetée
        conn.execute('''
            UPDATE transactions 
            SET status = 'failed' 
            WHERE id = ?
        ''', (transaction_id,))

        # Ajouter notification
        add_notification(
            transaction['user_id'],
            'Transaction rejetée',
            f'Votre {transaction["type"]} de {transaction["amount"]} USDT a été rejetée. Raison: {reason}',
            'error'
        )

        conn.commit()

        return jsonify({'success': True, 'message': 'Transaction rejetée'})

    except Exception as e:
        conn.rollback()
        return jsonify({'error': f'Erreur: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/admin/support')
@admin_required
def admin_support():
    """Gestion des tickets de support"""
    conn = get_db_connection()

    try:
        tickets = conn.execute('''
            SELECT st.*, u.first_name, u.last_name, u.email,
                   (SELECT COUNT(*) FROM support_messages sm WHERE sm.ticket_id = st.id) as message_count
            FROM support_tickets st
            JOIN users u ON st.user_id = u.id
            ORDER BY st.created_at DESC
        ''').fetchall()
    except:
        tickets = []

    conn.close()

    return render_template('admin_support.html', tickets=tickets)

@app.route('/admin/support/ticket/<int:ticket_id>')
@admin_required
def admin_support_ticket(ticket_id):
    """Voir les détails d'un ticket de support"""
    conn = get_db_connection()

    # Récupérer le ticket
    ticket = conn.execute('''
        SELECT st.*, u.first_name, u.last_name, u.email
        FROM support_tickets st
        JOIN users u ON st.user_id = u.id
        WHERE st.id = ?
    ''', (ticket_id,)).fetchone()

    if not ticket:
        flash('Ticket non trouvé', 'error')
        return redirect(url_for('admin_support'))

    # Récupérer les messages
    messages = conn.execute('''
        SELECT sm.*, u.first_name, u.last_name
        FROM support_messages sm
        LEFT JOIN users u ON sm.user_id = u.id
        WHERE sm.ticket_id = ?
        ORDER BY sm.created_at ASC
    ''', (ticket_id,)).fetchall()

    conn.close()

    return render_template('admin_support_ticket.html', ticket=ticket, messages=messages)

@app.route('/admin/support/reply', methods=['POST'])
@admin_required
def admin_support_reply():
    """Répondre à un ticket de support"""
    data = request.get_json()
    ticket_id = data.get('ticket_id')
    message = data.get('message', '').strip()

    if not message:
        return jsonify({'error': 'Message requis'}), 400

    conn = get_db_connection()

    try:
        # Ajouter la réponse admin
        conn.execute('''
            INSERT INTO support_messages (ticket_id, message, is_admin)
            VALUES (?, ?, 1)
        ''', (ticket_id, message))

        # Mettre à jour le statut du ticket
        conn.execute('''
            UPDATE support_tickets 
            SET status = 'admin_reply'
            WHERE id = ?
        ''', (ticket_id,))

        # Récupérer les infos du ticket pour notification
        ticket = conn.execute('''
            SELECT st.*, u.first_name, u.email
            FROM support_tickets st
            JOIN users u ON st.user_id = u.id
            WHERE st.id = ?
        ''', (ticket_id,)).fetchone()

        conn.commit()

        # Ajouter notification à l'utilisateur
        if ticket:
            add_notification(
                ticket['user_id'],
                'Réponse du support',
                f'Vous avez reçu une réponse à votre ticket #{ticket_id}',
                'info'
            )

        return jsonify({'success': True})

    except Exception as e:
        conn.rollback()
        return jsonify({'error': f'Erreur: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/admin/support/close/<int:ticket_id>', methods=['POST'])
@admin_required
def admin_close_ticket(ticket_id):
    """Fermer un ticket de support"""
    conn = get_db_connection()

    try:
        # Récupérer les infos du ticket
        ticket = conn.execute('''
            SELECT user_id, subject FROM support_tickets WHERE id = ?
        ''', (ticket_id,)).fetchone()

        if not ticket:
            return jsonify({'error': 'Ticket non trouvé'}), 404

        # Fermer le ticket
        conn.execute('''
            UPDATE support_tickets 
            SET status = 'closed'
            WHERE id = ?
        ''', (ticket_id,))

        conn.commit()

        # Notification utilisateur
        add_notification(
            ticket['user_id'],
            'Ticket fermé',
            f'Votre ticket #{ticket_id} a été fermé par l\'équipe support',
            'info'
        )

        return jsonify({'success': True})

    except Exception as e:
        conn.rollback()
        return jsonify({'error': f'Erreur: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/admin/calculate-profits', methods=['POST'])
@admin_required
def admin_calculate_profits():
    """Déclencher manuellement le calcul des profits quotidiens"""
    try:
        calculate_daily_profits()
        return jsonify({
            'success': True, 
            'message': 'Profits quotidiens calculés avec succès!'
        })
    except Exception as e:
        return jsonify({
            'error': f'Erreur lors du calcul des profits: {str(e)}'
        }), 500

@app.route('/calculate-profits-now', methods=['POST'])
@login_required  
def user_calculate_profits():
    """Permettre aux utilisateurs de déclencher le calcul des profits"""
    try:
        calculate_daily_profits()
        return jsonify({
            'success': True, 
            'message': 'Vos profits ont été recalculés!'
        })
    except Exception as e:
        return jsonify({
            'error': f'Erreur lors du calcul des profits: {str(e)}'
        }), 500

@app.route('/update-plan-profits', methods=['POST'])
@login_required
def update_plan_profits():
    """Mettre à jour les profits des plans existants"""
    try:
        conn = get_db_connection()

        # Mettre à jour les plans avec les nouveaux taux
        updates = [
            ('Rocket Launch', 0.50, '🚀 Plan meteore ultra-rentable ! 50% quotidien pendant 3 jours.'),
            ('Mega Booster', 0.40, '💥 Plan mega booster ! 40% quotidien pendant 5 jours.'),
            ('Super Express', 0.35, '⚡ Plan super express ! 35% quotidien pendant 7 jours.'),
            ('Lightning Pro', 0.30, '⚡ Plan lightning pro ! 30% quotidien pendant 10 jours.'),
            ('Turbo Flash', 0.25, '🔥 Plan turbo flash ! 25% quotidien pendant 14 jours.')
        ]

        for name, daily_rate, description in updates:
            conn.execute('''
                UPDATE roi_plans 
                SET daily_rate = ?, description = ?
                WHERE name = ?
            ''', (daily_rate, description, name))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'Profits des plans Turbo mis à jour ! Tous les plans offrent maintenant plus de 70% de profit total !'
        })

    except Exception as e:
        return jsonify({
            'error': f'Erreur: {str(e)}'
        }), 500

@app.route('/restore-investments', methods=['POST'])
@login_required
def restore_investments():
    """Restaurer les investissements perdus d'un utilisateur"""
    try:
        # Vérifier s'il n'y a vraiment aucun investissement actif
        conn = get_db_connection()
        active_count = conn.execute('''
            SELECT COUNT(*) as count 
            FROM user_investments 
            WHERE user_id = ? AND is_active = 1
        ''', (session['user_id'],)).fetchone()['count']

        if active_count > 0:
            conn.close()
            return jsonify({
                'error': 'Vous avez déjà des investissements actifs'
            }), 400

        conn.close()

        # Restaurer avec des investissements de base
        success = restore_user_investments(session['user_id'])

        if success:
            return jsonify({
                'success': True,
                'message': 'Vos investissements ont été restaurés! Rechargez la page pour les voir.'
            })
        else:
            return jsonify({
                'error': 'Erreur lors de la restauration'
            }), 500

    except Exception as e:
        return jsonify({
            'error': f'Erreur: {str(e)}'
        }), 500

# Security Routes
@app.route('/security')
@login_required
def security_settings():
    """Page des paramètres de sécurité"""
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    # Créer la table security_logs si elle n'existe pas
    try:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS security_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                ip_address TEXT,
                user_agent TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        conn.commit()
    except Exception as e:
        print(f"Erreur création table security_logs: {e}")

    # Récupérer les logs de sécurité récents
    try:
        security_logs = conn.execute('''
            SELECT * FROM security_logs 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT 10
        ''', (session['user_id'],)).fetchall()
    except Exception as e:
        print(f"Erreur récupération logs: {e}")
        security_logs = []

    conn.close()

    return render_template('security.html', user=user, security_logs=security_logs)

@app.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Changer le mot de passe"""
    data = request.get_json()
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    confirm_password = data.get('confirm_password')

    if not all([current_password, new_password, confirm_password]):
        return jsonify({'error': 'Tous les champs sont requis'}), 400

    if new_password != confirm_password:
        return jsonify({'error': 'Les nouveaux mots de passe ne correspondent pas'}), 400

    if len(new_password) < 8:
        return jsonify({'error': 'Le mot de passe doit contenir au moins 8 caractères'}), 400

    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    # Vérifier l'ancien mot de passe
    if not check_password_hash(user['password_hash'], current_password):
        conn.close()
        return jsonify({'error': 'Mot de passe actuel incorrect'}), 401

    # Mettre à jour le mot de passe
    new_password_hash = generate_password_hash(new_password)
    conn.execute('''
        UPDATE users 
        SET password_hash = ? 
        WHERE id = ?
    ''', (new_password_hash, session['user_id']))

    # Enregistrer dans les logs de sécurité
    log_security_action(session['user_id'], 'password_changed', 'Mot de passe modifié avec succès')

    conn.commit()
    conn.close()

    # Ajouter notification
    add_notification(
        session['user_id'],
        'Mot de passe modifié',
        'Votre mot de passe a été modifié avec succès.',
        'success'
    )

    return jsonify({'success': True, 'message': 'Mot de passe modifié avec succès'})

@app.route('/enable-2fa', methods=['POST'])
@login_required
def enable_2fa():
    """Activer l'authentification 2FA"""
    import pyotp
    import qrcode
    import io
    import base64

    try:
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

        if user['two_fa_enabled']:
            return jsonify({'error': '2FA déjà activé'}), 400

        # Générer une clé secrète pour l'utilisateur
        secret = pyotp.random_base32()

        # Créer l'URI pour le QR code
        totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            user['email'], 
            issuer_name="Ttrust"
        )

        # Générer le QR code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(totp_uri)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        # Convertir en base64
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        qr_code_b64 = base64.b64encode(buffer.getvalue()).decode()

        # Stocker temporairement la clé secrète
        conn.execute('''
            UPDATE users 
            SET two_fa_secret = ? 
            WHERE id = ?
        ''', (secret, session['user_id']))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'secret': secret,
            'qr_code': f"data:image/png;base64,{qr_code_b64}",
            'manual_entry_key': secret
        })

    except ImportError:
        return jsonify({'error': 'Modules 2FA non disponibles. Installez pyotp et qrcode'}), 500
    except Exception as e:
        return jsonify({'error': f'Erreur lors de l\'activation 2FA: {str(e)}'}), 500

@app.route('/verify-2fa', methods=['POST'])
@login_required
def verify_2fa():
    """Vérifier et finaliser l'activation 2FA"""
    import pyotp

    try:
        data = request.get_json()
        token = data.get('token')

        if not token:
            return jsonify({'error': 'Code de vérification requis'}), 400

        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

        if not user['two_fa_secret']:
            return jsonify({'error': 'Processus 2FA non initié'}), 400

        # Vérifier le token
        totp = pyotp.TOTP(user['two_fa_secret'])
        if not totp.verify(token, valid_window=1):
            return jsonify({'error': 'Code de vérification invalide'}), 400

        # Activer 2FA
        conn.execute('''
            UPDATE users 
            SET two_fa_enabled = 1 
            WHERE id = ?
        ''', (session['user_id'],))

        # Enregistrer dans les logs
        log_security_action(session['user_id'], '2fa_enabled', 'Authentification 2FA activée')

        conn.commit()
        conn.close()

        # Ajouter notification
        add_notification(
            session['user_id'],
            'Authentification 2FA activée',
            'Votre authentification à deux facteurs a été activée avec succès.',
            'success'
        )

        return jsonify({'success': True, 'message': 'Authentification 2FA activée avec succès'})

    except ImportError:
        return jsonify({'error': 'Modules 2FA non disponibles'}), 500
    except Exception as e:
        return jsonify({'error': f'Erreur lors de la vérification: {str(e)}'}), 500

@app.route('/disable-2fa', methods=['POST'])
@login_required
def disable_2fa():
    """Désactiver l'authentification 2FA"""
    data = request.get_json()
    password = data.get('password')

    if not password:
        return jsonify({'error': 'Mot de passe requis pour désactiver 2FA'}), 400

    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    # Vérifier le mot de passe
    if not check_password_hash(user['password_hash'], password):
        conn.close()
        return jsonify({'error': 'Mot de passe incorrect'}), 401

    # Désactiver 2FA
    conn.execute('''
        UPDATE users 
        SET two_fa_enabled = 0, two_fa_secret = NULL 
        WHERE id = ?
    ''', (session['user_id'],))

    # Enregistrer dans les logs
    log_security_action(session['user_id'], '2fa_disabled', 'Authentification 2FA désactivée')

    conn.commit()
    conn.close()

    # Ajouter notification
    add_notification(
        session['user_id'],
        'Authentification 2FA désactivée',
        'Votre authentification à deux facteurs a été désactivée.',
        'warning'
    )

    return jsonify({'success': True, 'message': 'Authentification 2FA désactivée'})

def update_admin_password(email, new_password):
    """Mettre à jour le mot de passe d'un administrateur existant"""
    try:
        conn = get_db_connection()

        # Vérifier si l'admin existe
        existing_admin = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
        if existing_admin:
            password_hash = generate_password_hash(new_password)
            conn.execute('UPDATE users SET password_hash = ? WHERE email = ?', (password_hash, email))
            conn.commit()
            conn.close()
            print(f"✅ Mot de passe mis à jour pour {email}")
            return True
        else:
            print(f"❌ Administrateur {email} non trouvé")
            conn.close()
            return False

    except Exception as e:
        print(f"❌ Erreur mise à jour mot de passe: {e}")
        return False

def create_secure_admin(email, password, first_name="Admin", last_name="System"):
    """Créer un compte administrateur sécurisé"""
    try:
        conn = get_db_connection()

        # Vérifier si l'admin existe déjà
        existing_admin = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
        if existing_admin:
            print(f"⚠️ Administrateur {email} existe déjà")
            # Mettre à jour le mot de passe si différent
            update_admin_password(email, password)
            conn.close()
            return False

        # Créer le compte admin
        password_hash = generate_password_hash(password)
        referral_code = generate_referral_code()

        cursor = conn.execute('''
            INSERT INTO users (email, password_hash, first_name, last_name, referral_code, kyc_status, balance)
            VALUES (?, ?, ?, ?, ?, 'verified', 0.0)
        ''', (email, password_hash, first_name, last_name, referral_code))

        admin_id = cursor.lastrowid
        conn.commit()
        conn.close()

        print(f"✅ Administrateur {email} créé avec succès (ID: {admin_id})")
        return True

    except Exception as e:
        print(f"❌ Erreur création admin: {e}")
        return False

def log_security_action(user_id, action, details=""):
    """Enregistrer une action de sécurité"""
    conn = None
    try:
        conn = get_db_connection()
        if not conn:
            return

        # Créer table de logs de sécurité si elle n'existe pas
        try:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS security_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT,
                    ip_address TEXT,
                    user_agent TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
        except Exception as e:
            print(f"⚠️ Erreur création table security_logs: {e}")

        # Récupérer l'IP et User-Agent depuis Flask si disponible
        ip_address = None
        user_agent = None
        try:
            from flask import request
            if request:
                ip_address = request.remote_addr or 'unknown'
                user_agent = request.headers.get('User-Agent', '')[:500]  # Limit length
        except:
            ip_address = 'unknown'
            user_agent = 'unknown'

        # Limiter la longueur des données
        action = action[:100] if action else 'unknown_action'
        details = details[:1000] if details else ''

        conn.execute('''
            INSERT INTO security_logs (user_id, action, details, ip_address, user_agent)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, action, details, ip_address, user_agent))

        conn.commit()

    except Exception as e:
        print(f"❌ Erreur log sécurité: {e}")
        if conn:
            try:
                conn.rollback()
            except:
                pass
    finally:
        if conn:
            try:
                conn.close()
            except:
                pass

if __name__ == '__main__':
    # Initialize database with retry logic
    max_init_retries = 3
    for init_attempt in range(max_init_retries):
        try:
            init_db()
            print("✅ Base de données initialisée avec succès")

            # Tenter de restaurer les données depuis la sauvegarde
            if REPLIT_DB_AVAILABLE:
                restore_critical_data()

            break
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e) and init_attempt < max_init_retries - 1:
                print(f"⚠️ Base de données verrouillée, tentative {init_attempt + 1}/{max_init_retries}")
                import time
                time.sleep(2)
                continue
            else:
                print(f"❌ Erreur initialisation DB: {e}")
                break
        except Exception as e:
            print(f"❌ Erreur inattendue initialisation: {e}")
            break

    # Créer les comptes administrateur sécurisés
    print("🔐 Initialisation des comptes administrateur...")
    create_secure_admin('admin@ttrust.com', 'AdminSecure2024!', 'Admin', 'Principal')
    create_secure_admin('support@ttrust.com', 'SupportSecure2024!', 'Support', 'Team')
    create_secure_admin('security@ttrust.com', 'SecuritySecure2024!', 'Security', 'Team')
    create_secure_admin('a@gmail.com', 'aaaaaa', 'Admin', 'User')

    # Mettre à jour le mot de passe du compte a@gmail.com
    update_admin_password('a@gmail.com', 'aaaaaa')

    # Setup scheduler for daily profit calculation and backup
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        func=calculate_daily_profits,
        trigger="cron",
        hour=0,
        minute=0,
        id='daily_profits'
    )

    # Sauvegarde périodique toutes les 30 minutes si Replit DB disponible
    if REPLIT_DB_AVAILABLE:
        scheduler.add_job(
            func=backup_critical_data,
            trigger="interval",
            minutes=30,
            id='backup_data'
        )

    scheduler.start()

    # Shutdown scheduler when exiting the app
    atexit.register(lambda: scheduler.shutdown())

    # Get port from environment variable (Render requirement)
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)