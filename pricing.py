import csv
import time
from datetime import datetime

from config import (
    DB_ECONOMY_CACHE, DB_HISTORY_FILE, DEFAULT_ECONOMY_DATA,
    load_json, save_json, format_currency, psychological_round, fit_text,
    ask_number, backup_json, log_activity
)
from ui import (
    Theme, clear_screen, print_banner, draw_box,
    prompt_input, msg_success, msg_error, msg_info, pause
)

# ==============================================================================
# MODUL 3: KALKULATOR HARGA REGIONAL, RIWAYAT, & KOMPARASI (D4)
# ==============================================================================
DEFAULT_WEIGHTS = (0.45, 0.30, 0.15, 0.10)
DEFAULT_MAX_DISCOUNT = 75.0
DEFAULT_STORE_FEE = 30.0
DEFAULT_TAX = 10.0

def compute_region_price(
    base_usd: float,
    code: str,
    region_data: dict,
    weights: tuple = (0.45, 0.30, 0.15, 0.10),
    max_discount_pct: float = 75.0,
    store_fee_pct: float = 30.0,
    tax_pct: float = 10.0
) -> dict:
    """Menghitung rekomendasi harga regional, batas diskon, dan pendapatan bersih."""
    w_ppp, w_inc, w_cos, w_inf = weights

    if code == "US":
        rec_local = psychological_round(base_usd, "USD")
        rec_usd = rec_local
        discount_pct = 0.0
    else:
        composite_index = (
            (region_data["ppp_index"] * w_ppp) +
            (region_data["income_index"] * w_inc) +
            (region_data["cost_living"] * w_cos) +
            ((1.0 - min(region_data["inflation"], 0.5)) * w_inf)
        )
        # Terapkan batas maksimal diskon regional (batas bawah composite_index)
        min_multiplier = max(0.05, 1.0 - (max_discount_pct / 100.0))
        effective_index = max(composite_index, min_multiplier)

        adjusted_usd = base_usd * effective_index
        raw_local = adjusted_usd * region_data["rate_usd"]
        rec_local = psychological_round(raw_local, region_data["currency"])
        rec_usd = rec_local / region_data["rate_usd"]
        discount_pct = ((rec_usd - base_usd) / base_usd) * 100

    # Hitung pendapatan bersih setelah pajak/VAT dan komisi toko (Steam 30%)
    net_factor = max(0.0, (1.0 - (tax_pct / 100.0)) * (1.0 - (store_fee_pct / 100.0)))
    net_local = rec_local * net_factor
    net_usd = rec_usd * net_factor

    steam_ratio = region_data["steam_current"] / 29.99
    steam_ref = psychological_round(base_usd * steam_ratio, region_data["currency"])

    return {
        "region_code": code,
        "region_name": region_data["name"],
        "continent": region_data.get("continent", "Lainnya"),
        "currency": region_data["currency"],
        "symbol": region_data["symbol"],
        "recommended_local": rec_local,
        "recommended_usd": round(rec_usd, 2),
        "discount_percent": round(discount_pct, 2),
        "net_local": round(net_local, 2),
        "net_usd": round(net_usd, 2),
        "steam_ref_local": steam_ref
    }

