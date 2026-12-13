#!/usr/bin/env python3
"""
Пульт управления ПК/ноутбуком с телефона через локальную сеть (Wi-Fi).
Не требует установки сторонних библиотек — работает на стандартном Python 3.

Как запустить:
    python pc_remote_control.py
После запуска откройте на телефоне адрес, который появится в терминале.
"""

import html
import json
import socket
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Настройки
HOST = "0.0.0.0"  # Слушать все сетевые интерфейсы (для доступа с телефона по Wi-Fi)
PORT = 8080       # Порт сервера
PIN_CODE = ""     # Оставьте пустым "" без пароля или задайте пин-код, например "1234"

# Популярные сайты по коротким словам (можно добавлять свои)
SITE_ALIASES = {
    "ютуб": "https://www.youtube.com",
    "youtube": "https://www.youtube.com",
    "ютюб": "https://www.youtube.com",
    "гугл": "https://www.google.com",
    "google": "https://www.google.com",
    "яндекс": "https://ya.ru",
    "yandex": "https://ya.ru",
    "вк": "https://vk.com",
    "vk": "https://vk.com",
    "твич": "https://www.twitch.tv",
    "twitch": "https://www.twitch.tv",
    "кинопоиск": "https://www.kinopoisk.ru",
    "kinopoisk": "https://www.kinopoisk.ru",
    "телеграм": "https://web.telegram.org",
    "telegram": "https://web.telegram.org",
    "тг": "https://web.telegram.org",
    "вики": "https://ru.wikipedia.org",
    "википедия": "https://ru.wikipedia.org",
    "wikipedia": "https://ru.wikipedia.org",
    "гитхаб": "https://github.com",
    "github": "https://github.com",
    "нейросеть": "https://chatgpt.com",
    "chatgpt": "https://chatgpt.com",
    "музыка": "https://music.youtube.com",
    "нетфликс": "https://www.netflix.com",
    "netflix": "https://www.netflix.com",
}


