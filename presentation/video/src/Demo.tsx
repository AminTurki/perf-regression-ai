import React from "react";
import {
  AbsoluteFill, Easing, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import data from "../public/data.json";

// Toutes les valeurs affichées viennent des vraies exécutions du projet (data.json, sorties réelles).
const C = {
  bg: "#14213D", bg2: "#1B2B4F", card: "#22325A", text: "#E8ECF4", muted: "#9AA6BF",
  amber: "#FCA311", red: "#FF5A6A", teal: "#2EC4B6", ice: "#8DA2C7", term: "#0D1526",
};
const SANS = "'Segoe UI', 'Segoe UI Emoji', system-ui, sans-serif";
const MONO = "'Cascadia Mono', Consolas, monospace";

// Découpage (frames à 30 i/s)
const S = {
  title: [0, 240], context: [240, 420], load: [660, 690], chart: [1350, 510],
  rules: [1860, 420], ai: [2280, 720], results: [3000, 360], end: [3360, 240],
} as const;
export const TOTAL = 3600;

const ease = Easing.bezier(0.22, 1, 0.36, 1);
const fade = (f: number, start: number, len = 14) =>
  interpolate(f, [start, start + len], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });

// ---------------------------------------------------------------- briques communes
const SceneFrame: React.FC<{ dur: number; children: React.ReactNode }> = ({ dur, children }) => {
  const f = useCurrentFrame();
  const o = Math.min(fade(f, 0, 16), interpolate(f, [dur - 14, dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  const s = interpolate(f, [0, 20], [1.025, 1], { extrapolateRight: "clamp", easing: ease });
  return <AbsoluteFill style={{ opacity: o, transform: `scale(${s})` }}>{children}</AbsoluteFill>;
};

const Background: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <AbsoluteFill style={{
        backgroundImage: "linear-gradient(rgba(141,162,199,.06) 1px, transparent 1px), linear-gradient(90deg, rgba(141,162,199,.06) 1px, transparent 1px)",
        backgroundSize: "48px 48px", backgroundPosition: `${-f * 0.3}px 0px`,
      }} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 70% 10%, rgba(252,163,17,.10), transparent 55%)" }} />
    </AbsoluteFill>
  );
};

const Eyebrow: React.FC<{ n: string; text: string }> = ({ n, text }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ position: "absolute", left: 120, top: 70, opacity: fade(f, 4), display: "flex", gap: 18, alignItems: "center" }}>
      <div style={{ fontFamily: MONO, fontSize: 26, color: C.bg, background: C.amber, borderRadius: 10, padding: "4px 14px", fontWeight: 700 }}>{n}</div>
      <div style={{ fontFamily: SANS, fontSize: 30, letterSpacing: 3, color: C.amber, fontWeight: 700 }}>{text}</div>
    </div>
  );
};

const Title: React.FC<{ children: React.ReactNode; top?: number }> = ({ children, top = 122 }) => {
  const f = useCurrentFrame();
  return (
    <div style={{
      position: "absolute", left: 120, top, right: 120, fontFamily: SANS, fontWeight: 600, fontSize: 62,
      color: C.text, opacity: fade(f, 8), transform: `translateY(${(1 - fade(f, 8, 20)) * 24}px)`, lineHeight: 1.15,
    }}>{children}</div>
  );
};

/** Sous-titre en bas de l'écran : la « narration » de la vidéo. */
const Caption: React.FC<{ items: Array<[number, string]> }> = ({ items }) => {
  const f = useCurrentFrame();
  let idx = -1;
  items.forEach(([at], i) => { if (f >= at) idx = i; });
  if (idx < 0) return null;
  const [at, text] = items[idx];
  const o = fade(f, at, 12);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 56, display: "flex", justifyContent: "center" }}>
      <div style={{
        maxWidth: 1500, background: "rgba(8,14,28,.82)", border: "1px solid rgba(252,163,17,.35)", borderRadius: 18,
        padding: "18px 34px", fontFamily: SANS, fontSize: 36, color: C.text, textAlign: "center", lineHeight: 1.3,
        opacity: o, transform: `translateY(${(1 - o) * 12}px)`,
      }}>{text}</div>
    </div>
  );
};

