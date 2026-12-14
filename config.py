"""Konfigurasi penyimpanan lokal, validasi input, hashing kata sandi, dan utilitas JSON."""

import hashlib
import json
import math
import os
import re
import secrets
import shutil
from datetime import datetime
from typing import Any, List, Optional, Tuple

from regions_data import CONTINENTS, DEFAULT_ECONOMY_DATA, ISO3_MAP

DB_USERS_FILE = "d1_pengguna.json"
DB_ECONOMY_CACHE = "d3_indikator_ekonomi.json"
DB_HISTORY_FILE = "d4_riwayat_rekomendasi.json"
DB_LOG_FILE = "d5_log_aktivitas.json"
BACKUP_DIR = "backups"

MAX_LOGIN_ATTEMPTS = 3
LOCKOUT_SECONDS = 60
CANCEL_WORD = "batal"

_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_INT_PATTERN = re.compile(r"-?[0-9]+")
_FLOAT_PATTERN = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


def validate_email(email: str) -> bool:
    """Memvalidasi format alamat email publisher."""
    if not email:
        return False
    return bool(_EMAIL_PATTERN.match(email.strip()))


def _parse_numeric_text(raw_value: Any, allow_float: bool) -> Optional[float]:
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if allow_float:
        normalized = text.replace(",", ".")
        if not _FLOAT_PATTERN.fullmatch(normalized):
            return None
        return float(normalized)
    if not _INT_PATTERN.fullmatch(text):
        return None
    return int(text)


def validate_number(
    raw_value: Any,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    allow_float: bool = True,
) -> Tuple[bool, Optional[float]]:
    """Validasi ketat angka 0-9 (plus titik/koma desimal bila allow_float=True)."""
    try:
        number = _parse_numeric_text(raw_value, allow_float=allow_float)
    except (TypeError, ValueError, OverflowError):
        return False, None

    if number is None or not math.isfinite(number):
        return False, None
    if min_val is not None and number < min_val:
        return False, None
    if max_val is not None and number > max_val:
        return False, None
    return True, number


def _format_range_hint(
    min_val: Optional[float],
    max_val: Optional[float],
) -> str:
    if min_val is not None and max_val is not None:
        return f" antara {min_val} - {max_val}"
    if min_val is not None:
        return f" minimal {min_val}"
    if max_val is not None:
        return f" maksimal {max_val}"
    return ""


def ask_number(
    label: str,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    allow_float: bool = True,
) -> Optional[float]:
    """Meminta input angka secara berulang hingga valid atau dibatalkan."""
    from ui import msg_error, prompt_input

    kind = (
        "angka"
        if allow_float
        else "bilangan bulat (angka saja, tanpa huruf/desimal)"
    )
    range_hint = _format_range_hint(min_val, max_val)

    while True:
        raw = prompt_input(label)
        if raw.lower() == CANCEL_WORD:
            return None
        ok, number = validate_number(raw, min_val, max_val, allow_float)
        if ok:
            return number
        msg_error(
            f"Input tidak valid. Masukkan {kind}{range_hint}. "
            f"Ketik '{CANCEL_WORD}' untuk kembali."
        )


def generate_salt() -> str:
    """Menghasilkan salt acak 16-byte dalam format heksadesimal."""
    return secrets.token_hex(16)


def hash_password(password: str, salt: str) -> str:
    """Menghitung hash SHA-256 bersalt dengan 1000 iterasi tambahan."""
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    for _ in range(1000):
        digest = hashlib.sha256((digest + salt).encode("utf-8")).hexdigest()
    return digest


