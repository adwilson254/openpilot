import time

import raylib_nb as rl

from openpilot.common.qrcode import make_texture
from openpilot.selfdrive.openrivian.tailscale.status import login_url, read_status
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import FontWeight, gui_app
from openpilot.system.ui.widgets import Widget


class TailscaleLogin(Widget):
  """Offroad QR login for Tailscale. Hidden once the comma is on the tailnet."""

  POLL_S = 2.0

  def __init__(self):
    super().__init__()
    self._url = ""
    self._texture: rl.Texture | None = None
    self._last_poll = 0.0
    self._shown = False

  def tick(self) -> None:
    now = time.monotonic()
    if now - self._last_poll >= self.POLL_S:
      self._last_poll = now
      self._refresh()

    if self._url and not ui_state.started and not self._shown:
      gui_app.push_widget(self)
      self._shown = True
    elif self._shown and (ui_state.started or not self._url):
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

  def _render(self, rect: rl.Rectangle) -> None:
    rl.clear_background(rl.Color(18, 21, 19, 255))
    title = gui_app.font(FontWeight.BOLD)
    body = gui_app.font(FontWeight.NORMAL)
    rl.draw_text_ex(title, "Sign in to Tailscale", rl.Vector2(rect.x + 48, rect.y + 36), 48, 0, rl.WHITE)
    rl.draw_text_ex(body, "Scan with your phone, then approve this comma.", rl.Vector2(rect.x + 48, rect.y + 100), 32, 0, rl.WHITE)
    if self._texture:
      size = min(rect.height - 180, rect.width * 0.42)
      qr = rl.Rectangle(rect.x + rect.width - size - 48, rect.y + 150, size, size)
      source = rl.Rectangle(0, 0, self._texture.width, self._texture.height)
      rl.draw_texture_pro(self._texture, source, qr, rl.Vector2(0, 0), 0, rl.WHITE)
    rl.draw_text_ex(body, self._url, rl.Vector2(rect.x + 48, rect.y + rect.height - 64), 24, 0, rl.WHITE)
