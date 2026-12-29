import json
import os
from datetime import datetime, timezone
import requests

URL = os.environ["KI_PXWEB_URL"]
QUERY = json.loads(os.environ["KI_QUERY_JSON"])
MA_WINDOW = int(os.environ.get("KI_MA_WINDOW", "6"))
OUT_PATH = os.environ.get("MACRO_OUT_PATH", "macro.json")


def main() -> None:
    res = requests.post(URL, json=QUERY, timeout=30)
    res.raise_for_status()
    data = res.json()

    values = [v for v in data.get("value", []) if v is not None]
    if not values:
        raise ValueError("Inga numeriska värden i PxWeb-svaret.")

    latest = float(values[-1])
    window = values[-MA_WINDOW:]
    ma = round(sum(float(v) for v in window) / len(window), 2)

    dim_time = data["dimension"]["Tid"]["category"]["label"]
    labels = list(dim_time.values())
    period = labels[-1] if labels else "unknown"

    payload = {
        "source": "Konjunkturinstitutet (PxWeb)",
        "period": period,
        "value": latest,
        "ma_window": MA_WINDOW,
        "ma": ma,
        "above_110": latest > 110,
        "below_ma": latest < ma,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
