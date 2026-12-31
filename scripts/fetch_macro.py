import csv
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path
import requests

MACRO_PATH = Path("macro.json")

FRED_SERIES = {
    "curve10y2y": "T10Y2Y",
    "hyOas": "BAMLH0A0HYM2",
    "igOas": "BAMLC0A0CM",
    "t10yie": "T10YIE",
}


def load_macro(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def fetch_fred_latest(series_id: str) -> tuple[float, str] | None:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    res = requests.get(url, timeout=30)
    res.raise_for_status()
    reader = csv.reader(io.StringIO(res.text))
    next(reader, None)  # header
    latest = None
    for row in reader:
        if len(row) >= 2 and row[1] not in ("", "."):
            try:
                latest = (float(row[1]), row[0])
            except ValueError:
                continue
    return latest


def fetch_stooq_close(symbol: str) -> float | None:
    url = f"https://stooq.com/q/d/l/?s={symbol.lower()}&i=d"
    res = requests.get(url, timeout=30)
    res.raise_for_status()
    rows = list(csv.DictReader(io.StringIO(res.text)))
    for row in reversed(rows):
        close = row.get("Close")
        if close and close not in ("", "N/D"):
            try:
                return float(close)
            except ValueError:
                continue
    return None


def fetch_cape_multpl() -> float | None:
    url = "https://www.multpl.com/shiller-pe"
    res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    res.raise_for_status()
    match = re.search(r'id="current"[^>]*>.*?Current Shiller PE Ratio.*?([0-9]+(?:\.[0-9]+)?)', res.text, re.S)
    return float(match.group(1)) if match else None


def main() -> None:
    payload = load_macro(MACRO_PATH)
    indicators = payload.get("indicators")
    if not isinstance(indicators, dict):
        indicators = {}

    for key, series_id in FRED_SERIES.items():
        try:
            obs = fetch_fred_latest(series_id)
            if obs:
                val, period = obs
                if key == "t10yie":
                    payload["t10yie"] = round(val, 2)
                else:
                    indicators[key] = {"value": round(val, 2), "period": period}
        except Exception as err:
            print(f"Varning: kunde inte hämta {series_id}: {err}")

    try:
        rsp = fetch_stooq_close("rsp.us")
        spx = fetch_stooq_close("spx")
        if rsp and spx and spx != 0:
            indicators["breadth"] = {
                "value": round(rsp / spx, 3),
                "period": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
    except Exception as err:
        print(f"Varning: kunde inte hämta breadth: {err}")

    try:
        cape = fetch_cape_multpl()
        if cape is not None:
            indicators["capeRatio"] = {
                "value": round(cape, 2),
                "period": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
    except Exception as err:
        print(f"Varning: kunde inte hämta CAPE: {err}")

    payload["indicators"] = indicators
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()

    MACRO_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
