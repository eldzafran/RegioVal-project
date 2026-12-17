import os
import re
import math
import json
import shutil
import secrets
import hashlib
from datetime import datetime

# ==============================================================================
# KONFIGURASI PENYIMPANAN LOKAL (Sesuai DFD D1-D4)
# ==============================================================================
DB_USERS_FILE = "d1_pengguna.json"
DB_ECONOMY_CACHE = "d2_indikator_ekonomi.json"
DB_HISTORY_FILE = "d3_riwayat_rekomendasi.json"
DB_LOG_FILE = "d4_log_aktivitas.json"
BACKUP_DIR = "backups"
_LEGACY_DATA_FILES = {
    DB_ECONOMY_CACHE: "d3_indikator_ekonomi.json",
    DB_HISTORY_FILE: "d4_riwayat_rekomendasi.json",
    DB_LOG_FILE: "d5_log_aktivitas.json",
}

MAX_LOGIN_ATTEMPTS = 3
LOCKOUT_SECONDS = 60

# Pemetaan Kode ISO-2 ke ISO-3 untuk World Bank Open Data API (15 Negara)
ISO3_MAP = {
    "ID": "IDN", "JP": "JPN", "KR": "KOR", "CN": "CHN", "IN": "IND", "PH": "PHL",
    "US": "USA", "BR": "BRA", "AR": "ARG",
    "DE": "DEU", "GB": "GBR",
    "TR": "TUR",
    "VN": "VNM", "TH": "THA", "MX": "MEX"
}

CONTINENTS = ["Semua Benua", "Asia", "Amerika", "Eropa", "Timur Tengah"]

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
            "symbol": "JP¥",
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
            "symbol": "CN¥",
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
            "symbol": "MX$",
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
    if not email:
        return False
    return bool(_EMAIL_PATTERN.match(email.strip()))

_INT_PATTERN = re.compile(r"-?[0-9]+")
_FLOAT_PATTERN = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")

CANCEL_WORD = "batal"

def validate_number(raw_value, min_val=None, max_val=None, allow_float: bool = True):
    """Validasi ketat: hanya digit 0-9 (plus satu titik/koma desimal kalau allow_float).
    Huruf campuran seperti '12abc', '5e3', '1_000', 'nan', 'inf' otomatis ditolak."""
    if raw_value is None:
        return False, None
    text = str(raw_value).strip()
    try:
        if allow_float:
            text = text.replace(",", ".")
            if not _FLOAT_PATTERN.fullmatch(text):
                return False, None
            number = float(text)
        else:
            if not _INT_PATTERN.fullmatch(text):
                return False, None
            number = int(text)
    except (TypeError, ValueError, OverflowError):
        return False, None
    if not math.isfinite(number):  # tolak angka yang terlalu besar (jadi inf)
        return False, None
    if min_val is not None and number < min_val:
        return False, None
    if max_val is not None and number > max_val:
        return False, None
    return True, number

def ask_number(label: str, min_val=None, max_val=None, allow_float: bool = True):
    """Minta angka berulang-ulang sampai valid (TIDAK keluar ke menu saat salah input).
    Return angka, atau None kalau user mengetik 'batal'."""
    from ui import prompt_input, msg_error
    while True:
        raw = prompt_input(label)
        if raw.lower() == CANCEL_WORD:
            return None
        ok, number = validate_number(raw, min_val, max_val, allow_float)
        if ok:
            return number
        kind = "angka" if allow_float else "bilangan bulat (angka saja, tanpa huruf/desimal)"
        if min_val is not None and max_val is not None:
            rng = f" antara {min_val} - {max_val}"
        elif min_val is not None:
            rng = f" minimal {min_val}"
        elif max_val is not None:
            rng = f" maksimal {max_val}"
        else:
            rng = ""
        msg_error(f"Input tidak valid. Masukkan {kind}{rng}. Ketik '{CANCEL_WORD}' untuk kembali.")

# ==============================================================================
# UTILITAS HASH PASSWORD (SALTED) & VERIFIKASI
# ==============================================================================
def generate_salt() -> str:
    return secrets.token_hex(16)

def hash_password(password: str, salt: str) -> str:
    digest = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    for _ in range(1000):
        digest = hashlib.sha256((digest + salt).encode('utf-8')).hexdigest()
    return digest

