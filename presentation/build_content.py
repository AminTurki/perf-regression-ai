"""Construit presentation/slides.json (contenu, mise en page, animations, notes) et le discours.

    python presentation/prepare_data.py     # chiffres réels -> deck_data.json
    python presentation/make_assets.py      # captures d'écran -> assets/
    python presentation/build_content.py    # -> slides.json + docs/discours.md / .html
    powershell -File presentation/render_deck.ps1 presentation/slides.json <out.pptx> <dossier png>
"""

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
D = json.loads((HERE / "deck_data.json").read_text(encoding="utf-8"))
EV = D.get("evaluation")

# ---------- palette & typo ----------
NAVY, NAVY2, LIGHT, WHITE = "14213D", "22325A", "F4F6FB", "FFFFFF"
TEXT, MUTED, ICE, ICE_DARK = "1D2433", "5C677D", "DCE3F0", "8DA2C7"
AMBER, AMBER_DARK, SOFT_AMBER = "FCA311", "A86400", "FFF1D6"
TEAL, SOFT_TEAL, RED, SOFT_RED = "1E8C7E", "DDF1EE", "D62839", "FCE3E5"
ON_DARK_MUTED = "B8C2D9"
HEAD, BODY, MONO, EMOJI = "Segoe UI Semibold", "Segoe UI", "Consolas", "Segoe UI Emoji"
TOTAL = 14

slides = []


def T(x, y, w, h, text=None, paras=None, **kw):
    el = {"type": "text", "x": x, "y": y, "w": w, "h": h, **kw}
    if paras is not None:
        el["paras"] = paras
    else:
        el["text"] = text
    return el


def B(x, y, w, h, fill=None, **kw):
    return {"type": "box", "x": x, "y": y, "w": w, "h": h, "fill": fill, **kw}


def A(effect="Fade", trigger="after", dur=0.45, delay=0, dir=None):
    a = {"effect": effect, "trigger": trigger, "dur": dur, "delay": delay}
    if dir:
        a["dir"] = dir
    return a


def icon(x, y, d, emoji, fill=WHITE, anim=None, size=None):
    el = B(x, y, d, d, fill, shape="oval", text=emoji, font=EMOJI, size=size or int(d * 0.45), align="center",
           color=TEXT, margin=0)
    if anim:
        el["anim"] = anim
    return el


def header(eyebrow, title, dark=False):
    return [
        T(48, 24, 864, 18, eyebrow, size=11, bold=True, color=AMBER if dark else AMBER_DARK, font=BODY),
        T(48, 42, 864, 50, title, size=28, font=HEAD, color=WHITE if dark else TEXT),
    ]


def footer(n, dark=False):
    c = "8D99B3" if dark else "8A93A6"
    return [T(48, 512, 600, 16, "Sujet 11 · Analyse de performance et détection de régressions par IA", size=9, color=c),
            T(812, 512, 100, 16, f"{n} / {TOTAL}", size=9, color=c, align="right")]


def slide(bg, transition, elements, notes, dur=1.2):
    n = len(slides) + 1
    slides.append({"bg": bg, "transition": transition, "transition_dur": dur,
                   "elements": elements + (footer(n, bg == NAVY) if n > 1 else []), "notes": notes})


def pct(v):
    return f"{round(100 * v)} %"


def num(v, d=1):
    s = f"{v:.{d}f}".replace(".", ",")
    return s


# ---------- évaluation (avec valeurs par défaut tant qu'elle n'est pas finie) ----------
if EV:
    det = EV["detectors"]
    q = EV["llm_quality"]
    stab = EV.get("stability", {}).get("mixed")
else:
    det, q, stab = {}, {}, None


def acc(name):
    return pct(det[name]["accuracy"]) if name in det else "…"


def metric(name, key):
    return det[name]["regression"][key] if name in det else 0


def fa(name):
    return det[name]["false_alarms_on_stable"] if name in det else "…"


# =====================================================================
# 1. Titre
# =====================================================================
spike = [[0, 452], [90, 444], [170, 456], [260, 440], [350, 450], [430, 442], [520, 452], [600, 444],
         [650, 448], [690, 356], [730, 450], [800, 440], [880, 452], [960, 444]]
slide(NAVY, "FadeSmoothly", [
    {"type": "polyline", "points": spike, "color": AMBER, "weight": 3, "anim": A("Wipe", dur=1.6, dir="Left")},
    T(700, 352, 200, 20, "régression… ou bruit ?", size=13, italic=True, color=AMBER, anim=A("Fade", dur=0.4)),
    T(60, 96, 840, 20, "PROJET TEST LOGICIEL ASSISTÉ PAR IA · SUJET 11", size=13, bold=True, color=AMBER),
    T(60, 124, 800, 120, "Détecter les régressions de performance avec l'IA", size=42, font=HEAD, color=WHITE,
      anim=A("Fade", dur=0.8)),
    T(60, 252, 780, 30, "Locust  ·  pandas / scipy  ·  LLM local (Ollama, llama3.1:8b)  ·  GitHub Actions", size=18,
      color=ON_DARK_MUTED, anim=A("Fade", dur=0.6)),
    T(60, 486, 840, 22, "3ᵉ année Génie Informatique  ·  Présenté par : Prénom NOM & Prénom NOM", size=14,
      color=ON_DARK_MUTED),
], """[Personne A — 30 s]
Bonjour à tous. Nous allons vous présenter notre projet de test logiciel assisté par l'IA, le sujet 11 : l'analyse des résultats de performance et la détection de régressions.
L'idée est simple : quand on sort une nouvelle version d'une application, est-ce qu'elle est plus lente que l'ancienne ? Et surtout, est-ce qu'une intelligence artificielle peut répondre à cette question de façon fiable ?
Je vais présenter le problème et notre architecture, puis [Personne B] présentera les mesures, l'analyse et les résultats.""", dur=1.5)

# =====================================================================
# 2. Le problème
# =====================================================================
mp = D["mixed_p95"]
vmax = max(max(e["v1"], e["v2"]) for e in mp)
scale = 260 / (vmax * 1.12)
els = header("LE PROBLÈME", "Plus lente… ou juste du bruit ?")
base_y = 440
gx = 70
for i, e in enumerate(mp):
    x = gx + i * 96
    h1, h2 = max(e["v1"] * scale, 2), max(e["v2"] * scale, 2)
    v2c = RED if e["endpoint"] == "/orders" else NAVY
    els += [
        B(x, base_y - h1, 34, h1, ICE_DARK, shape="rect", anim=A("Wipe", dur=0.35, dir="Down")),
        B(x + 38, base_y - h2, 34, h2, v2c, shape="rect", anim=A("Wipe", trigger="with", dur=0.35, dir="Down")),
        T(x - 6, base_y - h1 - 18, 46, 16, num(e["v1"]), size=10, color=MUTED, align="center"),
        T(x + 32, base_y - h2 - 18, 46, 16, num(e["v2"]), size=10, color=v2c, bold=True, align="center"),
        T(x - 14, base_y + 6, 100, 18, e["endpoint"], size=11, color=TEXT, align="center", font=MONO),
    ]
