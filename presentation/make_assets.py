"""Génère les images de la présentation (captures d'écran) avec Edge headless.

    python presentation/make_assets.py
Images écrites dans presentation/assets/.
"""

import html
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
EDGE = "C:/Program Files/Google/Chrome/Application/chrome.exe"  # Chrome : Edge headless n ecrit rien ici
PROFILE = Path(tempfile.gettempdir()) / "chrome-deck-profile"

BASE_CSS = """
body{margin:0;background:#F4F6FB;font-family:'Cascadia Mono','Consolas',monospace;}
.win{margin:24px;border-radius:14px;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.45);background:#0D1526}
.bar{background:#1F2B45;padding:10px 14px;display:flex;gap:8px;align-items:center}
.dot{width:13px;height:13px;border-radius:50%}
.ttl{color:#9AA5B6;font:13px 'Segoe UI',sans-serif;margin-left:10px}
pre{margin:0;padding:18px 22px;color:#E6EAF1;font-size:17px;line-height:1.5;white-space:pre-wrap}
.c{color:#FCA311}.ok{color:#2EC4B6}.bad{color:#FF6B6B}.mu{color:#7D8AA3}.k{color:#8EA4FF}.s{color:#C3E88D}
"""


def window(title: str, body: str) -> str:
    return (f"<!doctype html><meta charset='utf-8'><style>{BASE_CSS}</style><div class='win'><div class='bar'>"
            "<span class='dot' style='background:#FF5F57'></span><span class='dot' style='background:#FEBC2E'></span>"
            f"<span class='dot' style='background:#28C840'></span><span class='ttl'>{html.escape(title)}</span></div>"
            f"<pre>{body}</pre></div>")


def shoot(page: str, name: str, w: int, h: int) -> None:
    ASSETS.mkdir(exist_ok=True)
    src = ASSETS / f"_{name}.html"
    src.write_text(page, encoding="utf-8")
    out = ASSETS / f"{name}.png"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={PROFILE}",
                    "--force-device-scale-factor=2", f"--window-size={w},{h}", f"--screenshot={out}",
                    src.as_uri()], check=False, timeout=120, capture_output=True)
    src.unlink()
    print(("ok  " if out.exists() else "ERR ") + str(out))


def terminal() -> None:
    ci = (HERE / "ci_output.txt").read_text(encoding="utf-8").splitlines()
    base = (HERE / "ci_output_base.txt").read_text(encoding="utf-8").splitlines()
    tests = (HERE / "pytest_output.txt").read_text(encoding="utf-8").strip()

    def block(cmd, lines):
        out = [f"<span class='c'>&gt;</span> {html.escape(cmd)}"]
        for ln in lines:
            if ln.startswith("exit="):
                code = ln.split("=")[1]
                cls = "ok" if code == "0" else "bad"
                out.append(f"<span class='{cls}'>code de sortie : {code}</span>")
            elif "aucune" in ln:
                out.append(f"<span class='ok'>{html.escape(ln)}</span>")
            elif ln.startswith("Régressions"):
                out.append(f"<span class='bad'>{html.escape(ln)}</span>")
            else:
                out.append(f"<span class='mu'>{html.escape(ln)}</span>")
        return "\n".join(out)

    body = "\n\n".join([
        f"<span class='c'>&gt;</span> python -m pytest -q\n<span class='ok'>{html.escape(tests)}</span>",
        block("python analyze.py results/baseline/... --no-llm --fail-on-regression", base),
        block("python analyze.py results/mixed/... --no-llm --fail-on-regression", ci),
    ])
    shoot(window("perf-gate — PowerShell", body), "terminal", 900, 448)


def llm_json() -> None:
    runs = ROOT / "reports" / "evaluation" / "runs.jsonl"
    chosen = None
    if runs.exists():
        for line in runs.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["result"] and r["temperature"] == 0.0:
                if chosen is None or (r["scenario"], r["prompt"]) == ("mixed", "guided"):
                    chosen = r
    if chosen is None:
        print("pas encore de réponse LLM")
        return
    res = chosen["result"]
    item = next((e for e in res["endpoints"] if e["status"] == "regression"), res["endpoints"][0])
    excerpt = {"overall_verdict": res["overall_verdict"], "endpoints": [item, "…"],
               "bottlenecks": res["bottlenecks"][:1], "summary": res["summary"][:160] + "…"}
    text = json.dumps(excerpt, indent=2, ensure_ascii=False)
    esc = html.escape(text)
    import re
    esc = re.sub(r"(&quot;[a-z0-9_]+&quot;)(:)", r"<span class='k'>\1</span>\2", esc)
    esc = re.sub(r"(: )(&quot;.*?&quot;)", r"\1<span class='s'>\2</span>", esc)
    esc = re.sub(r"(: )(-?\d+\.?\d*)", r"\1<span class='c'>\2</span>", esc)
    title = f"réponse de llama3.1:8b — scénario {chosen['scenario']}, prompt {chosen['prompt']}"
    shoot(window(title, esc), "llm_json", 900, 640)


def report() -> None:
    rep = ROOT / "reports" / "mixed-ia" / "report.html"
    if not rep.exists():
        print("pas de rapport IA pour mixed")
        return
    page = rep.read_text(encoding="utf-8").replace("max-width:1100px", "max-width:1180px")
    shoot(page, "report", 1240, 900)


if __name__ == "__main__":
    terminal()
    llm_json()
    report()