def hash_password_legacy(password: str) -> str:
    """Menghitung hash SHA-256 tanpa salt untuk kompatibilitas data lama."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(
    password: str,
    stored_hash: str,
    salt: Optional[str] = None,
) -> bool:
    """Memverifikasi kata sandi terhadap hash tersimpan."""
    if salt:
        return hash_password(password, salt) == stored_hash
    return hash_password_legacy(password) == stored_hash


def load_json(filepath: str, default_data: Any) -> Any:
    """Membaca file JSON lokal atau membuat file baru dari nilai default."""
    if not os.path.exists(filepath):
        save_json(filepath, default_data)
        return default_data
    try:
        with open(filepath, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return default_data


def save_json(filepath: str, data: Any) -> None:
    """Menyimpan struktur data Python ke file JSON UTF-8."""
    with open(filepath, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)


def format_currency(amount: float, currency: str, symbol: str) -> str:
    """Memformat nominal mata uang lokal sesuai konvensi desimal."""
    if currency in ["IDR", "ARS", "INR", "JPY", "KRW", "VND"]:
        return f"{symbol}{int(round(amount)):,}".replace(",", ".")
    return f"{symbol}{amount:,.2f}"


def psychological_round(amount: float, currency: str) -> float:
    """Membulatkan nominal harga mengikuti pola psikologis tiap mata uang."""
    if currency == "IDR":
        if amount < 10000:
            return float(max(math.floor(amount / 1000 + 0.5) * 1000, 1000))
        tier = math.floor((amount + 1000) / 10000 + 0.5) * 10000 - 1000
        return float(max(tier, 9000))
    if currency == "KRW":
        return float(max(round(amount / 100) * 100, 100))
    if currency in ["ARS", "JPY"]:
        return float(max(round(amount / 10) * 10, 10))
    if currency == "INR":
        return float(max(round(amount / 5) * 5, 5))
    if currency == "VND":
        thousands = round(amount / 1000)
        return float(max(thousands * 1000, 1000))
    if currency == "THB":
        whole = int(round(amount))
        return float(max(whole - 1 if whole % 10 == 0 else whole, 9))
    whole = int(round(amount))
    return max(whole - 0.01, 0.99)


def backup_json(filepath: str) -> str:
    """Membuat salinan cadangan .bak berstempel waktu di folder backups/."""
    if not os.path.exists(filepath):
        return ""
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.basename(filepath)
    backup_path = os.path.join(BACKUP_DIR, f"{base_name}.{timestamp}.bak")
    shutil.copy2(filepath, backup_path)
    return backup_path


def list_backups(filepath: str) -> List[str]:
    """Mengembalikan daftar file cadangan untuk berkas tertentu (terbaru di atas)."""
    if not os.path.exists(BACKUP_DIR):
        return []
    base_name = os.path.basename(filepath)
    files = [
        name for name in os.listdir(BACKUP_DIR) if name.startswith(base_name + ".")
    ]
    files.sort(reverse=True)
    return files


def restore_json(filepath: str, backup_filename: str) -> bool:
    """Memulihkan berkas JSON dari cadangan dengan auto-backup kondisi aktif."""
    backup_path = os.path.join(BACKUP_DIR, backup_filename)
    if not os.path.exists(backup_path):
        return False
    backup_json(filepath)
    shutil.copy2(backup_path, filepath)
    return True


def log_activity(username: str, action: str, detail: str = "") -> None:
    """Mencatat satu entri aktivitas pengguna ke d5_log_aktivitas.json."""
    logs = load_json(DB_LOG_FILE, [])
    logs.append(
        {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "username": username,
            "action": action,
            "detail": detail,
        }
    )
    save_json(DB_LOG_FILE, logs)


def view_activity_log(
    username: Optional[str] = None,
    limit: int = 20,
) -> List[dict]:
    """Mengambil daftar aktivitas terbaru milik pengguna tertentu atau semua."""
    logs = load_json(DB_LOG_FILE, [])
    if username:
        logs = [entry for entry in logs if entry.get("username") == username]
    return logs[-limit:]


def fit_text(text: str, width: int) -> str:
    """Memotong teks agar muat pada lebar kolom tabel."""
    return text if len(text) <= width else text[: width - 1] + "…"


def select_continent_filter() -> Optional[str]:
    """Menampilkan pilihan filter benua dengan validasi ulang hingga valid."""
    from ui import Theme, draw_box, msg_error, prompt_input

    rows = [
        f"{Theme.CYAN}[{idx}]{Theme.RESET} {Theme.WHITE}{cont}{Theme.RESET}"
        for idx, cont in enumerate(CONTINENTS, 1)
    ]
    print()
    draw_box(
        "FILTER WILAYAH / BENUA",
        rows,
        width=48,
        footer=f"Ketik '{CANCEL_WORD}' untuk kembali",
    )
    while True:
        choice = prompt_input(f"Pilih wilayah [1-{len(CONTINENTS)}]: ")
        if choice.lower() == CANCEL_WORD:
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(CONTINENTS):
            return CONTINENTS[int(choice) - 1]
        msg_error(
            f"Pilihan tidak tersedia. Masukkan angka 1-{len(CONTINENTS)} "
            f"atau '{CANCEL_WORD}'."
        )