def _build_recommendation_summary(items: list, base_usd: float, max_disc: float) -> list:
    """Menyusun rangkuman & rekomendasi keputusan harga bagi developer/publisher."""
    non_us = [x for x in items if x["region_code"] != "US"]
    if not non_us:
        return [f"{Theme.GRAY}Data region non-US belum tersedia untuk dirangkum.{Theme.RESET}"]

    deepest = min(non_us, key=lambda x: x["discount_percent"])
    highest = max(non_us, key=lambda x: x["discount_percent"])
    avg_disc = sum(x["discount_percent"] for x in non_us) / len(non_us)
    avg_net_usd = sum(x["net_usd"] for x in non_us) / len(non_us)

    cheaper = [x["region_code"] for x in non_us if x["recommended_local"] < x["steam_ref_local"]]
    higher = [x["region_code"] for x in non_us if x["recommended_local"] > x["steam_ref_local"]]
    capped = [x["region_code"] for x in non_us if x["discount_percent"] <= -(max_disc - 1.5)]

    deep_price = format_currency(deepest["recommended_local"], deepest["currency"], deepest["symbol"])
    high_price = format_currency(highest["recommended_local"], highest["currency"], highest["symbol"])

    cheaper_str = ", ".join(cheaper) if cheaper else "-"
    higher_str = ", ".join(higher) if higher else "-"

    # Rekomendasi keputusan otomatis berdasarkan proporsi terhadap patokan Steam
    if len(higher) > len(cheaper):
        verdict = (
            f"Mayoritas ({len(higher)}/{len(non_us)}) di atas Steam Std; pertimbangkan "
            f"turunkan harga di pasar sensitif."
        )
    elif len(cheaper) > len(higher):
        verdict = (
            f"Mayoritas ({len(cheaper)}/{len(non_us)}) lebih ramah daya beli; aman dipakai "
            f"untuk mengejar volume rilis."
        )
    else:
        verdict = "Posisi harga seimbang terhadap Steam Std; lanjut uji elastisitas (menu [2])."

    rows = [
        f"Ringkasan Global  : Avg diskon {Theme.GREEN}{avg_disc:+.1f}%{Theme.RESET} (base ${base_usd:.2f}) | "
        f"Net avg {Theme.CYAN}${avg_net_usd:.2f}/kopi{Theme.RESET}",
        f"Diskon Terdalam   : {Theme.WHITE}{deepest['region_name']} ({deepest['region_code']}){Theme.RESET} -> "
        f"{Theme.GREEN}{deep_price}{Theme.RESET} (${deepest['recommended_usd']:.2f}, {deepest['discount_percent']:+.1f}%)",
        f"Penyesuaian Tipis : {Theme.WHITE}{highest['region_name']} ({highest['region_code']}){Theme.RESET} -> "
        f"{Theme.YELLOW}{high_price}{Theme.RESET} (${highest['recommended_usd']:.2f}, {highest['discount_percent']:+.1f}%)",
        "---",
        f"Lebih Murah ({len(cheaper):>2})  : {Theme.GREEN}{cheaper_str}{Theme.RESET}",
        f"Lebih Tinggi ({len(higher):>2}) : {Theme.YELLOW}{higher_str}{Theme.RESET}",
        "---",
        f"Keputusan         : {Theme.WHITE}{verdict}{Theme.RESET}"
    ]

    if capped:
        rows.append(
            f"Batas Diskon      : {Theme.CYAN}{', '.join(capped)}{Theme.RESET} menyentuh batas -{max_disc:.0f}% "
            f"(cek margin di menu [2] PED)."
        )

    return [fit_text(r, 94) if "\033[" not in r else r for r in rows]

