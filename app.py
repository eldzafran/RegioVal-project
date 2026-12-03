import base64
from pathlib import Path

import streamlit as st
from auth import init_db, register_user, login_user

LOGO_PATH = Path(__file__).resolve().with_name("regioval.png")

st.set_page_config(
    page_title="RegioVal - Dynamic Regional Pricing Engine",
    page_icon="🎮",
    layout="wide"
)

init_db()

if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False
if "user" not in st.session_state:
    st.session_state["user"] = {}
if "auth_mode" not in st.session_state:
    st.session_state["auth_mode"] = "login"


def render_auth_styles(logo_data: str):
    st.markdown(
        """
        <style>
        :root {
            color-scheme: dark;
        }
        [data-testid="stAppViewContainer"] {
            background: #1b1e23;
            color: #eef1f5;
        }
        [data-testid="stHeader"], footer {
            display: none;
        }
        div[data-testid="stMainBlockContainer"] {
            max-width: 1120px;
            padding: 0 1.5rem 3rem !important;
            margin-left: auto;
            margin-right: auto;
        }
        .rv-topbar {
            box-sizing: border-box;
            width: 100vw;
            height: 60px;
            margin-left: calc(50% - 50vw);
            padding: 0 max(calc((100vw - 968px) / 2), 2rem);
            display: flex;
            align-items: center;
            background: #14171b;
        }
        .rv-top-logo {
            display: block;
            width: 76px;
            height: auto;
        }
        div[data-testid="stHorizontalBlock"] {
            padding-top: 10vh;
        }
        .rv-brand {
            min-height: 430px;
            display: flex;
            align-items: center;
            justify-content: center;
            text-align: center;
        }
        .rv-brand img {
            display: block;
            width: min(100%, 300px);
            height: auto;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) {
            box-sizing: border-box;
            min-width: 0;
            width: 100%;
            max-width: 420px;
            margin-left: auto;
            padding: 1.5rem 1.8rem 2rem;
            border: 1px solid #30353d;
            border-radius: 6px;
            background: linear-gradient(145deg, #22262d, #1e2228);
            min-height: 430px;
        }
        .rv-card-title {
            margin: 0 0 1.25rem;
            color: #eef1f5;
            font-size: 25px;
            font-weight: 700;
        }
        div[data-testid="stTextInput"] label {
            color: #9ba2ac;
            font-size: 12px;
        }
        div[data-testid="stTextInput"] input {
            min-height: 42px;
            border-color: #343942;
            border-radius: 5px;
            background: #242830;
            color: #eef1f5;
        }
        div[data-testid="stTextInput"] input:focus {
            border-color: #159cf3;
            box-shadow: 0 0 0 1px #159cf3;
        }
        div[data-testid="stFormSubmitButton"] button {
            min-height: 42px;
            border: 0;
            border-radius: 5px;
            background: #159cf3;
            color: white;
            font-weight: 600;
        }
        div[data-testid="stFormSubmitButton"] button:hover {
            background: #0788dc;
            color: white;
        }
        div[data-testid="stButton"] button {
            min-height: 38px;
            border-color: #343942;
            border-radius: 5px;
            background: transparent;
            color: #eef1f5;
        }
        div[data-testid="stButton"] button:hover {
            border-color: #159cf3;
            color: #58bce9;
        }
        @media (max-width: 760px) {
            div[data-testid="stMainBlockContainer"] {
                padding: 0 1rem 2rem;
            }
            .rv-topbar {
                margin: 0 -1rem;
                padding: 0 1.5rem;
            }
            div[data-testid="stHorizontalBlock"] {
                flex-direction: column;
                align-items: stretch;
                padding-top: 1.5rem;
            }
            div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
                box-sizing: border-box;
                width: 100% !important;
                max-width: 100% !important;
                flex: 1 1 100% !important;
            }
            .rv-brand {
                min-height: 150px;
            }
            .rv-brand img {
                width: min(68vw, 260px);
            }
            div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) {
                margin: 0 auto;
                min-height: auto;
                padding: 1.25rem 1rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class="rv-topbar">
            <img class="rv-top-logo" src="data:image/png;base64,{logo_data}" alt="RegioVal">
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_auth_page():
    """Halaman autentikasi bergaya RegioVal."""
    logo_data = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    render_auth_styles(logo_data)
    col_brand, col_form = st.columns([1.1, 1], gap="large")

    with col_brand:
        st.markdown(
            f"""
            <div class="rv-brand">
                <img src="data:image/png;base64,{logo_data}" alt="RegioVal">
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_form:
        if st.session_state["auth_mode"] == "login":
            st.markdown('<div class="rv-card-title">MASUK</div>', unsafe_allow_html=True)
            with st.form("form_login"):
                identifier = st.text_input("Email atau Username")
                password = st.text_input("Kata Sandi", type="password")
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

            if st.button("Daftar akun", use_container_width=True):
                st.session_state["auth_mode"] = "register"
                st.rerun()
        else:
            st.markdown('<div class="rv-card-title">DAFTAR AKUN</div>', unsafe_allow_html=True)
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

            if st.button("Kembali ke Masuk", use_container_width=True):
                st.session_state["auth_mode"] = "login"
                st.rerun()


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