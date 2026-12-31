import json
import os
from datetime import datetime, timezone
from pathlib import Path
import requests

URL = os.environ["KI_PXWEB_URL"]
QUERY = json.loads(os.environ["KI_QUERY_JSON"])
MA_WINDOW = int(os.environ.get("KI_MA_WINDOW", "6"))
OUT_PATH = Path(os.environ.get("MACRO_OUT_PATH", "macro.json"))


def load_existing_macro(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def main() -> None:
    res = requests.post(URL, json=QUERY, timeout=30)
    res.raise_for_status()
    data = res.json()

    values = [float(v) for v in data.get("value", []) if v is not None]
    if not values:
        raise ValueError("Inga numeriska värden i PxWeb-svaret.")

    latest = round(values[-1], 2)
    window = values[-MA_WINDOW:]
    ma = round(sum(window) / len(window), 2)

    dim_time = data.get("dimension", {}).get("Tid", {}).get("category", {}).get("label", {})
    labels = list(dim_time.values())
    period = labels[-1] if labels else "unknown"

    payload = load_existing_macro(OUT_PATH)
    indicators = payload.get("indicators")
    if not isinstance(indicators, dict):
        indicators = {}

    payload.update({
        "source": "Konjunkturinstitutet (PxWeb)",
        "period": period,
        "value": latest,
        "ma_window": MA_WINDOW,
        "ma": ma,
        "above_110": latest > 110,
        "below_ma": latest < ma,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "indicators": indicators,
    })

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