def calculate_regional_pricing(current_user: dict):
    clear_screen()
    print_banner("MULTI-VARIABLE REGIONAL PRICING", user_info=current_user["username"])
    econ_data = load_json(DB_ECONOMY_CACHE, DEFAULT_ECONOMY_DATA)

    draw_box(
        "KALKULATOR HARGA REGIONAL STEAM",
        [
            f"{Theme.GRAY}Masukkan nama game & harga dasar USD (boleh desimal, mis. 29.99).{Theme.RESET}",
            f"{Theme.GRAY}Ketik 'batal' pada kolom harga untuk kembali ke dashboard.{Theme.RESET}"
        ],
        width=82
    )

    game_title = prompt_input("Nama Judul Game            : ") or "Untitled Game"
    base_usd = ask_number("Harga Dasar USD (mis. 29.99): ", min_val=0.01, allow_float=True)
    if base_usd is None:
        msg_info("Perhitungan dibatalkan.")
        pause()
        return

    weights = DEFAULT_WEIGHTS
    max_disc = DEFAULT_MAX_DISCOUNT
    store_fee = DEFAULT_STORE_FEE
    tax_rate = DEFAULT_TAX
    selected_cont = "Semua Benua"
    computed_items = []
    results = []

    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    C = Theme.CYAN
    R = Theme.RESET

    w_label = f"{int(weights[0]*100)}/{int(weights[1]*100)}/{int(weights[2]*100)}/{int(weights[3]*100)}"
    print(f"\n{B}╔{'═' * 126}╗{R}")
    title_bar = (
        f" REKOMENDASI: {game_title.upper()} | Base: ${base_usd:.2f} | Bobot: {w_label} | "
        f"Max Disc: {max_disc:.0f}% | Fee+Tax: {store_fee:.0f}%+{tax_rate:.0f}%"
    )
    print(f"{B}║{R}{W}{title_bar:<126}{R}{B}║{R}")
    print(f"{B}╠{'═' * 126}╣{R}")
    print(
        f"{B}║{R} {W}{'REGION':<24} {'BENUA':<13} {'HARGA LOKAL':<17} {'SETARA':<10} "
        f"{'DISKON':<9} {'NET (LOKAL)':<17} {'NET USD':<10} {'STEAM STD':<16}{R}  {B}║{R}"
    )
    print(f"{B}╟{'─' * 126}╢{R}")

    ordered_continents = ["Asia", "Amerika", "Eropa", "Timur Tengah"] if selected_cont == "Semua Benua" else [selected_cont]

    for cont_name in ordered_continents:
        cont_discounts = []
        for code, r in econ_data["regions"].items():
            if r.get("continent") != cont_name:
                continue

            item = compute_region_price(
                base_usd, code, r,
                weights=weights,
                max_discount_pct=max_disc,
                store_fee_pct=store_fee,
                tax_pct=tax_rate
            )
            computed_items.append(item)
            cont_discounts.append(item["discount_percent"])

            region_label = fit_text(f"{item['region_name']} ({code})", 24)
            rec_str = format_currency(item["recommended_local"], item["currency"], item["symbol"])
            net_str = format_currency(item["net_local"], item["currency"], item["symbol"])
            steam_str = format_currency(item["steam_ref_local"], item["currency"], item["symbol"])
            disc_color = Theme.GREEN if item["discount_percent"] < 0 else (Theme.YELLOW if item["discount_percent"] == 0 else Theme.RED)

            print(
                f"{B}║{R} {W}{region_label:<24}{R} {C}{cont_name:<13}{R} {Theme.GREEN}{rec_str:<17}{R} "
                f"${item['recommended_usd']:<9.2f} {disc_color}{item['discount_percent']:>+7.1f}%{R}  "
                f"{Theme.CYAN}{net_str:<17}{R} ${item['net_usd']:<9.2f} {Theme.GRAY}{steam_str:<16}{R}  {B}║{R}"
            )

            results.append({
                "region_code": item["region_code"],
                "region_name": item["region_name"],
                "continent": item["continent"],
                "currency": item["currency"],
                "symbol": item["symbol"],
                "recommended_local": item["recommended_local"],
                "recommended_usd": item["recommended_usd"],
                "discount_percent": item["discount_percent"],
                "net_local": item["net_local"],
                "net_usd": item["net_usd"]
            })

        if cont_discounts and selected_cont == "Semua Benua":
            avg_disc = sum(cont_discounts) / len(cont_discounts)
            avg_text = f"   >> Rata-rata penyesuaian harga benua {cont_name}: {avg_disc:+.1f}%"
            print(f"{B}║{R}{C}{avg_text:<126}{R}{B}║{R}")
            print(f"{B}╟{'─' * 126}╢{R}")

    print(f"{B}╚{'═' * 126}╝{R}")

    print()
    summary_rows = _build_recommendation_summary(computed_items, base_usd, max_disc)
    draw_box(
        f"KESIMPULAN REKOMENDASI - {fit_text(game_title.upper(), 40)}",
        summary_rows,
        width=100
    )

    history = load_json(DB_HISTORY_FILE, [])
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user": current_user["username"],
        "game_title": game_title,
        "base_usd": base_usd,
        "continent_filter": selected_cont,
        "parameters": {
            "weights": list(weights),
            "max_discount_pct": max_disc,
            "store_fee_pct": store_fee,
            "tax_pct": tax_rate
        },
        "recommendations": results
    }
    history.append(record)
    save_json(DB_HISTORY_FILE, history)
    log_activity(
        current_user["username"], "hitung_harga",
        f"{game_title} | base ${base_usd:.2f} | max_disc {max_disc:.0f}% | fee {store_fee:.0f}%+tax {tax_rate:.0f}%"
    )
    msg_success("Hasil perhitungan otomatis tersimpan ke d4_riwayat_rekomendasi.json.")

    msg_info("Ekspor ke CSV tersedia di menu [5] Riwayat Perhitungan.")
    pause()

