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
from openpilot.system.ui.widgets.label import UnifiedLabel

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
    self._qr_label = UnifiedLabel("sign in to\ntailscale", font_size=48, font_weight=FontWeight.BOLD,
                                  text_color=rl.Color(255, 255, 255, int(255 * 0.9)), line_height=0.8)
    self._qr_hint = UnifiedLabel("scan with your phone", font_size=28, font_weight=FontWeight.NORMAL,
                                 text_color=rl.Color(255, 255, 255, int(255 * 0.55)), line_height=0.9)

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
      # Comma four QR screens use the inverted texture: light modules on black.
      self._texture = make_texture(url, inverted=True)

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
    # Match the comma four pairing screens: black field, inverted QR, label beside it.
    rl.draw_rectangle_rec(rect, rl.BLACK)
    if self._manual:
      self._render_manual(rect)
    else:
      self._render_qr(rect)

  def _render_qr(self, rect: rl.Rectangle) -> None:
    if self._texture:
      scale = rect.height / self._texture.height
      pos = rl.Vector2(round(rect.x + 8), round(rect.y))
      rl.draw_texture_ex(self._texture, pos, 0.0, scale, rl.WHITE)
      label_x = rect.x + 8 + rect.height + 24
    else:
      label_x = rect.x + 24
      error_font = gui_app.font(FontWeight.BOLD)
      rl.draw_text_ex(error_font, "waiting for login QR", rl.Vector2(rect.x + 24, rect.y + rect.height / 2 - 16), 28, 0, rl.WHITE)

    label_width = int(rect.x + rect.width - label_x - 16)
    self._qr_label.set_max_width(label_width)
    self._qr_label.set_position(label_x, rect.y + 16)
    self._qr_label.render()
    self._qr_hint.set_max_width(label_width)
    self._qr_hint.set_position(label_x, rect.y + 118)
    self._qr_hint.render()
    self._mode_btn.render(rl.Rectangle(label_x, rect.y + rect.height - 48, max(160, label_width), 36))

  def _render_manual(self, rect: rl.Rectangle) -> None:
    body = gui_app.font(FontWeight.NORMAL)
    pad = 16
    self._mode_btn.render(rl.Rectangle(rect.x + pad, rect.y + 12, rect.width - 2 * pad, 40))
    top = rect.y + 60
    width = rect.width - 2 * pad
    btn_h = 40
    gap = 8
    self._server_btn.set_text(self._server or "Control plane")
    self._token_btn.set_text("Token entered" if self._token else "Token")
    self._server_btn.render(rl.Rectangle(rect.x + pad, top, width, btn_h))
    self._token_btn.render(rl.Rectangle(rect.x + pad, top + btn_h + gap, width, btn_h))
    self._connect_btn.render(rl.Rectangle(rect.x + pad, top + 2 * (btn_h + gap), width, btn_h))
    if self._message:
      rl.draw_text_ex(body, self._message, rl.Vector2(rect.x + pad, rect.y + rect.height - 28), 18, 0, rl.WHITE)
