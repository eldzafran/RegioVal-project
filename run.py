"""Jalankan file ini untuk membuka RegioVal."""
import os
import sys
import traceback

# Pastikan file data (.json / .csv) selalu tersimpan di folder program
FOLDER = os.path.dirname(os.path.abspath(__file__))
os.chdir(FOLDER)
sys.path.insert(0, FOLDER)

try:
    from dashboard import main
    main()
except (KeyboardInterrupt, EOFError):
    print("\n[*] Program dihentikan.")
except Exception:
    traceback.print_exc()
finally:
    # Tahan jendela agar tidak langsung tertutup saat dibuka dengan klik ganda
    try:
        input("\nTekan Enter untuk menutup...")
    except (KeyboardInterrupt, EOFError):
        pass