def _export_record_to_csv(username: str, game_title: str, recommendations: list):
    """Helper ekspor daftar rekomendasi ke file CSV."""
    safe_name = "".join(c if c.isalnum() else "_" for c in game_title)
    csv_filename = f"regioval_{safe_name}_{int(time.time())}.csv"
    fieldnames = [
        "region_code", "region_name", "continent", "currency",
        "recommended_local", "recommended_usd", "discount_percent",
        "net_local", "net_usd"
    ]
    cleaned_rows = [{k: row.get(k, "") for k in fieldnames} for row in recommendations]
    with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(cleaned_rows)
    log_activity(username, "export_csv", f"Ekspor CSV {csv_filename}")
    msg_success(f"Berhasil diekspor ke: {csv_filename}")

# ==============================================================================
# MANAJEMEN RIWAYAT: LIHAT DETAIL, EKSPOR ULANG, HAPUS, & BANDINGKAN
# ==============================================================================
def _display_history_detail(item: dict):
    """Menampilkan detail lengkap seluruh region dari satu entri riwayat."""
    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    C = Theme.CYAN
    R = Theme.RESET

    params = item.get("parameters", {})
    w = params.get("weights", [0.45, 0.30, 0.15, 0.10])
    w_str = f"{int(w[0]*100)}/{int(w[1]*100)}/{int(w[2]*100)}/{int(w[3]*100)}"
    max_d = params.get("max_discount_pct", "-")
    fee = params.get("store_fee_pct", 30)
    tax = params.get("tax_pct", 10)

    print(f"\n{B}╔{'═' * 108}╗{R}")
    head = f" DETAIL RIWAYAT: {item['game_title'].upper()} | Base: ${item['base_usd']:.2f} | Waktu: {item['timestamp']}"
    sub = f" Parameter -> Bobot: {w_str} | Max Diskon: {max_d}% | Komisi: {fee}% | Pajak: {tax}%"
    print(f"{B}║{R}{W}{head:<108}{R}{B}║{R}")
    print(f"{B}║{R}{C}{sub:<108}{R}{B}║{R}")
    print(f"{B}╠{'═' * 108}╣{R}")
    print(f"{B}║{R} {W}{'REGION':<24} {'BENUA':<14} {'HARGA LOKAL':<18} {'SETARA USD':<12} {'DISKON':<10} {'NET USD':<12}{R}            {B}║{R}")
    print(f"{B}╟{'─' * 108}╢{R}")

    for r in item.get("recommendations", []):
        sym = r.get("symbol", "")
        rec_str = format_currency(r["recommended_local"], r["currency"], sym) if sym else f"{r['currency']} {r['recommended_local']:,.2f}"
        net_usd = r.get("net_usd", round(r["recommended_usd"] * 0.63, 2))
        disc_color = Theme.GREEN if r["discount_percent"] < 0 else Theme.YELLOW
        label = fit_text(f"{r['region_name']} ({r['region_code']})", 24)
        print(
            f"{B}║{R} {W}{label:<24}{R} {C}{r.get('continent', '-'):<14}{R} {Theme.GREEN}{rec_str:<18}{R} "
            f"${r['recommended_usd']:<11.2f} {disc_color}{r['discount_percent']:>+7.1f}%{R}   ${net_usd:<11.2f}            {B}║{R}"
        )

    print(f"{B}╚{'═' * 108}╝{R}")

