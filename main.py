#!/usr/bin/env python3
"""
Мобильное приложение-пульт на Python (Kivy) для управления браузером ПК/ноутбука.
Работает в паре с сервером pc_remote_control.py, запущенным на компьютере.

Как запустить на телефоне:
1. Android (самый быстрый способ без сборки APK):
   Установите приложение Pydroid 3 из Google Play, откройте этот файл и нажмите ▶.
2. Сборка отдельного APK (на Linux / WSL):
   pip install buildozer
   buildozer init
   # Укажите в buildozer.spec: requirements = python3,kivy
   # и разрешения: android.permissions = INTERNET
   buildozer -v android debug
"""

import json
import os
import threading
import urllib.error
import urllib.request

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput

Window.clearcolor = (0.06, 0.09, 0.16, 1)  # #0f172a

CONFIG_FILE = "remote_config.json"


def load_config() -> dict:
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            pass
    return {"host": "192.168.1.100:8080", "pin": ""}


def save_config(host: str, pin: str) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"host": host, "pin": pin}, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


class RoundedButton(Button):
    def __init__(self, bg_color=(0.12, 0.16, 0.23, 1), radius=14, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self._bg_color = bg_color
        self._radius = dp(radius)

        with self.canvas.before:
            self._color_instr = Color(*self._bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])

        self.bind(pos=self._update_rect, size=self._update_rect, state=self._on_state)

    def _update_rect(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size

    def _on_state(self, _instance, state: str) -> None:
        r, g, b, a = self._bg_color
        if state == "down":
            self._color_instr.rgba = (max(0, r - 0.08), max(0, g - 0.08), max(0, b - 0.08), a)
        else:
            self._color_instr.rgba = (r, g, b, a)


class RemoteRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(18), spacing=dp(14), **kwargs)
        cfg = load_config()

        # Заголовок
        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(64), spacing=dp(4))
        header.add_widget(
            Label(
                text="Пульт ноутбука",
                font_size=dp(22),
                bold=True,
                color=(0.97, 0.98, 0.99, 1),
            )
        )
        header.add_widget(
            Label(
                text="Управление браузером по Wi-Fi",
                font_size=dp(14),
                color=(0.58, 0.64, 0.72, 1),
            )
        )
        self.add_widget(header)

        # Настройки подключения (IP:порт и ПИН)
        conn_box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(106), spacing=dp(8))
        self.host_input = TextInput(
            text=cfg.get("host", "192.168.1.100:8080"),
            hint_text="IP ноутбука (например 192.168.1.42:8080)",
            multiline=False,
            size_hint_y=None,
            height=dp(48),
            padding=[dp(12), dp(12)],
            background_color=(0.12, 0.16, 0.23, 1),
            foreground_color=(0.97, 0.98, 0.99, 1),
            hint_text_color=(0.58, 0.64, 0.72, 1),
            font_size=dp(15),
        )
        self.pin_input = TextInput(
            text=cfg.get("pin", ""),
            hint_text="ПИН-код (если задан на ПК)",
            password=True,
            multiline=False,
            size_hint_y=None,
            height=dp(48),
            padding=[dp(12), dp(12)],
            background_color=(0.12, 0.16, 0.23, 1),
            foreground_color=(0.97, 0.98, 0.99, 1),
            hint_text_color=(0.58, 0.64, 0.72, 1),
            font_size=dp(15),
        )
        conn_box.add_widget(self.host_input)
        conn_box.add_widget(self.pin_input)
        self.add_widget(conn_box)

        # Главная кнопка "Браузер"
        browser_btn = RoundedButton(
            text="Браузер",
            bg_color=(0.23, 0.51, 0.96, 1),
            radius=18,
            font_size=dp(20),
            bold=True,
            size_hint_y=None,
            height=dp(72),
            color=(1, 1, 1, 1),
        )
        browser_btn.bind(on_release=lambda _btn: self.open_browser_popup())
        self.add_widget(browser_btn)

        # Быстрые кнопки
        quick_grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(124))
        quick_sites = [
            ("YouTube", "youtube"),
            ("Google", "google"),
            ("Кинопоиск", "кинопоиск"),
            ("Telegram", "телеграм"),
        ]
        for label, keyword in quick_sites:
            btn = RoundedButton(
                text=label,
                bg_color=(0.12, 0.16, 0.23, 1),
                radius=14,
                font_size=dp(16),
                bold=True,
                color=(0.95, 0.96, 0.98, 1),
            )
            btn.bind(on_release=lambda _b, kw=keyword: self.send_open(kw, "auto"))
            quick_grid.add_widget(btn)
        self.add_widget(quick_grid)

        # Статус
        self.status_label = Label(
            text="Готово к работе. Нажмите «Браузер».",
            font_size=dp(14),
            color=(0.58, 0.64, 0.72, 1),
            halign="center",
            valign="middle",
        )
        self.status_label.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        self.add_widget(self.status_label)

    def open_browser_popup(self) -> None:
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))

        site_input = TextInput(
            hint_text="Введите сайт (ютуб, twitch.tv) или запрос",
            multiline=False,
            size_hint_y=None,
            height=dp(48),
            padding=[dp(12), dp(12)],
            background_color=(0.06, 0.09, 0.16, 1),
            foreground_color=(0.97, 0.98, 0.99, 1),
            hint_text_color=(0.58, 0.64, 0.72, 1),
            font_size=dp(15),
        )
        content.add_widget(site_input)

        # Режим: сайт/Google или поиск в YouTube
        mode_state = {"mode": "auto"}
        mode_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(42))
        btn_auto = RoundedButton(
            text="Сайт / Google",
            bg_color=(0.23, 0.51, 0.96, 1),
            radius=10,
            font_size=dp(13),
            bold=True,
        )
        btn_yt = RoundedButton(
            text="Поиск в YouTube",
            bg_color=(0.12, 0.16, 0.23, 1),
            radius=10,
            font_size=dp(13),
            bold=True,
        )

        def set_mode(new_mode: str) -> None:
            mode_state["mode"] = new_mode
            if new_mode == "auto":
                btn_auto._bg_color = (0.23, 0.51, 0.96, 1)
                btn_yt._bg_color = (0.12, 0.16, 0.23, 1)
            else:
                btn_auto._bg_color = (0.12, 0.16, 0.23, 1)
                btn_yt._bg_color = (0.23, 0.51, 0.96, 1)
            btn_auto._color_instr.rgba = btn_auto._bg_color
            btn_yt._color_instr.rgba = btn_yt._bg_color

        btn_auto.bind(on_release=lambda _b: set_mode("auto"))
        btn_yt.bind(on_release=lambda _b: set_mode("youtube_search"))
        mode_row.add_widget(btn_auto)
        mode_row.add_widget(btn_yt)
        content.add_widget(mode_row)

        actions = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(48))
        cancel_btn = RoundedButton(
            text="Отмена",
            bg_color=(0.20, 0.25, 0.33, 1),
            radius=12,
            font_size=dp(15),
        )
        open_btn = RoundedButton(
            text="Открыть на ПК",
            bg_color=(0.13, 0.77, 0.37, 1),
            radius=12,
            font_size=dp(15),
            bold=True,
        )
        actions.add_widget(cancel_btn)
        actions.add_widget(open_btn)
        content.add_widget(actions)

        popup = Popup(
            title="Открыть в браузере",
            content=content,
            size_hint=(0.92, None),
            height=dp(245),
            background_color=(0.12, 0.16, 0.23, 1),
            separator_color=(0.23, 0.51, 0.96, 1),
        )

        def submit(*_args) -> None:
            query = site_input.text.strip()
            if not query:
                return
            popup.dismiss()
            self.send_open(query, mode_state["mode"])

        cancel_btn.bind(on_release=lambda _b: popup.dismiss())
        open_btn.bind(on_release=submit)
        site_input.bind(on_text_validate=submit)
        popup.open()

    def send_open(self, query: str, mode: str) -> None:
        host = self.host_input.text.strip().rstrip("/")
        pin = self.pin_input.text.strip()
        if not host:
            self._set_status("Укажите IP и порт ноутбука.", is_error=True)
            return

        if not host.startswith(("http://", "https://")):
            base_url = f"http://{host}"
        else:
            base_url = host

        save_config(self.host_input.text.strip(), pin)
        self._set_status("Отправляю команду на ноутбук...")

        def worker() -> None:
            payload = json.dumps({"query": query, "mode": mode, "pin": pin}).encode("utf-8")
            req = urllib.request.Request(
                f"{base_url}/api/open",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    opened_url = data.get("url", query)
                    Clock.schedule_once(
                        lambda _dt: self._set_status(f"Открыто на ПК:\n{opened_url}", is_error=False)
                    )
            except urllib.error.HTTPError as err:
                try:
                    err_body = json.loads(err.read().decode("utf-8"))
                    msg = err_body.get("error", f"Ошибка сервера ({err.code})")
                except Exception:
                    msg = f"Ошибка сервера ({err.code})"
                Clock.schedule_once(lambda _dt, m=msg: self._set_status(m, is_error=True))
            except Exception:
                Clock.schedule_once(
                    lambda _dt: self._set_status(
                        "Нет связи с ноутбуком. Проверьте IP, порт и Wi-Fi.",
                        is_error=True,
                    )
                )

        threading.Thread(target=worker, daemon=True).start()

    def _set_status(self, message: str, is_error: bool = False) -> None:
        self.status_label.text = message
        self.status_label.color = (0.97, 0.44, 0.44, 1) if is_error else (0.52, 0.94, 0.67, 1)


class PCRemotePhoneApp(App):
    def build(self):
        self.title = "Пульт ПК"
        return RemoteRoot()


if __name__ == "__main__":
    PCRemotePhoneApp().run()