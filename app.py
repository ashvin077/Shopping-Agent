"""
Streamlit front-end for shopping_agent.py — "Modern Market" theme.
 
Run with:
    streamlit run streamlit_app.py
 
Assumes shopping_agent.py (and the src/ package it imports: src.reviews,
src.checkout, src.config) live in the same project root as this file.
"""
 
import os
import re
import uuid
import tempfile
 
import streamlit as st
 
# The agent module runs its module-level setup (LLM clients, DB engine,
# agent graph) exactly once per Python process thanks to import caching,
# so the InMemorySaver checkpointer persists across Streamlit reruns.
from src.agent.shopping_agent import agent
 
st.set_page_config(page_title="Modern Market", page_icon="🛍️", layout="centered")
 
 
def inject_html(html: str) -> None:
    """Render raw HTML/CSS without going through Streamlit's markdown parser.
 
    st.markdown(unsafe_allow_html=True) still runs content through a
    CommonMark parser. CommonMark's raw-HTML-block rule ends at the first
    blank line, so a multi-line <style> block with blank lines between rule
    groups gets cut off partway through and the remainder is re-parsed as
    plain text/paragraphs (which is what caused CSS to show up as visible
    text above the chat input). st.html() bypasses markdown parsing
    entirely, so this can't happen. Falls back gracefully on older
    Streamlit versions that predate st.html.
    """
    if hasattr(st, "html"):
        st.html(html)
    else:
        collapsed = "\n".join(line for line in html.splitlines() if line.strip() != "")
        st.markdown(collapsed, unsafe_allow_html=True)
 
 
# ---------------------------------------------------------------------------
# Design tokens & global styling — "Modern Market": near-black surface,
# violet primary + mint (organic) + amber (price) accents, geometric display
# type paired with a monospaced data face for prices/IDs/ratings.
# ---------------------------------------------------------------------------
inject_html(
    """
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet">
    <style>
      :root {
        --bg: #0F1115;
        --surface: #171A21;
        --surface-2: #1F2430;
        --border: #2A2F3A;
        --text: #EDEFF3;
        --text-muted: #8B92A5;
        --accent: #7C5CFC;
        --accent-soft: rgba(124, 92, 252, 0.14);
        --mint: #38D9A9;
        --amber: #FFB020;
      }
 
      .stApp { background: var(--bg); color: var(--text); }
 
      h1, h2, h3 { font-family: 'Space Grotesk', sans-serif; }
      body, p, span, div, .stMarkdown, textarea, input {
        font-family: 'Inter', sans-serif;
      }
 
      .hero-wrap { padding: 0.25rem 0 1.4rem 0; }
      .hero-eyebrow {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.72rem;
        letter-spacing: 0.2em;
        text-transform: uppercase;
        color: var(--accent);
        margin-bottom: 0.4rem;
      }
      .hero-title {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 2.5rem;
        font-weight: 700;
        margin: 0 0 0.3rem 0;
        background: linear-gradient(90deg, var(--text) 0%, var(--accent) 120%);
        -webkit-background-clip: text;
        background-clip: text;
        -webkit-text-fill-color: transparent;
      }
      .hero-tag { color: var(--text-muted); font-size: 1rem; }
      .hero-rule {
        margin-top: 1.1rem;
        height: 1px;
        background: linear-gradient(90deg, var(--border), transparent);
        border: none;
      }
 
      section[data-testid="stSidebar"] {
        background: var(--surface);
        border-right: 1px solid var(--border);
      }
      section[data-testid="stSidebar"] .block-container { padding-top: 2rem; }
      section[data-testid="stSidebar"] h3 {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: var(--accent);
      }
      section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] p {
        color: var(--text-muted) !important;
      }
 
      [data-testid="stFileUploaderDropzone"] {
        background: var(--surface-2);
        border: 1px dashed var(--border);
        border-radius: 12px;
      }
 
      .stButton > button {
        background: var(--surface-2);
        color: var(--text);
        border: 1px solid var(--border);
        border-radius: 10px;
        font-weight: 500;
        font-size: 0.9rem;
        padding: 0.5rem 0.9rem;
        transition: all 0.15s ease;
      }
      .stButton > button:hover {
        border-color: var(--accent);
        color: var(--accent);
        background: var(--accent-soft);
      }
      .stButton > button:disabled {
        opacity: 0.4;
      }
 
      [data-testid="stChatMessage"] { background: transparent; padding: 0.25rem 0; }
      [data-testid="stChatMessageContent"] {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 0.8rem 1.05rem;
      }
      [data-testid="stChatInput"] textarea {
        background: var(--surface) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 20px !important;
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 3px var(--accent-soft) !important;
        padding: 0.6rem 1rem !important;
      }
      [data-testid="stChatInput"] { 
      border-top: 1px solid var(--border);
      }
 
      /* ---------- Product card (signature element) ---------- */
      .product-card {
        display: flex;
        align-items: center;
        gap: 0.85rem;
        background: var(--surface-2);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 0.7rem 1rem;
        margin: 0.5rem 0;
        transition: border-color 0.15s ease;
      }
      .product-card:hover { border-color: var(--accent); }
      .product-rank {
        flex-shrink: 0;
        width: 1.9rem;
        height: 1.9rem;
        border-radius: 50%;
        background: var(--accent-soft);
        color: var(--accent);
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.8rem;
        font-weight: 600;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .product-body { flex: 1; min-width: 0; }
      .product-row { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
      .product-name { font-weight: 600; color: var(--text); }
      .product-meta {
        margin-top: 0.15rem;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.74rem;
        color: var(--text-muted);
        display: flex;
        gap: 0.75rem;
      }
      .product-meta .rating { color: var(--amber); }
      .product-price {
        flex-shrink: 0;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 600;
        font-size: 1rem;
        color: var(--text);
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 0.25rem 0.6rem;
      }
      .chip {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.66rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        padding: 0.15rem 0.5rem;
        border-radius: 999px;
        white-space: nowrap;
      }
      .chip-organic {
        background: rgba(56, 217, 169, 0.14);
        color: var(--mint);
        border: 1px solid rgba(56, 217, 169, 0.35);
      }
      .chip-standard {
        background: rgba(139, 146, 165, 0.12);
        color: var(--text-muted);
        border: 1px solid var(--border);
      }
    </style>
    """
)
 