els += [
    {"type": "line", "x1": 56, "y1": base_y, "x2": 548, "y2": base_y, "color": "B8C0CF", "weight": 1},
    T(56, 112, 492, 20, "p95 (ms) par endpoint — scénario « mixed », 20 utilisateurs, 30 s", size=12, color=MUTED),
    B(60, 140, 12, 12, ICE_DARK, shape="rect"), T(78, 137, 60, 18, "v1", size=11, color=MUTED),
    B(120, 140, 12, 12, NAVY, shape="rect"), T(138, 137, 60, 18, "v2", size=11, color=MUTED),
]
orders = next(e for e in mp if e["endpoint"] == "/orders")
trap = D["trap"]
els += [
    B(588, 118, 324, 128, SOFT_RED, radius=0.1, anim=A("Fly", dur=0.5, dir="Right"),
      paras=[{"text": f"🐢  /orders : p95 × {num(orders['v2'] / orders['v1'])}", "size": 18, "bold": True, "color": RED},
             {"text": "Vraie régression : la v2 fait une requête SQL par commande (N+1).", "size": 13, "color": TEXT}],
      margin=14, valign="middle"),
    B(588, 262, 324, 128, SOFT_AMBER, radius=0.1, anim=A("Fly", dur=0.5, dir="Right"),
      paras=[{"text": f"🎲  Code identique : p95 +{round(trap['p95_delta'])} %", "size": 18, "bold": True, "color": AMBER_DARK},
             {"text": f"{trap['endpoint']} dans le scénario « {trap['scenario']} » : simple bruit de mesure.", "size": 13,
              "color": TEXT}], margin=14, valign="middle"),
    T(588, 408, 324, 70, "Notre question : une IA sait-elle faire la différence… et le prouver ?", size=16,
      bold=True, color=NAVY, anim=A("Fade", dur=0.5)),
]
slide(LIGHT, "PushLeft", els, f"""[Personne A — 1 min]
Voici le cœur du problème. Ce graphique montre le 95ᵉ percentile des temps de réponse, endpoint par endpoint, pour deux versions de notre application.
Sur /orders, la v2 est {num(orders['v2'] / orders['v1'])} fois plus lente : c'est une vraie régression, que nous avons introduite exprès.
Mais attention : dans un autre scénario, où le code est strictement identique entre v1 et v2, /checkout montre quand même un p95 en hausse de {round(trap['p95_delta'])} %. Ce n'est pas une régression, c'est du bruit de mesure.
Toute la difficulté est là : distinguer une vraie dégradation d'une variation normale. Notre question était donc : une IA sait-elle faire cette différence, et surtout, peut-on le prouver avec des chiffres ?""")

# =====================================================================
# 3. Démarche
# =====================================================================
els = header("NOTRE DÉMARCHE", "Mesurer, analyser, évaluer")
steps = [("📊", "1. Mesurer", "Test de charge Locust sur la v1 puis la v2. Chaque requête est enregistrée (format JTL)."),
         ("🤖", "2. Analyser", "pandas et scipy calculent les chiffres. Le LLM les interprète et rédige le rapport."),
         ("✅", "3. Évaluer", "Les verdicts sont comparés à la vérité terrain : précision, rappel, nombres justes.")]
for i, (emo, title, body) in enumerate(steps):
    x = 48 + i * 302
    els += [
        B(x, 120, 260, 250, WHITE, radius=0.08, shadow=True, anim=A("Fade" if i == 0 else "Fly", dur=0.5, dir=None if i == 0 else "Left")),
        icon(x + 20, 140, 64, emo, fill=SOFT_AMBER, anim=A("GrowAndTurn", trigger="with", dur=0.6)),
        T(x + 20, 220, 220, 30, title, size=20, font=HEAD, color=TEXT, anim=A("Fade", trigger="with")),
        T(x + 20, 256, 220, 100, body, size=14, color=MUTED, anim=A("Fade", trigger="with")),
    ]
    if i < 2:
        els.append(B(x + 268, 230, 28, 30, AMBER, shape="chevron", anim=A("Fade", dur=0.3)))
els.append(B(48, 400, 864, 80, NAVY, radius=0.12, anim=A("Zoom", dur=0.5),
             paras=[{"text": "Principe clé : le LLM ne calcule rien.", "size": 20, "bold": True, "color": AMBER},
                    {"text": "Tous les chiffres viennent de pandas ; chaque nombre cité par l'IA est vérifié automatiquement.",
                     "size": 14, "color": WHITE}], margin=20))
slide(LIGHT, "GalleryLeft", els, """[Personne A — 45 s]
Notre démarche suit le cycle demandé par le sujet, en trois temps.
Un : mesurer. On lance un test de charge avec Locust sur la version 1, puis sur la version 2, et on enregistre chaque requête.
Deux : analyser. pandas et scipy calculent les percentiles et les tests statistiques, puis le modèle de langage interprète ces chiffres et rédige le rapport.
Trois : évaluer. Comme nous connaissons la bonne réponse, nous pouvons noter l'IA de façon objective.
Un principe a guidé tout le projet : le LLM ne calcule rien. Les modèles de langage sont mauvais en arithmétique, donc tous les chiffres viennent de pandas, et chaque nombre que l'IA recopie est vérifié.""")

# =====================================================================
# 4. Architecture
# =====================================================================
els = header("ARCHITECTURE", "Un pipeline, deux détecteurs, une vérification")
row = [("🖥️", "API v1 / v2", "FastAPI + SQLite"), ("🐝", "Locust", "20 utilisateurs"),
       ("📄", "Résultats JTL", "1 ligne par requête"), ("🧮", "pandas + scipy", "p95, tests statistiques")]
for i, (emo, t1, t2) in enumerate(row):
    x = 48 + i * 228
    els.append(B(x, 112, 180, 70, WHITE, radius=0.14, shadow=True, anim=A("Fade", dur=0.35),
                 paras=[{"text": f"{emo}  {t1}", "size": 15, "bold": True, "color": TEXT},
                        {"text": t2, "size": 12, "color": MUTED}], margin=12))
    if i < 3:
        els.append({"type": "line", "x1": x + 184, "y1": 147, "x2": x + 224, "y2": 147, "color": AMBER, "weight": 2.5,
                    "arrow": True})
