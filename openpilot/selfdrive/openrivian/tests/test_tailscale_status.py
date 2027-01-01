from openpilot.selfdrive.openrivian.tailscale.status import login_url, valid_control_plane, valid_token


def test_login_url_hidden_when_running():
  assert login_url({"BackendState": "Running", "AuthURL": "https://login.tailscale.com/a/abc"}) == ""


def test_login_url_shown_when_login_needed():
  url = "https://login.tailscale.com/a/abc"
  assert login_url({"BackendState": "NeedsLogin", "AuthURL": url}) == url


def test_login_url_empty_without_auth_url():
  assert login_url({"BackendState": "NeedsLogin", "AuthURL": ""}) == ""


def test_control_plane_requires_https():
  assert valid_control_plane("https://headscale.example.com")
  assert not valid_control_plane("http://headscale.example.com")
  assert not valid_control_plane("headscale.example.com")


def test_token_rejects_spaces_and_shell_characters():
  assert valid_token("tskey-auth-abc123")
  assert not valid_token("short")
  assert not valid_token("bad token")
  assert not valid_token("bad;token")