inject_html(
    """
    <div class="hero-wrap">
      <div class="hero-eyebrow">Market Assistant</div>
      <div class="hero-title">🛍️ Shopping Agent</div>
      <div class="hero-tag">Fresh finds, fair prices, one chat away.</div>
      <hr class="hero-rule" />
    </div>
    """
)
 
# ---------------------------------------------------------------------------
# Product-line card parsing & rendering
# ---------------------------------------------------------------------------
PRODUCT_LINE_RE = re.compile(
    r"^#?(?P<num>\d+)\.\s*(?P<name>.+?)\s*\(ID:\s*(?P<id>\d+)\)\s*[-—]\s*\$(?P<price>[\d.]+)"
    r"\s*★(?P<rating>[\d.]+)\s*[-—]\s*(?P<organic>organic|non-organic)\s*$",
    re.IGNORECASE,
)
 
 
def render_product_card(match: "re.Match") -> str:
    is_organic = match.group("organic").lower() == "organic"
    chip_class = "chip-organic" if is_organic else "chip-standard"
    chip_label = "🌱 Organic" if is_organic else "Standard"
    return f"""
    <div class="product-card">
        <div class="product-rank">{match.group('num')}</div>
        <div class="product-body">
            <div class="product-row">
                <span class="product-name">{match.group('name')}</span>
                <span class="chip {chip_class}">{chip_label}</span>
            </div>
            <div class="product-meta">
                <span>ID {match.group('id')}</span>
                <span class="rating">★ {match.group('rating')}</span>
            </div>
        </div>
        <div class="product-price">${match.group('price')}</div>
    </div>
    """
 
 