def hash_password_legacy(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def verify_password(password: str, stored_hash: str, salt: str = None) -> bool:
    if salt:
        return hash_password(password, salt) == stored_hash
    return hash_password_legacy(password) == stored_hash

# ==============================================================================
# UTILITAS & MANAJEMEN BASIS DATA LOKAL
# ==============================================================================
def _migrate_legacy_data_file(filepath: str):
    legacy_path = _LEGACY_DATA_FILES.get(filepath)
    if not os.path.exists(filepath) and legacy_path and os.path.exists(legacy_path):
        shutil.copy2(legacy_path, filepath)

def cleanup_legacy_data_files():
    """Migrasikan data lama sekali, lalu hapus file lama agar tidak ada duplikat."""
    for current_path, legacy_path in _LEGACY_DATA_FILES.items():
        _migrate_legacy_data_file(current_path)
        if os.path.exists(current_path) and os.path.exists(legacy_path):
            os.remove(legacy_path)

def load_json(filepath: str, default_data):
    _migrate_legacy_data_file(filepath)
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
    """Pembulatan psikologis harga ala Steam."""
    if currency == "IDR":
        if amount < 10000:
            # harga kecil: cukup bulatkan ke ribuan terdekat
            return float(max(math.floor(amount / 1000 + 0.5) * 1000, 1000))
        # harga normal: pilih harga berakhiran 9.000 yang terdekat
        # (mis. 116.000 -> 119.000, 240.000 -> 239.000, 398.000 -> 399.000)
        tier = math.floor((amount + 1000) / 10000 + 0.5) * 10000 - 1000
        return float(max(tier, 9000))
    elif currency == "KRW":
        return float(max(round(amount / 100) * 100, 100))
    elif currency in ["ARS", "JPY"]:
        return float(max(round(amount / 10) * 10, 10))
    elif currency == "INR":
        return float(max(round(amount / 5) * 5, 5))
    elif currency == "VND":
        thousands = round(amount / 1000)
        return float(max(thousands * 1000, 1000))
    elif currency == "THB":
        whole = int(round(amount))
        return float(max(whole - 1 if whole % 10 == 0 else whole, 9))
    else:
        whole = int(round(amount))
        return max(whole - 0.01, 0.99)

# ==============================================================================
# BACKUP & RESTORE DATA JSON
# ==============================================================================
def backup_json(filepath: str) -> str:
    _migrate_legacy_data_file(filepath)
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
    if not os.path.exists(BACKUP_DIR):
        return []
    base_names = [os.path.basename(filepath)]
    legacy_path = _LEGACY_DATA_FILES.get(filepath)
    if legacy_path:
        base_names.append(os.path.basename(legacy_path))
    files = [
        f for f in os.listdir(BACKUP_DIR)
        if any(f.startswith(base_name + ".") for base_name in base_names)
    ]
    files.sort(reverse=True)
    return files

def restore_json(filepath: str, backup_filename: str) -> bool:
    backup_path = os.path.join(BACKUP_DIR, backup_filename)
    if not os.path.exists(backup_path):
        return False
    backup_json(filepath)
    shutil.copy2(backup_path, filepath)
    return True

# ==============================================================================
# LOG AKTIVITAS PENGGUNA
# ==============================================================================
def log_activity(username: str, action: str, detail: str = ""):
    logs = load_json(DB_LOG_FILE, [])
    logs.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "username": username,
        "action": action,
        "detail": detail
    })
    save_json(DB_LOG_FILE, logs)

def view_activity_log(username: str = None, limit: int = 20) -> list:
    logs = load_json(DB_LOG_FILE, [])
    if username:
        logs = [l for l in logs if l.get("username") == username]
    return logs[-limit:]

def fit_text(text: str, width: int) -> str:
    """Potong teks agar muat di kolom tabel (menambah '…' jika terpotong)."""
    return text if len(text) <= width else text[:width - 1] + "…"

def select_continent_filter() -> str:
    from ui import draw_box, prompt_input, Theme, msg_error
    rows = [
        f"{Theme.CYAN}[{idx}]{Theme.RESET} {Theme.WHITE}{cont}{Theme.RESET}"
        for idx, cont in enumerate(CONTINENTS, 1)
    ]
    print()
    draw_box("FILTER WILAYAH / BENUA", rows, width=48, footer="Default: [1] Semua Benua")
    while True:
        choice = prompt_input(f"Pilih wilayah [1-{len(CONTINENTS)}]: ")
        if not choice:
            return CONTINENTS[0]
        if choice.isdigit() and 1 <= int(choice) <= len(CONTINENTS):
            return CONTINENTS[int(choice) - 1]
        msg_error(f"Pilihan tidak valid. Masukkan angka 1-{len(CONTINENTS)}.")
