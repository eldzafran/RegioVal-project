import os
import re
import sys

# Aktifkan dukungan warna ANSI di Windows CMD / PowerShell lama
if os.name == "nt":
    os.system("")

# ==============================================================================
# PALET WARNA TEMA REGIOVAL (Navy Blue, Crisp White, Cyan Accent)
# ==============================================================================
class Theme:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"

    # Warna Utama sesuai Logo RegioVal
    NAVY    = "\033[38;5;21m"     # Biru Navy Gelap (Monogram R & 'Val')
    BLUE    = "\033[38;5;33m"     # Biru Elektrik (Garis bingkai & aksen)
    CYAN    = "\033[38;5;45m"     # Biru Muda (Subjudul & sorotan)
    WHITE   = "\033[97m"          # Putih Terang ('Regio' & teks utama)
    GRAY    = "\033[38;5;245m"    # Abu-abu netral (border sekunder)

    # Warna Status & Angka
    GREEN   = "\033[38;5;46m"     # Sukses / Diskon / Profit
    YELLOW  = "\033[38;5;226m"    # Peringatan / Info
    RED     = "\033[38;5;196m"    # Error / Kenaikan harga

_ANSI_ESCAPE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

def visible_len(text: str) -> int:
    """Menghitung panjang teks tanpa kode warna ANSI agar bingkai kotak selalu presisi."""
    return len(_ANSI_ESCAPE.sub("", text))

def clear_screen():
    """Membersihkan layar terminal setiap berpindah menu/halaman."""
    os.system("cls" if os.name == "nt" else "clear")

def print_banner(subtitle: str = "DYNAMIC REGIONAL PRICING ENGINE", user_info: str = None):
    """Menampilkan Logo Geometris 'R' + Wordmark 'RegioVal' khas brand."""
    B = Theme.BLUE + Theme.BOLD
    N = Theme.NAVY + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    C = Theme.CYAN
    R = Theme.RESET

    logo_lines = [
        f"  {B}◥██████████◣{R}     {W}Regio{B}Val{R}",
        f"   {B}◥███████████◣{R}   {C}{subtitle}{R}",
        f"   {N}████{R}     {B}█████{R}  {Theme.GRAY}──────────────────────────────────────────{R}",
        f"   {N}████████████◤{R}   {Theme.GRAY}Steam Regional Pricing & Purchasing Power{R}",
        f"   {N}████{R}  {B}◥████◣{R}    {f'{Theme.GREEN}● Aktif: {W}{user_info}{R}' if user_info else f'{Theme.GRAY}● Mode : Guest / Belum Login{R}'}",
        f"   {N}████{R}    {B}◥████◣{R}",
    ]

    print()
    for line in logo_lines:
        print(line)
    print()

def draw_box(title: str, rows: list, width: int = 66, footer: str = None):
    """Menggambar panel kotak dengan border Unicode dan warna Navy/Blue."""
    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    G = Theme.GRAY
    R = Theme.RESET

    inner = width - 2
    title_str = f" {W}{title}{R} "
    pad_right = max(0, inner - visible_len(title_str) - 2)

    print(f"{B}╔══{title_str}{'═' * pad_right}╗{R}")
    for row in rows:
        if row == "---":
            print(f"{B}╟{'─' * inner}╢{R}")
            continue
        pad = max(0, inner - visible_len(row) - 2)
        print(f"{B}║{R} {row}{' ' * pad} {B}║{R}")

    if footer:
        print(f"{B}╟{'─' * inner}╢{R}")
        f_pad = max(0, inner - visible_len(footer) - 2)
        print(f"{B}║{R} {G}{footer}{R}{' ' * f_pad} {B}║{R}")

    print(f"{B}╚{'═' * inner}╝{R}")

def section_header(title: str, width: int = 66):
    """Header ringkas untuk sub-halaman input."""
    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    R = Theme.RESET
    inner = width - 2
    label = f" ◆ {W}{title}{R} "
    pad = max(0, inner - visible_len(label))
    print(f"\n{B}┌{'─' * inner}┐{R}")
    print(f"{B}│{R}{label}{' ' * pad}{B}│{R}")
    print(f"{B}└{'─' * inner}┘{R}")

def prompt_input(label: str) -> str:
    """Prompt input seragam dengan panah biru khas RegioVal."""
    return input(f"  {Theme.BLUE}{Theme.BOLD}❯{Theme.RESET} {Theme.WHITE}{label}{Theme.RESET}").strip()

def msg_success(text: str):
    print(f"  {Theme.GREEN}{Theme.BOLD}[✔]{Theme.RESET} {Theme.WHITE}{text}{Theme.RESET}")

def msg_error(text: str):
    print(f"  {Theme.RED}{Theme.BOLD}[✖]{Theme.RESET} {Theme.RED}{text}{Theme.RESET}")

def msg_info(text: str):
    print(f"  {Theme.CYAN}{Theme.BOLD}[i]{Theme.RESET} {text}")

def pause(text: str = "Tekan Enter untuk kembali ke menu..."):
    input(f"\n  {Theme.GRAY}{text}{Theme.RESET}")