els += [
    {"type": "line", "x1": 822, "y1": 186, "x2": 770, "y2": 236, "color": AMBER, "weight": 2.5, "arrow": True},
    {"type": "line", "x1": 790, "y1": 186, "x2": 470, "y2": 236, "color": AMBER, "weight": 2.5, "arrow": True},
    B(340, 240, 260, 70, SOFT_TEAL, radius=0.14, anim=A("Fly", dur=0.4, dir="Bottom"),
      paras=[{"text": "📏  Règles sans IA", "size": 15, "bold": True, "color": TEAL},
             {"text": "détecteur de référence", "size": 12, "color": TEXT}], margin=12),
    B(620, 240, 292, 70, SOFT_AMBER, radius=0.14, anim=A("Fly", trigger="with", dur=0.4, dir="Bottom"),
      paras=[{"text": "🤖  LLM local (Ollama)", "size": 15, "bold": True, "color": AMBER_DARK},
             {"text": "llama3.1:8b · sortie JSON imposée", "size": 12, "color": TEXT}], margin=12),
    {"type": "line", "x1": 766, "y1": 312, "x2": 766, "y2": 338, "color": AMBER, "weight": 2.5, "arrow": True},
    B(620, 340, 292, 62, WHITE, radius=0.14, shadow=True, anim=A("Fade", dur=0.4),
      paras=[{"text": "🔎  Vérification automatique", "size": 15, "bold": True, "color": TEXT},
             {"text": "nombres faux, endpoints inventés", "size": 12, "color": MUTED}], margin=12),
    {"type": "line", "x1": 766, "y1": 404, "x2": 766, "y2": 428, "color": AMBER, "weight": 2.5, "arrow": True},
    B(620, 430, 292, 62, NAVY, radius=0.14, anim=A("Fade", dur=0.4),
      paras=[{"text": "📑  Rapport + validation humaine", "size": 15, "bold": True, "color": WHITE},
             {"text": "report.html · validation.csv", "size": 12, "color": ON_DARK_MUTED}], margin=12),
    {"type": "line", "x1": 470, "y1": 312, "x2": 470, "y2": 338, "color": TEAL, "weight": 2.5, "arrow": True},
    B(340, 340, 260, 62, WHITE, radius=0.14, shadow=True, anim=A("Fade", dur=0.4),
      paras=[{"text": "⚙️  CI GitHub Actions", "size": 15, "bold": True, "color": TEXT},
             {"text": "code 0 / 1 / 2", "size": 12, "color": MUTED}], margin=12),
    T(48, 238, 270, 24, "Choix : un seul agent, sans framework", size=15, bold=True, color=NAVY, anim=A("Fade")),
    T(48, 270, 270, 200, paras=[
        {"text": "Une tâche = un seul appel au LLM", "bullet": True, "space_after": 8},
        {"text": "Contrôle par du code déterministe, pas par un 2ᵉ LLM qui pourrait halluciner", "bullet": True,
         "space_after": 8},
        {"text": "100 % local : aucune donnée envoyée à l'extérieur", "bullet": True}], size=13, color=TEXT,
      anim=A("Fade")),
]
slide(LIGHT, "CubeLeft", els, """[Personne A — 1 min 15]
Voici l'architecture. En haut, la chaîne de mesure : notre API en version 1 et 2, Locust qui la charge, les résultats au format JTL, le format de JMeter, et pandas qui calcule les métriques.
Ensuite, deux détecteurs travaillent sur les mêmes chiffres. À gauche, un détecteur à règles, sans aucune IA, qui nous sert de référence. À droite, le LLM, llama 3.1 8B, qui tourne en local avec Ollama. Sa réponse est forcée dans un schéma JSON.
La réponse de l'IA passe ensuite par une vérification automatique, puis produit un rapport HTML et une feuille de validation que l'humain doit remplir.
Le sujet nous laissait libres sur l'architecture : nous avons choisi un seul agent, sans framework. La tâche tient en un appel, et nous préférons contrôler l'IA avec du code plutôt qu'avec un deuxième LLM qui pourrait lui aussi se tromper.""")

# =====================================================================
# 5. Système sous test
# =====================================================================
els = header("SYSTÈME SOUS TEST", "Une API e-commerce avec des défauts connus")
els.append(T(48, 92, 864, 22, "FastAPI + SQLite  ·  5 endpoints  ·  20 000 produits  ·  +2 ms de latence simulée par requête SQL",
             size=14, color=MUTED))
cards = [("⚖️", "baseline", "v2 identique à v1 : sert à compter les fausses alertes", "tout stable", SOFT_TEAL, TEAL),
         ("🐢", "slow-endpoint", "/products/{id} recalcule la note + appel synchrone", "1 régression", SOFT_RED, RED),
         ("🔁", "n-plus-one", "/orders fait une requête SQL par commande", "1 régression", SOFT_RED, RED),
         ("💥", "errors", "/checkout échoue ~8 % du temps (HTTP 500)", "1 régression", SOFT_RED, RED),
         ("🚀", "improvement", "/search utilise un index en mémoire", "1 amélioration", SOFT_TEAL, TEAL),
         ("🧩", "mixed", "N+1 + erreurs + index en même temps", "2 régressions + 1 amélioration", SOFT_AMBER, AMBER_DARK)]
