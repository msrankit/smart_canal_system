const { useState, useEffect } = React;
const COLORS = { LOW: "var(--low)", MEDIUM: "var(--med)", HIGH: "var(--high)", WARMING_UP: "var(--wait)" };
const api = (p) => fetch(p).then((r) => r.json());
function Badge({ level }) {
  return /* @__PURE__ */ React.createElement("span", { className: "badge", style: { background: COLORS[level] } }, level.replace("_", " "));
}
function Chart({ title, unit, data, color, band }) {
  const w = 360, h = 110, pad = 28;
  if (data.length < 2) return /* @__PURE__ */ React.createElement("div", { className: "card" }, /* @__PURE__ */ React.createElement("h2", null, title), /* @__PURE__ */ React.createElement("div", { className: "empty" }, "Waiting for data\u2026"));
  let lo = Math.min(...data), hi = Math.max(...data);
  if (band) {
    lo = Math.min(lo, band);
    hi = Math.max(hi, band);
  }
  const span = hi - lo || 1;
  const x = (i) => pad + i / (data.length - 1) * (w - pad - 6);
  const y = (v) => h - 16 - (v - lo) / span * (h - 30);
  const pts = data.map((v, i) => `${x(i)},${y(v)}`).join(" ");
  return /* @__PURE__ */ React.createElement("div", { className: "card" }, /* @__PURE__ */ React.createElement("div", { className: "row" }, /* @__PURE__ */ React.createElement("h2", null, title), /* @__PURE__ */ React.createElement("b", null, data[data.length - 1].toFixed(2), " ", unit)), /* @__PURE__ */ React.createElement("svg", { viewBox: `0 0 ${w} ${h}`, width: "100%", role: "img", "aria-label": `${title} trend` }, /* @__PURE__ */ React.createElement("text", { x: "0", y: y(hi) + 3 }, hi.toFixed(1)), /* @__PURE__ */ React.createElement("text", { x: "0", y: y(lo) + 3 }, lo.toFixed(1)), band && /* @__PURE__ */ React.createElement("line", { x1: pad, x2: w - 6, y1: y(band), y2: y(band), stroke: "var(--high)", strokeDasharray: "4 3" }), /* @__PURE__ */ React.createElement("polyline", { points: pts, fill: "none", stroke: color, strokeWidth: "2" })));
}
function App() {
  const [nodes, setNodes] = useState([]);
  const [sel, setSel] = useState(null);
  const [series, setSeries] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [cfg, setCfg] = useState({});
  useEffect(() => {
    api("/api/config").then(setCfg).catch(() => {
    });
  }, []);
  useEffect(() => {
    const tick = async () => {
      try {
        const n = await api("/api/nodes");
        setNodes(n);
        setAlerts(await api("/api/alerts?limit=30"));
        const id = sel || n[0] && n[0].node_id;
        if (id) {
          if (!sel) setSel(id);
          setSeries(await api(`/api/readings/${id}?limit=150`));
        }
      } catch (e) {
      }
    };
    tick();
    const t = setInterval(tick, 2e3);
    return () => clearInterval(t);
  }, [sel]);
  const col = (k) => series.map((r) => r[k]);
  return /* @__PURE__ */ React.createElement(React.Fragment, null, /* @__PURE__ */ React.createElement("header", null, /* @__PURE__ */ React.createElement("h1", null, "Smart Canal Water Quality Monitor"), /* @__PURE__ */ React.createElement("p", null, "Early detection of algal blooms in irrigation canals \xB7 live sensor nodes, ML bloom-risk scoring, alerts \xB7 ", /* @__PURE__ */ React.createElement("a", { href: "/api/export/readings.csv", style: { color: "#fff" } }, "Download CSV"))), cfg.demo_mode && /* @__PURE__ */ React.createElement("div", { className: "card", style: { margin: "16px 20px 0", maxWidth: 1160, background: "#fff7e0", color: "#5a4300", fontSize: 13 } }, /* @__PURE__ */ React.createElement("b", null, "Demo mode:"), " these are simulated canal nodes. ", /* @__PURE__ */ React.createElement("b", null, "canal-km-12"), " develops an algal bloom; the other two only get rain turbidity spikes and should stay LOW. The scenario replays automatically."), /* @__PURE__ */ React.createElement("main", null, /* @__PURE__ */ React.createElement("div", { className: "cards" }, nodes.length === 0 && /* @__PURE__ */ React.createElement("div", { className: "empty" }, "No nodes yet. Start the simulator: ", /* @__PURE__ */ React.createElement("code", null, "python -m simulator.run_nodes")), nodes.map((n) => /* @__PURE__ */ React.createElement("div", { key: n.node_id, className: "card node" + (sel === n.node_id ? " sel" : ""), onClick: () => setSel(n.node_id) }, /* @__PURE__ */ React.createElement("div", { className: "row" }, /* @__PURE__ */ React.createElement("b", null, n.node_id), /* @__PURE__ */ React.createElement(Badge, { level: n.level })), /* @__PURE__ */ React.createElement("div", { className: "vals" }, /* @__PURE__ */ React.createElement("span", null, "pH", /* @__PURE__ */ React.createElement("br", null), /* @__PURE__ */ React.createElement("b", null, n.latest.ph.toFixed(2))), /* @__PURE__ */ React.createElement("span", null, "Turb.", /* @__PURE__ */ React.createElement("br", null), /* @__PURE__ */ React.createElement("b", null, n.latest.turbidity.toFixed(1))), /* @__PURE__ */ React.createElement("span", null, "DO", /* @__PURE__ */ React.createElement("br", null), /* @__PURE__ */ React.createElement("b", null, n.latest.dissolved_oxygen.toFixed(1))), /* @__PURE__ */ React.createElement("span", null, "Risk", /* @__PURE__ */ React.createElement("br", null), /* @__PURE__ */ React.createElement("b", null, n.risk == null ? "\u2014" : Math.round(n.risk * 100) + "%")))))), /* @__PURE__ */ React.createElement("section", { style: { display: "grid", gap: 12 } }, /* @__PURE__ */ React.createElement(Chart, { title: "pH", unit: "", data: col("ph"), color: "#0f766e", band: 8.8 }), /* @__PURE__ */ React.createElement(Chart, { title: "Turbidity", unit: "NTU", data: col("turbidity"), color: "#b45309", band: 60 }), /* @__PURE__ */ React.createElement(Chart, { title: "Dissolved oxygen", unit: "mg/L", data: col("dissolved_oxygen"), color: "#1d4ed8", band: 5 }), /* @__PURE__ */ React.createElement(Chart, { title: "ML bloom risk (0-1)", unit: "", data: col("risk").filter((v) => v != null), color: "#d64545", band: 0.65 })), /* @__PURE__ */ React.createElement("aside", { className: "card", style: { alignSelf: "start" } }, /* @__PURE__ */ React.createElement("h2", null, "Alerts"), alerts.length === 0 && /* @__PURE__ */ React.createElement("div", { className: "empty" }, "No alerts."), alerts.map((a, i) => /* @__PURE__ */ React.createElement("div", { key: i, className: "alert " + a.severity }, /* @__PURE__ */ React.createElement("b", null, a.node_id), " \xB7 ", a.message, /* @__PURE__ */ React.createElement("small", null, a.type, " \xB7 ", a.ts.replace("T", " ").slice(0, 16)))))));
}
ReactDOM.createRoot(document.getElementById("root")).render(/* @__PURE__ */ React.createElement(App, null));
