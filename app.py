import os, time, json, threading, requests
from http.server import BaseHTTPRequestHandler, HTTPServer
from playwright.sync_api import sync_playwright

TG_TOKEN = os.getenv("TG_TOKEN", "")
ANTHROPIC_KEY = os.getenv("ANTHROPIC_KEY", "")
API_URL = f"https://api.telegram.org/bot{TG_TOKEN}"

def send(chat_id, text):
    try:
        requests.post(f"{API_URL}/sendMessage", json={
            "chat_id": chat_id, "text": text[:4000]
        }, timeout=10)
    except Exception:
        pass

def solve_ai(qtext):
    try:
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 30,
                "messages": [{
                    "role": "user",
                    "content": "TOFAS test question. Reply ONLY with the final answer (number or A/B/C/D). No explanation.\n\n" + qtext
                }]
            },
            timeout=30
        )
        return r.json()["content"][0]["text"].strip()
    except Exception as e:
        return "ERR"

def run_tofas(chat_id, username, password):
    send(chat_id, "🚀 فتح المتصفح والدخول على QUREO...")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
            )
            page = browser.new_page()
            page.goto("https://portal.qureo.education", wait_until="networkidle", timeout=60000)

            # Login
            for sel in ['input[name="login_id"]', 'input[name="username"]', 'input[type="text"]']:
                loc = page.locator(sel).first
                if loc.count():
                    loc.fill(username)
                    break
            for sel in ['input[name="password"]', 'input[type="password"]']:
                loc = page.locator(sel).first
                if loc.count():
                    loc.fill(password)
                    break
            for sel in ['button[type="submit"]', 'button:has-text("ログイン")', 'button:has-text("Login")']:
                loc = page.locator(sel).first
                if loc.count():
                    loc.click()
                    break

            page.wait_for_load_state("networkidle", timeout=30000)
            send(chat_id, "✅ تم تسجيل الدخول")

            # Start TOFAS
            for sel in ['a:has-text("TOFAS")', 'button:has-text("TOFAS")', 'text=テスト', 'a:has-text("テスト")']:
                loc = page.locator(sel).first
                if loc.count():
                    loc.click()
                    break
            page.wait_for_load_state("networkidle", timeout=20000)

            # Solve loop
            for n in range(1, 300):
                try:
                    page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:
                    pass
                if page.locator('text=終了').count() or page.locator('text=結果').count():
                    send(chat_id, "🏁 الامتحان خلص!")
                    break
                qtext = ""
                for sel in ['main', '[role="main"]', '.question', 'body']:
                    loc = page.locator(sel).first
                    if loc.count():
                        qtext = loc.inner_text()[:2500]
                        if len(qtext) > 15:
                            break
                if not qtext:
                    time.sleep(1.5)
                    continue
                ans = solve_ai(qtext)
                send(chat_id, f"س{n}: {ans}")
                inp = page.locator('input[type="text"], input[type="number"], input:not([type])').first
                if inp.count():
                    inp.fill(ans)
                else:
                    for sel in [f'label:has-text("{ans}")', f'button:has-text("{ans}")', f'input[value="{ans}"]']:
                        loc = page.locator(sel).first
                        if loc.count():
                            loc.click()
                            break
                for sel in ['button:has-text("次へ")', 'button:has-text("Next")', 'button:has-text("送信")', 'button[type="submit"]']:
                    loc = page.locator(sel).first
                    if loc.count():
                        loc.click()
                        break
                time.sleep(0.7)
            browser.close()
    except Exception as e:
        send(chat_id, f"❌ خطأ: {str(e)[:200]}")

# Web server للـ Render
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")
    def log_message(self, *a): pass

def keep_alive():
    port = int(os.getenv("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), H).serve_forever()

def ping_self():
    url = os.getenv("RENDER_EXTERNAL_URL")
    while True:
        time.sleep(600)
        if url:
            try: requests.get(url, timeout=10)
            except Exception: pass

def tg_loop():
    last = 0
    while True:
        try:
            r = requests.get(f"{API_URL}/getUpdates", params={"offset": last+1, "timeout": 30}, timeout=40).json()
            for u in r.get("result", []):
                last = u["update_id"]
                msg = u.get("message", {})
                cid = msg.get("chat", {}).get("id")
                txt = (msg.get("text") or "").strip()
                if not cid or not txt: continue
                if txt == "/start":
                    send(cid, "ابعت: /go كود_الطالب كلمة_المرور")
                elif txt.startswith("/go"):
                    parts = txt.split()
                    if len(parts) < 3:
                        send(cid, "الاستخدام: /go 3536252 Lm7A9yQ_")
                        continue
                    threading.Thread(target=run_tofas, args=(cid, parts[1], parts[2]), daemon=True).start()
        except Exception:
            time.sleep(3)

if __name__ == "__main__":
    threading.Thread(target=keep_alive, daemon=True).start()
    threading.Thread(target=ping_self, daemon=True).start()
    tg_loop()
