from openpilot.selfdrive.openrivian.tailscale.status import login_url


def test_login_url_hidden_when_running():
  assert login_url({"BackendState": "Running", "AuthURL": "https://login.tailscale.com/a/abc"}) == ""


def test_login_url_shown_when_login_needed():
  url = "https://login.tailscale.com/a/abc"
  assert login_url({"BackendState": "NeedsLogin", "AuthURL": url}) == url


def test_login_url_empty_without_auth_url():
  assert login_url({"BackendState": "NeedsLogin", "AuthURL": ""}) == ""
