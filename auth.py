import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DB_NAME = "regiovals.db"

def init_db():
    """Membuat tabel users jika belum ada."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def register_user(username: str, email: str, password: str) -> tuple[bool, str]:
    """Mendaftarkan user baru dengan password yang sudah di-hash."""
    if not username or not email or not password:
        return False, "Semua kolom wajib diisi."
    if len(password) < 6:
        return False, "Password minimal harus 6 karakter."

    hashed_pw = generate_password_hash(password)
    
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username.strip(), email.strip().lower(), hashed_pw)
        )
        conn.commit()
        return True, "Registrasi berhasil! Silakan masuk melalui tab Login."
    except sqlite3.IntegrityError:
        return False, "Username atau Email sudah terdaftar."
    finally:
        conn.close()

def login_user(username_or_email: str, password: str) -> tuple[bool, str, dict]:
    """Memverifikasi kredensial user saat login."""
    if not username_or_email or not password:
        return False, "Masukkan username/email dan password.", {}

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "SELECT id, username, email, password_hash FROM users WHERE username = ? OR email = ?",
        (username_or_email.strip(), username_or_email.strip().lower())
    )
    user = c.fetchone()
    conn.close()

    if user and check_password_hash(user[3], password):
        user_data = {"id": user[0], "username": user[1], "email": user[2]}
        return True, f"Selamat datang kembali, {user[1]}!", user_data
    
    return False, "Username/Email atau Password salah.", {}