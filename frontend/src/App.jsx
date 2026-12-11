import React, { useEffect, useMemo, useState } from "react";
import ConfidenceCurve from "./components/ConfidenceCurve.jsx";

const MAX_REQUESTS = 25;

const EXAMPLE_TICKETS = [
  ["Delivery", "Hi, I am Rahul Sharma. Where is my order #ORD-48291? It was due 5 days ago."],
  ["Refund", "The headphones I received are damaged, I want a full refund. Email me at priya@example.com"],
  ["Password", "I forgot my password and the reset link is not arriving in my inbox."],
  ["Billing", "Why was I charged twice on my credit card for order #ORD-91022? Call 9876543210."],
  ["Cancel", "Please cancel my monthly subscription immediately before it renews."],
  ["Out-of-scope", "my booking was frozen"],
];

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function StatusLabel({ status }) {
  const cls =
    status === "Auto-replied"
      ? "status-auto"
      : status === "Escalated"
      ? "status-esc"
      : "status-res";
  return <span className={cls}>{status}</span>;
}

export default function App() {
  const [role, setRole] = useState("Reviewer");
  const [page, setPage] = useState("home");
  const [retriever, setRetriever] = useState("tfidf");
  const [useGemini, setUseGemini] = useState(true);
  const [thresholdPct, setThresholdPct] = useState(45);
  const [reqCount, setReqCount] = useState(0);

  const [config, setConfig] = useState(null);
  const [evalData, setEvalData] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [activeCustomerId, setActiveCustomerId] = useState(null);

  // Customer Shop & Orders state
  const [quantities, setQuantities] = useState({});
  const [shopMsg, setShopMsg] = useState(null);
  const [orders, setOrders] = useState([]);
  const [custTickets, setCustTickets] = useState([]);
  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [custTicketText, setCustTicketText] = useState("");
  const [custSubmitting, setCustSubmitting] = useState(false);
  const [custNotice, setCustNotice] = useState(null);
  const [selectedCustTicketId, setSelectedCustTicketId] = useState(null);
  const [custTicketDetail, setCustTicketDetail] = useState(null);

  // Manager state
  const [pinAuthed, setPinAuthed] = useState(false);
  const [pinInput, setPinInput] = useState("");
  const [pinError, setPinError] = useState(null);
  const [allTickets, setAllTickets] = useState([]);
  const [statusFilter, setStatusFilter] = useState("Escalated");
  const [intentFilter, setIntentFilter] = useState("All");
  const [selectedMgrTicketId, setSelectedMgrTicketId] = useState(null);
  const [mgrDetail, setMgrDetail] = useState(null);
  const [mgrReply, setMgrReply] = useState("");
  const [mgrLabel, setMgrLabel] = useState("");
  const [mgrNote, setMgrNote] = useState("");
  const [mgrMsg, setMgrMsg] = useState(null);

  // Agent Lab state
  const [labTab, setLabTab] = useState("demo");
  const [labText, setLabText] = useState("");
  const [labLoading, setLabLoading] = useState(false);
  const [labError, setLabError] = useState(null);
  const [labResult, setLabResult] = useState(null);
  const [copied, setCopied] = useState(false);

  const visiblePages = useMemo(() => {
    if (role === "Customer") {
      return [
        { id: "home", label: "🏠 Home" },
        { id: "shop", label: "🎟️ Shop" },
        { id: "orders", label: "🧾 My orders & tickets" },
      ];
    }
    if (role === "Manager") {
      return [
        { id: "home", label: "🏠 Home" },
        { id: "manager", label: "📊 Manager dashboard" },
      ];
    }
    return [
      { id: "home", label: "🏠 Home" },
      { id: "shop", label: "🎟️ Shop" },
      { id: "orders", label: "🧾 My orders & tickets" },
      { id: "manager", label: "📊 Manager dashboard" },
      { id: "lab", label: "🧪 Agent Lab" },
    ];
  }, [role]);

  useEffect(() => {
    if (!visiblePages.some((p) => p.id === page)) {
      setPage("home");
    }
  }, [visiblePages, page]);

  useEffect(() => {
    (async () => {
      try {
        const [cfg, custs, prods, resData] = await Promise.all([
          api("/api/config"),
          api("/api/customers"),
          api("/api/products"),
          api("/api/results"),
        ]);
        setConfig(cfg);
        setThresholdPct(Math.round((cfg.confidence_threshold || 0.45) * 100));
        if (!cfg.manager_pin_required) setPinAuthed(true);
        setCustomers(custs);
        if (custs.length > 0) setActiveCustomerId(custs[0].id);
        setProducts(prods);
        setEvalData(resData);
      } catch (e) {
        console.error(e);
      }
    })();
  }, []);

  const refreshCustomerData = async (cid) => {
    if (!cid) return;
    const [ords, tks] = await Promise.all([
      api(`/api/orders?customer_id=${cid}`),
      api(`/api/tickets?customer_id=${cid}`),
    ]);
    setOrders(ords);
    setCustTickets(tks);
    if (tks.length > 0 && !tks.some((t) => t.id === selectedCustTicketId)) {
      setSelectedCustTicketId(tks[0].id);
    }
  };

  useEffect(() => {
    if (activeCustomerId) refreshCustomerData(activeCustomerId);
  }, [activeCustomerId]);

  useEffect(() => {
    if (!selectedCustTicketId) {
      setCustTicketDetail(null);
      return;
    }
    api(`/api/tickets/${selectedCustTicketId}`).then(setCustTicketDetail).catch(() => {});
  }, [selectedCustTicketId]);

  const refreshManagerTickets = async () => {
    const tks = await api("/api/tickets?sort=confidence_asc");
    setAllTickets(tks);
  };

  useEffect(() => {
    if (page === "manager") refreshManagerTickets();
  }, [page]);

  const filteredMgrTickets = useMemo(() => {
    return allTickets.filter(
      (t) =>
        (statusFilter === "All" || t.status === statusFilter) &&
        (intentFilter === "All" || t.intent === intentFilter)
    );
  }, [allTickets, statusFilter, intentFilter]);

  useEffect(() => {
    if (filteredMgrTickets.length > 0 && !filteredMgrTickets.some((t) => t.id === selectedMgrTicketId)) {
      setSelectedMgrTicketId(filteredMgrTickets[0].id);
    } else if (filteredMgrTickets.length === 0) {
      setSelectedMgrTicketId(null);
      setMgrDetail(null);
    }
  }, [filteredMgrTickets]);

  useEffect(() => {
    if (!selectedMgrTicketId) return;
    api(`/api/tickets/${selectedMgrTicketId}`)
      .then((d) => {
        setMgrDetail(d);
        const t = d.ticket;
        let reply = t.final_reply || t.draft_reply || "";
        if (t.status === "Escalated" && reply.startsWith("Forwarded to a human agent")) {
          reply = t.draft_reply || "";
        }
        setMgrReply(reply);
        setMgrLabel(t.manager_label || t.intent || "other");
        setMgrNote(t.manager_note || "");
      })
      .catch(() => {});
  }, [selectedMgrTicketId]);

  const bestModelName = evalData?.results?.best_model_name || "Intent Classifier";
  const testConfValues = useMemo(
    () =>
      (evalData?.confidences || [])
        .filter((r) => r.source === "test")
        .map((r) => Number(r.confidence) * 100),
    [evalData]
  );
  const hwConfValues = useMemo(
    () =>
      (evalData?.confidences || [])
        .filter((r) => r.source === "handwritten")
        .map((r) => Number(r.confidence) * 100),
    [evalData]
  );

  const handleBuy = async (product) => {
    if (!activeCustomerId) return;
    const qty = Number(quantities[product.id] || 1);
    try {
      const order = await api("/api/orders", {
        method: "POST",
        body: JSON.stringify({ customer_id: activeCustomerId, product_id: product.id, quantity: qty }),
      });
      setShopMsg(`Order ${order.order_code} placed for ${qty}x ${product.name} ($${order.total_amount.toFixed(2)}).`);
      await refreshCustomerData(activeCustomerId);
    } catch (e) {
      setShopMsg(`Error: ${e.message}`);
    }
  };

  const handleRaiseTicket = async () => {
    setCustNotice(null);
    if (reqCount >= MAX_REQUESTS) {
      setCustNotice({ type: "err", text: `Session limit reached (${MAX_REQUESTS} requests). Refresh to reset.` });
      return;
    }
    if (!custTicketText.trim()) {
      setCustNotice({ type: "warn", text: "Please enter your support message before submitting." });
      return;
    }
    setCustSubmitting(true);
    try {
      const res = await api("/api/tickets", {
        method: "POST",
        body: JSON.stringify({
          customer_id: activeCustomerId,
          order_id: selectedOrderId ? Number(selectedOrderId) : null,
          text: custTicketText,
          retriever,
          use_llm: useGemini,
          threshold: thresholdPct / 100,
        }),
      });
      setReqCount((c) => c + 1);
      setCustNotice({ type: "ok", text: `Ticket #${res.ticket.id} submitted — Status: ${res.ticket.status}` });
      await refreshCustomerData(activeCustomerId);
      setSelectedCustTicketId(res.ticket.id);
    } catch (e) {
      setCustNotice({ type: "err", text: e.message });
    } finally {
      setCustSubmitting(false);
    }
  };

  const handleFeedback = async (ticketId, helpful) => {
    try {
      const endpoint = helpful ? `/api/tickets/${ticketId}/helpful` : `/api/tickets/${ticketId}/not-helpful`;
      await api(endpoint, { method: "POST" });
      await refreshCustomerData(activeCustomerId);
      const detail = await api(`/api/tickets/${ticketId}`);
      setCustTicketDetail(detail);
      setCustNotice({
        type: helpful ? "ok" : "warn",
        text: helpful ? "Thanks for your feedback!" : "Escalated to a human manager.",
      });
    } catch (e) {
      setCustNotice({ type: "err", text: e.message });
    }
  };

  const handleResolve = async () => {
    if (!selectedMgrTicketId) return;
    setMgrMsg(null);
    try {
      await api(`/api/tickets/${selectedMgrTicketId}/resolve`, {
        method: "POST",
        body: JSON.stringify({
          final_reply: mgrReply,
          manager_label: mgrLabel,
          manager_note: mgrNote,
        }),
      });
      setMgrMsg({ type: "ok", text: `Ticket #${selectedMgrTicketId} resolved and reply sent.` });
      await refreshManagerTickets();
      const detail = await api(`/api/tickets/${selectedMgrTicketId}`);
      setMgrDetail(detail);
    } catch (e) {
      setMgrMsg({ type: "err", text: e.message });
    }
  };

  const handleResetDemo = async () => {
    await api("/api/manager/reset", { method: "POST" });
    setMgrMsg({ type: "ok", text: "Demo database reset." });
    await refreshManagerTickets();
    if (activeCustomerId) await refreshCustomerData(activeCustomerId);
  };

  const handleLabAnalyze = async () => {
    setLabError(null);
    setCopied(false);
    if (reqCount >= MAX_REQUESTS) {
      setLabError(`Session limit reached (${MAX_REQUESTS} requests). Refresh to reset.`);
      return;
    }
    if (!labText.trim()) {
      setLabError("Please enter a customer ticket before clicking Analyse.");
      return;
    }
    setLabLoading(true);
    try {
      const res = await api("/api/agent/analyze", {
        method: "POST",
        body: JSON.stringify({
          text: labText,
          retriever,
          use_llm: useGemini,
          threshold: thresholdPct / 100,
        }),
      });
      setReqCount((c) => c + 1);
      setLabResult(res);
    } catch (e) {
      setLabError(e.message);
    } finally {
      setLabLoading(false);
    }
  };

  const presets = config?.demo_presets || {};
  const intents = config?.intents || [];

  // Manager KPIs
  const mgrKpis = useMemo(() => {
    const total = allTickets.length;
    if (!total) return { total: 0, autoPct: 0, escPct: 0, avgConf: 0, openEsc: 0, corrections: 0 };
    const autoCount = allTickets.filter((t) => t.status === "Auto-replied").length;
    const openEsc = allTickets.filter((t) => t.status === "Escalated").length;
    const avgConf = allTickets.reduce((s, t) => s + Number(t.confidence), 0) / total;
    const corrections = allTickets.filter((t) => t.manager_label && t.manager_label !== t.intent).length;
    return {
      total,
      autoPct: (autoCount / total) * 100,
      escPct: (openEsc / total) * 100,
      avgConf: avgConf * 100,
      openEsc,
      corrections,
    };
  }, [allTickets]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="side-card">
          <div className="side-heading">Viewing As</div>
          <div className="seg-group" title="Switch perspectives: Reviewer sees all pages; Customer sees Shop & Orders; Manager sees Dashboard.">
            {["Reviewer", "Customer", "Manager"].map((r) => (
              <button
                key={r}
                className={`seg-btn ${role === r ? "active" : ""}`}
                onClick={() => setRole(r)}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <h2 className="side-title">Agent Controls</h2>

        <div className="side-card">
          <div className="side-heading">Retriever</div>
          <div className="seg-group" title="Select how FAQ entries are matched: TF-IDF (lexical) or Embeddings (semantic).">
            {["tfidf", "embed"].map((m) => (
              <button
                key={m}
                className={`seg-btn ${retriever === m ? "active" : ""}`}
                onClick={() => setRetriever(m)}
              >
                {m}
              </button>
            ))}
          </div>
          <div className="muted" style={{ marginTop: "0.4rem" }}>
            {retriever === "tfidf"
              ? "Matches by shared words. Fast, light."
              : "Matches by meaning. Slower, handles rephrasing."}
          </div>
        </div>

        <div className="side-card">
          <div className="side-heading">Reply Drafting</div>
          <label style={{ display: "flex", alignItems: "center", gap: "0.55rem", cursor: "pointer", fontSize: "0.9rem" }} title="Generate a friendly FAQ-grounded reply via Gemini. Uncheck to preview the top FAQ directly.">
            <input type="checkbox" checked={useGemini} onChange={(e) => setUseGemini(e.target.checked)} />
            <span>Use Gemini for reply</span>
          </label>
        </div>

        <div className="side-card">
          <div className="side-heading">Escalation Threshold: {thresholdPct}%</div>
          <input
            type="range"
            min="10"
            max="90"
            step="5"
            value={thresholdPct}
            onChange={(e) => setThresholdPct(Number(e.target.value))}
            title="Tickets with confidence below this percentage are flagged for human escalation."
          />
          <div className="muted" style={{ marginTop: "0.35rem", lineHeight: 1.55 }}>
            <div><span style={{ color: "#f85149" }}>●</span> &lt; {thresholdPct}%: Escalate to human</div>
            <div><span style={{ color: "#d29922" }}>●</span> {thresholdPct}%–75%: Reply, check it</div>
            <div><span style={{ color: "#3fb950" }}>●</span> &gt; 75%: Confident reply</div>
          </div>
        </div>

        <div className="side-card">
          <div className="side-heading">Demo Quota</div>
          <div className="progress-track" title="Per-session analysis request limit.">
            <div className="progress-fill" style={{ width: `${Math.min(100, (reqCount / MAX_REQUESTS) * 100)}%` }} />
          </div>
          <div className="muted">{reqCount} of {MAX_REQUESTS} requests</div>
          <div style={{ display: "flex", justifyContent: "space-between", marginTop: "0.5rem", paddingTop: "0.4rem", borderTop: "1px solid #30363d", fontSize: "0.78rem", color: "#8b949e" }}>
            <span>Retriever: <strong>{retriever}</strong></span>
            <span>Model: <strong>{bestModelName}</strong></span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <div className="top-header">
          <div>
            <h1>🎧 Support Desk Agent</h1>
            <div className="subtitle">Simulated cinema ticketing &amp; AI support desk with PII masking, FAQ retrieval, and RAG.</div>
          </div>
        </div>

        <nav className="nav-bar">
          {visiblePages.map((p) => (
            <button key={p.id} className={`nav-btn ${page === p.id ? "active" : ""}`} onClick={() => setPage(p.id)}>
              {p.label}
            </button>
          ))}
        </nav>

        {/* 1. HOME */}
        {page === "home" && (
          <div>
            <h3>System Architecture Flow</h3>
            <div className="grid-6">
              {[
                ["1. Customer Shop", "Pick a movie pass or bundle and place a mock order."],
                ["2. My Orders", "View order status and raise a support ticket."],
                ["3. Support Agent", "Masks PII, cleans text, classifies intent, retrieves FAQs."],
                ["4. Confidence Check", "Compares prediction confidence against the session threshold."],
                ["5. Auto or Queue", "High confidence auto-replies; low enters Manager Queue."],
                ["6. Dashboard", "Manager reviews escalations, corrects labels, and resolves."],
              ].map(([t, d]) => (
                <div className="card" key={t} style={{ textAlign: "center" }}>
                  <div style={{ color: "#4f8bf9", fontWeight: 700, marginBottom: "0.3rem" }}>{t}</div>
                  <div className="muted">{d}</div>
                </div>
              ))}
            </div>

            <div className="card">
              <div className="card-title">How to Demo</div>
              <ol style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.92rem", color: "#c9d1d9" }}>
                <li><strong>Customer Journey:</strong> Go to <em>Shop</em> to place a mock order, then open <em>My orders &amp; tickets</em> to raise a ticket (free text or Low/Medium/High presets) and inspect the Journey Timeline.</li>
                <li><strong>Manager Triage:</strong> Open <em>Manager dashboard</em>, review escalations sorted by lowest confidence, edit the reply or intent label, and click <strong>Send &amp; Resolve</strong>.</li>
                <li><strong>Reviewer Controls:</strong> Adjust the <strong>Escalation Threshold</strong> or switch <strong>Retriever</strong> in the sidebar, and inspect saved benchmarks in <em>Agent Lab</em>.</li>
              </ol>
            </div>
            <div className="banner banner-warn">Demo only. Do not enter real personal data.</div>
          </div>
        )}

        {/* 2. SHOP */}
        {page === "shop" && (
          <div>
            <h3>Cinema &amp; Ticket Shop</h3>
            <div className="card">
              <div className="card-title">Demo Customer</div>
              <select value={activeCustomerId || ""} onChange={(e) => setActiveCustomerId(Number(e.target.value))}>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.name} ({c.tier} • {c.email})</option>
                ))}
              </select>
            </div>
            {shopMsg && <div className="banner banner-ok">{shopMsg}</div>}
            <div className="grid-2">
              {products.map((p) => (
                <div className="card" key={p.id}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>{p.name}</strong>
                    <span style={{ color: "#79b8ff", fontWeight: 700 }}>${p.price.toFixed(2)}</span>
                  </div>
                  <div className="muted" style={{ marginBottom: "0.35rem" }}>{p.category}</div>
                  <div style={{ fontSize: "0.9rem", color: "#c9d1d9", marginBottom: "0.7rem" }}>{p.description}</div>
                  <div style={{ display: "flex", gap: "0.5rem" }}>
                    <input
                      type="number"
                      min="1"
                      max="5"
                      style={{ width: 80 }}
                      value={quantities[p.id] || 1}
                      onChange={(e) => setQuantities({ ...quantities, [p.id]: e.target.value })}
                    />
                    <button className="btn btn-primary" style={{ flex: 1 }} onClick={() => handleBuy(p)}>
                      Buy
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 3. MY ORDERS & TICKETS */}
        {page === "orders" && (
          <div>
            <h3>My Orders &amp; Support Tickets</h3>
            <div className="card">
              <div className="card-title">Demo Customer</div>
              <select value={activeCustomerId || ""} onChange={(e) => setActiveCustomerId(Number(e.target.value))}>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.name} ({c.tier} • {c.email})</option>
                ))}
              </select>
            </div>

            <div className="card">
              <div className="card-title">Your Orders</div>
              {orders.length === 0 ? (
                <div className="muted">No orders yet. Visit Shop to place a mock order.</div>
              ) : (
                <table>
                  <thead>
                    <tr><th>Order</th><th>Item</th><th>Qty</th><th>Total</th><th>Status</th><th>Placed At</th></tr>
                  </thead>
                  <tbody>
                    {orders.map((o) => (
                      <tr key={o.id}>
                        <td><code>{o.order_code}</code></td>
                        <td>{o.product_name}</td>
                        <td>{o.quantity}</td>
                        <td>${Number(o.total_amount).toFixed(2)}</td>
                        <td>{o.status}</td>
                        <td className="muted">{o.created_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            <div className="card">
              <div className="card-title">Raise a Ticket</div>
              <select value={selectedOrderId} onChange={(e) => setSelectedOrderId(e.target.value)} style={{ marginBottom: "0.6rem" }}>
                <option value="">General / No specific order</option>
                {orders.map((o) => (
                  <option key={o.id} value={o.id}>{o.order_code} — {o.product_name} ({o.status})</option>
                ))}
              </select>

              <details style={{ marginBottom: "0.6rem" }}>
                <summary style={{ cursor: "pointer", color: "#79b8ff", fontSize: "0.88rem" }}>
                  Demo shortcuts (Low / Medium / High presets)
                </summary>
                <div className="grid-3" style={{ marginTop: "0.5rem" }}>
                  {Object.entries(presets).map(([lvl, info]) => (
                    <button key={lvl} className="btn btn-sm" onClick={() => setCustTicketText(info.text)}>
                      {info.label}
                    </button>
                  ))}
                </div>
              </details>

              <textarea
                rows={4}
                placeholder="Describe your issue... (PII is automatically masked)"
                value={custTicketText}
                onChange={(e) => setCustTicketText(e.target.value)}
              />
              <div style={{ marginTop: "0.6rem" }}>
                <button className="btn btn-primary" disabled={custSubmitting} onClick={handleRaiseTicket}>
                  {custSubmitting ? "Submitting..." : "Submit Ticket"}
                </button>
              </div>
              {custNotice && (
                <div className={`banner banner-${custNotice.type}`}>{custNotice.text}</div>
              )}
            </div>

            {custTickets.length > 0 && (
              <div className="card">
                <div className="card-title">Your Tickets &amp; Journey Timeline</div>
                <select
                  value={selectedCustTicketId || ""}
                  onChange={(e) => setSelectedCustTicketId(Number(e.target.value))}
                  style={{ marginBottom: "0.75rem" }}
                >
                  {custTickets.map((t) => (
                    <option key={t.id} value={t.id}>
                      #{t.id} [{t.status}] {t.text_masked.slice(0, 60)}
                    </option>
                  ))}
                </select>

                {custTicketDetail?.ticket && (
                  <>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.4rem" }}>
                      <span><strong>Masked:</strong> <code>{custTicketDetail.ticket.text_masked}</code></span>
                      <StatusLabel status={custTicketDetail.ticket.status} />
                    </div>
                    <div style={{ marginBottom: "0.4rem" }}>
                      <span className="pill">{custTicketDetail.ticket.intent}</span>
                      <span style={{ marginLeft: "0.6rem" }}>
                        Confidence: <strong>{(custTicketDetail.ticket.confidence * 100).toFixed(1)}%</strong>
                      </span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${custTicketDetail.ticket.confidence * 100}%` }} />
                    </div>

                    <div className={custTicketDetail.ticket.status === "Escalated" ? "banner banner-warn" : "banner banner-info"}>
                      {custTicketDetail.ticket.final_reply || custTicketDetail.ticket.draft_reply}
                    </div>

                    {custTicketDetail.ticket.status === "Auto-replied" && (
                      <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem" }}>
                        <button className="btn btn-sm" onClick={() => handleFeedback(custTicketDetail.ticket.id, true)}>Helpful</button>
                        <button className="btn btn-sm" onClick={() => handleFeedback(custTicketDetail.ticket.id, false)}>Not helpful</button>
                      </div>
                    )}

                    <div className="card-title" style={{ marginTop: "0.6rem" }}>Journey Timeline</div>
                    <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.86rem", color: "#c9d1d9" }}>
                      {(custTicketDetail.events || []).map((ev) => (
                        <li key={ev.id}>
                          <strong>{ev.step}</strong> (<code>{ev.at}</code>): {ev.detail}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            )}
          </div>
        )}

        {/* 4. MANAGER DASHBOARD */}
        {page === "manager" && (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
              <h3 style={{ margin: 0 }}>Manager Dashboard</h3>
              {pinAuthed && (
                <button className="btn btn-sm" onClick={handleResetDemo}>Reset demo data</button>
              )}
            </div>

            {!pinAuthed ? (
              <div className="card">
                <div className="card-title">Manager PIN Required</div>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <input type="password" value={pinInput} onChange={(e) => setPinInput(e.target.value)} placeholder="Enter MANAGER_PIN" />
                  <button
                    className="btn btn-primary"
                    onClick={async () => {
                      const r = await api("/api/manager/verify-pin", { method: "POST", body: JSON.stringify({ pin: pinInput }) });
                      if (r.valid) { setPinAuthed(true); setPinError(null); }
                      else setPinError("Incorrect PIN.");
                    }}
                  >
                    Unlock
                  </button>
                </div>
                {pinError && <div className="banner banner-err">{pinError}</div>}
              </div>
            ) : (
              <>
                <div className="grid-6" style={{ marginBottom: "0.9rem" }}>
                  <div className="card"><div className="card-title">Total Tickets</div><div className="kpi-val">{mgrKpis.total}</div></div>
                  <div className="card"><div className="card-title">Auto-Replied</div><div className="kpi-val">{mgrKpis.autoPct.toFixed(1)}%</div></div>
                  <div className="card"><div className="card-title">Escalated</div><div className="kpi-val">{mgrKpis.escPct.toFixed(1)}%</div></div>
                  <div className="card"><div className="card-title">Avg Confidence</div><div className="kpi-val">{mgrKpis.avgConf.toFixed(1)}%</div></div>
                  <div className="card"><div className="card-title">Open Escalations</div><div className="kpi-val">{mgrKpis.openEsc}</div></div>
                  <div className="card"><div className="card-title">Label Corrections</div><div className="kpi-val">{mgrKpis.corrections}</div></div>
                </div>

                <div className="card">
                  <div className="card-title">Escalation &amp; Ticket Queue (lowest confidence first)</div>
                  <div className="grid-2" style={{ marginBottom: "0.7rem" }}>
                    <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                      {["Escalated", "All", "Auto-replied", "Resolved"].map((s) => <option key={s}>{s}</option>)}
                    </select>
                    <select value={intentFilter} onChange={(e) => setIntentFilter(e.target.value)}>
                      {["All", ...intents].map((i) => <option key={i}>{i}</option>)}
                    </select>
                  </div>

                  {filteredMgrTickets.length === 0 ? (
                    <div className="muted">No tickets match the current filter.</div>
                  ) : (
                    <table>
                      <thead>
                        <tr><th>ID</th><th>Customer</th><th>Status</th><th>AI Intent</th><th>Confidence</th><th>Masked Text</th></tr>
                      </thead>
                      <tbody>
                        {filteredMgrTickets.map((t) => (
                          <tr
                            key={t.id}
                            onClick={() => setSelectedMgrTicketId(t.id)}
                            style={{ cursor: "pointer", background: selectedMgrTicketId === t.id ? "rgba(79,139,249,0.12)" : "transparent" }}
                          >
                            <td>#{t.id}</td>
                            <td>{t.customer_name}</td>
                            <td><StatusLabel status={t.status} /></td>
                            <td><code>{t.intent}</code></td>
                            <td>{(t.confidence * 100).toFixed(1)}%</td>
                            <td className="muted">{t.text_masked.slice(0, 60)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>

                {mgrDetail?.ticket && (
                  <div className="card">
                    <div className="card-title">Ticket #{mgrDetail.ticket.id} Detail &amp; Resolution</div>
                    <div style={{ marginBottom: "0.45rem" }}><strong>Masked:</strong> <code>{mgrDetail.ticket.text_masked}</code></div>
                    <div style={{ marginBottom: "0.45rem" }}>
                      <span className="pill">{mgrDetail.ticket.intent}</span>
                      <span style={{ marginLeft: "0.6rem" }}>Confidence: <strong>{(mgrDetail.ticket.confidence * 100).toFixed(1)}%</strong></span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${mgrDetail.ticket.confidence * 100}%` }} />
                    </div>

                    {mgrDetail.faqs?.length > 0 && (
                      <details style={{ margin: "0.6rem 0" }}>
                        <summary style={{ cursor: "pointer", color: "#79b8ff", fontSize: "0.88rem" }}>Top-3 Retrieved FAQs</summary>
                        {mgrDetail.faqs.map((f) => (
                          <div key={f.faq_id} style={{ marginTop: "0.45rem", fontSize: "0.86rem" }}>
                            <strong>#{f.faq_id} [{f.intent}] {f.question}</strong>
                            <div className="muted">{f.answer}</div>
                          </div>
                        ))}
                      </details>
                    )}

                    <label className="muted">Final Reply to Customer</label>
                    <textarea rows={4} value={mgrReply} onChange={(e) => setMgrReply(e.target.value)} style={{ marginBottom: "0.6rem" }} />
                    <div className="grid-2" style={{ marginBottom: "0.6rem" }}>
                      <div>
                        <label className="muted">Correct Intent Label</label>
                        <select value={mgrLabel} onChange={(e) => setMgrLabel(e.target.value)}>
                          {intents.map((i) => <option key={i}>{i}</option>)}
                        </select>
                      </div>
                      <div>
                        <label className="muted">Manager Note (optional)</label>
                        <input type="text" value={mgrNote} onChange={(e) => setMgrNote(e.target.value)} placeholder="Internal note..." />
                      </div>
                    </div>
                    <button className="btn btn-primary" onClick={handleResolve}>Send &amp; Resolve</button>
                    {mgrMsg && <div className={`banner banner-${mgrMsg.type}`}>{mgrMsg.text}</div>}
                  </div>
                )}

                <div className="grid-2">
                  <div className="card">
                    <div className="card-title">Database Confidence Curve</div>
                    <ConfidenceCurve
                      values={allTickets.map((t) => Number(t.confidence) * 100)}
                      pointValues={allTickets.map((t) => Number(t.confidence) * 100)}
                      thresholdPct={thresholdPct}
                      title="Live Database Ticket Confidences"
                    />
                  </div>
                  <div className="card">
                    <div className="card-title">Tickets by Intent</div>
                    {Object.entries(
                      allTickets.reduce((acc, t) => {
                        const k = t.intent || "other";
                        acc[k] = (acc[k] || 0) + 1;
                        return acc;
                      }, {})
                    ).map(([intent, count]) => (
                      <div key={intent} style={{ marginBottom: "0.45rem" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem" }}>
                          <span>{intent}</span>
                          <span>{count}</span>
                        </div>
                        <div className="progress-track">
                          <div className="progress-fill" style={{ width: `${(count / Math.max(1, allTickets.length)) * 100}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {/* 5. AGENT LAB */}
        {page === "lab" && (
          <div>
            <h3>Agent Lab (ML Backbone)</h3>
            <div className="nav-bar">
              {[
                ["demo", "Live demo"],
                ["how", "How it works"],
                ["model", "Model results"],
                ["retrieval", "Retrieval results"],
                ["errors", "Error analysis"],
                ["about", "About"],
              ].map(([id, lbl]) => (
                <button key={id} className={`nav-btn ${labTab === id ? "active" : ""}`} onClick={() => setLabTab(id)}>
                  {lbl}
                </button>
              ))}
            </div>

            {labTab === "demo" && (
              <div>
                <div className="grid-3" style={{ marginBottom: "0.6rem" }}>
                  {Object.entries(presets).map(([lvl, info]) => (
                    <button key={lvl} className="btn btn-sm" onClick={() => setLabText(info.text)}>
                      {info.label}
                    </button>
                  ))}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginBottom: "0.7rem" }}>
                  {EXAMPLE_TICKETS.map(([lbl, txt]) => (
                    <button key={lbl} className="btn btn-sm" onClick={() => setLabText(txt)}>{lbl}</button>
                  ))}
                </div>

                <textarea
                  rows={4}
                  placeholder="Enter a customer ticket..."
                  value={labText}
                  onChange={(e) => setLabText(e.target.value)}
                />
                <div style={{ marginTop: "0.6rem" }}>
                  <button className="btn btn-primary" disabled={labLoading} onClick={handleLabAnalyze}>
                    {labLoading ? "Analysing..." : "Analyse"}
                  </button>
                </div>
                {labError && <div className="banner banner-err">{labError}</div>}

                {labResult && !labResult.empty && (
                  <div style={{ marginTop: "0.9rem" }}>
                    <div className="card">
                      <div className="card-title">1. Privacy-Masked Ticket</div>
                      <code>{labResult.masked_text}</code>
                    </div>
                    <div className="card">
                      <div className="card-title">2. Predicted Intent &amp; Confidence</div>
                      <span className="pill">{labResult.intent}</span>
                      <span style={{ marginLeft: "0.6rem" }}><strong>{(labResult.confidence * 100).toFixed(1)}%</strong></span>
                      <div className="progress-track">
                        <div className="progress-fill" style={{ width: `${labResult.confidence * 100}%` }} />
                      </div>
                    </div>
                    <div className="card-title">3. Top-3 Matching FAQs</div>
                    {(labResult.faqs || []).map((f, i) => (
                      <div className="card" key={i}>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <strong>#{i + 1} [{f.intent}] {f.question}</strong>
                          <span style={{ color: "#79b8ff", fontSize: "0.84rem" }}>score: {Number(f.score).toFixed(4)}</span>
                        </div>
                        <div className="muted" style={{ marginTop: "0.3rem" }}>{f.answer}</div>
                      </div>
                    ))}
                    <div className="card">
                      <div className="card-title">4. Drafted Reply</div>
                      <div style={{ marginBottom: "0.6rem" }}>{labResult.draft_reply}</div>
                      <button
                        className="btn btn-sm"
                        onClick={() => {
                          navigator.clipboard?.writeText(labResult.draft_reply);
                          setCopied(true);
                          setTimeout(() => setCopied(false), 1800);
                        }}
                      >
                        {copied ? "Copied!" : "Copy reply"}
                      </button>
                    </div>
                    {labResult.confidence * 100 < thresholdPct && (
                      <div className="banner banner-warn">
                        Escalate to human — confidence ({(labResult.confidence * 100).toFixed(1)}%) is below {thresholdPct}%.
                      </div>
                    )}
                    <div className="card">
                      <ConfidenceCurve
                        values={testConfValues}
                        handwrittenValues={hwConfValues}
                        thresholdPct={thresholdPct}
                        markerPct={labResult.confidence * 100}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}

            {labTab === "how" && (
              <div className="grid-6">
                {[
                  ["1. Mask", "Replaces emails, phones, and names with [EMAIL], [PHONE], [NAME]."],
                  ["2. Clean", "Lowercases, tokenizes, removes stop words, and lemmatizes."],
                  ["3. Classify", "Predicts 1 of 8 intents + confidence via TF-IDF + ML."],
                  ["4. Retrieve", "Ranks Top-3 FAQ entries using cosine similarity."],
                  ["5. Generate", "Drafts a grounded reply with Gemini (or escalates)."],
                ].map(([t, d]) => (
                  <div className="card" key={t} style={{ textAlign: "center" }}>
                    <div style={{ color: "#4f8bf9", fontWeight: 700, marginBottom: "0.3rem" }}>{t}</div>
                    <div className="muted">{d}</div>
                  </div>
                ))}
              </div>
            )}

            {labTab === "model" && (
              <div>
                {!evalData?.results ? (
                  <div className="banner banner-info">Run train.py and evaluate_classifier.py to populate evaluation/results.json.</div>
                ) : (
                  <>
                    <div className="banner banner-ok">
                      Best Model: <strong>{evalData.results.best_model_name}</strong> (Macro-F1 = {Number(evalData.results.best_macro_f1).toFixed(4)})
                    </div>
                    <div className="card">
                      <div className="card-title">Model Comparison</div>
                      <table>
                        <thead><tr><th>Model</th><th>Accuracy</th><th>Macro-F1</th><th>Weighted-F1</th></tr></thead>
                        <tbody>
                          {(evalData.results.model_comparison || []).map((r) => (
                            <tr key={r.Model} className={r.Model === evalData.results.best_model_name ? "best-row" : ""}>
                              <td>{r.Model}</td><td>{r.Accuracy}</td><td>{r["Macro-F1"]}</td><td>{r["Weighted-F1"]}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div className="grid-2">
                      <div className="card">
                        <ConfidenceCurve values={testConfValues} handwrittenValues={hwConfValues} thresholdPct={thresholdPct} />
                      </div>
                      <div className="card">
                        <div className="card-title">Class Distribution</div>
                        <img src="/api/assets/class_distribution.png" alt="Class distribution" style={{ width: "100%", borderRadius: 6 }} />
                      </div>
                    </div>
                  </>
                )}
              </div>
            )}

            {labTab === "retrieval" && (
              <div className="card">
                <div className="card-title">FAQ Retrieval Benchmark</div>
                {!evalData?.results?.retrieval_comparison ? (
                  <div className="banner banner-info">Run evaluation/evaluate_retrieval.py to populate retrieval results.</div>
                ) : (
                  <table>
                    <thead><tr><th>Retriever</th><th>Top-1 Hit Rate</th><th>Top-3 Hit Rate</th></tr></thead>
                    <tbody>
                      {evalData.results.retrieval_comparison.map((r) => (
                        <tr key={r.Retriever}>
                          <td>{r.Retriever}</td><td>{r["Top-1 Hit Rate"]}</td><td>{r["Top-3 Hit Rate"]}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}

            {labTab === "errors" && (
              <div>
                <div className="card">
                  <div className="card-title">Misclassified Tickets ({evalData?.misclassified?.length || 0})</div>
                  {!evalData?.misclassified?.length ? (
                    <div className="banner banner-ok">No misclassified tickets in the current test split.</div>
                  ) : (
                    <table>
                      <thead><tr><th>ID</th><th>True</th><th>Predicted</th><th>Confidence</th><th>Text</th></tr></thead>
                      <tbody>
                        {evalData.misclassified.map((m) => (
                          <tr key={m.ticket_id}>
                            <td>{m.ticket_id}</td><td>{m.true_label}</td><td>{m.predicted_label}</td><td>{m.confidence}</td><td>{m.masked_text}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
                <div className="card">
                  <details>
                    <summary style={{ cursor: "pointer", color: "#79b8ff" }}>Technical view (Confusion Matrix)</summary>
                    <img src="/api/assets/confusion_matrix.png" alt="Confusion Matrix" style={{ width: "100%", maxWidth: 620, marginTop: "0.75rem", borderRadius: 6 }} />
                  </details>
                </div>
              </div>
            )}

            {labTab === "about" && (
              <div className="card">
                <div className="card-title">About Support Desk Agent</div>
                <p><strong>Aim:</strong> Automate customer support triage with PII masking, intent classification, FAQ retrieval, and grounded Gemini RAG replies.</p>
                <p><strong>Dataset:</strong> 1,200 synthetic tickets, 32 FAQ entries, 8 intents.</p>
                <p><strong>Tech Stack:</strong> Python, FastAPI, scikit-learn, NLTK, SQLite, React + Vite, Vercel.</p>
                <div className="banner banner-warn">Demo only. Do not enter real personal data.</div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
