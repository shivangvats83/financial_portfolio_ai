"""Single-owner authentication for the local portfolio workspace."""

import os
import sqlite3
from contextlib import closing
from getpass import getpass
from hashlib import pbkdf2_hmac
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes
from time import monotonic

import streamlit as st

from ui.components import heading, workspace_brand


PASSWORD_LIMIT = 256
USERNAME_LIMIT = 128
HASH_ROUNDS = 600_000
OWNER_DB = Path(__file__).resolve().parents[1] / "data" / "owner-login.db"


def _digest(password, salt):
    return pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ROUNDS)


def make_password_hash(password):
    salt = token_bytes(16)
    return f"{salt.hex()}:{_digest(password, salt).hex()}"


def _owner_credentials():
    username = os.environ.get("PORTFOLIO_LOGIN_USER", "")
    encoded_hash = os.environ.get("PORTFOLIO_PASSWORD_HASH", "")
    if not (username or encoded_hash) and OWNER_DB.is_file():
        with closing(sqlite3.connect(OWNER_DB)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'owner'").fetchone():
                row = db.execute("SELECT username, digest FROM owner WHERE id = 1").fetchone()
                if row:
                    username, encoded_hash = row
    try:
        salt_hex, digest_hex = encoded_hash.split(":")
        salt, digest = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
    except ValueError:
        return None
    if not 0 < len(username) <= USERNAME_LIMIT or len(salt) != 16 or len(digest) != 32:
        return None
    return username, salt, digest


def _create_owner(username, password):
    OWNER_DB.parent.mkdir(exist_ok=True)
    encoded_hash = make_password_hash(password)
    with closing(sqlite3.connect(OWNER_DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS owner (id INTEGER PRIMARY KEY, username TEXT, digest TEXT)")
        result = db.execute("INSERT OR IGNORE INTO owner VALUES (1, ?, ?)", (username, encoded_hash))
        return result.rowcount == 1


def render_login():
    credentials = _owner_credentials()
    setup = credentials is None
    local_server = st.get_option("server.address") in {"127.0.0.1", "::1"}
    configured_from_env = os.environ.get("PORTFOLIO_LOGIN_USER") or os.environ.get("PORTFOLIO_PASSWORD_HASH")
    with st.container(key="login_panel"):
        workspace_brand()
        if setup and (not local_server or configured_from_env):
            heading("Sign in", page=True)
            st.info("Start the app on localhost or configure owner credentials using QUICKSTART.md.")
            return

        title = "Create your login" if setup else "Sign in"
        description = (
            "Enter an email or phone number and choose a password with at least 12 characters."
            if setup else "Enter your credentials to open your portfolio."
        )
        heading(title, description, page=True)
        with st.form("sign_in", clear_on_submit=True, border=False):
            username = st.text_input("Email or phone number", max_chars=USERNAME_LIMIT).strip()
            password = st.text_input("Password", type="password", max_chars=PASSWORD_LIMIT)
            submitted = st.form_submit_button(title, type="primary", use_container_width=True)

        if submitted:
            if setup:
                if not username or not 12 <= len(password) <= PASSWORD_LIMIT:
                    st.error("Enter an email or phone number and a password with at least 12 characters.")
                    return
                if _create_owner(username, password):
                    st.session_state.signed_in = True
                st.rerun()

            now = monotonic()
            if now < st.session_state.get("next_login_attempt", 0):
                st.error("Wait a moment before trying again.")
                return

            owner, salt, digest = credentials
            username_matches = compare_digest(username.encode("utf-8"), owner.encode("utf-8"))
            password_matches = compare_digest(_digest(password, salt), digest)
            if username_matches and password_matches:
                st.session_state.pop("next_login_attempt", None)
                st.session_state.signed_in = True
                st.rerun()
            st.session_state.next_login_attempt = now + 1
            st.error("Incorrect username or password.")


def sign_out():
    st.session_state.clear()


if __name__ == "__main__":
    password = getpass("Choose your portfolio password: ")
    if not 12 <= len(password) <= PASSWORD_LIMIT:
        raise SystemExit(f"Use a password between 12 and {PASSWORD_LIMIT} characters.")
    if password != getpass("Confirm your password: "):
        raise SystemExit("The passwords do not match.")
    print(make_password_hash(password))
