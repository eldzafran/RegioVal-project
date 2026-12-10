print("Regioval Beginning")

import os
import re
import json
import shutil
import secrets
import hashlib
from datetime import datetime

# ==============================================================================
# KONFIGURASI PENYIMPANAN LOKAL (Sesuai DFD D1, D2, D3, D4 pada SKPL pppp)
# ==============================================================================
DB_USERS_FILE = "d1_pengguna.json"
DB_ECONOMY_CACHE = "d3_indikator_ekonomi.json"
DB_HISTORY_FILE = "d4_riwayat_rekomendasi.json"
DB_LOG_FILE = "d5_log_aktivitas.json"          # Log aktivitas pengguna
BACKUP_DIR = "backups"                          # Folder penyimpanan backup JSON

# Pemetaan Kode ISO-2 ke ISO-3 untuk World Bank Open Data API
ISO3_MAP = {
    "ID": "IDN", "JP": "JPN", "KR": "KOR", "CN": "CHN", "IN": "IND", "PH": "PHL",
    "US": "USA", "BR": "BRA", "AR": "ARG",
    "DE": "DEU", "GB": "GBR",
    "TR": "TUR",
    "VN": "VNM", "TH": "THA", "MX": "MEX"
}

# Daftar Benua yang didukung untuk filter
CONTINENTS = ["Semua Benua", "Asia", "Amerika", "Eropa", "Timur Tengah"]

# Data default indikator ekonomi 12 Negara Kunci Pasar Game (Fallback Cache)
DEFAULT_ECONOMY_DATA = {
    "last_updated": "2026-12-03 17:30:00 (Cached)",
    "source": "World Bank / IMF Cached Dataset",
    "regions": {
        # --- BENUA ASIA ---
        "ID": {
            "name": "Indonesia",
            "continent": "Asia",
            "currency": "IDR",
            "symbol": "Rp",
            "rate_usd": 16000.0,
            "ppp_index": 0.60,
            "income_index": 0.55,
            "cost_living": 0.58,
            "inflation": 0.028,
            "steam_current": 399000
        },
        "JP": {
            "name": "Jepang",
            "continent": "Asia",
            "currency": "JPY",
            "symbol": "¥",
            "rate_usd": 152.0,
            "ppp_index": 0.85,
            "income_index": 0.88,
            "cost_living": 0.86,
            "inflation": 0.024,
            "steam_current": 3400
        },
        "KR": {
            "name": "Korea Selatan",
            "continent": "Asia",
            "currency": "KRW",
            "symbol": "₩",
            "rate_usd": 1380.0,
            "ppp_index": 0.82,
            "income_index": 0.86,
            "cost_living": 0.84,
            "inflation": 0.023,
            "steam_current": 32000
        },
        "CN": {
            "name": "Tiongkok",
            "continent": "Asia",
            "currency": "CNY",
            "symbol": "¥",
            "rate_usd": 7.25,
            "ppp_index": 0.66,
            "income_index": 0.64,
            "cost_living": 0.65,
            "inflation": 0.006,
            "steam_current": 108.00
        },
        "IN": {
            "name": "India",
            "continent": "Asia",
            "currency": "INR",
            "symbol": "₹",
            "rate_usd": 84.0,
            "ppp_index": 0.48,
            "income_index": 0.42,
            "cost_living": 0.45,
            "inflation": 0.048,
            "steam_current": 1300
        },
        "PH": {
            "name": "Filipina",
            "continent": "Asia",
            "currency": "PHP",
            "symbol": "₱",
            "rate_usd": 58.5,
            "ppp_index": 0.56,
            "income_index": 0.51,
            "cost_living": 0.54,
            "inflation": 0.032,
            "steam_current": 910.00
        },
        "VN": {
            "name": "Vietnam",
            "continent": "Asia",
            "currency": "VND",
            "symbol": "₫",
            "rate_usd": 25400.0,
            "ppp_index": 0.46,
            "income_index": 0.38,
            "cost_living": 0.42,
            "inflation": 0.033,
            "steam_current": 300000
        },
        "TH": {
            "name": "Thailand",
            "continent": "Asia",
            "currency": "THB",
            "symbol": "฿",
            "rate_usd": 34.5,
            "ppp_index": 0.58,
            "income_index": 0.52,
            "cost_living": 0.55,
            "inflation": 0.012,
            "steam_current": 999.00
        },
        # --- BENUA AMERIKA ---
        "US": {
            "name": "Amerika Serikat",
            "continent": "Amerika",
            "currency": "USD",
            "symbol": "$",
            "rate_usd": 1.0,
            "ppp_index": 1.00,
            "income_index": 1.00,
            "cost_living": 1.00,
            "inflation": 0.025,
            "steam_current": 29.99
        },
        "BR": {
            "name": "Brasil",
            "continent": "Amerika",
            "currency": "BRL",
            "symbol": "R$",
            "rate_usd": 5.80,
            "ppp_index": 0.68,
            "income_index": 0.62,
            "cost_living": 0.65,
            "inflation": 0.042,
            "steam_current": 88.99
        },
        "AR": {
            "name": "Argentina",
            "continent": "Amerika",
            "currency": "ARS",
            "symbol": "ARS ",
            "rate_usd": 1050.0,
            "ppp_index": 0.57,
            "income_index": 0.50,
            "cost_living": 0.54,
            "inflation": 0.310,
            "steam_current": 14990
        },
        "MX": {
            "name": "Meksiko",
            "continent": "Amerika",
            "currency": "MXN",
            "symbol": "$",
            "rate_usd": 20.1,
            "ppp_index": 0.62,
            "income_index": 0.58,
            "cost_living": 0.60,
            "inflation": 0.045,
            "steam_current": 599.00
        },
        # --- BENUA EROPA ---
        "DE": {
            "name": "Jerman (Zona Euro)",
            "continent": "Eropa",
            "currency": "EUR",
            "symbol": "€",
            "rate_usd": 0.94,
            "ppp_index": 0.96,
            "income_index": 0.95,
            "cost_living": 0.96,
            "inflation": 0.021,
            "steam_current": 28.99
        },
        "GB": {
            "name": "Inggris",
            "continent": "Eropa",
            "currency": "GBP",
            "symbol": "£",
            "rate_usd": 0.79,
            "ppp_index": 0.97,
            "income_index": 0.94,
            "cost_living": 0.96,
            "inflation": 0.023,
            "steam_current": 24.99
        },
        # --- TIMUR TENGAH ---
        "TR": {
            "name": "Turki",
            "continent": "Timur Tengah",
            "currency": "TRY",
            "symbol": "₺",
            "rate_usd": 35.0,
            "ppp_index": 0.61,
            "income_index": 0.54,
            "cost_living": 0.58,
            "inflation": 0.284,
            "steam_current": 290.00
        }
    }
}

