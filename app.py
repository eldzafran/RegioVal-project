import streamlit as st
from auth import init_db, register_user, login_user

# Konfigurasi halaman
st.set_page_config(
    page_title="RegioVal - Dynamic Regional Pricing Engine",
    page_icon="🎮",
    layout="wide"
)

# Inisialisasi database saat aplikasi pertama kali dimuat
init_db()

# Inisialisasi Session State untuk autentikasi
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False
if "user" not in st.session_state:
    st.session_state["user"] = {}

def render_auth_page():
    """Halaman Portal Login & Register."""
    col1, col2, col3 = st.columns([1, 1.5, 1])
    
    with col2:
        st.title("🎮 RegioVal")
        st.caption("Dynamic Regional Pricing Engine — Portal Publisher")
        st.divider()

        tab_login, tab_register = st.tabs(["🔑 Masuk (Login)", "📝 Daftar Akun (Register)"])

        # --- TAB LOGIN ---
        with tab_login:
            with st.form("form_login"):
                identifier = st.text_input("Username atau Email")
                password = st.text_input("Password", type="password")
                submit_login = st.form_submit_button("Masuk", use_container_width=True)

                if submit_login:
                    success, msg, user_data = login_user(identifier, password)
                    if success:
                        st.session_state["logged_in"] = True
                        st.session_state["user"] = user_data
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        # --- TAB REGISTER ---
        with tab_register:
            with st.form("form_register"):
                new_username = st.text_input("Username Publisher")
                new_email = st.text_input("Email Aktif")
                new_password = st.text_input("Password (min. 6 karakter)", type="password")
                confirm_password = st.text_input("Konfirmasi Password", type="password")
                submit_reg = st.form_submit_button("Buat Akun", use_container_width=True)

                if submit_reg:
                    if new_password != confirm_password:
                        st.warning("Konfirmasi password tidak cocok!")
                    else:
                        success, msg = register_user(new_username, new_email, new_password)
                        if success:
                            st.success(msg)
                        else:
                            st.error(msg)

def render_dashboard():
    """Halaman Utama Dashboard RegioVal (Hanya bisa diakses setelah Login)."""
    user = st.session_state["user"]
    
    # Sidebar Profil & Logout
    with st.sidebar:
        st.markdown(f"👤 **{user['username']}**")
        st.caption(f"📧 {user['email']}")
        if st.button("Keluar (Logout)", use_container_width=True):
            st.session_state["logged_in"] = False
            st.session_state["user"] = {}
            st.rerun()
        st.divider()

    st.title("🎮 RegioVal: Dynamic Regional Pricing Engine")
    st.info("Autentikasi berhasil! Di tahap berikutnya, modul Auto-Ingestion API dan Kalkulator Multi-Variabel akan ditempatkan di halaman ini.")

# --- ALUR UTAMA APLIKASI ---
if __name__ == "__main__":
    if not st.session_state["logged_in"]:
        render_auth_page()
    else:
        render_dashboard()