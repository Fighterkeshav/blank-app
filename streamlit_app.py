import os
import base64
import time
from typing import Dict, List, Optional, Tuple

import requests
import streamlit as st


# ---------------------------
# Page configuration
# ---------------------------
st.set_page_config(
    page_title="Cloud IDE (Judge0 + AI)",
    page_icon="💻",
    layout="wide",
)


# ---------------------------
# Utilities
# ---------------------------
def get_env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    return value if value is not None and value != "" else default


def b64e(raw: str) -> str:
    return base64.b64encode(raw.encode("utf-8")).decode("utf-8")


def b64d(raw: Optional[str]) -> str:
    if not raw:
        return ""
    try:
        return base64.b64decode(raw).decode("utf-8", errors="ignore")
    except Exception:
        return raw


@st.cache_data(show_spinner=False)
def fetch_languages(
    mode: str,
    direct_url: str,
    rapidapi_host: str,
    rapidapi_key: str,
) -> List[Dict]:
    """Fetch available languages from Judge0 and cache.

    Returns a list of language dicts with keys: id, name
    """
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if mode == "RapidAPI":
        headers.update({
            "X-RapidAPI-Key": rapidapi_key,
            "X-RapidAPI-Host": rapidapi_host,
        })
        url = f"https://{rapidapi_host}/languages"
    else:
        base = direct_url.rstrip("/")
        url = f"{base}/languages"

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        langs = resp.json()
        # Sort by name for nicer UX
        langs = sorted(langs, key=lambda x: x.get("name", ""))
        return langs
    except Exception:
        # Fallback to a minimal set of common languages
        return [
            {"id": 71, "name": "Python (3.x)"},
            {"id": 54, "name": "C++ (GCC)"},
            {"id": 50, "name": "C (GCC)"},
            {"id": 62, "name": "Java (OpenJDK)"},
            {"id": 63, "name": "JavaScript (Node.js)"},
            {"id": 80, "name": "Go (1.x)"},
            {"id": 51, "name": "C# (.NET)"},
            {"id": 72, "name": "Ruby (2.x)"},
            {"id": 73, "name": "Rust (1.x)"},
        ]


def editor_lang_from_name(name: str) -> str:
    n = name.lower()
    if "python" in n:
        return "python"
    if "c++" in n:
        return "cpp"
    if n.startswith("c (") or n.startswith("c ") or n == "c":
        return "c"
    if "java (" in n and "javascript" not in n:
        return "java"
    if "javascript" in n or "node" in n:
        return "javascript"
    if "typescript" in n:
        return "typescript"
    if "go" in n:
        return "go"
    if "c#" in n or "dotnet" in n or ".net" in n:
        return "csharp"
    if "rust" in n:
        return "rust"
    if "ruby" in n:
        return "ruby"
    if "php" in n:
        return "php"
    return "plaintext"


def submit_to_judge0(
    source_code: str,
    language_id: int,
    stdin_text: str,
    mode: str,
    direct_url: str,
    rapidapi_host: str,
    rapidapi_key: str,
    wait: bool = True,
) -> Tuple[Dict, Optional[str]]:
    """Submit code to Judge0 and optionally wait for result.

    Returns (response_json, error_message)
    """
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if mode == "RapidAPI":
        headers.update({
            "X-RapidAPI-Key": rapidapi_key,
            "X-RapidAPI-Host": rapidapi_host,
        })
        base = f"https://{rapidapi_host}"
    else:
        base = direct_url.rstrip("/")

    # Use base64 for safer transmission
    params = "base64_encoded=true&wait=true" if wait else "base64_encoded=true&wait=false"
    url = f"{base}/submissions?{params}"
    payload = {
        "language_id": language_id,
        "source_code": b64e(source_code),
        "stdin": b64e(stdin_text or ""),
    }

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        # If not waiting, poll until completion
        if not wait:
            token = data.get("token")
            if not token:
                return data, "Missing token from Judge0 response."
            poll_url = f"{base}/submissions/{token}?base64_encoded=true"
            t0 = time.time()
            while True:
                r = requests.get(poll_url, headers=headers, timeout=15)
                r.raise_for_status()
                j = r.json()
                status_id = j.get("status", {}).get("id", 1)
                if status_id in {3, 4, 5, 6, 7, 8, 9, 10}:
                    data = j
                    break
                if time.time() - t0 > 25:
                    break
                time.sleep(0.5)
        return data, None
    except Exception as exc:
        return {}, str(exc)


# ---------------------------
# Session state initialization
# ---------------------------
if "files" not in st.session_state:
    st.session_state.files = [
        {
            "name": "main.py",
            "language_name": "Python (3.x)",
            "editor_lang": "python",
            "language_id": 71,
            "code": 'print("Hello, Judge0!")\n',
        }
    ]

