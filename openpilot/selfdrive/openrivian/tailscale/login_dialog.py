import os
import subprocess
import time
from pathlib import Path

import raylib_nb as rl

from openpilot.common.qrcode import make_texture
from openpilot.selfdrive.openrivian.tailscale.status import login_url, read_status, valid_control_plane, valid_token
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import FontWeight, gui_app
from openpilot.system.ui.widgets import DialogResult, Widget
from openpilot.system.ui.widgets.button import Button
from openpilot.system.ui.widgets.keyboard import Keyboard

ROOT = Path("/data/tailscale")
LOGIN_SH = ROOT / "login.sh"


class TailscaleLogin(Widget):
  """Offroad login. QR is the default. A second mode accepts a control plane and token."""

  POLL_S = 2.0

  def __init__(self):
    super().__init__()
    self._url = ""
    self._texture: rl.Texture | None = None
    self._last_poll = 0.0
    self._shown = False
    self._manual = False
    self._server = ""
    self._token = ""
    self._message = ""
    self._keyboard = Keyboard(min_text_size=1, password_mode=False)
    self._mode_btn = Button("Control plane and token", self._toggle_mode, font_size=22)
    self._server_btn = Button("Control plane", self._edit_server, font_size=22)
    self._token_btn = Button("Token", self._edit_token, font_size=22)
    self._connect_btn = Button("Connect", self._connect, font_size=22)

  def tick(self) -> None:
    now = time.monotonic()
    if now - self._last_poll >= self.POLL_S:
      self._last_poll = now
      self._refresh()

    needs_login = (not ui_state.started) and read_status().get("BackendState") != "Running" and LOGIN_SH.is_file()
    if needs_login and not self._shown:
      gui_app.push_widget(self)
      self._shown = True
    elif self._shown and not needs_login:
      gui_app.pop_widget()
      self._shown = False

  def _refresh(self) -> None:
    url = "" if ui_state.started else login_url(read_status())
    if url == self._url:
      return
    if self._texture and self._texture.id != 0:
      rl.unload_texture(self._texture)
      self._texture = None
    self._url = url
    if url:
      self._texture = make_texture(url)

  def _toggle_mode(self) -> None:
    self._manual = not self._manual
    self._message = ""
    self._mode_btn.set_text("Use QR login" if self._manual else "Control plane and token")

  def _edit_server(self) -> None:
    self._open_keyboard("Control plane URL", self._server, self._save_server, password=False)

  def _edit_token(self) -> None:
    self._open_keyboard("Auth token", self._token, self._save_token, password=True)

  def _open_keyboard(self, title: str, current: str, save, password: bool) -> None:
    self._keyboard.reset()
    self._keyboard.set_title(title)
    self._keyboard.set_text(current)
    self._keyboard._password_mode = password

    def done(result: DialogResult) -> None:
      if result == DialogResult.CONFIRM:
        save(self._keyboard.text.strip())

    self._keyboard.set_callback(done)
    gui_app.push_widget(self._keyboard)

  def _save_server(self, value: str) -> None:
    self._server = value
    self._message = "" if valid_control_plane(value) else "Control plane must be an https URL"

  def _save_token(self, value: str) -> None:
    self._token = value
    self._message = "" if valid_token(value) else "Token format is not valid"

  def _connect(self) -> None:
    if not valid_control_plane(self._server):
      self._message = "Control plane must be an https URL"
      return
    if not valid_token(self._token):
      self._message = "Token format is not valid"
      return
    try:
      ROOT.mkdir(parents=True, exist_ok=True)
      server_path = ROOT / "login_server"
      key_path = ROOT / "auth_key"
      server_path.write_text(self._server.strip() + "\n")
      key_path.write_text(self._token.strip() + "\n")
      os.chmod(key_path, 0o600)
      subprocess.Popen(["bash", str(LOGIN_SH)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
      self._token = ""
      self._message = "Connecting with the control plane and token"
    except OSError:
      self._message = "Could not start Tailscale login"

  def _render(self, rect: rl.Rectangle) -> None:
    rl.clear_background(rl.Color(18, 21, 19, 255))
    title = gui_app.font(FontWeight.BOLD)
    body = gui_app.font(FontWeight.NORMAL)
    compact = rect.height < 400
    pad = 16 if compact else 36
    title_size = 26 if compact else 40
    rl.draw_text_ex(title, "Sign in to Tailscale", rl.Vector2(rect.x + pad, rect.y + 10), title_size, 0, rl.WHITE)

    btn_h = 36 if compact else 64
    mode_y = rect.y + (42 if compact else 80)
    self._mode_btn.render(rl.Rectangle(rect.x + pad, mode_y, rect.width - 2 * pad, btn_h))

    if self._manual:
      self._render_manual(rect, body, compact, pad, mode_y + btn_h + 8)
    else:
      self._render_qr(rect, body, compact, pad, mode_y + btn_h + 8)

  def _render_qr(self, rect: rl.Rectangle, body, compact: bool, pad: int, top: float) -> None:
    qr_size = 118 if compact else min(rect.height - 220, rect.width * 0.42)
    text_width = rect.width - qr_size - 3 * pad
    hint = "Scan to approve" if compact else "Scan with your phone, then approve this comma."
    rl.draw_text_ex(body, hint, rl.Vector2(rect.x + pad, top), 18 if compact else 28, 0, rl.WHITE)
    if self._url:
      shown = self._url if len(self._url) < 34 or not compact else self._url[:31] + "..."
      rl.draw_text_ex(body, shown, rl.Vector2(rect.x + pad, top + (28 if compact else 48)), 16 if compact else 22, 0, rl.WHITE)
    if self._texture:
      qr = rl.Rectangle(rect.x + rect.width - qr_size - pad, top, qr_size, qr_size)
      source = rl.Rectangle(0, 0, self._texture.width, self._texture.height)
      rl.draw_texture_pro(self._texture, source, qr, rl.Vector2(0, 0), 0, rl.WHITE)

  def _render_manual(self, rect: rl.Rectangle, body, compact: bool, pad: int, top: float) -> None:
    if not compact:
      rl.draw_text_ex(body, "Copy the control plane and token from your phone, then enter them here.",
                      rl.Vector2(rect.x + pad, top), 26, 0, rl.WHITE)
      top += 40
    width = rect.width - 2 * pad
    btn_h = 34 if compact else 64
    gap = 6 if compact else 12
    self._server_btn.set_text(self._server or "Control plane")
    self._token_btn.set_text("Token entered" if self._token else "Token")
    self._server_btn.render(rl.Rectangle(rect.x + pad, top, width, btn_h))
    self._token_btn.render(rl.Rectangle(rect.x + pad, top + btn_h + gap, width, btn_h))
    self._connect_btn.render(rl.Rectangle(rect.x + pad, top + 2 * (btn_h + gap), width, btn_h))
    if self._message:
      rl.draw_text_ex(body, self._message, rl.Vector2(rect.x + pad, top + 3 * (btn_h + gap)), 16 if compact else 24, 0, rl.WHITE)
