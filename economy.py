import json
import ssl
import urllib.error
import urllib.request
from datetime import datetime

from config import (
    DB_ECONOMY_CACHE, ISO3_MAP, DEFAULT_ECONOMY_DATA,
    load_json, save_json, select_continent_filter, log_activity
)
from ui import (
    Theme, clear_screen, print_banner, draw_box,
    msg_success, msg_error, msg_info, pause
)

# ==============================================================================
# MODUL 2: AUTO-INGESTION KURS & WORLD BANK API (D3)
# ==============================================================================
def _build_ssl_context(verify: bool = True):
    if not verify:
        return ssl._create_unverified_context()
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()

def fetch_json_api(url: str, timeout: int = 10):
    req = urllib.request.Request(url, headers={'User-Agent': 'RegioVal-CLI/2.4'})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_build_ssl_context(True)) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLCertVerificationError):
            with urllib.request.urlopen(req, timeout=timeout, context=_build_ssl_context(False)) as resp:
                return json.loads(resp.read().decode('utf-8'))
        raise

def fetch_world_bank_indicator(indicator_code: str) -> dict:
    countries = ";".join(ISO3_MAP.values())
    url = f"https://api.worldbank.org/v2/country/{countries}/indicator/{indicator_code}?format=json&mrnev=1&per_page=50"
    data = fetch_json_api(url)
    results = {}
    if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
        for entry in data[1]:
            iso3 = entry.get("countryiso3code")
            val = entry.get("value")
            if iso3 and val is not None:
                results[iso3] = float(val)
    return results

def sync_economy_data(username: str = "system"):
    clear_screen()
    print_banner("LIVE MACROECONOMIC & FX SYNC", user_info=username)
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    total_regions = len(econ_data["regions"])

    draw_box(
        "SINKRONISASI DATA EKONOMI PUBLIK",
        [
            f"Target Wilayah : {Theme.WHITE}{total_regions} Negara Pasar Utama Steam{Theme.RESET}",
            f"Sumber Kurs    : {Theme.CYAN}open.er-api.com (ExchangeRate API){Theme.RESET}",
            f"Sumber Makro   : {Theme.CYAN}api.worldbank.org (PPP, GNI, CPI Inflation){Theme.RESET}"
        ],
        width=68
    )

    success_fx = False
    success_wb = False

    try:
        msg_info("Mengambil kurs mata uang live...")
        fx_payload = fetch_json_api("https://open.er-api.com/v6/latest/USD")
        if fx_payload.get("result") == "success":
            rates = fx_payload.get("rates", {})
            for code, reg in econ_data["regions"].items():
                curr = reg["currency"]
                if curr in rates:
                    reg["rate_usd"] = float(rates[curr])
            success_fx = True
            msg_success(f"Kurs {total_regions} mata uang berhasil diperbarui.")
    except Exception as e:
        msg_error(f"Gagal mengambil kurs live ({e}).")

    try:
        msg_info("Mengambil indikator PPP, GNI per Kapita, & Inflasi World Bank...")
        ppp_raw = fetch_world_bank_indicator("PA.NUS.PPP")
        gni_raw = fetch_world_bank_indicator("NY.GNP.PCAP.PP.CD")
        inf_raw = fetch_world_bank_indicator("FP.CPI.TOTL.ZG")

        us_gni = gni_raw.get("USA", 80000.0)

        for code, reg in econ_data["regions"].items():
            if code == "US":
                continue
            iso3 = ISO3_MAP.get(code)

            if iso3 in ppp_raw and reg["rate_usd"] > 0:
                price_level_ratio = ppp_raw[iso3] / reg["rate_usd"]
                reg["ppp_index"] = round(min(max(price_level_ratio ** 0.5, 0.35), 0.98), 2)

            if iso3 in gni_raw and us_gni > 0:
                income_ratio = gni_raw[iso3] / us_gni
                reg["income_index"] = round(min(max(income_ratio ** 0.35, 0.30), 0.98), 2)

            reg["cost_living"] = round((reg["ppp_index"] * 0.6) + (reg["income_index"] * 0.4), 2)

            if iso3 in inf_raw:
                reg["inflation"] = round(max(inf_raw[iso3] / 100.0, 0.0), 4)

        success_wb = True
        msg_success("Indikator makroekonomi World Bank berhasil diperbarui.")
    except Exception as e:
        msg_error(f"Gagal mengambil data World Bank ({e}).")

    if success_fx or success_wb:
        econ_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S (Live API)")
        econ_data["source"] = "Open Exchange Rates API + World Bank Open Data API"
        save_json(DB_ECONOMY_CACHE, econ_data)
        log_activity(username, "sync_api", "Sinkronisasi data kurs & indikator ekonomi live")
        msg_success("Cache lokal (d3_indikator_ekonomi.json) telah diperbarui!")
    else:
        msg_error("Semua API gagal dijangkau. Sistem tetap menggunakan fallback cache lokal.")

    pause()

def view_economy_indicators(username: str = "User"):
    clear_screen()
    print_banner("REGIONAL ECONOMIC INDICATORS", user_info=username)
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)
    selected_cont = select_continent_filter()
    if selected_cont is None:
        return

    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    C = Theme.CYAN
    R = Theme.RESET

    print(f"\n{B}╔{'═' * 103}╗{R}")
    header = f" INDIKATOR EKONOMI [{selected_cont.upper()}] | Update: {econ_data['last_updated']}"
    print(f"{B}║{R}{W}{header:<103}{R}{B}║{R}")
    src = f" Sumber: {econ_data.get('source', 'Cached Dataset')}"
    print(f"{B}║{R}{C}{src:<103}{R}{B}║{R}")
    print(f"{B}╠{'═' * 103}╣{R}")
    print(f"{B}║{R} {W}{'KODE':<5} {'NEGARA':<20} {'BENUA':<14} {'KURS/USD':<12} {'PPP':<7} {'INCOME':<8} {'COST':<7} {'INFLASI':<8}{R}              {B}║{R}")
    print(f"{B}╟{'─' * 103}╢{R}")

    for code, r in econ_data["regions"].items():
        cont = r.get("continent", "Lainnya")
        if selected_cont != "Semua Benua" and cont != selected_cont:
            continue
        inf_pct = r['inflation'] * 100
        inf_color = Theme.RED if inf_pct >= 10.0 else Theme.GREEN
        row_str = (
            f" {C}{code:<5}{R} {W}{r['name']:<20}{R} {cont:<14} {r['rate_usd']:<12,.2f} "
            f"{r['ppp_index']:<7.2f} {r['income_index']:<8.2f} {r['cost_living']:<7.2f} "
            f"{inf_color}{f'{inf_pct:.1f}%':<7}{R}"
        )
        print(f"{B}║{R}{row_str}               {B}║{R}")

    print(f"{B}╚{'═' * 103}╝{R}")
    pause()