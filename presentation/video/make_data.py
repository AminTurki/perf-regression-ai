"""Rassemble les chiffres réels utilisés par la vidéo -> public/data.json.

    python presentation/video/make_data.py
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DECK = json.loads((HERE.parent / "deck_data.json").read_text(encoding="utf-8"))
EV = DECK["evaluation"]

data = {
    "mixed_p95": DECK["mixed_p95"],
    "orders_hist": DECK["orders_hist"],
    "trap": DECK["trap"],
    "contamination": DECK["contamination"],
    "detectors": {k: {"accuracy": v["accuracy"], "precision": v["regression"]["precision"],
                      "recall": v["regression"]["recall"], "false_alarms": v["false_alarms_on_stable"]}
                  for k, v in EV["detectors"].items()},
    "llm_quality": EV["llm_quality"],
}
(HERE / "public" / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
print("ok", list(data))
