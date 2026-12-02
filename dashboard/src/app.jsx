const { useState, useEffect } = React;
const COLORS = { LOW:"var(--low)", MEDIUM:"var(--med)", HIGH:"var(--high)", WARMING_UP:"var(--wait)" };
const api = (p) => fetch(p).then(r => r.json());

function Badge({ level }) {
  return <span className="badge" style={{ background: COLORS[level] }}>{level.replace("_", " ")}</span>;
}

function Chart({ title, unit, data, color, band }) {
  const w = 360, h = 110, pad = 28;
  if (data.length < 2) return <div className="card"><h2>{title}</h2><div className="empty">Waiting for data…</div></div>;
  let lo = Math.min(...data), hi = Math.max(...data);
  if (band) { lo = Math.min(lo, band); hi = Math.max(hi, band); }
  const span = hi - lo || 1;
  const x = (i) => pad + (i / (data.length - 1)) * (w - pad - 6);
  const y = (v) => h - 16 - ((v - lo) / span) * (h - 30);
  const pts = data.map((v, i) => `${x(i)},${y(v)}`).join(" ");
  return (
    <div className="card">
      <div className="row"><h2>{title}</h2><b>{data[data.length-1].toFixed(2)} {unit}</b></div>
      <svg viewBox={`0 0 ${w} ${h}`} width="100%" role="img" aria-label={`${title} trend`}>
        <text x="0" y={y(hi)+3}>{hi.toFixed(1)}</text>
        <text x="0" y={y(lo)+3}>{lo.toFixed(1)}</text>
        {band && <line x1={pad} x2={w-6} y1={y(band)} y2={y(band)} stroke="var(--high)" strokeDasharray="4 3" />}
        <polyline points={pts} fill="none" stroke={color} strokeWidth="2" />
      </svg>
    </div>
  );
}

function App() {
  const [nodes, setNodes] = useState([]);
  const [sel, setSel] = useState(null);
  const [series, setSeries] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [cfg, setCfg] = useState({});
  useEffect(() => { api("/api/config").then(setCfg).catch(() => {}); }, []);

  useEffect(() => {
    const tick = async () => {
      try {
        const n = await api("/api/nodes"); setNodes(n);
        setAlerts(await api("/api/alerts?limit=30"));
        const id = sel || (n[0] && n[0].node_id);
        if (id) { if (!sel) setSel(id); setSeries(await api(`/api/readings/${id}?limit=150`)); }
      } catch (e) {}
    };
    tick(); const t = setInterval(tick, 2000); return () => clearInterval(t);
  }, [sel]);

  const col = (k) => series.map(r => r[k]);
  return (
    <>
      <header>
        <h1>Smart Canal Water Quality Monitor</h1>
        <p>Early detection of algal blooms in irrigation canals · live sensor nodes, ML bloom-risk scoring, alerts · <a href="/api/export/readings.csv" style={{ color: "#fff" }}>Download CSV</a></p>
      </header>
      {cfg.demo_mode && <div className="card" style={{ margin: "16px 20px 0", maxWidth: 1160, background: "#fff7e0", color: "#5a4300", fontSize: 13 }}>
        <b>Demo mode:</b> these are simulated canal nodes. <b>canal-km-12</b> develops an algal bloom; the other two only get rain turbidity spikes and should stay LOW. The scenario replays automatically.</div>}
      <main>
        <div className="cards">
          {nodes.length === 0 && <div className="empty">No nodes yet. Start the simulator: <code>python -m simulator.run_nodes</code></div>}
          {nodes.map(n => (
            <div key={n.node_id} className={"card node" + (sel === n.node_id ? " sel" : "")} onClick={() => setSel(n.node_id)}>
              <div className="row"><b>{n.node_id}</b><Badge level={n.level} /></div>
              <div className="vals">
                <span>pH<br/><b>{n.latest.ph.toFixed(2)}</b></span>
                <span>Turb.<br/><b>{n.latest.turbidity.toFixed(1)}</b></span>
                <span>DO<br/><b>{n.latest.dissolved_oxygen.toFixed(1)}</b></span>
                <span>Risk<br/><b>{n.risk == null ? "—" : Math.round(n.risk * 100) + "%"}</b></span>
              </div>
            </div>
          ))}
        </div>
        <section style={{ display: "grid", gap: 12 }}>
          <Chart title="pH" unit="" data={col("ph")} color="#0f766e" band={8.8} />
          <Chart title="Turbidity" unit="NTU" data={col("turbidity")} color="#b45309" band={60} />
          <Chart title="Dissolved oxygen" unit="mg/L" data={col("dissolved_oxygen")} color="#1d4ed8" band={5} />
          <Chart title="ML bloom risk (0-1)" unit="" data={col("risk").filter(v => v != null)} color="#d64545" band={0.65} />
        </section>
        <aside className="card" style={{ alignSelf: "start" }}>
          <h2>Alerts</h2>
          {alerts.length === 0 && <div className="empty">No alerts.</div>}
          {alerts.map((a, i) => (
            <div key={i} className={"alert " + a.severity}>
              <b>{a.node_id}</b> · {a.message}
              <small>{a.type} · {a.ts.replace("T", " ").slice(0, 16)}</small>
            </div>
          ))}
        </aside>
      </main>
    </>
  );
}
ReactDOM.createRoot(document.getElementById("root")).render(<App />);
