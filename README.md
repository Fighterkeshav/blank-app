## ☁️ Next-Gen Cloud IDE (Judge0 + AI)

Lightweight, browser-based IDE powered by Judge0 with a Monaco editor, console, and optional AI assistant (OpenAI or Gemini). Similar to Replit/VS Code in the cloud — open, extensible, and AI-native.

### Features
- Multi-language execution via Judge0 (Direct or RapidAPI)
- Monaco editor (syntax highlighting, themes)
- Multi-file tabs, stdin input, console output
- Optional AI assistant: explain, debug, and generate code

### Quickstart
1) Install deps
```bash
pip install -r requirements.txt
```

2) Run
```bash
streamlit run streamlit_app.py
```

3) Configure (sidebar)
- Judge0 Mode: Direct or RapidAPI
- Direct URL example: `https://ce.judge0.com`
- RapidAPI Host: `judge0-ce.p.rapidapi.com`
- RapidAPI Key: your key

### Environment Variables (optional)
- `JUDGE0_URL` (default: `https://ce.judge0.com`)
- `JUDGE0_RAPIDAPI_HOST` (default: `judge0-ce.p.rapidapi.com`)
- `JUDGE0_RAPIDAPI_KEY`
- `OPENAI_API_KEY`, `OPENAI_MODEL` (default: `gpt-4o-mini`)
- `GOOGLE_API_KEY`, `GEMINI_MODEL` (default: `gemini-1.5-flash`)

### Notes
- Some environments block public Judge0; use your own instance if needed.
- If Monaco editor fails to load, the app falls back to a simple textarea.
- Language list is cached; use "Reload Languages" in the sidebar after changing connection settings.