# ==============================================================================
# UTILITAS VALIDASI INPUT
# ==============================================================================
_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

def validate_email(email: str) -> bool:
    """Mengembalikan True jika format email valid (regex sederhana RFC-like)."""
    if not email:
        return False
    return bool(_EMAIL_PATTERN.match(email.strip()))

def validate_number(raw_value, min_val=None, max_val=None, allow_float: bool = True):
    """
    Validasi input angka dari user (mis. harga, jumlah unit).
    Mengembalikan tuple (is_valid: bool, number: float|int|None).
    """
    if raw_value is None:
        return False, None
    try:
        text = str(raw_value).strip().replace(",", ".") if allow_float else str(raw_value).strip()
        number = float(text) if allow_float else int(text)
    except (TypeError, ValueError):
        return False, None
    if min_val is not None and number < min_val:
        return False, None
    if max_val is not None and number > max_val:
        return False, None
    return True, number

# ==============================================================================
# UTILITAS HASH PASSWORD (SALTED) & VERIFIKASI
# ==============================================================================
def generate_salt() -> str:
    """Membuat salt acak (16 byte / 32 karakter hex) unik per pengguna."""
    return secrets.token_hex(16)

def hash_password(password: str, salt: str) -> str:
    """
    Hash password dengan salt menggunakan SHA-256 + iterasi berulang
    (sederhana, untuk memperberat brute-force dibanding SHA-256 polos).
    """
    digest = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    for _ in range(1000):
        digest = hashlib.sha256((digest + salt).encode('utf-8')).hexdigest()
    return digest

def hash_password_legacy(password: str) -> str:
    """Hash lama (tanpa salt). Dipertahankan agar akun lama tetap bisa login."""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def verify_password(password: str, stored_hash: str, salt: str = None) -> bool:
    """
    Verifikasi password terhadap hash tersimpan.
    Jika user punya 'salt' -> pakai skema baru (salted).
    Jika tidak (akun lama) -> fallback ke skema lama agar tetap kompatibel.
    """
    if salt:
        return hash_password(password, salt) == stored_hash
    return hash_password_legacy(password) == stored_hash