if "active_file" not in st.session_state:
    st.session_state.active_file = 0

if "stdin" not in st.session_state:
    st.session_state.stdin = ""

if "console" not in st.session_state:
    st.session_state.console = ""


# ---------------------------
# Sidebar: Settings and Assistant
# ---------------------------
with st.sidebar:
    st.header("Settings")
    mode = st.radio("Judge0 Mode", ["Direct", "RapidAPI"], horizontal=True)

    direct_url = st.text_input(
        "Judge0 URL (Direct)",
        value=get_env("JUDGE0_URL", "https://ce.judge0.com"),
        help="Base URL for a Judge0 instance (e.g., https://ce.judge0.com)",
    )
    rapidapi_host = st.text_input(
        "RapidAPI Host",
        value=get_env("JUDGE0_RAPIDAPI_HOST", "judge0-ce.p.rapidapi.com"),
    )
    rapidapi_key = st.text_input(
        "RapidAPI Key",
        value=get_env("JUDGE0_RAPIDAPI_KEY", ""),
        type="password",
    )

    cols = st.columns([1, 1])
    with cols[0]:
        refresh_langs = st.button("Reload Languages")
    with cols[1]:
        theme = st.selectbox("Editor Theme", ["vs-dark", "vs-light", "hc-black"], index=0)

    st.markdown("---")
    with st.expander("AI Assistant (optional)"):
        provider = st.selectbox("Provider", ["Off", "OpenAI", "Gemini"], index=0)
        model_openai = st.text_input("OpenAI model", value=get_env("OPENAI_MODEL", "gpt-4o-mini"))
        model_gemini = st.text_input("Gemini model", value=get_env("GEMINI_MODEL", "gemini-1.5-flash"))
        openai_key = st.text_input("OpenAI API Key", value=get_env("OPENAI_API_KEY", ""), type="password")
        google_key = st.text_input("Google API Key", value=get_env("GOOGLE_API_KEY", ""), type="password")
        prompt = st.text_area("Ask the assistant", placeholder="Explain this code, suggest improvements, or write a test...", height=150)
        ask = st.button("Ask AI")


# ---------------------------
# Load languages (cached)
# ---------------------------
if refresh_langs:
    fetch_languages.clear()

languages = fetch_languages(mode, direct_url, rapidapi_host, rapidapi_key)
lang_names = [l["name"] for l in languages]
name_to_id = {l["name"]: l["id"] for l in languages}


# ---------------------------
# Header / Toolbar
# ---------------------------
st.title("☁️ Next-Gen Cloud IDE")
st.caption("Judge0-powered multi-language execution with an AI-native workflow")

toolbar_cols = st.columns([1.2, 1, 2, 1])
with toolbar_cols[0]:
    # Active language selection affects current tab/file
    current_lang_name = st.selectbox(
        "Language",
        options=lang_names,
        index=min(0, len(lang_names) - 1),
        key="global_language_select",
    )
with toolbar_cols[1]:
    st.session_state.stdin = st.text_input("Program input (stdin)", value=st.session_state.stdin, placeholder="Input passed to your program")
with toolbar_cols[2]:
    pass
with toolbar_cols[3]:
    run_clicked = st.button("▶️ Run", type="primary")


# Keep current file's language metadata synced with selection
if languages:
    st.session_state.files[st.session_state.active_file]["language_name"] = current_lang_name
    st.session_state.files[st.session_state.active_file]["language_id"] = name_to_id.get(current_lang_name, 71)
    st.session_state.files[st.session_state.active_file]["editor_lang"] = editor_lang_from_name(current_lang_name)


# ---------------------------
# Editor Tabs
# ---------------------------
add_col, _, remove_col = st.columns([1, 8, 1])
with add_col:
    if st.button("➕ New file"):
        st.session_state.files.append({
            "name": f"file{len(st.session_state.files)+1}.txt",
            "language_name": current_lang_name if languages else "Plain Text",
            "editor_lang": editor_lang_from_name(current_lang_name) if languages else "plaintext",
            "language_id": name_to_id.get(current_lang_name, 71) if languages else 71,
            "code": "",
        })
        st.session_state.active_file = len(st.session_state.files) - 1
with remove_col:
    if st.button("🗑️ Close file") and len(st.session_state.files) > 1:
        idx = st.session_state.active_file
        st.session_state.files.pop(idx)
        st.session_state.active_file = max(0, idx - 1)


tab_labels = [f["name"] for f in st.session_state.files]
tabs = st.tabs(tab_labels)


