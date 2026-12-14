import time
import getpass
import pwinput
from datetime import datetime

from config import (
    DB_USERS_FILE,
    generate_salt, hash_password, verify_password,
    validate_email, validate_number,
    load_json, save_json, log_activity, MAX_LOGIN_ATTEMPTS, LOCKOUT_SECONDS
)
from ui import (
    Theme, clear_screen, print_banner, draw_box,
    prompt_input, msg_success, msg_error, msg_info, pause
)

# ==============================================================================
# MODUL 1: AUTENTIKASI PENGGUNA (D1)
# ==============================================================================
def register_cli():
    clear_screen()
    print_banner("PUBLISHER ACCOUNT REGISTRATION")
    draw_box(
        "REGISTRASI PUBLISHER BARU",
        [
            f"{Theme.GRAY}Buat akun publisher untuk menyimpan riwayat harga & log.{Theme.RESET}",
            f"{Theme.CYAN}•{Theme.RESET} Email harus valid (contoh: studio@domain.com)",
            f"{Theme.CYAN}•{Theme.RESET} Password minimal 6 karakter (terenkripsi SHA-256 + Salt)"
        ],
        width=66
    )

    username = prompt_input("Username : ")
    email = prompt_input("Email    : ").lower()
    password = pwinput.pwinput(
    prompt=f"  {Theme.BLUE}{Theme.BOLD}❯{Theme.RESET} {Theme.WHITE}Password (min. 6 karakter): {Theme.RESET}",
    mask="*").strip()

    if not username or not validate_email(email):
        msg_error("Input tidak valid. Pastikan username terisi & format email benar.")
        pause()
        return

    valid_pw, _ = validate_number(len(password), min_val=6)
    if not valid_pw:
        msg_error("Password harus terdiri dari minimal 6 karakter.")
        pause()
        return

    users = load_json(DB_USERS_FILE, [])
    for u in users:
        if u["username"] == username or u["email"] == email:
            msg_error("Username atau Email sudah terdaftar.")
            pause()
            return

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

def login_cli():
    clear_screen()
    print_banner("PUBLISHER AUTHENTICATION PORTAL")
    draw_box(
        "MASUK KE REGIOVAL CLI",
        [f"{Theme.GRAY}Masukkan kredensial akun publisher Anda untuk melanjutkan.{Theme.RESET}"],
        width=66
    )

    identifier = prompt_input("Username / Email : ")
    key = identifier.lower()

    left = _lock_seconds_left(key)
    if left:
        msg_error(f"Terlalu banyak percobaan gagal. Coba lagi dalam {left} detik.")
        log_activity(identifier, "login_diblokir", "Percobaan login saat terkunci")
        pause()
        return None

    password = pwinput.pwinput(
    prompt=f"  {Theme.BLUE}{Theme.BOLD}❯{Theme.RESET} {Theme.WHITE}Password         : {Theme.RESET}",
    mask="*").strip()
    users = load_json(DB_USERS_FILE, [])

    reason = "Username/email tidak ditemukan"
    for u in users:
        if u["username"] == identifier or u["email"] == identifier.lower():
            if verify_password(password, u["password_hash"], u.get("salt")):
                _failed_logins.pop(key, None)
                msg_success(f"Selamat datang kembali, {u['username']}!")
                log_activity(u["username"], "login", "Login berhasil")
                time.sleep(0.8)
                return u
            reason = "Password salah"
            break

    remaining = _record_failure(key)
    msg_error("Kredensial salah atau akun tidak ditemukan.")
    log_activity(identifier, "login_gagal", reason)
    if remaining > 0:
        msg_info(f"Sisa percobaan: {remaining}")
    else:
        msg_error(f"Akun dikunci selama {LOCKOUT_SECONDS} detik.")
        log_activity(identifier, "login_dikunci", f"Gagal {MAX_LOGIN_ATTEMPTS}x berturut-turut")
    pause()
    return None