# ==============================================================================
# UTILITAS & MANAJEMEN BASIS DATA LOKAL
# ==============================================================================
def load_json(filepath: str, default_data):
    if not os.path.exists(filepath):
        save_json(filepath, default_data)
        return default_data
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default_data

def save_json(filepath: str, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def format_currency(amount: float, currency: str, symbol: str) -> str:
    if currency in ["IDR", "ARS", "INR", "JPY", "KRW", "VND"]:
        return f"{symbol}{int(round(amount)):,}".replace(",", ".")
    return f"{symbol}{amount:,.2f}"

def psychological_round(amount: float, currency: str) -> float:
    """Pembulatan psikologis harga ala Steam (Proses 4.3 pada DFD Level 2)."""
    if currency == "IDR":
        thousands = round(amount / 1000)
        if thousands > 10:
            rem = thousands % 10
            if rem in [8, 0]:
                thousands = (thousands // 10) * 10 - 1
        return float(max(thousands * 1000, 1000))
    elif currency == "KRW":
        return float(max(round(amount / 100) * 100, 100))
    elif currency in ["ARS", "JPY"]:
        return float(max(round(amount / 10) * 10, 10))
    elif currency == "INR":
        return float(max(round(amount / 5) * 5, 5))
    elif currency == "VND":
        # Mata uang tanpa desimal, nominal besar -> bulatkan ke ribuan terdekat
        thousands = round(amount / 1000)
        return float(max(thousands * 1000, 1000))
    elif currency == "THB":
        # Harga Baht lazim berakhiran 9 (mis. 299, 999)
        whole = int(round(amount))
        return float(max(whole - 1 if whole % 10 == 0 else whole, 9))
    elif currency == "MXN":
        # Harga Peso ala Steam, berakhiran .99
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)
    else:
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)

# ==============================================================================
# BACKUP & RESTORE DATA JSON
# ==============================================================================
def backup_json(filepath: str) -> str:
    """
    Membuat salinan cadangan (backup) sebuah file JSON ke folder BACKUP_DIR
    dengan nama bertimestamp. Mengembalikan path backup, atau "" jika gagal/tidak ada file.
    """
    if not os.path.exists(filepath):
        return ""
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.basename(filepath)
    backup_path = os.path.join(BACKUP_DIR, f"{base_name}.{timestamp}.bak")
    shutil.copy2(filepath, backup_path)
    return backup_path

def list_backups(filepath: str) -> list:
    """Mengembalikan daftar nama file backup (terbaru lebih dulu) untuk sebuah file JSON."""
    if not os.path.exists(BACKUP_DIR):
        return []
    base_name = os.path.basename(filepath)
    files = [f for f in os.listdir(BACKUP_DIR) if f.startswith(base_name + ".")]
    files.sort(reverse=True)
    return files

def restore_json(filepath: str, backup_filename: str) -> bool:
    """Mengembalikan isi file JSON dari salah satu file backup yang dipilih."""
    backup_path = os.path.join(BACKUP_DIR, backup_filename)
    if not os.path.exists(backup_path):
        return False
    # Amankan kondisi saat ini sebelum menimpa, jaga-jaga restore salah pilih
    backup_json(filepath)
    shutil.copy2(backup_path, filepath)
    return True

# ==============================================================================
# LOG AKTIVITAS PENGGUNA
# ==============================================================================
def log_activity(username: str, action: str, detail: str = ""):
    """
    Mencatat aktivitas pengguna (login, hitung harga, hapus data, dll)
    ke dalam d5_log_aktivitas.json.
    """
    logs = load_json(DB_LOG_FILE, [])
    logs.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "username": username,
        "action": action,
        "detail": detail
    })
    save_json(DB_LOG_FILE, logs)

def view_activity_log(username: str = None, limit: int = 20) -> list:
    """Mengambil log aktivitas, opsional difilter per-username, N entri terbaru."""
    logs = load_json(DB_LOG_FILE, [])
    if username:
        logs = [l for l in logs if l.get("username") == username]
    return logs[-limit:]

def select_continent_filter() -> str:
    """Menampilkan menu pemilihan benua dan mengembalikan nama benua terpilih."""
    print("\nFilter Wilayah / Benua:")
    for idx, cont in enumerate(CONTINENTS, 1):
        print(f"  {idx}. {cont}")
    choice = input("Pilih wilayah [1-5, default=1]: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(CONTINENTS):
        return CONTINENTS[int(choice) - 1]
    return "Semua Benua"
