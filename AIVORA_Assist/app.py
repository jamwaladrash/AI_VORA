import os
import sqlite3
import uuid
import streamlit as st
from dotenv import load_dotenv
from google import genai

# Configuration
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
DB_NAME = "aivora.db"

st.set_page_config(
    page_title="AIVORA Assist",
    page_icon="🤖",
    layout="wide"
)

# Database connection
def connect_db():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# Create database tables
def init_db():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                title TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT,
                role TEXT,
                content TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(chat_id)
                REFERENCES chats(id) ON DELETE CASCADE
            )
        """)

def get_chats():
    with connect_db() as conn:
        return conn.execute(
            "SELECT id, title FROM chats ORDER BY created_at DESC"
        ).fetchall()

def create_chat():
    chat_id = str(uuid.uuid4())
    with connect_db() as conn:
        conn.execute(
            "INSERT INTO chats (id, title) VALUES (?, ?)",
            (chat_id, "New Chat")
        )
    return chat_id

def get_messages(chat_id):
    with connect_db() as conn:
        return conn.execute(
            "SELECT role, content FROM messages "
            "WHERE chat_id = ? ORDER BY id",
            (chat_id,)
        ).fetchall()

def save_message(chat_id, role, content):
    with connect_db() as conn:
        conn.execute(
            "INSERT INTO messages (chat_id, role, content) "
            "VALUES (?, ?, ?)",
            (chat_id, role, content)
        )

def delete_chat(chat_id):
    with connect_db() as conn:
        conn.execute(
            "DELETE FROM chats WHERE id = ?",
            (chat_id,)
        )

# Initialize
init_db()

st.title("🤖 AIVORA Assist")
st.caption("Your Personal AI Assistant")

if not API_KEY:
    st.error("Gemini API Key missing. Check your .env file.")
    st.stop()

client = genai.Client(api_key=API_KEY)

if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None

# Sidebar
with st.sidebar:
    st.title("💬 Previous Chats")

    if st.button("➕ New Chat", use_container_width=True):
        st.session_state.current_chat_id = create_chat()
        st.rerun()

    chats = get_chats()

    for chat_id, title in chats:
        if st.button(title, key=chat_id, use_container_width=True):
            st.session_state.current_chat_id = chat_id
            st.rerun()

    if st.session_state.current_chat_id:
        st.divider()
        if st.button("🗑️ Delete Current Chat",
                     use_container_width=True):
            delete_chat(st.session_state.current_chat_id)
            st.session_state.current_chat_id = None
            st.rerun()

# Create first chat automatically
if st.session_state.current_chat_id is None:
    st.session_state.current_chat_id = create_chat()

current_id = st.session_state.current_chat_id

# Display chat history
messages = get_messages(current_id)

for role, content in messages:
    with st.chat_message(role):
        st.write(content)

# User input
question = st.chat_input("Ask AIVORA anything...")

if question:
    save_message(current_id, "user", question)

    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        with st.spinner("AIVORA is thinking..."):
            try:
                history = get_messages(current_id)

                contents = [
                    {
                        "role": "user" if role == "user" else "model",
                        "parts": [{"text": content}]
                    }
                    for role, content in history
                ]

                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=contents
                )

                answer = response.text or "No response received."

                st.write(answer)
                save_message(current_id, "assistant", answer)

                # Set title from first message
                with connect_db() as conn:
                    conn.execute(
                        """UPDATE chats SET title = ?
                           WHERE id = ? AND title = 'New Chat'""",
                        (question[:35], current_id)
                    )

            except Exception as e:
                st.error(f"Something went wrong: {e}")