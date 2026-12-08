import os
import requests
from flask import Flask, request, render_template_string

app = Flask(__name__)

HTML_PAGE = """
<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Akif AI</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 16px; background: #111; color: #eee; }
    textarea { width: 100%; height: 110px; padding: 10px; border-radius: 8px; border: 1px solid #444; background: #1e1e1e; color: #fff; }
    button { margin-top: 10px; padding: 10px 20px; border: none; border-radius: 8px; background: #2ea043; color: #fff; cursor: pointer; }
    .cevap { margin-top: 20px; padding: 14px; border-radius: 8px; background: #1b222c; white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Akif AI</h1>
  <form method="POST">
    <textarea name="prompt" placeholder="Bir şeyler yaz...">{{ prompt or "" }}</textarea><br>
    <button type="submit">Gönder</button>
  </form>
  {% if reply %}
    <div class="cevap">{{ reply }}</div>
  {% endif %}
</body>
</html>
"""

def ask_gemini(prompt_text: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "GEMINI_API_KEY ortam değişkeni bulunamadı."

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent?key={api_key}"
    payload = {
        "contents": [
            {"parts": [{"text": prompt_text}]}
        ]
    }
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates", [])
    if not candidates:
        return "Yanıt alınamadı."
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts).strip() or "Boş yanıt döndü."

@app.route("/", methods=["GET", "POST"])
def index():
    reply = None
    prompt_text = ""
    if request.method == "POST":
        prompt_text = (request.form.get("prompt") or "").strip()
        if prompt_text:
            try:
                reply = ask_gemini(prompt_text)
            except Exception as e:
                reply = f"Hata oluştu: {e}"
    return render_template_string(HTML_PAGE, reply=reply, prompt=prompt_text)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