def render_message_content(content: str) -> None:
    """Render assistant text, upgrading any '#N. Name (ID:X) — $P ★R — organic'
    lines into product cards; everything else renders as normal markdown."""
    buffer = []
 
    def flush():
        text = "\n".join(buffer).strip()
        if text:
            st.markdown(text)
        buffer.clear()
 
    for line in content.splitlines():
        m = PRODUCT_LINE_RE.match(line.strip())
        if m:
            flush()
            inject_html(render_product_card(m))
        else:
            buffer.append(line)
    flush()
 
 
# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
if "thread_id" not in st.session_state:
    st.session_state.thread_id = f"user-{uuid.uuid4()}"
 
if "messages" not in st.session_state:
    st.session_state.messages = []  # list of {"role": ..., "content": ...}
 
thread_config = {"configurable": {"thread_id": st.session_state.thread_id}}
 
 
def run_agent_turn(display_text: str, agent_input_text: str) -> None:
    """Append a user turn, call the agent, append and render the reply.
    Shared by both the chat input and the sidebar 'Search this image' button."""
    st.session_state.messages.append({"role": "user", "content": display_text})
    with st.chat_message("user", avatar="🧺"):
        st.markdown(display_text)
 
    with st.chat_message("assistant", avatar="🛍️"):
        with st.spinner("Checking the shelves..."):
            try:
                result = agent.invoke(
                    {"messages": [{"role": "user", "content": agent_input_text}]},
                    thread_config,
                )
                reply = result["messages"][-1].content
            except Exception as e:
                reply = f"Sorry, something went wrong: {e}"
        render_message_content(reply)
 
    st.session_state.messages.append({"role": "assistant", "content": reply})
 
 
def save_uploaded_image(image_file) -> str:
    suffix = os.path.splitext(image_file.name)[1] or ".jpg"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(image_file.getbuffer())
    tmp.close()
    return tmp.name
 
 
# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 📷 Snap a product")
    st.caption("Have a photo instead of words? Drop it here.")
    uploaded_image = st.file_uploader(
        "Product photo", type=["jpg", "jpeg", "png", "webp"], label_visibility="collapsed"
    )
    if uploaded_image is not None:
        st.image(uploaded_image, use_container_width=True)
 
    st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)
 
    search_image_clicked = st.button(
        "🔍  Search this image", use_container_width=True, disabled=uploaded_image is None
    )
    new_cart_clicked = st.button("↻  Start a new cart", use_container_width=True)
 
    if new_cart_clicked:
        st.session_state.thread_id = f"user-{uuid.uuid4()}"
        st.session_state.messages = []
        st.rerun()
 
# ---------------------------------------------------------------------------
# Render chat history
# ---------------------------------------------------------------------------
for msg in st.session_state.messages:
    avatar = "🧺" if msg["role"] == "user" else "🛍️"
    with st.chat_message(msg["role"], avatar=avatar):
        if msg["role"] == "assistant":
            render_message_content(msg["content"])
        else:
            st.markdown(msg["content"])
 
# ---------------------------------------------------------------------------
# Sidebar "Search this image" button — handled here, after history render,
# so the new turn isn't drawn twice.
# ---------------------------------------------------------------------------
if search_image_clicked and uploaded_image is not None:
    image_path = save_uploaded_image(uploaded_image)
    run_agent_turn(
        display_text="🔍 Search using the uploaded photo",
        agent_input_text=f"Here is a photo of the product I want: [Attached image path: {image_path}]",
    )
 
# ---------------------------------------------------------------------------
# Chat input
# ---------------------------------------------------------------------------
user_text = st.chat_input("What are you shopping for today?")
 
if user_text is not None:
    agent_input_text = user_text
    if uploaded_image is not None:
        image_path = save_uploaded_image(uploaded_image)
        agent_input_text = f"{user_text}\n\n[Attached image path: {image_path}]"
 
    run_agent_turn(display_text=user_text, agent_input_text=agent_input_text)