def view_history(current_user: dict):
    """Menampilkan daftar riwayat dan sub-menu lihat detail, ekspor ulang CSV, & hapus."""
    while True:
        clear_screen()
        print_banner("CALCULATION HISTORY ARCHIVE", user_info=current_user["username"])
        all_history = load_json(DB_HISTORY_FILE, [])
        user_hist = [h for h in all_history if h.get("user") == current_user["username"]]

        if not user_hist:
            draw_box("RIWAYAT PERHITUNGAN HARGA", [f"{Theme.GRAY}Belum ada riwayat perhitungan tersimpan.{Theme.RESET}"], width=76)
            pause()
            return

        rows = []
        for idx, item in enumerate(user_hist, 1):
            filter_info = item.get("continent_filter", "Semua Benua")
            rows.append(
                f"{Theme.CYAN}[{idx}]{Theme.RESET} {Theme.WHITE}{item['game_title']}{Theme.RESET} "
                f"(Base: ${item['base_usd']:.2f} | {filter_info}) {Theme.GRAY}[{item['timestamp']}]{Theme.RESET}"
            )
            sample_recs = item["recommendations"][:3]
            summary_str = ", ".join(
                f"{r['region_code']}: {r['currency']} {r['recommended_local']:,.0f} ({r['discount_percent']:+.1f}%)"
                for r in sample_recs
            )
            rows.append(f"    {Theme.GREEN}↳ {summary_str}{Theme.RESET}")
            if idx < len(user_hist):
                rows.append("---")

        draw_box(f"DAFTAR RIWAYAT PERHITUNGAN ({len(user_hist)} ENTRI)", rows, width=88)

        action_rows = [
            f"{Theme.CYAN}[1]{Theme.RESET} Lihat Detail Lengkap Riwayat",
            f"{Theme.CYAN}[2]{Theme.RESET} Ekspor Ulang Riwayat ke CSV",
            f"{Theme.CYAN}[3]{Theme.RESET} Hapus Satu Entri Riwayat",
            f"{Theme.CYAN}[4]{Theme.RESET} Hapus Semua Riwayat Saya",
            "---",
            f"{Theme.GRAY}[0] Kembali ke Dashboard{Theme.RESET}"
        ]
        print()
        draw_box("AKSI RIWAYAT", action_rows, width=54)
        act = prompt_input("Pilih aksi [0-4]: ")

        if act == "0":
            return
        elif act == "1":
            idx = ask_number(f"Nomor riwayat [1-{len(user_hist)}]: ", min_val=1, max_val=len(user_hist), allow_float=False)
            if idx is not None:
                _display_history_detail(user_hist[idx - 1])
                pause()
        elif act == "2":
            idx = ask_number(f"Nomor riwayat yang diekspor [1-{len(user_hist)}]: ", min_val=1, max_val=len(user_hist), allow_float=False)
            if idx is not None:
                chosen = user_hist[idx - 1]
                _export_record_to_csv(current_user["username"], chosen["game_title"], chosen["recommendations"])
                pause()
        elif act == "3":
            idx = ask_number(f"Nomor riwayat yang dihapus [1-{len(user_hist)}]: ", min_val=1, max_val=len(user_hist), allow_float=False)
            if idx is None:
                continue
            target = user_hist[idx - 1]
            confirm = prompt_input(f"Hapus riwayat '{target['game_title']}' [{target['timestamp']}]? (y/n): ").lower()
            if confirm == "y":
                backup_json(DB_HISTORY_FILE)
                all_history.remove(target)
                save_json(DB_HISTORY_FILE, all_history)
                log_activity(current_user["username"], "hapus_riwayat", f"Hapus riwayat {target['game_title']} ({target['timestamp']})")
                msg_success("Satu entri riwayat berhasil dihapus (backup otomatis tersimpan).")
            else:
                msg_info("Penghapusan dibatalkan.")
            pause()
        elif act == "4":
            delete_all_user_history(current_user)
        else:
            msg_error("Pilihan tidak valid.")
            pause()

def delete_all_user_history(user: dict):
    """Menghapus seluruh riwayat perhitungan milik user aktif dengan auto-backup."""
    history = load_json(DB_HISTORY_FILE, [])
    user_hist = [h for h in history if h.get("user") == user["username"]]
    if not user_hist:
        msg_info("Tidak ada riwayat perhitungan untuk dihapus.")
        pause()
        return

    confirm = prompt_input(f"Yakin menghapus SEMUA ({len(user_hist)}) riwayat milik '{user['username']}'? (y/n): ").lower()
    if confirm != "y":
        msg_info("Penghapusan dibatalkan.")
        pause()
        return

    backup_json(DB_HISTORY_FILE)
    remaining = [h for h in history if h.get("user") != user["username"]]
    save_json(DB_HISTORY_FILE, remaining)
    removed = len(history) - len(remaining)
    log_activity(user["username"], "hapus_data", f"Menghapus semua ({removed}) entri riwayat perhitungan")
    msg_success(f"{removed} entri riwayat berhasil dihapus (backup tersimpan di 'backups/').")
    pause()