for i, (emo, name, desc, chip, chip_bg, chip_fg) in enumerate(cards):
    x, y = 48 + (i % 3) * 294, 128 + (i // 3) * 170
    els += [
        B(x, y, 276, 154, WHITE, radius=0.08, shadow=True, anim=A("Fade" if i % 3 else "Fly", dur=0.4, dir="Bottom" if i % 3 == 0 else None)),
        icon(x + 16, y + 16, 44, emo, fill=LIGHT, size=20),
        T(x + 70, y + 26, 196, 24, name, size=16, bold=True, font=MONO, color=TEXT),
        T(x + 16, y + 70, 246, 44, desc, size=13, color=MUTED),
        B(x + 16, y + 118, min(246, 26 + 7.2 * len(chip)), 24, chip_bg, radius=0.5, text=chip, size=11, bold=True,
          color=chip_fg, margin=4, align="center"),
    ]
els.append(T(48, 470, 864, 30, "Vérité terrain : on sait à l'avance quelle réponse est juste, donc on peut noter l'IA objectivement.",
             size=15, bold=True, color=NAVY, anim=A("Fade")))
slide(LIGHT, "ConveyorLeft", els, """[Personne A — 1 min]
Pour pouvoir évaluer l'IA, il nous fallait un système dont on connaît les défauts. Nous avons donc écrit une petite API e-commerce avec FastAPI et SQLite : cinq endpoints, vingt mille produits. Chaque requête SQL ajoute deux millisecondes, pour simuler une vraie base de données distante.
La version 2 active des défauts selon six scénarios. Baseline : rien ne change, c'est notre contrôle pour compter les fausses alertes. Slow-endpoint : un endpoint devient lent. N-plus-one : le fameux problème des requêtes N+1. Errors : le paiement échoue dans 8 % des cas. Improvement : au contraire, une recherche devient plus rapide. Et mixed : un mélange.
Pour chaque scénario et chaque endpoint, nous connaissons la bonne réponse. C'est notre vérité terrain.
Je laisse maintenant la parole à [Personne B] pour la partie mesure et analyse.""")

# =====================================================================
# 6. Test de charge
# =====================================================================
hist = D["orders_hist"]
els = header("MESURE", "Locust : chaque requête est enregistrée")
stats = [("20", "utilisateurs simultanés"), ("30 s", "par version"), ("~1 400", "requêtes par exécution")]
for i, (big, small) in enumerate(stats):
    y = 112 + i * 92
    els += [T(48, y, 220, 50, big, size=36, font=HEAD, color=NAVY, anim=A("Fly", dur=0.4, dir="Left")),
            T(48, y + 50, 260, 22, small, size=13, color=MUTED, anim=A("Fade", trigger="with"))]
els.append(B(48, 392, 360, 96, WHITE, radius=0.1, shadow=True, anim=A("Fade"),
             paras=[{"text": "Format JTL (comme JMeter)", "size": 14, "bold": True, "color": TEXT},
                    {"text": "timeStamp, elapsed, label, responseCode, success…", "size": 11, "font": MONO, "color": MUTED},
                    {"text": "→ l'analyseur lit aussi de vrais fichiers JMeter", "size": 12, "color": TEXT}], margin=12))
hx0, hy0, hw, hh = 470, 440, 430, 250
hmax = max(max(hist["v1"]), max(hist["v2"]))
bw = hw / len(hist["bins"])
els += [T(460, 104, 452, 22, "Distribution des temps de réponse de /orders — scénario n-plus-one", size=12, bold=True, color=TEXT),
        B(470, 130, 12, 12, ICE_DARK, shape="rect"), T(488, 127, 160, 18, f"v1 (médiane {num(hist['v1_p50'])} ms)", size=11, color=MUTED),
        B(660, 130, 12, 12, RED, shape="rect"), T(678, 127, 200, 18, f"v2 (médiane {num(hist['v2_p50'])} ms)", size=11, color=MUTED)]
for i, b in enumerate(hist["bins"]):
    x = hx0 + i * bw
    for vals, col, trig in ((hist["v1"], ICE_DARK, "after" if i == 0 else "with"), (hist["v2"], RED, "with")):
        if vals[i]:
            h = max(vals[i] / hmax * hh, 2)
            els.append(B(x + 2, hy0 - h, bw - 4, h, col, shape="rect", transparency=10 if col == RED else 0,
                         anim=A("Wipe", trigger=trig, dur=0.6, dir="Down")))
    if i % 2 == 0:
        els.append(T(x - 6, hy0 + 4, 40, 16, b, size=10, color=MUTED, align="center"))
els += [{"type": "line", "x1": hx0, "y1": hy0, "x2": hx0 + hw, "y2": hy0, "color": "B8C0CF", "weight": 1},
        T(hx0, hy0 + 20, hw, 18, "temps de réponse (ms) — nombre de requêtes par tranche de 10 ms", size=10, color=MUTED, align="center")]
slide(LIGHT, "RevealSmoothLeft", els, f"""[Personne B — 1 min]
Merci. Pour la mesure, nous utilisons Locust : vingt utilisateurs simultanés pendant trente secondes, ce qui donne environ mille quatre cents requêtes par exécution.
Nous avons ajouté un hook dans Locust pour enregistrer chaque requête au format JTL, le format CSV de JMeter. Avantage : notre analyseur fonctionne aussi avec de vrais fichiers JMeter.
À droite, vous voyez ce que cela donne pour /orders dans le scénario N+1 : en gris la version 1, centrée autour de {num(hist['v1_p50'])} millisecondes ; en rouge la version 2, autour de {num(hist['v2_p50'])} millisecondes. Ici, la régression saute aux yeux. Mais ce n'est pas toujours le cas.""")

# =====================================================================
# 7. Statistiques
# =====================================================================
els = header("ANALYSE SANS IA", "Significatif ne veut pas dire important")
mets = [("Mann-Whitney", "La différence entre v1 et v2 est-elle due au hasard ?", "p-value"),
        ("Cliff's delta", "Quelle est la taille de l'effet ? Entre −1 et 1, |d| ≥ 0,33 = moyen", "taille d'effet"),
        ("Fisher exact", "Le taux d'erreurs a-t-il vraiment augmenté ?", "erreurs")]
for i, (t, d, chip) in enumerate(mets):
    x = 48 + i * 294
    els.append(B(x, 104, 276, 100, WHITE, radius=0.08, shadow=True, anim=A("Fade" if i else "Fly", dur=0.4, dir=None if i else "Bottom"),
                 paras=[{"text": t, "size": 17, "bold": True, "color": NAVY},
                        {"text": d, "size": 13, "color": MUTED}], margin=16, valign="middle"))
els += [
    B(48, 226, 430, 262, NAVY, radius=0.06, anim=A("Fly", dur=0.5, dir="Left"),
      paras=[{"text": "Détecteur à règles (référence sans IA)", "size": 16, "bold": True, "color": AMBER, "space_after": 10},
             {"text": "Régression de latence si :", "size": 13, "color": WHITE},
             {"text": "p < 0,01  ET  d ≥ 0,33  ET  p95 ≥ +15 %", "size": 14, "font": MONO, "color": WHITE, "space_after": 8},
             {"text": "Régression d'erreurs si :", "size": 13, "color": WHITE},
             {"text": "+2 points  ET  Fisher p < 0,01", "size": 14, "font": MONO, "color": WHITE, "space_after": 10},
             {"text": "Seuils fixés avant l'expérience, jamais retouchés.", "size": 12, "italic": True, "color": ON_DARK_MUTED}],
      margin=24, valign="middle"),
    B(498, 226, 414, 262, SOFT_AMBER, radius=0.06, anim=A("Fly", dur=0.5, dir="Right"),
      paras=[{"text": "Le piège", "size": 13, "bold": True, "color": AMBER_DARK},
             {"text": f"+{round(trap['p95_delta'])} %", "size": 48, "font": HEAD, "color": AMBER_DARK},
             {"text": f"p95 de {trap['endpoint']} avec un code identique (« {trap['scenario']} »)", "size": 13, "color": TEXT, "space_after": 8},
             {"text": f"p = {trap['mw_p']:.4f}  →  « significatif »", "size": 14, "font": MONO, "color": TEXT},
             {"text": f"Cliff d = {num(trap['cliff'], 2)}  →  effet petit  →  stable ✅", "size": 14, "font": MONO, "color": TEAL, "bold": True}],
      margin=24, valign="middle"),
]
slide(LIGHT, "PushUp", els, f"""[Personne B — 1 min 15]
Comment décider s'il y a régression ? pandas calcule les percentiles, puis nous appliquons trois tests. Mann-Whitney nous dit si la différence peut être due au hasard. Cliff's delta mesure la taille de la différence. Et le test exact de Fisher vérifie si le taux d'erreurs a vraiment augmenté.
Pourquoi la taille d'effet ? Regardez à droite : avec un code identique, le p95 de {trap['endpoint']} augmente de {round(trap['p95_delta'])} %, et la p-value vaut {trap['mw_p']:.4f}. Statistiquement, c'est « significatif ». Mais l'effet est petit, d égal {num(trap['cliff'], 2)} : ce n'est que du bruit. Avec mille requêtes, presque tout devient significatif.
Notre détecteur à règles exige donc trois conditions à la fois. Important : ces seuils ont été fixés avant l'expérience, et nous ne les avons jamais ajustés pour obtenir de meilleurs résultats.""")

# =====================================================================
# 8. L'IA
# =====================================================================
els = header("ANALYSE PAR L'IA", "Deux prompts, une sortie JSON imposée")
els += [
    B(48, 104, 410, 110, WHITE, radius=0.08, shadow=True, anim=A("Fly", dur=0.45, dir="Left"),
      paras=[{"text": "Prompt « naive »", "size": 16, "bold": True, "color": NAVY},
             {"text": "Percentiles, erreurs et débit seulement.", "size": 13, "color": MUTED},
             {"text": "Consigne minimale : « régression, amélioration ou stable ? »", "size": 13, "color": MUTED}],
      margin=16, valign="top"),
    B(48, 228, 410, 186, SOFT_AMBER, radius=0.06, anim=A("Fly", dur=0.45, dir="Left"),
      paras=[{"text": "Prompt « guided »", "size": 16, "bold": True, "color": AMBER_DARK, "space_after": 4},
             {"text": "+ tests statistiques fournis et expliqués", "size": 13, "color": TEXT, "bullet": True},
             {"text": "+ ordre de grandeur du bruit (10 à 20 % sur le p95)", "size": 13, "color": TEXT, "bullet": True},
             {"text": "+ « p-value petite ET effet moyen »", "size": 13, "color": TEXT, "bullet": True},
             {"text": "+ « n'invente aucun nombre »", "size": 13, "color": TEXT, "bullet": True},
             {"text": "+ cause présentée comme une hypothèse", "size": 13, "color": TEXT, "bullet": True}],
      margin=16, valign="top"),
    T(48, 428, 410, 60, paras=[{"text": "Journal de prompts automatique", "size": 13, "bold": True, "color": NAVY},
                               {"text": "prompt, données, réponse brute, durée, tokens → logs/prompt_journal.jsonl", "size": 12,
                                "color": MUTED}], anim=A("Fade")),
    {"type": "image", "path": str(HERE / "assets" / "llm_json.png"), "x": 482, "y": 100, "w": 430, "shadow": False,
     "anim": A("Zoom", dur=0.6)},
    B(492, 414, 410, 74, SOFT_RED, radius=0.12, anim=A("Fly", dur=0.45, dir="Bottom"),
      paras=[{"text": "⚠️  Erreur réelle détectée par la vérification", "size": 13, "bold": True, "color": RED},
             {"text": "25,2 → 89,0 sont les p95 globaux. Pour /orders : 19,0 → 98,2.", "size": 12, "color": TEXT}],
      margin=12),
]
slide(LIGHT, "FlipLeft", els, """[Personne B — 1 min 15]
Passons à l'IA. Nous utilisons llama 3.1 8B en local avec Ollama. Nous avons comparé deux prompts.
Le prompt naïf donne seulement les percentiles, les erreurs et le débit, avec une consigne minimale.
Le prompt guidé ajoute les tests statistiques avec leur interprétation, l'ordre de grandeur du bruit, l'obligation d'avoir à la fois une petite p-value et un effet moyen, l'interdiction d'inventer des nombres, et demande de présenter les causes comme des hypothèses. Par contre, nous ne lui donnons pas nos seuils exacts : sinon on testerait seulement sa capacité à appliquer une règle.
À droite, une vraie réponse du modèle. Grâce au paramètre format d'Ollama, la sortie respecte toujours notre schéma JSON, ce qui permet de la comparer automatiquement à la vérité terrain. Et regardez les chiffres : pour /orders, le modèle a recopié 25,2 et 89 millisecondes, qui sont les p95 globaux de toute l'application, et non ceux de /orders, qui sont 19 et 98,2. Le verdict est juste, mais les chiffres sont faux : c'est exactement ce que notre vérification automatique détecte.""")

# =====================================================================
# 9. Résultats
# =====================================================================
els = header("ÉVALUATION", "30 décisions comparées à la vérité terrain")
tiles = [("rules", "Règles sans IA", TEAL, SOFT_TEAL), ("llm_naive", "LLM · prompt naive", AMBER_DARK, SOFT_AMBER),
         ("llm_guided", "LLM · prompt guided", AMBER_DARK, SOFT_AMBER)]
for i, (k, label, fg, bg) in enumerate(tiles):
    x = 48 + i * 294
    els.append(B(x, 100, 276, 118, bg, radius=0.08, anim=A("Zoom", dur=0.45),
                 paras=[{"text": acc(k), "size": 44, "font": HEAD, "color": fg},
                        {"text": f"{label} · exactitude", "size": 13, "color": TEXT}], margin=14, align="center"))
# barres précision / rappel
cx0, cy0, ch = 70, 470, 170
els += [T(48, 232, 470, 20, "Détection des régressions : précision et rappel", size=13, bold=True, color=TEXT),
        B(56, 258, 12, 12, NAVY, shape="rect"), T(72, 255, 70, 18, "précision", size=11, color=MUTED),
        B(150, 258, 12, 12, AMBER, shape="rect"), T(166, 255, 60, 18, "rappel", size=11, color=MUTED)]
for i, (k, label, _, _) in enumerate(tiles):
    x = cx0 + i * 150
    for j, (key, col) in enumerate((("precision", NAVY), ("recall", AMBER))):
        v = metric(k, key)
        h = max(v * ch, 2)
        els += [B(x + j * 46, cy0 - h, 40, h, col, shape="rect",
                  anim=A("Wipe", trigger="after" if (i, j) == (0, 0) else "with", dur=0.6, dir="Down")),
                T(x + j * 46 - 6, cy0 - h - 18, 52, 16, pct(v) if k in det else "…", size=10, bold=True, color=col, align="center")]
    els.append(T(x - 10, cy0 + 4, 112, 16, label.replace("LLM · prompt ", "LLM "), size=10, color=TEXT, align="center"))
els.append({"type": "line", "x1": 56, "y1": cy0, "x2": 500, "y2": cy0, "color": "B8C0CF", "weight": 1})
qn, qg = q.get("naive", {}), q.get("guided", {})
stab_txt = f"{stab['endpoints_unanimous']} endpoints avec le même verdict sur 3 exécutions" if stab else "en cours"
els.append(B(530, 236, 382, 252, WHITE, radius=0.06, shadow=True, anim=A("Fly", dur=0.5, dir="Right"),
             paras=[{"text": "Qualité des réponses du LLM", "size": 15, "bold": True, "color": NAVY, "space_after": 8},
                    {"text": f"Nombres recopiés justes : {qn.get('numbers_correct', '…')} (naive), {qg.get('numbers_correct', '…')} (guided)",
                     "size": 13, "color": TEXT, "bullet": True, "space_after": 6},
                    {"text": f"Fausses alertes sur endpoints stables : {fa('rules')} (règles), {fa('llm_naive')} (naive), {fa('llm_guided')} (guided)",
                     "size": 13, "color": TEXT, "bullet": True, "space_after": 6},
                    {"text": f"JSON valide : {pct(qg['valid_json_rate']) if qg else '…'} grâce au schéma imposé",
                     "size": 13, "color": TEXT, "bullet": True, "space_after": 6},
                    {"text": f"Stabilité (T = 0,7) : {stab_txt}", "size": 13, "color": TEXT, "bullet": True, "space_after": 6},
                    {"text": f"Durée : ~{round(qg.get('mean_duration_s', 0))} s par analyse contre < 1 s pour les règles",
                     "size": 13, "color": TEXT, "bullet": True}], margin=16, valign="top"))
slide(LIGHT, "RippleCenter", els, f"""[Personne B — 1 min 30]
Voici les résultats, sur trente décisions : six scénarios fois cinq endpoints.
Le détecteur à règles, sans IA, obtient {acc('rules')} d'exactitude. Le LLM obtient {acc('llm_naive')} avec le prompt naïf et {acc('llm_guided')} avec le prompt guidé.
À gauche, la précision et le rappel sur les régressions. Le rappel du LLM est de {pct(metric('llm_naive', 'recall'))} et {pct(metric('llm_guided', 'recall'))} : il ne rate presque aucune vraie régression. Mais sa précision n'est que de {pct(metric('llm_naive', 'precision'))} et {pct(metric('llm_guided', 'precision'))} : il voit des régressions partout. Le LLM fait {fa('llm_naive')} et {fa('llm_guided')} fausses alertes sur des endpoints stables, contre {fa('rules')} pour les règles.
Surprise : le prompt guidé, plus long et plus détaillé, fait moins bien que le prompt naïf. Avec plus de chiffres et de consignes, ce petit modèle de 8 milliards de paramètres se perd davantage : plus de fausses alertes et plus de nombres mal recopiés. Plus de prompt engineering n'est donc pas toujours mieux.
Côté qualité : le JSON est toujours valide grâce au schéma, mais seulement {qn.get('numbers_correct', '…')} et {qg.get('numbers_correct', '…')} nombres sont recopiés correctement. Et chaque analyse prend environ {round(qg.get('mean_duration_s', 0))} secondes sur notre carte graphique de 4 Go.""")

# =====================================================================
# 10. Erreurs de l'IA
# =====================================================================
ex = D.get("llm_examples", [])
fal = next((e for e in ex if e["kind"] == "verdict" and e["truth"] == "stable" and e["prompt"] == "guided"),
           next((e for e in ex if e["kind"] == "verdict"), None))
wn = next((e for e in ex if e["kind"] == "number" and e["claimed"] is not None), None)
cause = next((e for e in ex if e["kind"] == "cause" and "N+1" in e["cause"] and "orders" not in e["endpoint"]),
             next((e for e in ex if e["kind"] == "cause"), None))


def short(s, n=120):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def wrong(qq):
    ok, tot = qq["numbers_correct"].split("/")
    return int(tot) - int(ok)


wrong_total = wrong(qn) if qn else 0
wrong_guided = wrong(qg) if qg else 0
cols = [
    ("🚨", "Fausses alertes", SOFT_RED, RED,
     f"« {short(fal['why'])} »" if fal else "…",
     f"{fal['endpoint']} ({fal['scenario']}) : {fal['truth']} en réalité" if fal else ""),
    ("🔢", "Nombres mal recopiés", SOFT_AMBER, AMBER_DARK,
     f"{wrong_total} (naive) et {wrong_guided} (guided) valeurs fausses sur {qn['numbers_correct'].split('/')[1]}, alors qu'elles sont sous ses yeux" if qn else "…",
     f"Exemple : {wn['field']} de {wn['endpoint']} : l'IA dit {wn['claimed']}, la vraie valeur est {wn['actual']}" if wn else ""),
    ("🕵️", "Causes inventées", ICE, NAVY,
     f"« {short(cause['cause'], 100)} »" if cause else "…",
     f"proposé pour {cause['endpoint']} ({cause['scenario']}) : une hypothèse, pas un fait" if cause else ""),
]
els = header("ESPRIT CRITIQUE", "Ce que l'IA fait de travers")
for i, (emo, t, bg, fg, quote, detail) in enumerate(cols):
    x = 48 + i * 294
    els += [B(x, 104, 276, 300, bg, radius=0.06, anim=A("Fly" if i == 0 else "Fade", dur=0.45, dir="Bottom" if i == 0 else None)),
            icon(x + 18, 120, 54, emo, fill=WHITE, anim=A("GrowAndTurn", trigger="with", dur=0.5), size=24),
            T(x + 82, 132, 180, 30, t, size=17, bold=True, color=fg, anim=A("Fade", trigger="with")),
            T(x + 18, 188, 240, 130, quote, size=14, italic=True, color=TEXT, anim=A("Fade", trigger="with")),
            T(x + 18, 320, 240, 76, detail, size=12, color=MUTED, anim=A("Fade", trigger="with"))]
els.append(B(48, 420, 864, 66, NAVY, radius=0.14, anim=A("Zoom", dur=0.5),
             paras=[{"text": "L'IA rédige bien, mais elle ne doit pas décider seule.", "size": 19, "bold": True, "color": AMBER},
                    {"text": "Chaque rapport est vérifié par le code, puis validé par un humain (validation.csv).", "size": 13,
                     "color": WHITE}], margin=16))
slide(LIGHT, "DoorsVertical", els, f"""[Personne A — 1 min 15]
Le sujet insiste sur l'esprit critique, alors regardons les erreurs concrètes de l'IA.
Premier type : les fausses alertes. Par exemple, sur {fal['endpoint'] if fal else '…'} dans le scénario {fal['scenario'] if fal else '…'}, l'IA annonce une régression alors que l'endpoint est stable. Sa justification cite des pourcentages, mais ignore la taille d'effet.
Deuxième type : les nombres mal recopiés. On lui demande de recopier des valeurs qu'elle a sous les yeux, et elle se trompe quand même {wrong_total} fois avec le prompt naïf et {wrong_guided} fois avec le prompt guidé. Sans notre vérification automatique, ces erreurs passeraient dans le rapport.
Troisième type : les causes inventées. L'IA propose des explications plausibles, comme des requêtes N+1, sur des endpoints où il n'y en a pas.
Conclusion : l'IA rédige de bons rapports lisibles, mais elle ne doit pas décider seule.""")

# =====================================================================
# 11. Incident
# =====================================================================
cont = D["contamination"]
els = header("INCIDENT RÉEL", "Quand la machine de mesure est occupée", dark=True)
els += [
    B(48, 116, 380, 210, NAVY2, radius=0.06, anim=A("Fly", dur=0.5, dir="Left"),
      paras=[{"text": f"{cont['dirty']['accuracy']} %", "size": 72, "font": HEAD, "color": "FF6B6B"},
             {"text": "exactitude des règles quand les mesures sont prises pendant que le LLM tourne", "size": 14,
              "color": WHITE}], margin=20, align="center"),
    B(452, 196, 56, 50, AMBER, shape="arrow", anim=A("Wipe", dur=0.4, dir="Left")),
    B(532, 116, 380, 210, NAVY2, radius=0.06, anim=A("Fly", dur=0.5, dir="Right"),
      paras=[{"text": f"{cont['clean']['accuracy']} %", "size": 72, "font": HEAD, "color": "2EC4B6"},
             {"text": "mêmes règles, mêmes scénarios, mesures refaites sur une machine au repos", "size": 14,
              "color": WHITE}], margin=20, align="center"),
    T(48, 346, 864, 30, f"Médiane de la v1 : {num(cont['p50_dirty'])} ms au lieu de {num(cont['p50_clean'])} ms  →  "
                        f"{cont['dirty']['false_alarms']} fausses alertes", size=17, bold=True, color=AMBER, align="center",
      anim=A("Fade")),
    B(48, 394, 864, 94, NAVY2, radius=0.1, anim=A("Fade", dur=0.5),
      paras=[{"text": "Leçon : un test de charge mesure aussi la machine.", "size": 16, "bold": True, "color": WHITE},
             {"text": "Correction : détection des gels → code de sortie 2 « mesure non fiable ».", "size": 13, "color": ON_DARK_MUTED},
             {"text": "Limite : un ralentissement continu de la machine n'est pas encore détecté automatiquement.", "size": 13,
              "color": ON_DARK_MUTED}], margin=18),
]
slide(NAVY, "Curtains", els, f"""[Personne A — 1 min]
Nous voulons aussi vous montrer une erreur qui ne vient pas de l'IA, mais de nous. Pendant le projet, des tests de charge ont tourné en même temps que le LLM, qui occupe le processeur et la carte graphique.
Résultat : avec exactement les mêmes règles, l'exactitude est tombée à {cont['dirty']['accuracy']} %, avec {cont['dirty']['false_alarms']} fausses alertes. La médiane de la version 1 était de {num(cont['p50_dirty'])} millisecondes au lieu de {num(cont['p50_clean'])}. Après avoir refait les mesures sur une machine au repos, nous sommes revenus à {cont['clean']['accuracy']} %.
La leçon : un test de charge mesure aussi la machine. Nous avons ajouté une détection des gels qui déclare la mesure non fiable, avec un code de sortie 2. Mais cette détection ne repère pas encore un ralentissement continu : c'est une limite que nous assumons.""", dur=1.6)

# =====================================================================
# 12. CI
# =====================================================================
els = header("REPRODUCTIBILITÉ", "Une porte de performance en intégration continue")
els.append({"type": "image", "path": str(HERE / "assets" / "terminal.png"), "x": 48, "y": 104, "w": 470, "anim": A("Zoom", dur=0.6)})
rows = [("🧪", "9 tests unitaires pytest", "lecture JTL, statistiques, règles, vérification de l'IA"),
        ("⚙️", "GitHub Actions", "baseline → code 0 (passe), régression → code 1 (bloque)"),
        ("🚦", "Code 2", "mesure non fiable : relancer au lieu de conclure"),
        ("📘", "README + journal de prompts", "pour refaire la démonstration pas à pas"),
        ("🔒", "Pas de LLM en CI", "un runner n'a ni GPU ni Ollama : règles seulement")]
for i, (emo, t, d) in enumerate(rows):
    y = 108 + i * 78
    els += [icon(540, y, 46, emo, fill=SOFT_AMBER, size=20, anim=A("Fade", dur=0.3)),
            T(598, y + 2, 314, 22, t, size=15, bold=True, color=TEXT, anim=A("Fade", trigger="with")),
            T(598, y + 25, 314, 40, d, size=12, color=MUTED, anim=A("Fade", trigger="with"))]
slide(LIGHT, "FerrisWheelLeft", els, """[Personne B — 45 s]
Pour la reproductibilité, tout est dans un dépôt Git avec un README. Neuf tests unitaires vérifient la partie déterministe : lecture des fichiers, statistiques, règles et vérification de l'IA.
Nous avons aussi une porte de performance en intégration continue avec GitHub Actions. Sur la capture, vous voyez les vraies sorties : la baseline passe avec le code 0, le scénario avec régressions est bloqué avec le code 1. Le code 2 signifie que la mesure n'est pas fiable et qu'il faut relancer.
Le LLM n'est pas utilisé en CI : les runners n'ont ni GPU ni Ollama. Dans notre conception, l'IA sert au rapport, et les règles servent à la décision automatique.""")

# =====================================================================
# 13. Bilan
# =====================================================================
els = header("BILAN", "Coûts, limites et éthique")
grid = [("💰", "Coût", f"~{round(qg.get('mean_duration_s', 0))} s par analyse IA sur une carte de 4 Go, contre moins d'une seconde pour les règles. Gratuit et local."),
        ("⚠️", "Limites", "Modèle 8B : fausses alertes, nombres faux, et le prompt guidé fait moins bien que le naïf. 6 scénarios seulement. CI partagée bruitée."),
        ("🔒", "Éthique", "Les données restent en local. Une IA ne doit pas bloquer une mise en production sans validation humaine."),
        ("🚀", "Pistes", "Modèle plus grand ou cloud, historique de plusieurs exécutions, détection des ralentissements continus, Grafana.")]
for i, (emo, t, d) in enumerate(grid):
    x, y = 48 + (i % 2) * 438, 104 + (i // 2) * 160
    els += [B(x, y, 426, 146, WHITE, radius=0.08, shadow=True, anim=A("Fade" if i else "Zoom", dur=0.4)),
            icon(x + 18, y + 18, 50, emo, fill=SOFT_AMBER, size=22),
            T(x + 82, y + 26, 320, 28, t, size=18, bold=True, color=NAVY),
            T(x + 82, y + 58, 326, 80, d, size=13, color=MUTED)]
els.append(T(48, 440, 864, 50, "Les statistiques décident, l'IA explique, l'humain valide.", size=24, font=HEAD,
             color=AMBER_DARK, align="center", anim=A("Zoom", dur=0.6)))
slide(LIGHT, "PageCurlDoubleLeft", els, f"""[Personne B — 1 min]
Pour conclure, notre bilan. Le coût : environ {round(qg.get('mean_duration_s', 0))} secondes par analyse avec l'IA, contre moins d'une seconde pour les règles ; en échange, c'est gratuit et local.
Les limites : un modèle de 8 milliards de paramètres fait des fausses alertes et recopie mal certains nombres, et un prompt plus riche ne l'aide pas. Notre évaluation ne porte que sur six scénarios, et les runners de CI sont bruités.
L'éthique : nos données de performance ne quittent pas la machine, et selon nous une IA ne doit jamais bloquer une mise en production sans validation humaine.
Comme pistes, on pourrait tester un modèle plus grand, comparer plusieurs exécutions dans le temps, ou brancher Grafana.
Notre conclusion tient en une phrase : les statistiques décident, l'IA explique, l'humain valide.""", dur=1.4)

# =====================================================================
# 14. Démo & merci
# =====================================================================
cmds = ["python -m pytest -q",
        "python scripts/run_load.py --scenarios mixed",
        "python analyze.py results/mixed/v1.jtl.csv     results/mixed/v2.jtl.csv",
        "start reports/mixed/report.html"]
els = header("DÉMONSTRATION", "Démonstration, puis vos questions", dark=True)
report_png = HERE / "assets" / "report.png"
code_w = 470 if report_png.exists() else 864
els.append(B(48, 110, code_w, 220, NAVY2, radius=0.05, anim=A("Fly", dur=0.5, dir="Left"),
             paras=[{"text": f"{i + 1}.  {c}", "size": 13 if code_w < 600 else 15, "font": MONO, "color": WHITE,
                     "space_after": 12} for i, c in enumerate(cmds)], margin=20, valign="middle"))
if report_png.exists():
    els.append({"type": "image", "path": str(report_png), "x": 540, "y": 110, "w": 372, "h": 270, "anim": A("Zoom", dur=0.6)})
els += [T(48, 396, 864, 66, "Merci !", size=44, font=HEAD, color=WHITE, align="center", anim=A("Zoom", dur=0.6)),
        T(48, 462, 864, 30, "Des questions ?", size=22, color=AMBER, align="center", anim=A("Fade", dur=0.5))]
slide(NAVY, "Honeycomb", els, """[Personne A puis Personne B — démonstration 2 à 3 min]
Personne A : Nous allons maintenant vous faire une courte démonstration. D'abord les tests unitaires, qui passent tous. Ensuite, un test de charge sur le scénario mixed : Locust charge la version 1, puis la version 2. Pendant ce temps, rien d'autre ne tourne sur la machine.
Personne B : Puis l'analyse. Le détecteur à règles et le LLM travaillent sur les mêmes chiffres. On ouvre le rapport HTML : le tableau calculé par pandas, le verdict de l'IA, ses hypothèses de goulots d'étranglement, et surtout la vérification automatique qui signale les nombres faux.
(Si le temps manque, ouvrir directement le rapport déjà généré dans reports/mixed/report.html.)
Personne A : Merci pour votre attention. Nous sommes prêts à répondre à vos questions.""", dur=1.6)

assert len(slides) == TOTAL, len(slides)
(HERE / "slides.json").write_text(json.dumps({"deck": {"body_font": BODY}, "slides": slides}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")

# ---------- discours ----------
titles = ["Titre", "Le problème", "Notre démarche", "Architecture", "Système sous test", "Mesure (Locust)",
          "Analyse statistique", "Analyse par l'IA", "Résultats", "Erreurs de l'IA", "Incident de mesure",
          "Intégration continue", "Bilan", "Démonstration et questions"]
md = ["# Discours de la présentation (binôme)", "",
      "Durée visée : ~12 min de présentation + 2 à 3 min de démonstration. Personne A : slides 1-5, 10, 11. "
      "Personne B : slides 6-9, 12, 13. Slide 14 à deux.", ""]
for i, (t, s) in enumerate(zip(titles, slides), 1):
    md += [f"## Slide {i} — {t}", "", s["notes"], ""]
(ROOT / "docs" / "discours.md").write_text("\n".join(md), encoding="utf-8")
body = []
for line in md:
    if line.startswith("# "):
        body.append(f"<h1>{html.escape(line[2:])}</h1>")
    elif line.startswith("## "):
        body.append(f"<h2>{html.escape(line[3:])}</h2>")
    elif line.startswith("[Personne") or line.startswith("Personne"):
        body.append(f"<p class='who'>{html.escape(line)}</p>")
    elif line.strip():
        body.append(f"<p>{html.escape(line)}</p>")
css = ("body{font-family:'Segoe UI',sans-serif;max-width:760px;margin:2rem auto;padding:0 1.2rem;color:#1D2433;line-height:1.6}"
       "h1{color:#14213D}h2{color:#14213D;border-top:1px solid #DCE3F0;padding-top:1rem;margin-top:1.6rem;font-size:1.15rem;"
       "break-after:avoid}.who{font-weight:700;color:#A86400;margin-bottom:.2rem}p{margin:.35rem 0}")
(ROOT / "docs" / "discours.html").write_text(f"<!doctype html><meta charset='utf-8'><title>Discours — Sujet 11</title>"
                                             f"<style>{css}</style>" + "\n".join(body), encoding="utf-8")
words = sum(len(s["notes"].split()) for s in slides)
print(f"slides.json : {len(slides)} slides · discours : {words} mots (~{words / 140:.0f} min à 140 mots/min)")
