import os
import time
from flask import Flask, request, jsonify, render_template_string
from google import genai
from google.genai import types

app = Flask(__name__)

HTML_PAGE = """
<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Akif AI</title>
  <style>
    body { background: #111; color: #fff; font-family: Arial, sans-serif; max-width: 720px; margin: 24px auto; padding: 0 16px; }
    textarea { width: 100%; height: 120px; background: #1e1e1e; color: #fff; border: 1px solid #333; border-radius: 8px; padding: 12px; box-sizing: border-box; }
    button { background: #2e8b57; color: #fff; border: none; border-radius: 8px; padding: 10px 18px; margin-top: 10px; cursor: pointer; font-size: 15px; }
    #out { margin-top: 16px; padding: 14px; background: #1a1a1a; border-radius: 8px; white-space: pre-wrap; min-height: 24px; }
  </style>
</head>
<body>
  <h1>Akif AI</h1>
  <textarea id="msg" placeholder="Bir şey yaz..."></textarea>
  <button onclick="sendMsg()">Gönder</button>
  <div id="out"></div>
  <script>
    async function sendMsg() {
      const msgEl = document.getElementById("msg");
      const outEl = document.getElementById("out");
      const message = msgEl.value.trim();
      if (!message) {
        outEl.textContent = "Lütfen bir mesaj yaz.";
        return;
      }
      outEl.textContent = "Gönderiliyor...";
      try {
        const res = await fetch("/chat", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({message})
        });
        const data = await res.json();
        outEl.textContent = data.reply || data.error || "Yanıt alınamadı.";
      } catch (err) {
        outEl.textContent = "Bağlantı hatası: " + err.message;
      }
    }
  </script>
</body>
</html>
"""


def generate_with_retry(client: genai.Client, prompt: str, retries: int = 2) -> str:
    last_exc = None
    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=prompt,
            )
            return getattr(response, "text", None) or "Yanıt alınamadı."
        except Exception as exc:
            last_exc = exc
            err_str = str(exc)
            if ("503" in err_str or "UNAVAILABLE" in err_str or "timed out" in err_str.lower()) and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise last_exc


@app.get("/")
def index():
    return render_template_string(HTML_PAGE)


@app.post("/chat")
def chat():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return jsonify({"error": "GEMINI_API_KEY ortam değişkeni tanımlı değil."}), 500

    data = request.get_json(silent=True) or {}
    prompt = (data.get("message") or "").strip()
    if not prompt:
        return jsonify({"error": "Lütfen bir mesaj yaz."}), 400

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=90000),
        )
        reply = generate_with_retry(client, prompt)
        return jsonify({"reply": reply})
    except Exception as exc:
        return jsonify({"error": f"Hata oluştu: {exc}"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
