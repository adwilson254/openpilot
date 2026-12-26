from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_spinner_uses_openrivian_logo():
  spinner = (ROOT / "openpilot/system/ui/spinner.py").read_text()
  assert 'images/openrivian_logo.png' in spinner
  assert 'images/ap_logo.png' not in spinner


def test_openrivian_logo_is_present():
  logo = ROOT / "openpilot/selfdrive/assets/images/openrivian_logo.png"
  assert logo.is_file()
  data = logo.read_bytes()
  assert len(data) > 1000
  assert data[:3] == b'\xff\xd8\xff'