# Prefer Monaco via streamlit-code-editor; gracefully fallback to textarea if unavailable
try:
    from streamlit_code_editor import code_editor as monaco_editor
    HAS_MONACO = True
except Exception:
    HAS_MONACO = False


def render_editor(initial_code: str, editor_lang: str, height: int, key: str) -> str:
    if HAS_MONACO:
        resp = monaco_editor(
            initial_code,
            height=height,
            lang=editor_lang,
            theme=theme,
            key=key,
        )
        if isinstance(resp, dict) and "text" in resp:
            return resp["text"]
        # Some versions return a raw string
        return resp if isinstance(resp, str) else initial_code
    return st.text_area("Code", value=initial_code, height=height, key=key)


for i, (tab, file) in enumerate(zip(tabs, st.session_state.files)):
    with tab:
        # Rename file
        fn_cols = st.columns([3, 1])
        with fn_cols[0]:
            new_name = st.text_input("File name", value=file["name"], key=f"fn_{i}")
            if new_name and new_name != file["name"]:
                file["name"] = new_name
        with fn_cols[1]:
            if st.button("Set Active", key=f"active_{i}"):
                st.session_state.active_file = i

        code_updated = render_editor(
            file["code"],
            file.get("editor_lang", "plaintext"),
            height=420,
            key=f"editor_{i}",
        )
        file["code"] = code_updated


# ---------------------------
# Run via Judge0
# ---------------------------
if run_clicked:
    active = st.session_state.files[st.session_state.active_file]
    lang_id = active.get("language_id", 71)
    code = active.get("code", "")
    stdin_text = st.session_state.stdin

    with st.spinner("Submitting to Judge0..."):
        result, err = submit_to_judge0(
            source_code=code,
            language_id=lang_id,
            stdin_text=stdin_text,
            mode=mode,
            direct_url=direct_url,
            rapidapi_host=rapidapi_host,
            rapidapi_key=rapidapi_key,
            wait=True,
        )

    console_lines: List[str] = []
    if err:
        console_lines.append(f"[client-error] {err}")
    if result:
        status = result.get("status", {}).get("description", "(unknown)")
        console_lines.append(f"[status] {status}")
        out = b64d(result.get("stdout"))
        err_out = b64d(result.get("stderr"))
        comp_out = b64d(result.get("compile_output"))
        if out:
            console_lines.append("[stdout]\n" + out)
        if err_out:
            console_lines.append("[stderr]\n" + err_out)
        if comp_out:
            console_lines.append("[compiler]\n" + comp_out)
        if not any([out, err_out, comp_out]):
            console_lines.append("(no output)")
    st.session_state.console = "\n\n".join(console_lines)


# ---------------------------
# Console Output
# ---------------------------
st.markdown("---")
st.subheader("Console")

cc1, cc2 = st.columns([1, 0.2])
with cc1:
    st.code(st.session_state.console or "", language=None)
with cc2:
    if st.button("Clear Console"):
        st.session_state.console = ""


# ---------------------------
# AI Assistant (optional)
# ---------------------------
if 'ask' in locals() and ask and provider != "Off":
    active = st.session_state.files[st.session_state.active_file]
    context_snippet = active.get("code", "")[:4000]
    lang_label = active.get("language_name", "")
    system_prompt = (
        "You are an expert coding assistant embedded in a lightweight cloud IDE. "
        "Be concise, provide line-specific suggestions when relevant, and include code blocks."
    )
    user_prompt = (
        f"Language: {lang_label}\n\n" \
        f"Current file: {active.get('name')}\n\n" \
        f"Code:\n{context_snippet}\n\n" \
        f"User request:\n{prompt}"
    )

    answer = None
    error_msg = None
    try:
        if provider == "OpenAI" and openai_key:
            try:
                from openai import OpenAI
                oai = OpenAI(api_key=openai_key)
                resp = oai.chat.completions.create(
                    model=model_openai,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.2,
                )
                answer = resp.choices[0].message.content
            except Exception as inner_exc:
                error_msg = str(inner_exc)
        elif provider == "Gemini" and google_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=google_key)
                model = genai.GenerativeModel(model_gemini)
                resp = model.generate_content(system_prompt + "\n\n" + user_prompt)
                answer = getattr(resp, "text", None) or "(no response)"
            except Exception as inner_exc:
                error_msg = str(inner_exc)
        else:
            error_msg = "Missing API key for the selected provider."
    except Exception as exc:
        error_msg = str(exc)

    st.markdown("---")
    st.subheader("AI Assistant Response")
    if answer:
        st.markdown(answer)
    if error_msg:
        st.error(error_msg)