type Line = { at: number; kind: "cmd" | "out"; text: string; color?: string; size?: number };

/** Rejoue un terminal : les commandes sont « tapées », les sorties apparaissent. */
const Terminal: React.FC<{ lines: Line[]; title: string; x?: number; y?: number; w?: number; h?: number; children?: React.ReactNode }> =
  ({ lines, title, x = 120, y = 230, w = 1680, h = 640, children }) => {
    const f = useCurrentFrame();
    const visible = lines.filter((l) => f >= l.at);
    const last = visible[visible.length - 1];
    return (
      <div style={{
        position: "absolute", left: x, top: y, width: w, height: h, background: C.term, borderRadius: 22, overflow: "hidden",
        boxShadow: "0 30px 80px rgba(0,0,0,.45)", border: "1px solid rgba(141,162,199,.18)", opacity: fade(f, 0, 12),
      }}>
        <div style={{ height: 52, background: "#1F2B45", display: "flex", alignItems: "center", gap: 12, padding: "0 22px" }}>
          {["#FF5F57", "#FEBC2E", "#28C840"].map((c) => <div key={c} style={{ width: 16, height: 16, borderRadius: 8, background: c }} />)}
          <div style={{ fontFamily: SANS, fontSize: 20, color: C.muted, marginLeft: 12 }}>{title}</div>
        </div>
        <div style={{ padding: "22px 30px", fontFamily: MONO, fontSize: 27, lineHeight: 1.55, color: C.text, whiteSpace: "pre" }}>
          {visible.map((l, i) => {
            if (l.kind === "cmd") {
              const n = Math.floor(Math.max(0, f - l.at) * 2.2);
              const typed = l.text.slice(0, n);
              const cursor = l === last && Math.floor(f / 15) % 2 === 0 ? "▌" : "";
              return <div key={i}><span style={{ color: C.amber }}>PS&gt; </span>{typed}<span style={{ color: C.amber }}>{cursor}</span></div>;
            }
            return <div key={i} style={{ color: l.color ?? C.muted, fontSize: l.size ?? 27, opacity: fade(f, l.at, 6) }}>{l.text}</div>;
          })}
          {children}
        </div>
      </div>
    );
  };

/** Barre de progression d'une attente réelle, rejouée en accéléré. */
const FastForward: React.FC<{ from: number; to: number; label: string; factor: string }> = ({ from, to, label, factor }) => {
  const f = useCurrentFrame();
  if (f < from || f > to + 20) return null;
  const p = interpolate(f, [from, to], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 22, margin: "6px 0", opacity: fade(f, from, 8) }}>
      <div style={{ width: 620, height: 18, background: "#22304F", borderRadius: 9, overflow: "hidden" }}>
        <div style={{ width: `${p * 100}%`, height: "100%", background: C.amber }} />
      </div>
      <div style={{ fontFamily: SANS, fontSize: 24, color: C.amber, fontWeight: 600 }}>⏩ {label} · accéléré {factor}</div>
    </div>
  );
};

const Chip: React.FC<{ at: number; children: React.ReactNode; color: string; style?: React.CSSProperties }> = ({ at, children, color, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f - at, fps, config: { damping: 14 } });
  if (f < at) return null;
  return (
    <div style={{
      position: "absolute", background: "rgba(8,14,28,.92)", border: `2px solid ${color}`, borderRadius: 18, padding: "18px 26px",
      fontFamily: SANS, fontSize: 30, color: C.text, transform: `scale(${0.85 + 0.15 * s})`, opacity: s, boxShadow: "0 18px 40px rgba(0,0,0,.4)",
      ...style,
    }}>{children}</div>
  );
};