def compare_history_calculations(current_user: dict):
    """Membandingkan dua hasil perhitungan dari riwayat pengguna secara berdampingan."""
    clear_screen()
    print_banner("COMPARE PRICING CALCULATIONS", user_info=current_user["username"])
    history = load_json(DB_HISTORY_FILE, [])
    user_hist = [h for h in history if h.get("user") == current_user["username"]]

    if len(user_hist) < 2:
        draw_box(
            "BANDINGKAN DUA HASIL PERHITUNGAN",
            [f"{Theme.YELLOW}Minimal dibutuhkan 2 riwayat perhitungan untuk melakukan komparasi.{Theme.RESET}"],
            width=76
        )
        pause()
        return

    rows = [
        f"{Theme.CYAN}[{i}]{Theme.RESET} {Theme.WHITE}{h['game_title']}{Theme.RESET} "
        f"(Base: ${h['base_usd']:.2f} | Filter: {h.get('continent_filter', 'Semua Benua')}) {Theme.GRAY}[{h['timestamp']}]{Theme.RESET}"
        for i, h in enumerate(user_hist, 1)
    ]
    draw_box("PILIH DUA RIWAYAT UNTUK DIBANDINGKAN", rows, width=86)

    msg_info("Ketik 'batal' untuk kembali ke dashboard.")
    idx1 = ask_number(f"Pilih Riwayat Pertama [1-{len(user_hist)}]: ", min_val=1, max_val=len(user_hist), allow_float=False)
    if idx1 is None:
        return
    while True:
        idx2 = ask_number(f"Pilih Riwayat Kedua   [1-{len(user_hist)}]: ", min_val=1, max_val=len(user_hist), allow_float=False)
        if idx2 is None:
            return
        if idx2 == idx1:
            msg_error("Pilih nomor yang berbeda dari riwayat pertama.")
            continue
        break

    h1 = user_hist[idx1 - 1]
    h2 = user_hist[idx2 - 1]

    map1 = {r["region_code"]: r for r in h1.get("recommendations", [])}
    map2 = {r["region_code"]: r for r in h2.get("recommendations", [])}
    common_codes = [c for c in map1.keys() if c in map2]

    if not common_codes:
        msg_error("Kedua riwayat tidak memiliki region yang sama untuk dibandingkan (filter benua berbeda).")
        pause()
        return

    B = Theme.BLUE + Theme.BOLD
    W = Theme.WHITE + Theme.BOLD
    C = Theme.CYAN
    R = Theme.RESET

    print(f"\n{B}╔{'═' * 116}╗{R}")
    title_str = f" KOMPARASI: [1] {h1['game_title']} (${h1['base_usd']:.2f})  VS  [2] {h2['game_title']} (${h2['base_usd']:.2f})"
    print(f"{B}║{R}{W}{title_str:<116}{R}{B}║{R}")
    print(f"{B}╠{'═' * 116}╣{R}")
    print(
        f"{B}║{R} {W}{'REGION':<22} {'HARGA [1]':<18} {'USD [1]':<10} {'HARGA [2]':<18} "
        f"{'USD [2]':<10} {'SELISIH USD':<13} {'SELISIH DISC':<13}{R}     {B}║{R}"
    )
    print(f"{B}╟{'─' * 116}╢{R}")

    for code in common_codes:
        r1 = map1[code]
        r2 = map2[code]
        sym = r1.get("symbol", "")
        p1_str = format_currency(r1["recommended_local"], r1["currency"], sym) if sym else f"{r1['recommended_local']:,.0f}"
        p2_str = format_currency(r2["recommended_local"], r2["currency"], sym) if sym else f"{r2['recommended_local']:,.0f}"

        diff_usd = r2["recommended_usd"] - r1["recommended_usd"]
        diff_disc = r2["discount_percent"] - r1["discount_percent"]
        diff_color = Theme.GREEN if diff_usd < 0 else (Theme.RED if diff_usd > 0 else Theme.GRAY)
        label = fit_text(f"{r1['region_name']} ({code})", 22)

        print(
            f"{B}║{R} {W}{label:<22}{R} {C}{p1_str:<18}{R} ${r1['recommended_usd']:<9.2f} "
            f"{C}{p2_str:<18}{R} ${r2['recommended_usd']:<9.2f} "
            f"{diff_color}${diff_usd:>+9.2f}    {diff_disc:>+7.1f}%{R}          {B}║{R}"
        )

    print(f"{B}╚{'═' * 116}╝{R}")
    log_activity(current_user["username"], "bandingkan_harga", f"Komparasi {h1['game_title']} vs {h2['game_title']}")
    pause()