def get_local_ip() -> str:
    """Определяет локальный IP-адрес ноутбука в Wi-Fi сети."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def resolve_target_url(query: str, mode: str = "auto") -> str:
    """Превращает ввод пользователя (слово, домен или запрос) в готовую ссылку."""
    raw = query.strip()
    if not raw:
        return "https://www.google.com"

    if mode == "youtube_search":
        return "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(raw)

    lower = raw.lower()
    if lower in SITE_ALIASES:
        return SITE_ALIASES[lower]

    if lower.startswith(("http://", "https://")):
        return raw

    # Если похоже на домен (есть точка, нет пробелов)
    if "." in raw and " " not in raw:
        return "https://" + raw

    # Иначе ищем в Google
    return "https://www.google.com/search?q=" + urllib.parse.quote_plus(raw)


HTML_PAGE = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="theme-color" content="#0f172a" />
  <title>Пульт управления ПК</title>
  <style>
    :root {
      --bg: #0f172a;
      --card: #1e293b;
      --card-hover: #334155;
      --accent: #3b82f6;
      --accent-hover: #2563eb;
      --text: #f8fafc;
      --muted: #94a3b8;
      --border: #334155;
      --ok: #22c55e;
      --err: #ef4444;
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 24px 16px;
    }
    .container {
      width: 100%;
      max-width: 440px;
    }
    header {
      text-align: center;
      margin-bottom: 24px;
    }
    header h1 {
      margin: 0 0 6px;
      font-size: 22px;
      font-weight: 700;
    }
    header p {
      margin: 0;
      color: var(--muted);
      font-size: 14px;
    }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
    }
    .btn-main {
      grid-column: 1 / -1;
      background: linear-gradient(135deg, #3b82f6, #2563eb);
      color: #fff;
      border: none;
      border-radius: 18px;
      padding: 22px 20px;
      font-size: 18px;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      cursor: pointer;
      box-shadow: 0 10px 25px rgba(37, 99, 235, 0.35);
      transition: transform 0.12s ease;
    }
    .btn-main:active { transform: scale(0.98); }
    .btn-quick {
      background: var(--card);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 12px;
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      transition: background 0.15s ease, transform 0.12s ease;
    }
    .btn-quick:active { background: var(--card-hover); transform: scale(0.98); }

    /* Модальное окно ввода сайта */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(2, 6, 23, 0.78);
      backdrop-filter: blur(4px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 50;
    }
    .modal-backdrop.open { display: flex; }
    .modal {
      width: 100%;
      max-width: 420px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 20px;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.5);
    }
    .modal h2 {
      margin: 0 0 8px;
      font-size: 19px;
    }
    .modal p {
      margin: 0 0 14px;
      font-size: 13px;
      color: var(--muted);
    }
    .input {
      width: 100%;
      padding: 14px 14px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-size: 16px;
      outline: none;
      margin-bottom: 12px;
    }
    .input:focus { border-color: var(--accent); }
    .mode-row {
      display: flex;
      gap: 8px;
      margin-bottom: 16px;
    }
    .chip {
      flex: 1;
      padding: 10px 8px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--muted);
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      text-align: center;
    }
    .chip.active {
      background: rgba(59, 130, 246, 0.18);
      border-color: var(--accent);
      color: #fff;
    }
    .modal-actions {
      display: flex;
      gap: 10px;
    }
    .btn-secondary {
      flex: 1;
      padding: 14px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: transparent;
      color: var(--muted);
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-primary {
      flex: 2;
      padding: 14px;
      border-radius: 12px;
      border: none;
      background: var(--accent);
      color: #fff;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-primary:active { background: var(--accent-hover); }
    .toast {
      margin-top: 18px;
      padding: 12px 14px;
      border-radius: 12px;
      font-size: 14px;
      text-align: center;
      display: none;
    }
    .toast.ok { display: block; background: rgba(34, 197, 94, 0.15); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.35); }
    .toast.err { display: block; background: rgba(239, 68, 68, 0.15); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.35); }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>💻 Пульт ноутбука</h1>
      <p>Управление браузером с телефона</p>
    </header>

    <div class="grid">
      <button class="btn-main" id="openBrowserModal">
        <span>🌐</span>
        <span>Браузер</span>
      </button>

      <button class="btn-quick" onclick="openDirect('youtube')">▶ YouTube</button>
      <button class="btn-quick" onclick="openDirect('google')">🔍 Google</button>
      <button class="btn-quick" onclick="openDirect('кинопоиск')">🎬 Кинопоиск</button>
      <button class="btn-quick" onclick="openDirect('телеграм')">✈ Telegram</button>
    </div>

    <div id="toast" class="toast"></div>
  </div>

  <!-- Окно ввода адреса / запроса -->
  <div class="modal-backdrop" id="modalBackdrop">
    <div class="modal">
      <h2>Открыть в браузере</h2>
      <p>Введите название сайта (например: <b>ютуб</b>), ссылку (<b>habr.com</b>) или поисковый запрос.</p>

      <form id="browserForm">
        <input
          type="text"
          id="siteInput"
          class="input"
          placeholder="Например: ютуб или twitch.tv"
          autocomplete="off"
          required
        />

        __PIN_FIELD__

        <div class="mode-row">
          <button type="button" class="chip active" data-mode="auto">Сайт / Google</button>
          <button type="button" class="chip" data-mode="youtube_search">Поиск в YouTube</button>
        </div>

        <div class="modal-actions">
          <button type="button" class="btn-secondary" id="closeModal">Отмена</button>
          <button type="submit" class="btn-primary">Открыть на ПК</button>
        </div>
      </form>
    </div>
  </div>

  <script>
    const backdrop = document.getElementById("modalBackdrop");
    const openBtn = document.getElementById("openBrowserModal");
    const closeBtn = document.getElementById("closeModal");
    const siteInput = document.getElementById("siteInput");
    const form = document.getElementById("browserForm");
    const toast = document.getElementById("toast");
    const chips = document.querySelectorAll(".chip");
    let currentMode = "auto";

    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        chips.forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        currentMode = chip.dataset.mode;
      });
    });

    openBtn.addEventListener("click", () => {
      backdrop.classList.add("open");
      setTimeout(() => siteInput.focus(), 50);
    });

    closeBtn.addEventListener("click", () => {
      backdrop.classList.remove("open");
    });

    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("open");
    });

    function showToast(message, isError = false) {
      toast.textContent = message;
      toast.className = "toast " + (isError ? "err" : "ok");
    }

    async function sendOpenRequest(query, mode = "auto") {
      const pinEl = document.getElementById("pinInput");
      const pin = pinEl ? pinEl.value : "";

      try {
        const res = await fetch("/api/open", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query, mode, pin })
        });
        const data = await res.json();
        if (!res.ok) {
          showToast(data.error || "Ошибка", true);
          return false;
        }
        showToast("Открыто на ноутбуке: " + data.url);
        return true;
      } catch (err) {
        showToast("Нет связи с ноутбуком", true);
        return false;
      }
    }

    async function openDirect(keyword) {
      await sendOpenRequest(keyword, "auto");
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const query = siteInput.value.trim();
      if (!query) return;
      const ok = await sendOpenRequest(query, currentMode);
      if (ok) {
        siteInput.value = "";
        backdrop.classList.remove("open");
      }
    });
  </script>
</body>
</html>
"""


class RemoteHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        # Компактный лог в терминал ноутбука
        print(f"[{self.address_string()}] {format % args}")

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path not in ("/", "/index.html"):
            self.send_error(404, "Not Found")
            return

        pin_field = ""
        if PIN_CODE:
            pin_field = (
                '<input type="password" id="pinInput" class="input" '
                'placeholder="ПИН-код доступа" inputmode="numeric" required />'
            )

        page = HTML_PAGE.replace("__PIN_FIELD__", pin_field).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self) -> None:
        if self.path != "/api/open":
            self._send_json(404, {"error": "Неизвестный маршрут"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
            data = json.loads(raw_body.decode("utf-8"))
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "Неверный формат запроса"})
            return

        if PIN_CODE and str(data.get("pin", "")) != PIN_CODE:
            self._send_json(403, {"error": "Неверный ПИН-код"})
            return

        query = str(data.get("query", "")).strip()
        mode = str(data.get("mode", "auto"))
        if not query:
            self._send_json(400, {"error": "Введите название сайта или ссылку"})
            return

        target_url = resolve_target_url(query, mode)
        opened = webbrowser.open(target_url, new=2)
        if not opened:
            self._send_json(500, {"error": "Не удалось открыть браузер на компьютере"})
            return

        print(f"Открыто в браузере: {html.unescape(target_url)}")
        self._send_json(200, {"status": "ok", "url": target_url})


def main() -> None:
    local_ip = get_local_ip()
    server = ThreadingHTTPServer((HOST, PORT), RemoteHandler)
    print("=" * 52)
    print("Сервер управления ПК запущен!")
    print(f"Откройте на телефоне (в той же Wi-Fi сети):")
    print(f"    http://{local_ip}:{PORT}")
    print("Для остановки нажмите Ctrl+C")
    print("=" * 52)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()