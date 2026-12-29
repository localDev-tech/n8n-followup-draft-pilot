"""Refresh static availability examples from the Python pilot."""
import datetime as dt
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
integration = ROOT.parent / "integration-pilot"
if not integration.exists():
    integration = ROOT.parent / "followup-integration-pilot"
sys.path.insert(0, str(integration))
from availability import preview


def build():
    dates = {"normal": "2027-03-15", "spring": "2027-03-14", "fall": "2027-11-07"}
    current = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
    data = {key: preview(day, "00:00", "04:00", "America/New_York", 30, current)
            for key, day in dates.items()}
    path = ROOT / "index.html"
    html = path.read_text(encoding="utf-8")
    pattern = r'(<script id="availability-data" type="application/json">).*?(</script>)'
    html, count = re.subn(pattern, lambda m: m[1] + json.dumps(data, separators=(",", ":")) + m[2],
                          html, count=1, flags=re.S)
    if count != 1:
        raise ValueError("Availability data element not found")
    path.write_text(html, encoding="utf-8")
    return {key: len(value) for key, value in data.items()}


if __name__ == "__main__":
    print(build())
