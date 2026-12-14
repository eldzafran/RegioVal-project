import time
import pwinput
from datetime import datetime

from config import (
    DB_USERS_FILE,
    generate_salt, hash_password, verify_password,
    validate_email,
    load_json, save_json, log_activity, MAX_LOGIN_ATTEMPTS, LOCKOUT_SECONDS,
    CANCEL_WORD
)
from ui import (
    Theme, clear_screen, print_banner, draw_box,
    prompt_input, msg_success, msg_error, msg_info, pause
)

# ==============================================================================
# MODUL 1: AUTENTIKASI PENGGUNA (D1)
# ==============================================================================
def _ask_password(label: str) -> str:
    return pwinput.pwinput(
        prompt=f"  {Theme.BLUE}{Theme.BOLD}❯{Theme.RESET} {Theme.WHITE}{label}{Theme.RESET}",
        mask="*"
    ).strip()

def register_cli():
    clear_screen()
    print_banner("PUBLISHER ACCOUNT REGISTRATION")
    draw_box(
        "REGISTRASI PUBLISHER BARU",
        [
            f"{Theme.GRAY}Buat akun publisher untuk menyimpan riwayat harga & log.{Theme.RESET}",
            f"{Theme.CYAN}•{Theme.RESET} Email harus valid (contoh: studio@domain.com)",
            f"{Theme.CYAN}•{Theme.RESET} Password minimal 6 karakter (terenkripsi SHA-256 + Salt)",
            f"{Theme.GRAY}Ketik '{CANCEL_WORD}' pada Username/Email untuk kembali ke menu awal.{Theme.RESET}"
        ],
        width=70
    )

    users = load_json(DB_USERS_FILE, [])

    # Username: ulangi sampai terisi & belum dipakai
    while True:
        username = prompt_input("Username : ")
        if username.lower() == CANCEL_WORD:
            return
        if not username:
            msg_error("Username tidak boleh kosong.")
            continue
        if any(u["username"] == username for u in users):
            msg_error("Username sudah terdaftar. Pilih username lain.")
            continue
        break

    # Email: ulangi sampai format valid & belum dipakai
    while True:
        email = prompt_input("Email    : ").lower()
        if email == CANCEL_WORD:
            return
        if not validate_email(email):
            msg_error("Format email tidak valid (contoh: studio@domain.com).")
            continue
        if any(u["email"] == email for u in users):
            msg_error("Email sudah terdaftar. Gunakan email lain.")
            continue
        break

    # Password: ulangi sampai minimal 6 karakter
    while True:
        password = _ask_password("Password (min. 6 karakter): ")
        if len(password) >= 6:
            break
        msg_error("Password harus terdiri dari minimal 6 karakter.")

    salt = generate_salt()
    users.append({
        "username": username,
        "email": email,
        "password_hash": hash_password(password, salt),
        "salt": salt,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(DB_USERS_FILE, users)
    log_activity(username, "register", "Registrasi akun publisher baru")
    msg_success("Registrasi berhasil! Silakan masuk menggunakan akun Anda.")
    pause()

_failed_logins = {}  # {identifier: {"count": int, "locked_until": float}}

def _lock_seconds_left(key: str) -> int:
    """Sisa detik akun terkunci (0 kalau tidak terkunci)."""
    info = _failed_logins.get(key)
    if not info:
        return 0
    left = info["locked_until"] - time.time()
    if left > 0:
        return int(left) + 1
    if info["locked_until"]:  # kunci sudah habis, reset hitungan
        _failed_logins.pop(key)
    return 0

def _record_failure(key: str) -> int:
    """Catat gagal login. Return sisa percobaan."""
    info = _failed_logins.setdefault(key, {"count": 0, "locked_until": 0.0})
    info["count"] += 1
    if info["count"] >= MAX_LOGIN_ATTEMPTS:
        info["locked_until"] = time.time() + LOCKOUT_SECONDS
    return MAX_LOGIN_ATTEMPTS - info["count"]

def _find_user(users: list, identifier: str):
    for u in users:
        if u["username"] == identifier or u["email"] == identifier.lower():
            return u
    return None

def login_cli():
    """Login dengan batas percobaan. Saat gagal, user diminta mengisi ulang di sini
    (tidak keluar ke menu) sampai berhasil, akun terkunci, atau mengetik 'batal'."""
    clear_screen()
    print_banner("PUBLISHER AUTHENTICATION PORTAL")
    draw_box(
        "MASUK KE REGIOVAL CLI",
        [
            f"{Theme.GRAY}Masukkan kredensial akun publisher Anda untuk melanjutkan.{Theme.RESET}",
            f"{Theme.GRAY}Maksimal {MAX_LOGIN_ATTEMPTS} percobaan. Ketik '{CANCEL_WORD}' pada Username untuk kembali.{Theme.RESET}"
        ],
        width=70
    )

    users = load_json(DB_USERS_FILE, [])

    while True:
        identifier = prompt_input("Username / Email : ")
        if identifier.lower() == CANCEL_WORD:
            return None
        if not identifier:
            msg_error("Username / Email tidak boleh kosong.")
            continue

        matched = _find_user(users, identifier)
        # Username & email milik akun yang sama berbagi satu hitungan percobaan
        key = matched["username"].lower() if matched else identifier.lower()

        left = _lock_seconds_left(key)
        if left:
            msg_error(f"Terlalu banyak percobaan gagal. Coba lagi dalam {left} detik.")
            log_activity(identifier, "login_diblokir", "Percobaan login saat terkunci")
            pause()
            return None

        password = _ask_password("Password         : ")

        if matched and verify_password(password, matched["password_hash"], matched.get("salt")):
            _failed_logins.pop(key, None)
            msg_success(f"Selamat datang kembali, {matched['username']}!")
            log_activity(matched["username"], "login", "Login berhasil")
            time.sleep(0.8)
            return matched

        reason = "Password salah" if matched else "Username/email tidak ditemukan"
        remaining = _record_failure(key)
        msg_error("Kredensial salah atau akun tidak ditemukan.")
        log_activity(identifier, "login_gagal", reason)
        if remaining > 0:
            msg_info(f"Sisa percobaan: {remaining}")
            continue

        msg_error(f"Akun dikunci selama {LOCKOUT_SECONDS} detik.")
        log_activity(identifier, "login_dikunci", f"Gagal {MAX_LOGIN_ATTEMPTS}x berturut-turut")
        pause()
        return None