// ---------------------------------------------------------------- scènes
const TitleScene: React.FC = () => {
  const f = useCurrentFrame();
  const pts = [[0, 820], [170, 806], [320, 828], [480, 798], [640, 814], [800, 800], [960, 818], [1120, 804], [1230, 812],
    [1300, 620], [1370, 816], [1520, 798], [1680, 818], [1920, 806]];
  const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${x},${y}`).join(" ");
  const draw = interpolate(f, [10, 120], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  return (
    <SceneFrame dur={S.title[1]}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <path d={d} fill="none" stroke={C.amber} strokeWidth={6} pathLength={1} strokeDasharray={1} strokeDashoffset={draw} strokeLinejoin="round" />
      </svg>
      <div style={{ position: "absolute", left: 1330, top: 600, fontFamily: SANS, fontStyle: "italic", fontSize: 34, color: C.amber, opacity: fade(f, 110) }}>
        régression… ou bruit ?
      </div>
      <div style={{ position: "absolute", left: 120, top: 220, fontFamily: SANS, fontSize: 32, letterSpacing: 4, color: C.amber, fontWeight: 700, opacity: fade(f, 6) }}>
        DÉMO · PROJET TEST LOGICIEL ASSISTÉ PAR IA · SUJET 11
      </div>
      <div style={{ position: "absolute", left: 120, top: 280, width: 1500, fontFamily: SANS, fontWeight: 600, fontSize: 96, lineHeight: 1.08, color: C.text, opacity: fade(f, 16, 20), transform: `translateY(${(1 - fade(f, 16, 24)) * 30}px)` }}>
        Détecter les régressions de performance avec l'IA
      </div>
      <div style={{ position: "absolute", left: 120, top: 520, fontFamily: SANS, fontSize: 38, color: C.muted, opacity: fade(f, 40) }}>
        Locust · pandas / scipy · Ollama (llama3.1:8b) · GitHub Actions
      </div>
    </SceneFrame>
  );
};

const ContextScene: React.FC = () => {
  const f = useCurrentFrame();
  const defects: Array<[string, string, string, string]> = [
    ["🔁", "/orders", "une requête SQL par commande (N+1)", C.red],
    ["💥", "/checkout", "≈ 8 % d'erreurs HTTP 500", C.red],
    ["🚀", "/search", "index en mémoire : plus rapide", C.teal],
  ];
  return (
    <SceneFrame dur={S.context[1]}>
      <Eyebrow n="1" text="LE SYSTÈME TESTÉ" />
      <Title>Une API e-commerce en deux versions</Title>
      <div style={{ position: "absolute", left: 120, top: 280, width: 560, height: 440, background: C.card, borderRadius: 26, padding: 40, opacity: fade(f, 20), boxSizing: "border-box" }}>
        <div style={{ fontFamily: SANS, fontSize: 64, fontWeight: 700, color: C.ice }}>v1</div>
        <div style={{ fontFamily: SANS, fontSize: 34, color: C.text, marginTop: 18, lineHeight: 1.4 }}>Version de référence<br />FastAPI + SQLite<br />5 endpoints</div>
      </div>
      <div style={{ position: "absolute", left: 720, top: 470, fontSize: 70, color: C.amber, opacity: fade(f, 40) }}>➜</div>
      <div style={{ position: "absolute", left: 820, top: 280, width: 980, height: 440, background: C.card, borderRadius: 26, padding: 40, opacity: fade(f, 45), boxSizing: "border-box" }}>
        <div style={{ fontFamily: SANS, fontSize: 64, fontWeight: 700, color: C.amber }}>v2 <span style={{ fontSize: 34, color: C.muted, fontWeight: 400 }}>· scénario « mixed »</span></div>
        {defects.map(([emo, ep, txt, col], i) => (
          <div key={ep} style={{ display: "flex", gap: 22, alignItems: "center", marginTop: 26, opacity: fade(f, 70 + i * 24), transform: `translateX(${(1 - fade(f, 70 + i * 24, 18)) * 40}px)` }}>
            <div style={{ fontSize: 46 }}>{emo}</div>
            <div style={{ fontFamily: MONO, fontSize: 36, color: col, width: 230 }}>{ep}</div>
            <div style={{ fontFamily: SANS, fontSize: 34, color: C.text }}>{txt}</div>
          </div>
        ))}
      </div>
      <Caption items={[[30, "On a injecté nous-mêmes 2 régressions et 1 amélioration dans la v2."],
        [230, "On connaît donc la bonne réponse : c'est la vérité terrain pour noter l'IA."]]} />
    </SceneFrame>
  );
};

const LoadScene: React.FC = () => {
  const py = ".\\.venv\\Scripts\\python";
  const tableColor = (t: string) => (t.includes("/orders") || t.includes("31(10.95%)") ? C.red : C.muted);
  const table = [
    "Name               # reqs   # fails          Med (ms)   req/s",
    "POST /checkout        283   31(10.95%)              17    9.59",
    "GET  /orders          184    0(0.00%)               89    6.23",
    "GET  /products        352    0(0.00%)               10   11.92",
    "GET  /products/{id}   354    0(0.00%)                9   11.99",
    "GET  /search          178    0(0.00%)                9    6.03",
  ];
  const lines: Line[] = [
    { at: 0, kind: "cmd", text: `${py} -m pytest -q` },
    { at: 50, kind: "out", text: "9 passed in 3.14s", color: C.teal },
    { at: 85, kind: "cmd", text: `${py} scripts\\run_load.py --scenarios mixed --duration 30s` },
    { at: 160, kind: "out", text: "[mixed] v1: 20 utilisateurs pendant 30s…" },
    { at: 280, kind: "out", text: "[mixed] v1: terminé en 33 s", color: C.text },
    { at: 295, kind: "out", text: "[mixed] v2: 20 utilisateurs pendant 30s…" },
    { at: 415, kind: "out", text: "[mixed] v2: terminé en 33 s", color: C.text },
    ...table.map((t, i): Line => ({ at: 440 + i * 6, kind: "out", text: t, size: 25, color: i === 0 ? C.ice : tableColor(t) })),
  ];
  const f = useCurrentFrame();
  const show = (a: number, b: number) => f >= a && f < b;
  return (
    <SceneFrame dur={S.load[1]}>
      <Eyebrow n="2" text="MESURE" />
      <Title top={118}>Tests unitaires, puis test de charge Locust</Title>
      <Terminal lines={lines} title="PowerShell — perf-regression-ai" y={220} h={680}>
        {show(165, 300) && <FastForward from={170} to={270} label="v1 : 30 s" factor="×15" />}
        {show(300, 440) && <FastForward from={305} to={405} label="v2 : 30 s" factor="×15" />}
      </Terminal>
      <Chip at={520} color={C.red} style={{ right: 150, top: 700 }}>
        <b style={{ color: C.red }}>/orders</b> : médiane 11 → 89 ms<br /><b style={{ color: C.red }}>/checkout</b> : 11 % d'erreurs
      </Chip>
      <Caption items={[[10, "Les 9 tests unitaires de l'analyseur passent."],
        [150, "Locust envoie 20 utilisateurs sur la v1, puis sur la v2. Chaque requête est enregistrée."],
        [470, "Résultat réel de la v2 : /orders est 8 fois plus lent, /checkout échoue souvent."]]} />
    </SceneFrame>
  );
};

const ChartScene: React.FC = () => {
  const f = useCurrentFrame();
  const rows = data.mixed_p95;
  const max = Math.max(...rows.map((r) => Math.max(r.v1, r.v2))) * 1.12;
  const H = 470, base = 860, x0 = 150;
  return (
    <SceneFrame dur={S.chart[1]}>
      <Eyebrow n="3" text="ANALYSE STATISTIQUE (SANS IA)" />
      <Title>p95 par endpoint : v1 contre v2</Title>
      <div style={{ position: "absolute", left: x0, top: 270, display: "flex", gap: 30, fontFamily: SANS, fontSize: 26, color: C.muted, opacity: fade(f, 10) }}>
        <span><span style={{ display: "inline-block", width: 22, height: 22, background: C.ice, marginRight: 10, verticalAlign: "middle" }} />v1</span>
        <span><span style={{ display: "inline-block", width: 22, height: 22, background: C.text, marginRight: 10, verticalAlign: "middle" }} />v2</span>
      </div>
      {rows.map((r, i) => {
        const x = x0 + i * 190;
        const g = interpolate(f, [20 + i * 8, 70 + i * 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
        const h1 = (r.v1 / max) * H * g, h2 = (r.v2 / max) * H * g;
        const col = r.endpoint === "/orders" ? C.red : C.text;
        return (
          <React.Fragment key={r.endpoint}>
            <div style={{ position: "absolute", left: x, top: base - h1, width: 70, height: h1, background: C.ice, borderRadius: "6px 6px 0 0" }} />
            <div style={{ position: "absolute", left: x + 78, top: base - h2, width: 70, height: h2, background: col, borderRadius: "6px 6px 0 0" }} />
            <div style={{ position: "absolute", left: x + 70, top: base - h2 - 44, width: 90, textAlign: "center", fontFamily: MONO, fontSize: 26, color: col, opacity: g }}>{r.v2.toFixed(0)}</div>
            <div style={{ position: "absolute", left: x - 10, top: base - h1 - 44, width: 90, textAlign: "center", fontFamily: MONO, fontSize: 24, color: C.muted, opacity: g }}>{r.v1.toFixed(0)}</div>
            <div style={{ position: "absolute", left: x - 20, top: base + 14, width: 190, textAlign: "center", fontFamily: MONO, fontSize: 26, color: C.text }}>{r.endpoint}</div>
          </React.Fragment>
        );
      })}
      <div style={{ position: "absolute", left: x0 - 20, top: base, width: 960, height: 3, background: "#3A4A6E" }} />
      <Chip at={150} color={C.amber} style={{ left: 1180, top: 300, width: 600 }}>
        <div style={{ color: C.amber, fontWeight: 700, fontSize: 34 }}>⚠️ Le piège</div>
        Avec un code <b>identique</b>, le p95 de /checkout a bougé de <b style={{ color: C.amber }}>+{Math.round(data.trap.p95_delta)} %</b>.
        <div style={{ color: C.muted, fontSize: 26, marginTop: 8 }}>C'est du bruit de mesure, pas une régression.</div>
      </Chip>
      <Chip at={300} color={C.teal} style={{ left: 1180, top: 590, width: 600 }}>
        <div style={{ color: C.teal, fontWeight: 700, fontSize: 32 }}>La solution : 3 tests</div>
        <div style={{ fontFamily: MONO, fontSize: 26, marginTop: 8, lineHeight: 1.5 }}>Mann-Whitney · Cliff's delta · Fisher</div>
        <div style={{ color: C.muted, fontSize: 26 }}>« significatif » ET « effet assez grand »</div>
      </Chip>
      <Caption items={[[20, "pandas calcule les percentiles de chaque version."], [150, "Mais une hausse peut n'être que du bruit…"],
        [300, "…donc on exige un test statistique ET une taille d'effet suffisante."]]} />
    </SceneFrame>
  );
};

const RulesScene: React.FC = () => {
  const py = ".\\.venv\\Scripts\\python";
  const lines: Line[] = [
    { at: 0, kind: "cmd", text: `${py} analyze.py results\\mixed\\... --no-llm --fail-on-regression` },
    { at: 75, kind: "out", text: "Rapport : reports\\mixed-ci\\report.md" },
    { at: 85, kind: "out", text: "Régressions détectées : GET /orders, POST /checkout", color: C.red },
    { at: 100, kind: "cmd", text: "$LASTEXITCODE" },
    { at: 118, kind: "out", text: "1", color: C.red },
    { at: 170, kind: "cmd", text: `${py} analyze.py results\\baseline\\... --no-llm --fail-on-regression` },
    { at: 245, kind: "out", text: "Régressions détectées : aucune", color: C.teal },
    { at: 260, kind: "cmd", text: "$LASTEXITCODE" },
    { at: 278, kind: "out", text: "0", color: C.teal },
  ];
  return (
    <SceneFrame dur={S.rules[1]}>
      <Eyebrow n="4" text="DÉTECTEUR À RÈGLES · PORTE CI" />
      <Title>Sans IA : les 2 vraies régressions, 0 fausse alerte</Title>
      <Terminal lines={lines} title="PowerShell — porte de performance (comme dans la CI)" y={250} h={560} />
      <Chip at={125} color={C.red} style={{ right: 150, top: 470 }}>code 1 → la CI <b style={{ color: C.red }}>bloque</b></Chip>
      <Chip at={285} color={C.teal} style={{ right: 150, top: 640 }}>code 0 → la CI <b style={{ color: C.teal }}>laisse passer</b></Chip>
      <Caption items={[[20, "Les règles statistiques trouvent /orders et /checkout, et rien d'autre."],
        [240, "Sur la baseline (code identique), la CI laisse passer : code 0."]]} />
    </SceneFrame>
  );
};

const AIScene: React.FC = () => {
  const f = useCurrentFrame();
  const py = ".\\.venv\\Scripts\\python";
  const lines: Line[] = [
    { at: 0, kind: "cmd", text: `${py} analyze.py results\\mixed\\v1.jtl.csv results\\mixed\\v2.jtl.csv` },
    { at: 175, kind: "out", text: "Régressions détectées : GET /orders, GET /products/{id}, POST /checkout", color: C.red },
  ];
  const termOut = interpolate(f, [215, 235], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const imgIn = fade(f, 225, 18);
  const pan = interpolate(f, [250, 560], [0, -630], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.quad) });
  return (
    <SceneFrame dur={S.ai[1]}>
      <Eyebrow n="5" text="ANALYSE PAR L'IA" />
      <Title>Le LLM rédige le rapport… et se trompe</Title>
      {f < 240 && (
        <div style={{ opacity: termOut }}>
          <Terminal lines={lines} title="PowerShell — perf-regression-ai" y={250} h={360}>
            <FastForward from={80} to={165} label="llama3.1:8b en local : 159 s" factor="×56" />
          </Terminal>
        </div>
      )}
      {f >= 225 && (
        <div style={{ position: "absolute", left: 120, top: 240, width: 1060, height: 660, borderRadius: 20, overflow: "hidden", background: "#fff", opacity: imgIn, boxShadow: "0 30px 80px rgba(0,0,0,.45)" }}>
          <div style={{ height: 44, background: "#E6EAF1", display: "flex", alignItems: "center", padding: "0 18px", fontFamily: SANS, fontSize: 18, color: "#5C677D" }}>
            reports/mixed-ia/report.html
          </div>
          <Img src={staticFile("report.png")} style={{ width: 1060, transform: `translateY(${pan}px)` }} />
        </div>
      )}
      <Chip at={330} color={C.red} style={{ left: 1230, top: 250, width: 570 }}>
        <div style={{ color: C.red, fontWeight: 700 }}>🚨 Fausse alerte</div>
        <span style={{ fontFamily: MONO, fontSize: 28 }}>/products/{"{id}"}</span> est stable en réalité.
      </Chip>
      <Chip at={450} color={C.amber} style={{ left: 1230, top: 470, width: 570 }}>
        <div style={{ color: C.amber, fontWeight: 700 }}>🔢 Nombres faux</div>
        Pour /orders, l'IA écrit 25,2 → 89,0 ms.<br />Vrai p95 : <b>19,0 → 98,2 ms</b>.
      </Chip>
      <Chip at={580} color={C.teal} style={{ left: 1230, top: 710, width: 570 }}>
        <div style={{ color: C.teal, fontWeight: 700 }}>✅ Vérifié par le code</div>
        18/20 nombres justes · validation humaine obligatoire.
      </Chip>
      <Caption items={[[10, "Même analyse, cette fois avec un LLM local : environ 3 minutes."],
        [240, "Le rapport est clair et lisible…"], [330, "…mais l'IA signale une régression qui n'existe pas…"],
        [450, "…et recopie de faux chiffres : les p95 globaux au lieu de ceux de /orders."],
        [580, "Notre code vérifie chaque nombre cité par l'IA."]]} />
    </SceneFrame>
  );
};

const ResultsScene: React.FC = () => {
  const f = useCurrentFrame();
  const d = data.detectors as Record<string, { accuracy: number; false_alarms: number; precision: number }>;
  const tiles: Array<[string, string, string]> = [["rules", "Règles sans IA", C.teal], ["llm_naive", "IA · prompt simple", C.amber], ["llm_guided", "IA · prompt détaillé", C.amber]];
  return (
    <SceneFrame dur={S.results[1]}>
      <Eyebrow n="6" text="ÉVALUATION · 30 DÉCISIONS" />
      <Title>Qui a raison ? Comparaison à la vérité terrain</Title>
      {tiles.map(([k, label, col], i) => {
        const at = 30 + i * 30;
        const v = Math.round(d[k].accuracy * 100 * interpolate(f, [at, at + 45], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease }));
        return (
          <div key={k} style={{ position: "absolute", left: 120 + i * 570, top: 300, width: 530, height: 400, background: C.card, borderRadius: 28, opacity: fade(f, at), textAlign: "center", boxSizing: "border-box", paddingTop: 60 }}>
            <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 150, color: col, lineHeight: 1 }}>{v} %</div>
            <div style={{ fontFamily: SANS, fontSize: 36, color: C.text, marginTop: 24 }}>{label}</div>
            <div style={{ fontFamily: SANS, fontSize: 30, color: C.muted, marginTop: 14 }}>{d[k].false_alarms} fausse{d[k].false_alarms > 1 ? "s" : ""} alerte{d[k].false_alarms > 1 ? "s" : ""}</div>
          </div>
        );
      })}
      <Caption items={[[40, "L'IA ne rate aucune vraie régression, mais elle crie au loup trop souvent."],
        [200, "Surprise : le prompt le plus détaillé fait moins bien que le prompt simple."]]} />
    </SceneFrame>
  );
};

const EndScene: React.FC = () => {
  const f = useCurrentFrame();
  const words = ["Les statistiques décident,", "l'IA explique,", "l'humain valide."];
  return (
    <SceneFrame dur={S.end[1]}>
      <div style={{ position: "absolute", left: 0, right: 0, top: 290, textAlign: "center" }}>
        {words.map((w, i) => (
          <div key={w} style={{ fontFamily: SANS, fontWeight: 600, fontSize: 86, color: i === 2 ? C.amber : C.text, opacity: fade(f, 10 + i * 22), transform: `translateY(${(1 - fade(f, 10 + i * 22, 20)) * 26}px)` }}>{w}</div>
        ))}
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, top: 720, textAlign: "center", fontFamily: MONO, fontSize: 38, color: C.muted, opacity: fade(f, 90) }}>
        github.com/AminTurki/perf-regression-ai
      </div>
    </SceneFrame>
  );
};

// ---------------------------------------------------------------- montage
export const Demo: React.FC = () => {
  const scenes: Array<[readonly [number, number], React.FC]> = [
    [S.title, TitleScene], [S.context, ContextScene], [S.load, LoadScene], [S.chart, ChartScene],
    [S.rules, RulesScene], [S.ai, AIScene], [S.results, ResultsScene], [S.end, EndScene],
  ];
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <Background />
      {scenes.map(([[from, dur], Comp]) => (
        <Sequence key={from} from={from} durationInFrames={dur}><Comp /></Sequence>
      ))}
      <div style={{ position: "absolute", right: 40, top: 30, fontFamily: SANS, fontSize: 22, color: "rgba(154,166,191,.7)" }}>
        Démo réelle · sorties authentiques du projet
      </div>
    </AbsoluteFill>
  );
};
