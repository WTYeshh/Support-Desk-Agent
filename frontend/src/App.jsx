import React, { Suspense, lazy, useEffect, useState } from "react";

const ConfidenceCurve = lazy(() => import("./components/ConfidenceCurve.jsx"));

const LANDING_MOVIES = [
  {
    id: 1,
    title: "Nebula Drift",
    genre: "Sci-Fi • 2h 14m",
    rating: "PG-13",
    price: 16.5,
    gradient: "linear-gradient(135deg, #311042 0%, #6D28D9 48%, #EC4899 100%)",
  },
  {
    id: 2,
    title: "Midnight Signal",
    genre: "Thriller • 1h 58m",
    rating: "UA",
    price: 15.0,
    gradient: "linear-gradient(135deg, #0F172A 0%, #1D4ED8 55%, #06B6D4 100%)",
  },
  {
    id: 3,
    title: "Sunlit Atelier",
    genre: "Drama • 1h 52m",
    rating: "PG",
    price: 14.0,
    gradient: "linear-gradient(135deg, #431407 0%, #EA580C 52%, #FBBF24 100%)",
  },
];

async function api(path, options = {}) {
  const res = await fetch(path, {
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Error ${res.status}`);
  return data;
}

function StatusBadge({ status }) {
  const cls =
    status === "Auto-replied"
      ? "badge-teal"
      : status === "Escalated"
      ? "badge-red"
      : "badge-indigo";
  return <span className={`badge ${cls}`}>{status}</span>;
}

function SemicircleGauge({ pct, thresholdPct }) {
  const color = pct < thresholdPct ? "#EF4444" : pct < 75 ? "#F59E0B" : "#6366F1";
  const dash = ((pct / 100) * 204.2).toFixed(1);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
      <svg width="160" height="90" viewBox="0 0 160 90">
        <path d="M 15 80 A 65 65 0 0 1 145 80" fill="none" stroke="#E2E8F0" strokeWidth="14" strokeLinecap="round" />
        <path
          d="M 15 80 A 65 65 0 0 1 145 80"
          fill="none"
          stroke={color}
          strokeWidth="14"
          strokeLinecap="round"
          strokeDasharray={`${dash} 204.2`}
        />
        <text x="80" y="74" textAnchor="middle" fontSize="20" fontWeight="700" fill="currentColor">
          {pct.toFixed(1)}%
        </text>
      </svg>
    </div>
  );
}

export default function App() {
  const [route, setRoute] = useState(window.location.pathname || "/");
  const [user, setUser] = useState(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [theme, setTheme] = useState(() => localStorage.getItem("rd_theme") || "light");
  const [profileOpen, setProfileOpen] = useState(false);

  // Auth forms
  const [loginUser, setLoginUser] = useState("");
  const [loginPass, setLoginPass] = useState("");
  const [loginErr, setLoginErr] = useState(null);
  const [signupName, setSignupName] = useState("");
  const [signupEmail, setSignupEmail] = useState("");
  const [signupPass, setSignupPass] = useState("");

  // Client state
  const [movies, setMovies] = useState([]);
  const [seatRows, setSeatRows] = useState(["A", "B", "C", "D", "E"]);
  const [seatCols, setSeatCols] = useState([1, 2, 3, 4, 5, 6, 7, 8]);
  const [activeMovie, setActiveMovie] = useState(null);
  const [activeShowtime, setActiveShowtime] = useState("");
  const [takenSeats, setTakenSeats] = useState([]);
  const [selectedSeats, setSelectedSeats] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [stubBooking, setStubBooking] = useState(null);
  const [clientTickets, setClientTickets] = useState([]);
  const [helpBookingId, setHelpBookingId] = useState("");
  const [helpText, setHelpText] = useState("");
  const [helpErr, setHelpErr] = useState(null);
  const [activeClientTicket, setActiveClientTicket] = useState(null);
  const [followupText, setFollowupText] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifs, setNotifs] = useState({ unread: 0, notifications: [] });

  // Admin state
  const [dashData, setDashData] = useState(null);
  const [inboxData, setInboxData] = useState({ tickets: [], escalated_count: 0, intents: [] });
  const [inboxStatus, setInboxStatus] = useState("Escalated");
  const [inboxIntent, setInboxIntent] = useState("All");
  const [inboxSort, setInboxSort] = useState("confidence_asc");
  const [adminTicket, setAdminTicket] = useState(null);
  const [adminReplyText, setAdminReplyText] = useState("");
  const [adminLabel, setAdminLabel] = useState("");
  const [adminNote, setAdminNote] = useState("");
  const [adminNotice, setAdminNotice] = useState(null);

  // Admin Studio
  const [studioTab, setStudioTab] = useState("controls");
  const [studioData, setStudioData] = useState(null);
  const [ctrlRet, setCtrlRet] = useState("tfidf");
  const [ctrlGem, setCtrlGem] = useState(true);
  const [ctrlTh, setCtrlTh] = useState(45);
  const [ctrlEscOther, setCtrlEscOther] = useState(false);
  const [promptDraft, setPromptDraft] = useState("");
  const [promptNote, setPromptNote] = useState("");
  const [sampleTicket, setSampleTicket] = useState("Where is my order? It was due 5 days ago.");
  const [promptTestRes, setPromptTestRes] = useState(null);
  const [promptWarn, setPromptWarn] = useState(null);
  const [playInput, setPlayInput] = useState("");
  const [playTrace, setPlayTrace] = useState(null);
  const [playLoading, setPlayLoading] = useState(false);
  const [playErr, setPlayErr] = useState(null);
  const [playRetOverride, setPlayRetOverride] = useState("global");
  const [playGemOverride, setPlayGemOverride] = useState("global");
  const [playThOverride, setPlayThOverride] = useState("");
  const [auditLogs, setAuditLogs] = useState([]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("rd_theme", theme);
  }, [theme]);

  const navigate = (to) => {
    window.history.pushState({}, "", to);
    setRoute(to);
    setLoginErr(null);
    setAdminNotice(null);
    setProfileOpen(false);
    setNotifOpen(false);
  };

  useEffect(() => {
    const onPop = () => setRoute(window.location.pathname || "/");
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    api("/api/auth/me")
      .then((d) => setUser(d.user))
      .catch(() => setUser(null))
      .finally(() => setLoadingAuth(false));
  }, []);

  useEffect(() => {
    if (!user) return;
    const poll = () => {
      if (user.role === "admin") {
        api(`/api/admin/inbox?status=${inboxStatus}&intent=${inboxIntent}&sort=${inboxSort}`)
          .then(setInboxData)
          .catch(() => {});
      } else {
        api("/api/notifications").then(setNotifs).catch(() => {});
        if (activeClientTicket?.ticket?.id) {
          api(`/api/help/tickets/${activeClientTicket.ticket.id}`)
            .then(setActiveClientTicket)
            .catch(() => {});
        }
      }
    };
    poll();
    const id = setInterval(poll, 10000);
    return () => clearInterval(id);
  }, [user, activeClientTicket?.ticket?.id, inboxStatus, inboxIntent, inboxSort]);

  useEffect(() => {
    if (!user) return;
    if (user.role !== "admin") {
      if (route === "/movies") {
        api("/api/movies").then((d) => {
          setMovies(d.movies);
          setSeatRows(d.seat_rows);
          setSeatCols(d.seat_cols);
        });
      } else if (route === "/bookings") {
        api("/api/bookings").then((d) => setBookings(d.bookings));
      } else if (route === "/help") {
        Promise.all([api("/api/bookings"), api("/api/help/tickets")]).then(([b, t]) => {
          setBookings(b.bookings);
          setClientTickets(t.tickets);
        });
      }
    } else {
      if (route === "/admin") {
        api("/api/admin/dashboard").then(setDashData);
      } else if (route === "/admin/inbox") {
        api(`/api/admin/inbox?status=${inboxStatus}&intent=${inboxIntent}&sort=${inboxSort}`).then(setInboxData);
      } else if (route === "/admin/studio") {
        api("/api/admin/studio").then((d) => {
          setStudioData(d);
          setCtrlRet(d.settings.retriever);
          setCtrlGem(Boolean(d.settings.use_gemini));
          setCtrlTh(Math.round(d.settings.threshold * 100));
          setCtrlEscOther(Boolean(d.settings.escalate_other));
          setPromptDraft(d.active_template);
        });
      } else if (route === "/admin/audit") {
        api("/api/admin/audit").then((d) => setAuditLogs(d.logs));
      }
    }
  }, [route, user]);

  const handleUserLogin = async (e) => {
    e.preventDefault();
    setLoginErr(null);
    try {
      const d = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username: loginUser, password: loginPass }),
      });
      setUser(d.user);
      setLoginPass("");
      navigate(d.user.role === "admin" ? "/admin" : "/movies");
    } catch (err) {
      setLoginErr(err.message);
    }
  };

  const handleAdminLogin = async (e) => {
    e.preventDefault();
    setLoginErr(null);
    try {
      const d = await api("/api/auth/admin-login", {
        method: "POST",
        body: JSON.stringify({ username: loginUser, password: loginPass }),
      });
      setUser(d.user);
      setLoginPass("");
      navigate("/admin");
    } catch (err) {
      setLoginErr(err.message);
    }
  };

  const handleSignup = async (e) => {
    e.preventDefault();
    setLoginErr(null);
    try {
      const d = await api("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify({ name: signupName, email: signupEmail, password: signupPass }),
      });
      setUser(d.user);
      navigate("/movies");
    } catch (err) {
      setLoginErr(err.message);
    }
  };

  const handleLogout = async () => {
    await api("/api/auth/logout", { method: "POST" });
    setUser(null);
    setActiveClientTicket(null);
    setAdminTicket(null);
    setProfileOpen(false);
    navigate("/");
  };

  const openSeatPicker = async (movie, showtime) => {
    const st = showtime || movie.showtimes[0];
    setActiveMovie(movie);
    setActiveShowtime(st);
    setSelectedSeats([]);
    setStubBooking(null);
    const d = await api(`/api/movies/${movie.id}/seats?showtime=${encodeURIComponent(st)}`);
    setTakenSeats(d.taken_seats);
    navigate("/book");
  };

  const confirmBooking = async () => {
    const d = await api("/api/bookings", {
      method: "POST",
      body: JSON.stringify({
        movie_id: activeMovie.id,
        showtime: activeShowtime,
        seats: selectedSeats,
      }),
    });
    setStubBooking(d.booking);
    navigate("/stub");
  };

  const submitHelpTicket = async (e) => {
    e.preventDefault();
    setHelpErr(null);
    try {
      const d = await api("/api/help/tickets", {
        method: "POST",
        body: JSON.stringify({
          text: helpText,
          booking_id: helpBookingId ? Number(helpBookingId) : null,
        }),
      });
      setHelpText("");
      setActiveClientTicket(d);
      const list = await api("/api/help/tickets");
      setClientTickets(list.tickets);
    } catch (err) {
      setHelpErr(err.message);
    }
  };

  const openAdminTicket = async (id) => {
    const d = await api(`/api/admin/tickets/${id}`);
    setAdminTicket(d);
    const cleanDraft = (d.ticket.draft_reply || "").replace(/^\[Fallback FAQ Reply\]\s*/i, "");
    setAdminReplyText(cleanDraft);
    setAdminLabel(d.ticket.manager_label || d.ticket.intent || "other");
    setAdminNote(d.ticket.manager_note || "");
    setAdminNotice(null);
    navigate("/admin/ticket");
  };

  if (loadingAuth) {
    return <div style={{ padding: "3rem", textAlign: "center", color: "var(--muted)" }}>Loading ReelDesk...</div>;
  }

  const isAdmin = user?.role === "admin";

  return (
    <div className={`app-wrap ${isAdmin ? "admin-theme" : ""}`}>
      {/* Top Website Navbar */}
      <header className={`topbar ${isAdmin ? "admin-bar" : ""}`}>
        <div className="topbar-inner">
          <div className="brand" onClick={() => navigate(isAdmin ? "/admin" : "/")}>
            <svg width="34" height="34" viewBox="0 0 36 36" fill="none">
              <rect x="2" y="2" width="32" height="32" rx="9" fill={isAdmin ? "#6366F1" : "#0D9488"} />
              <path
                d="M10 13.5C10 12.1193 11.1193 11 12.5 11H23.5C24.8807 11 26 12.1193 26 13.5V15.5C24.8954 15.5 24 16.3954 24 17.5C24 18.6046 24.8954 19.5 26 19.5V22.5C26 23.8807 24.8807 25 23.5 25H12.5C11.1193 25 10 23.8807 10 22.5V19.5C11.1046 19.5 12 18.6046 12 17.5C12 16.3954 11.1046 15.5 10 15.5V13.5Z"
                fill="#0B1F33"
              />
              <circle cx="18" cy="18" r="2.6" fill={isAdmin ? "#A5B4FC" : "#14B8A6"} />
            </svg>
            <div>
              <div className="brand-title">ReelDesk</div>
              <div className="brand-sub">
                {isAdmin ? "Admin Operations Console" : "Cinema Tickets & Support"}
              </div>
            </div>
          </div>

          <div className="nav-links">
            {!isAdmin && (
              <button className={`nav-pill ${route === "/" ? "active" : ""}`} onClick={() => navigate("/")}>
                Home
              </button>
            )}

            {isAdmin && (
              <>
                <button className={`nav-pill ${route === "/admin" ? "active" : ""}`} onClick={() => navigate("/admin")}>
                  Dashboard
                </button>
                <button className={`nav-pill ${route === "/admin/inbox" ? "active" : ""}`} onClick={() => navigate("/admin/inbox")}>
                  Inbox ({inboxData.escalated_count || 0})
                </button>
                <button className={`nav-pill ${route === "/admin/studio" ? "active" : ""}`} onClick={() => navigate("/admin/studio")}>
                  Agent Studio
                </button>
                <button className={`nav-pill ${route === "/admin/audit" ? "active" : ""}`} onClick={() => navigate("/admin/audit")}>
                  Audit Log
                </button>
              </>
            )}

            {user && !isAdmin && (
              <>
                <button className={`nav-pill ${route === "/movies" || route === "/book" ? "active" : ""}`} onClick={() => navigate("/movies")}>
                  Movies
                </button>
                <button className={`nav-pill ${route === "/bookings" || route === "/stub" ? "active" : ""}`} onClick={() => navigate("/bookings")}>
                  My Bookings
                </button>
                <button className={`nav-pill ${route === "/help" ? "active" : ""}`} onClick={() => navigate("/help")}>
                  Help Centre
                </button>
                <div style={{ position: "relative" }}>
                  <button
                    className="nav-pill"
                    style={{ background: "rgba(255,255,255,0.12)" }}
                    onClick={() => setNotifOpen(!notifOpen)}
                  >
                    Alerts ({notifs.unread})
                  </button>
                  {notifOpen && (
                    <div
                      className="saas-card"
                      style={{ position: "absolute", right: 0, top: "2.4rem", width: 290, zIndex: 50 }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.5rem" }}>
                        <strong>Notifications</strong>
                        <button
                          className="btn"
                          style={{ padding: "2px 8px", fontSize: "0.72rem" }}
                          onClick={async () => {
                            await api("/api/notifications/read", { method: "POST" });
                            setNotifs((n) => ({ ...n, unread: 0 }));
                          }}
                        >
                          Mark read
                        </button>
                      </div>
                      {notifs.notifications.length === 0 ? (
                        <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>No notifications yet.</div>
                      ) : (
                        notifs.notifications.slice(0, 6).map((n) => (
                          <div key={n.id} style={{ fontSize: "0.78rem", padding: "0.4rem 0", borderTop: "1px solid var(--border)" }}>
                            <div>{n.text}</div>
                            <div style={{ fontSize: "0.68rem", color: "var(--muted)" }}>{n.at}</div>
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </div>
              </>
            )}

            {/* Theme Toggle on Top Right */}
            <button
              className="theme-toggle"
              onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
              title="Switch light / dark theme"
            >
              <span>{theme === "light" ? "🌙" : "☀️"}</span>
              <span>{theme === "light" ? "Dark" : "Light"}</span>
            </button>

            {/* Miniature Profile Pill (when logged in) OR Single Sign In button (when logged out) */}
            {user ? (
              <div className="profile-pill" onClick={() => setProfileOpen(!profileOpen)}>
                <span className={`profile-avatar ${isAdmin ? "admin" : ""}`}>
                  {(user.name || "U")[0].toUpperCase()}
                </span>
                <span style={{ fontSize: "0.82rem", fontWeight: 600 }}>{user.name}</span>
                <span className={`profile-role ${isAdmin ? "admin" : ""}`}>
                  {isAdmin ? "Admin" : "User"}
                </span>
                {profileOpen && (
                  <div className="profile-menu" onClick={(e) => e.stopPropagation()}>
                    <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>{user.name}</div>
                    <div style={{ fontSize: "0.74rem", color: "var(--muted)", marginBottom: "0.65rem" }}>
                      {isAdmin ? "Administrator • Full Agent Access" : "Cinema Member"}
                    </div>
                    <button
                      className={`btn ${isAdmin ? "btn-admin" : "btn-teal"}`}
                      style={{ width: "100%", padding: "0.4rem" }}
                      onClick={handleLogout}
                    >
                      Sign Out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <button className="btn btn-teal" onClick={() => navigate("/login")}>
                Sign In
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="main-container">
        {/* 1. CLEAN WEBSITE LANDING PAGE */}
        {route === "/" && (
          <>
            <section className="hero-banner">
              <span className="badge badge-teal" style={{ marginBottom: "0.85rem" }}>Now Showing &bull; ReelDesk Cinema</span>
              <h1 style={{ fontSize: "clamp(1.9rem, 3.6vw, 2.9rem)", margin: "0 0 0.75rem", lineHeight: 1.15 }}>
                Book cinema tickets. Get instant support.
              </h1>
              <p style={{ color: "#cbd5e1", maxWidth: 620, margin: "0 0 1.5rem", fontSize: "1rem" }}>
                Reserve seats for tonight&apos;s fictional premieres, grab your digital ticket stub, and reach our Help Centre anytime.
              </p>
              <button
                className="btn btn-teal"
                style={{ padding: "0.65rem 1.5rem", fontSize: "0.95rem" }}
                onClick={() => navigate(user ? (isAdmin ? "/admin" : "/movies") : "/login")}
              >
                {user ? (isAdmin ? "Open Admin Console" : "Browse Movies") : "Sign In"}
              </button>
            </section>

            {/* Website-style Now Showing Preview */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.85rem" }}>
              <h2 style={{ margin: 0, fontSize: "1.25rem" }}>Featured Screenings Tonight</h2>
              <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>Sign in to pick seats</span>
            </div>
            <div className="grid-3" style={{ marginBottom: "1.75rem" }}>
              {LANDING_MOVIES.map((m) => (
                <div
                  key={m.id}
                  className="saas-card poster-card"
                  style={{ padding: 0, overflow: "hidden", cursor: "pointer" }}
                  onClick={() => navigate(user && !isAdmin ? "/movies" : "/login")}
                >
                  <div style={{ background: m.gradient, color: "#fff", padding: "1.25rem", minHeight: 150, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
                    <span className="badge" style={{ background: "rgba(0,0,0,0.45)", color: "#fff", width: "fit-content" }}>{m.rating}</span>
                    <div>
                      <div style={{ fontSize: "1.25rem", fontWeight: 700 }}>{m.title}</div>
                      <div style={{ fontSize: "0.78rem", opacity: 0.9 }}>{m.genre}</div>
                    </div>
                  </div>
                  <div style={{ padding: "0.9rem 1.1rem", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>${m.price.toFixed(2)}</strong>
                    <span style={{ fontSize: "0.8rem", fontWeight: 600, color: "var(--teal)" }}>Book Seats &rarr;</span>
                  </div>
                </div>
              ))}
            </div>

            <div className="grid-3">
              <div className="kpi-card">
                <div className="kpi-label">1. Movies &amp; Seats</div>
                <div style={{ fontWeight: 700, fontSize: "1.02rem", margin: "0.25rem 0" }}>Interactive Seat Map</div>
                <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>Pick showtimes, select seats in real time, and get your digital stub.</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">2. My Bookings</div>
                <div style={{ fontWeight: 700, fontSize: "1.02rem", margin: "0.25rem 0" }}>Instant E-Tickets</div>
                <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>Access your confirmed reservations and perforated ticket stubs anytime.</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">3. Help Centre</div>
                <div style={{ fontWeight: 700, fontSize: "1.02rem", margin: "0.25rem 0" }}>24/7 Query Support</div>
                <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>Raise a query linked to your booking for instant answers or human handoff.</div>
              </div>
            </div>
          </>
        )}

        {/* 2. SEPARATE USER LOGIN PAGE */}
        {route === "/login" && (
          <div className="saas-card" style={{ maxWidth: 420, margin: "2rem auto" }}>
            <h2 style={{ marginTop: 0 }}>Sign In</h2>
            <p style={{ fontSize: "0.86rem", color: "var(--muted)", marginBottom: "1rem" }}>
              Sign in to book movie tickets and manage your support queries.
            </p>
            {loginErr && <div className="badge badge-red" style={{ display: "block", padding: "0.6rem", marginBottom: "0.85rem", borderRadius: 8 }}>{loginErr}</div>}
            <form onSubmit={handleUserLogin} style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
              <div>
                <label className="kpi-label">Username or Email</label>
                <input className="input" value={loginUser} onChange={(e) => setLoginUser(e.target.value)} placeholder="user" required />
              </div>
              <div>
                <label className="kpi-label">Password</label>
                <input className="input" type="password" value={loginPass} onChange={(e) => setLoginPass(e.target.value)} placeholder="••••" required />
              </div>
              <button type="submit" className="btn btn-teal">Sign In</button>
            </form>
            <p style={{ fontSize: "0.8rem", color: "var(--muted)", marginTop: "1rem", textAlign: "center" }}>
              New here?{" "}
              <span style={{ color: "var(--teal)", fontWeight: 600, cursor: "pointer" }} onClick={() => navigate("/signup")}>
                Create an account
              </span>
            </p>
          </div>
        )}

        {/* 3. SEPARATE ADMIN LOGIN PAGE */}
        {route === "/admin/login" && (
          <div className="saas-card" style={{ maxWidth: 420, margin: "2rem auto", borderTop: "4px solid #6366f1" }}>
            <span className="badge badge-indigo" style={{ marginBottom: "0.5rem" }}>Restricted Portal</span>
            <h2 style={{ margin: "0 0 0.35rem" }}>Admin Console Sign In</h2>
            <p style={{ fontSize: "0.86rem", color: "var(--muted)", marginBottom: "1rem" }}>
              Sign in to access the Agent Monitor, Escalated Inbox, and Agent Studio.
            </p>
            {loginErr && <div className="badge badge-red" style={{ display: "block", padding: "0.6rem", marginBottom: "0.85rem", borderRadius: 8 }}>{loginErr}</div>}
            <form onSubmit={handleAdminLogin} style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
              <div>
                <label className="kpi-label">Admin Username</label>
                <input className="input" value={loginUser} onChange={(e) => setLoginUser(e.target.value)} placeholder="admin" required />
              </div>
              <div>
                <label className="kpi-label">Password</label>
                <input className="input" type="password" value={loginPass} onChange={(e) => setLoginPass(e.target.value)} placeholder="••••" required />
              </div>
              <button type="submit" className="btn btn-admin">
                Sign In to Admin Console
              </button>
            </form>
          </div>
        )}

        {/* 4. CLIENT SIGNUP */}
        {route === "/signup" && (
          <div className="saas-card" style={{ maxWidth: 420, margin: "2rem auto" }}>
            <h2 style={{ marginTop: 0 }}>Create Account</h2>
            {loginErr && <div className="badge badge-red" style={{ display: "block", padding: "0.6rem", marginBottom: "0.85rem", borderRadius: 8 }}>{loginErr}</div>}
            <form onSubmit={handleSignup} style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
              <div>
                <label className="kpi-label">Full Name</label>
                <input className="input" value={signupName} onChange={(e) => setSignupName(e.target.value)} required />
              </div>
              <div>
                <label className="kpi-label">Email</label>
                <input className="input" type="email" value={signupEmail} onChange={(e) => setSignupEmail(e.target.value)} required />
              </div>
              <div>
                <label className="kpi-label">Password (min 8 chars)</label>
                <input className="input" type="password" minLength={8} value={signupPass} onChange={(e) => setSignupPass(e.target.value)} required />
              </div>
              <button type="submit" className="btn btn-teal">Create Account</button>
            </form>
          </div>
        )}

        {/* 5. CLIENT: MOVIES */}
        {route === "/movies" && user && !isAdmin && (
          <>
            <h2 style={{ marginTop: 0 }}>Now Showing</h2>
            <div className="grid-3">
              {movies.map((m) => (
                <div className="saas-card poster-card" key={m.id} style={{ padding: 0, overflow: "hidden", display: "flex", flexDirection: "column" }}>
                  <div style={{ background: m.gradient, color: "#fff", padding: "1.1rem", minHeight: 140, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <span className="badge" style={{ background: "rgba(0,0,0,0.4)", color: "#fff" }}>{m.rating}</span>
                      <span className="badge" style={{ background: "rgba(0,0,0,0.35)", color: "#fff" }}>{m.duration}</span>
                    </div>
                    <div>
                      <div style={{ fontSize: "1.2rem", fontWeight: 700 }}>{m.title}</div>
                      <div style={{ fontSize: "0.75rem", opacity: 0.9 }}>{m.tagline}</div>
                    </div>
                  </div>
                  <div style={{ padding: "1rem", flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: "0.75rem" }}>
                    <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                      {m.genre.map((g) => <span key={g} className="badge badge-gray">{g}</span>)}
                    </div>
                    <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                      {m.showtimes.map((st) => (
                        <button key={st} className="btn" style={{ padding: "0.25rem 0.6rem", fontSize: "0.76rem" }} onClick={() => openSeatPicker(m, st)}>
                          {st}
                        </button>
                      ))}
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: "0.6rem", borderTop: "1px solid var(--border)" }}>
                      <strong>${m.price.toFixed(2)}</strong>
                      <button className="btn btn-teal" onClick={() => openSeatPicker(m, m.showtimes[0])}>Book Tickets</button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        {/* 6. CLIENT: SEAT PICKER */}
        {route === "/book" && user && activeMovie && (
          <div className="grid-2">
            <div className="saas-card">
              <button className="btn" style={{ marginBottom: "0.75rem", fontSize: "0.76rem" }} onClick={() => navigate("/movies")}>
                &larr; Back to Movies
              </button>
              <h2 style={{ margin: "0 0 0.25rem" }}>{activeMovie.title}</h2>
              <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1rem" }}>
                Showtime: <strong>{activeShowtime}</strong> &bull; ${activeMovie.price.toFixed(2)} / seat
              </div>
              <div style={{ textAlign: "center", marginBottom: "1rem", fontSize: "0.72rem", color: "var(--muted)", letterSpacing: "0.1em" }}>
                SCREEN THIS WAY
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem", alignItems: "center" }}>
                {seatRows.map((r) => (
                  <div key={r} style={{ display: "flex", gap: "0.4rem", alignItems: "center" }}>
                    <strong style={{ width: 18, fontSize: "0.75rem", color: "var(--muted)" }}>{r}</strong>
                    {seatCols.map((c) => {
                      const seat = `${r}${c}`;
                      const isTaken = takenSeats.includes(seat);
                      const isSel = selectedSeats.includes(seat);
                      return (
                        <button
                          key={seat}
                          disabled={isTaken}
                          className={`seat-btn ${isTaken ? "taken" : isSel ? "selected" : ""}`}
                          onClick={() => {
                            if (isSel) setSelectedSeats(selectedSeats.filter((s) => s !== seat));
                            else if (selectedSeats.length < 8) setSelectedSeats([...selectedSeats, seat]);
                          }}
                        >
                          {c}
                        </button>
                      );
                    })}
                  </div>
                ))}
              </div>
            </div>

            <div className="saas-card" style={{ height: "fit-content" }}>
              <h3 style={{ marginTop: 0 }}>Mock Checkout</h3>
              <p style={{ fontSize: "0.88rem" }}>Seats: <strong>{selectedSeats.length ? selectedSeats.join(", ") : "None"}</strong></p>
              <p style={{ fontSize: "1.05rem" }}>Total: <strong>${(selectedSeats.length * activeMovie.price).toFixed(2)}</strong></p>
              <button className="btn btn-teal" style={{ width: "100%" }} disabled={selectedSeats.length === 0} onClick={confirmBooking}>
                Confirm Mock Booking
              </button>
            </div>
          </div>
        )}

        {/* 7. CLIENT: TICKET STUB */}
        {route === "/stub" && user && stubBooking && (
          <div className="saas-card" style={{ maxWidth: 460, margin: "1.5rem auto", borderTop: "6px solid #0d9488" }}>
            <span className="badge badge-teal">{stubBooking.status}</span>
            <h2 style={{ margin: "0.5rem 0 0.25rem" }}>{stubBooking.movie_title}</h2>
            <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1rem" }}>Code: <code>{stubBooking.booking_code}</code></div>
            <div style={{ borderTop: "2px dashed var(--border)", paddingTop: "1rem", fontSize: "0.88rem" }}>
              <div>Showtime: <strong>{stubBooking.showtime}</strong></div>
              <div>Seats: <strong>{(stubBooking.seats || []).join(", ")}</strong></div>
              <div>Total: <strong>${Number(stubBooking.total_amount).toFixed(2)}</strong></div>
            </div>
            <div style={{ marginTop: "1.2rem", display: "flex", gap: "0.5rem" }}>
              <button className="btn" onClick={() => navigate("/bookings")}>My Bookings</button>
              <button
                className="btn btn-teal"
                style={{ flex: 1 }}
                onClick={() => {
                  setHelpBookingId(String(stubBooking.id));
                  navigate("/help");
                }}
              >
                Need help with this booking?
              </button>
            </div>
          </div>
        )}

        {/* 8. CLIENT: MY BOOKINGS */}
        {route === "/bookings" && user && !isAdmin && (
          <>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
              <h2 style={{ margin: 0 }}>My Bookings</h2>
              <button className="btn btn-teal" onClick={() => navigate("/movies")}>Book New Tickets</button>
            </div>
            {bookings.length === 0 ? (
              <div className="saas-card" style={{ textAlign: "center", padding: "2.5rem" }}>
                <h3>No bookings yet</h3>
                <p style={{ color: "var(--muted)", fontSize: "0.88rem" }}>Pick a fictional screening to generate your first ticket stub.</p>
                <button className="btn btn-teal" onClick={() => navigate("/movies")}>Browse Movies</button>
              </div>
            ) : (
              <div className="grid-2">
                {bookings.map((b) => (
                  <div className="saas-card" key={b.id} style={{ borderLeft: "4px solid #0d9488" }}>
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <div>
                        <div style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{b.booking_code} &bull; {b.showtime}</div>
                        <h3 style={{ margin: "0.2rem 0" }}>{b.movie_title}</h3>
                        <div style={{ fontSize: "0.82rem", color: "var(--muted)" }}>Seats: <strong>{(b.seats || []).join(", ")}</strong> &bull; ${Number(b.total_amount).toFixed(2)}</div>
                      </div>
                      <StatusBadge status={b.status} />
                    </div>
                    <div style={{ marginTop: "0.85rem", display: "flex", gap: "0.5rem" }}>
                      <button className="btn" onClick={() => { setStubBooking(b); navigate("/stub"); }}>View Stub</button>
                      <button className="btn btn-teal" onClick={() => { setHelpBookingId(String(b.id)); navigate("/help"); }}>Raise Query</button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {/* 9. CLIENT: HELP CENTRE */}
        {route === "/help" && user && !isAdmin && (
          <div className="grid-2">
            <div>
              <div className="saas-card">
                <h3 style={{ marginTop: 0 }}>Raise a Support Query</h3>
                {helpErr && <div className="badge badge-red" style={{ display: "block", padding: "0.5rem", marginBottom: "0.7rem", borderRadius: 8 }}>{helpErr}</div>}
                <form onSubmit={submitHelpTicket} style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                  <select className="input" value={helpBookingId} onChange={(e) => setHelpBookingId(e.target.value)}>
                    <option value="">General / No specific booking</option>
                    {bookings.map((b) => (
                      <option key={b.id} value={b.id}>{b.booking_code} — {b.movie_title} ({b.showtime})</option>
                    ))}
                  </select>
                  <textarea className="input" rows={4} value={helpText} onChange={(e) => setHelpText(e.target.value)} placeholder="Describe your issue..." required />
                  <button type="submit" className="btn btn-teal">Send Query</button>
                </form>
              </div>

              <div className="saas-card">
                <h3 style={{ marginTop: 0 }}>Your Tickets</h3>
                {clientTickets.length === 0 ? (
                  <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>No tickets raised yet.</div>
                ) : (
                  clientTickets.map((t) => (
                    <div
                      key={t.id}
                      onClick={() => api(`/api/help/tickets/${t.id}`).then(setActiveClientTicket)}
                      style={{ padding: "0.65rem", border: "1px solid var(--border)", borderRadius: 8, marginBottom: "0.5rem", cursor: "pointer" }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between" }}>
                        <strong>Ticket #{t.id}</strong>
                        <StatusBadge status={t.status} />
                      </div>
                      <div style={{ fontSize: "0.8rem", color: "var(--muted)", marginTop: "0.25rem" }}>{t.text_masked}</div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div>
              {activeClientTicket?.ticket ? (
                <div className="saas-card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: "0.65rem", borderBottom: "1px solid var(--border)", marginBottom: "0.8rem" }}>
                    <strong>Ticket #{activeClientTicket.ticket.id}</strong>
                    <StatusBadge status={activeClientTicket.ticket.status} />
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem", marginBottom: "1rem" }}>
                    {(activeClientTicket.messages || []).map((m) => (
                      <div
                        key={m.id}
                        style={{
                          alignSelf: m.sender_type === "client" ? "flex-end" : "flex-start",
                          background: m.sender_type === "client" ? "#0F2942" : m.sender_type === "admin" ? "#CCFBF1" : "#E2E8F0",
                          color: m.sender_type === "client" ? "#FFFFFF" : "#0F172A",
                          padding: "0.65rem 0.9rem",
                          borderRadius: 12,
                          maxWidth: "85%",
                          fontSize: "0.86rem",
                        }}
                      >
                        <div style={{ fontSize: "0.7rem", fontWeight: 700, marginBottom: "0.2rem", opacity: 0.85 }}>
                          {m.sender_type === "client"
                            ? "You (masked)"
                            : m.sender_type === "admin"
                            ? "Human agent"
                            : m.body.includes("Forwarded to a human agent")
                            ? "Forwarded to a human agent"
                            : "Support Agent (AI)"}
                        </div>
                        <div>{m.body}</div>
                      </div>
                    ))}
                  </div>

                  {activeClientTicket.ticket.status === "Auto-replied" && (
                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.85rem" }}>
                      <button
                        className="btn"
                        onClick={async () => {
                          const d = await api(`/api/help/tickets/${activeClientTicket.ticket.id}/feedback`, {
                            method: "POST",
                            body: JSON.stringify({ helpful: true }),
                          });
                          setActiveClientTicket(d);
                        }}
                      >
                        Helpful
                      </button>
                      <button
                        className="btn"
                        style={{ borderColor: "#EF4444", color: "#EF4444" }}
                        onClick={async () => {
                          const d = await api(`/api/help/tickets/${activeClientTicket.ticket.id}/feedback`, {
                            method: "POST",
                            body: JSON.stringify({ helpful: false }),
                          });
                          setActiveClientTicket(d);
                        }}
                      >
                        Not helpful (Escalate)
                      </button>
                    </div>
                  )}

                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      const d = await api(`/api/help/tickets/${activeClientTicket.ticket.id}/followup`, {
                        method: "POST",
                        body: JSON.stringify({ text: followupText }),
                      });
                      setFollowupText("");
                      setActiveClientTicket(d);
                    }}
                    style={{ display: "flex", gap: "0.5rem" }}
                  >
                    <input className="input" value={followupText} onChange={(e) => setFollowupText(e.target.value)} placeholder="Send a follow-up..." required />
                    <button type="submit" className="btn btn-teal">Send</button>
                  </form>
                </div>
              ) : (
                <div className="saas-card" style={{ textAlign: "center", color: "var(--muted)", padding: "2.5rem" }}>
                  Select a ticket or submit a query to view the conversation thread.
                </div>
              )}
            </div>
          </div>
        )}

        {/* 10. ADMIN DASHBOARD (Distinct Indigo Executive Operations UI) */}
        {route === "/admin" && isAdmin && !dashData && (
          <div className="saas-card" style={{ textAlign: "center", padding: "2.5rem", color: "var(--muted)" }}>
            Loading Admin Operations Dashboard...
          </div>
        )}
        {route === "/admin" && isAdmin && dashData && (
          <>
            <div className="saas-card" style={{ background: "linear-gradient(135deg, #0F172A 0%, #312E81 100%)", color: "#fff", border: "none", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
              <div>
                <span className="badge badge-indigo" style={{ marginBottom: "0.4rem" }}>Admin Operations Console</span>
                <h2 style={{ margin: 0 }}>AI Support &amp; Escalation Monitor</h2>
                <div style={{ fontSize: "0.84rem", color: "#c7d2fe", marginTop: "0.25rem" }}>
                  Escalating queries below {(dashData.threshold * 100).toFixed(0)}% confidence &bull; Retriever: {dashData.health.retriever.toUpperCase()}
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button className="btn" onClick={() => navigate("/admin/studio")}>Agent Studio</button>
                <button className="btn btn-admin" onClick={() => navigate("/admin/inbox")}>
                  Review Escalations ({dashData.kpis.open_escalations})
                </button>
              </div>
            </div>

            {/* Row 1: KPI Cards */}
            <div className="grid-6" style={{ marginBottom: "1rem" }}>
              <div className="kpi-card"><div className="kpi-label">Total Tickets</div><div className="kpi-val">{dashData.kpis.total}</div></div>
              <div className="kpi-card"><div className="kpi-label">Auto-Resolved</div><div className="kpi-val">{dashData.kpis.auto_pct}%</div></div>
              <div className="kpi-card"><div className="kpi-label">Escalated</div><div className="kpi-val">{dashData.kpis.esc_pct}%</div></div>
              <div className="kpi-card"><div className="kpi-label">Avg Confidence</div><div className="kpi-val">{dashData.kpis.avg_conf}%</div></div>
              <div className="kpi-card"><div className="kpi-label">Open Escalations</div><div className="kpi-val">{dashData.kpis.open_escalations}</div></div>
              <div className="kpi-card"><div className="kpi-label">Label Corrections</div><div className="kpi-val">{dashData.kpis.corrections}</div></div>
            </div>

            {/* Row 2: Confidence Bell Curve + Success Ratio */}
            <div className="grid-2" style={{ marginBottom: "0.25rem" }}>
              <div className="saas-card">
                <h3 style={{ marginTop: 0 }}>Confidence Bell Curve</h3>
                <Suspense fallback={<div style={{ padding: "2rem", textAlign: "center", color: "var(--muted)" }}>Loading curve...</div>}>
                  <ConfidenceCurve
                    values={dashData.test_confidences?.length ? dashData.test_confidences : dashData.db_confidences}
                    pointValues={dashData.db_confidences}
                    thresholdPct={dashData.threshold * 100}
                    title={`Ticket Confidence Distribution (Threshold: ${(dashData.threshold * 100).toFixed(0)}%)`}
                  />
                </Suspense>
              </div>

              <div className="saas-card">
                <h3 style={{ marginTop: 0 }}>Success &amp; Resolution Ratio</h3>
                <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginTop: 0 }}>
                  Live breakdown of AI auto-replies, manager-resolved tickets, and open escalations.
                </p>

                <div style={{ display: "flex", height: 18, borderRadius: 999, overflow: "hidden", background: "var(--card-2)", marginBottom: "1rem" }}>
                  <div style={{ width: `${dashData.kpis.auto_pct}%`, background: "#0D9488" }} title={`Auto-replied: ${dashData.kpis.auto_pct}%`} />
                  <div style={{ width: `${dashData.kpis.resolved_pct}%`, background: "#6366F1" }} title={`Resolved: ${dashData.kpis.resolved_pct}%`} />
                  <div style={{ width: `${dashData.kpis.esc_pct}%`, background: "#EF4444" }} title={`Escalated: ${dashData.kpis.esc_pct}%`} />
                </div>

                <div style={{ display: "grid", gap: "0.65rem", fontSize: "0.86rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span><span style={{ color: "#0D9488" }}>●</span> Auto-Replied (AI ≥ {(dashData.threshold * 100).toFixed(0)}%)</span>
                    <strong>{dashData.kpis.auto_count} ({dashData.kpis.auto_pct}%)</strong>
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span><span style={{ color: "#6366F1" }}>●</span> Resolved by Human</span>
                    <strong>{dashData.kpis.resolved_count} ({dashData.kpis.resolved_pct}%)</strong>
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span><span style={{ color: "#EF4444" }}>●</span> Open Escalations (&lt; {(dashData.threshold * 100).toFixed(0)}%)</span>
                    <strong>{dashData.kpis.esc_count} ({dashData.kpis.esc_pct}%)</strong>
                  </div>
                </div>
              </div>
            </div>

            {/* Row 3: Gemini API Usage & Agent Health */}
            <div className="saas-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.8rem" }}>
                <h3 style={{ margin: 0 }}>Gemini API Usage &amp; Agent Health</h3>
                <span className={`badge ${dashData.health.gemini_enabled ? "badge-teal" : "badge-gray"}`}>
                  Gemini API: {dashData.health.gemini_enabled ? "Enabled" : "Disabled"}
                </span>
              </div>

              <div className="grid-2" style={{ alignItems: "center" }}>
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.86rem", marginBottom: "0.35rem" }}>
                    <span>Gemini Quota Used</span>
                    <strong>{dashData.health.gemini_calls} / {dashData.health.gemini_limit} ({dashData.health.gemini_remaining} tests left)</strong>
                  </div>
                  <div style={{ height: 10, background: "var(--card-2)", borderRadius: 999, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        width: `${Math.min(100, (dashData.health.gemini_calls / Math.max(1, dashData.health.gemini_limit)) * 100)}%`,
                        background: "linear-gradient(90deg, #6366F1, #0D9488)",
                      }}
                    />
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "0.6rem", fontSize: "0.82rem" }}>
                  <div><div style={{ color: "var(--muted)" }}>Retriever</div><strong>{dashData.health.retriever.toUpperCase()}</strong></div>
                  <div><div style={{ color: "var(--muted)" }}>API Key</div><strong>{dashData.health.gemini_configured ? "Configured" : "Fallback"}</strong></div>
                  <div><div style={{ color: "var(--muted)" }}>Fallbacks</div><strong>{dashData.health.fallback_count}</strong></div>
                </div>
              </div>
            </div>

            {/* Row 4: Backend ML & Retrieval Ratios + Tickets by Intent */}
            <div className="grid-2">
              <div className="saas-card">
                <h3 style={{ marginTop: 0 }}>Backend Classifier &amp; Retrieval Ratios</h3>
                {dashData.eval_results ? (
                  <>
                    <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "0.6rem" }}>
                      Best Classifier: <strong>{dashData.eval_results.best_model_name}</strong> (Macro-F1: <strong>{(dashData.eval_results.best_macro_f1 * 100).toFixed(2)}%</strong>)
                    </div>
                    <table style={{ marginBottom: "0.9rem" }}>
                      <thead><tr><th>Model</th><th>Accuracy</th><th>Macro-F1</th></tr></thead>
                      <tbody>
                        {(dashData.eval_results.model_comparison || []).map((m) => (
                          <tr key={m.Model}>
                            <td><strong>{m.Model}</strong></td>
                            <td>{(m.Accuracy * 100).toFixed(2)}%</td>
                            <td>{(m["Macro-F1"] * 100).toFixed(2)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <div style={{ fontSize: "0.82rem", fontWeight: 700, marginBottom: "0.4rem" }}>FAQ Retrieval Hit Rate</div>
                    {(dashData.eval_results.retrieval_comparison || []).map((r) => (
                      <div key={r.Retriever} style={{ marginBottom: "0.45rem", fontSize: "0.8rem" }}>
                        <div style={{ display: "flex", justifyContent: "space-between" }}>
                          <span>{r.Retriever}</span>
                          <strong>Top-1: {(r["Top-1 Hit Rate"] * 100).toFixed(1)}% &bull; Top-3: {(r["Top-3 Hit Rate"] * 100).toFixed(1)}%</strong>
                        </div>
                        <div style={{ height: 6, background: "var(--card-2)", borderRadius: 999 }}>
                          <div style={{ height: "100%", width: `${r["Top-3 Hit Rate"] * 100}%`, background: "#0D9488", borderRadius: 999 }} />
                        </div>
                      </div>
                    ))}
                  </>
                ) : (
                  <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>No saved evaluation results found.</div>
                )}
              </div>

              <div className="saas-card">
                <h3 style={{ marginTop: 0 }}>Tickets by Intent</h3>
                {Object.entries(dashData.intent_counts).map(([k, v]) => (
                  <div key={k} style={{ marginBottom: "0.5rem", fontSize: "0.84rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <span>{k}</span><strong>{v}</strong>
                    </div>
                    <div style={{ height: 7, background: "var(--card-2)", borderRadius: 999 }}>
                      <div style={{ height: "100%", width: `${(v / Math.max(1, dashData.kpis.total)) * 100}%`, background: "#6366F1", borderRadius: 999 }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Row 5: Core AI Pipeline Features & Guardrails */}
            <div className="saas-card" style={{ marginTop: "0.25rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.85rem" }}>
                <div>
                  <h3 style={{ margin: 0 }}>Core AI Pipeline Features &amp; Guardrails</h3>
                  <div style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                    End-to-end verification of the 5 core Support Desk Agent capabilities
                  </div>
                </div>
                <button className="btn" onClick={() => navigate("/admin/studio")}>Inspect in Agent Studio &rarr;</button>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "0.75rem" }}>
                <div style={{ padding: "0.85rem", borderRadius: 10, background: "var(--card-2)", border: "1px solid var(--border)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <strong style={{ fontSize: "0.88rem" }}>1. Intent Classification</strong>
                    <span className="badge badge-teal">Active</span>
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                    Every ticket is classified into 8 support intents ({dashData.kpis.total} tickets processed{dashData.eval_results ? `, ${dashData.eval_results.best_model_name}` : ""}).
                  </div>
                </div>

                <div style={{ padding: "0.85rem", borderRadius: 10, background: "var(--card-2)", border: "1px solid var(--border)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <strong style={{ fontSize: "0.88rem" }}>2. Top-3 FAQ Retrieval</strong>
                    <span className="badge badge-teal">{dashData.health.retriever.toUpperCase()}</span>
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                    Retrieves the top 3 matching FAQ entries with similarity scores for every ticket before drafting a reply.
                  </div>
                </div>

                <div style={{ padding: "0.85rem", borderRadius: 10, background: "var(--card-2)", border: "1px solid var(--border)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <strong style={{ fontSize: "0.88rem" }}>3. FAQ-Grounded RAG</strong>
                    <span className={`badge ${dashData.health.gemini_enabled ? "badge-teal" : "badge-amber"}`}>
                      {dashData.health.gemini_enabled ? "Gemini + FAQ" : "FAQ Fallback"}
                    </span>
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                    Replies are strictly grounded in the retrieved FAQ context using the versioned RAG prompt in Agent Studio.
                  </div>
                </div>

                <div style={{ padding: "0.85rem", borderRadius: 10, background: "var(--card-2)", border: "1px solid var(--border)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <strong style={{ fontSize: "0.88rem" }}>4. PII Masking</strong>
                    <span className="badge badge-teal">Enforced</span>
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                    Emails, phone numbers, and names are masked to <code>[EMAIL]</code>, <code>[PHONE]</code>, and <code>[NAME]</code> before classification or storage.
                  </div>
                </div>

                <div style={{ padding: "0.85rem", borderRadius: 10, background: "var(--card-2)", border: "1px solid var(--border)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <strong style={{ fontSize: "0.88rem" }}>5. Human Draft Review</strong>
                    <span className="badge badge-indigo">{dashData.kpis.open_escalations} Open</span>
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                    Low-confidence (&lt; {(dashData.threshold * 100).toFixed(0)}%) or flagged drafts enter the Escalation Inbox for human review, Gemini refinement, and approval.
                  </div>
                </div>
              </div>
            </div>
          </>
        )}

        {/* 11. ADMIN INBOX */}
        {route === "/admin/inbox" && isAdmin && (
          <>
            <h2 style={{ marginTop: 0 }}>Escalated Ticket Inbox</h2>
            <div className="saas-card" style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
              <select className="input" style={{ width: 180 }} value={inboxStatus} onChange={(e) => setInboxStatus(e.target.value)}>
                {["Escalated", "All", "Auto-replied", "Resolved"].map((s) => <option key={s}>{s}</option>)}
              </select>
              <select className="input" style={{ width: 200 }} value={inboxIntent} onChange={(e) => setInboxIntent(e.target.value)}>
                <option value="All">All Intents</option>
                {inboxData.intents.map((i) => <option key={i} value={i}>{i}</option>)}
              </select>
              <select className="input" style={{ width: 200 }} value={inboxSort} onChange={(e) => setInboxSort(e.target.value)}>
                <option value="confidence_asc">Lowest Confidence</option>
                <option value="oldest">Oldest First</option>
                <option value="newest">Newest First</option>
              </select>
            </div>
            <div className="saas-card" style={{ overflowX: "auto" }}>
              <table>
                <thead><tr><th>ID</th><th>Status</th><th>Intent</th><th>Confidence</th><th>Masked Query</th><th>Action</th></tr></thead>
                <tbody>
                  {inboxData.tickets.map((t) => (
                    <tr key={t.id}>
                      <td><strong>#{t.id}</strong></td>
                      <td><StatusBadge status={t.status} /></td>
                      <td>{t.intent}</td>
                      <td><strong>{(t.confidence * 100).toFixed(1)}%</strong></td>
                      <td>{t.text_masked}</td>
                      <td><button className="btn btn-admin" onClick={() => openAdminTicket(t.id)}>Review</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {/* 12. ADMIN TICKET DETAIL */}
        {route === "/admin/ticket" && isAdmin && adminTicket && (
          <div className="grid-2">
            <div className="saas-card">
              <button className="btn" style={{ marginBottom: "0.75rem" }} onClick={() => navigate("/admin/inbox")}>&larr; Back to Inbox</button>
              <h3 style={{ marginTop: 0 }}>Ticket #{adminTicket.ticket.id} Thread</h3>
              {adminNotice && <div className="badge badge-indigo" style={{ display: "block", padding: "0.5rem", marginBottom: "0.75rem", borderRadius: 8 }}>{adminNotice}</div>}
              <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem", marginBottom: "1rem" }}>
                {adminTicket.messages.map((m) => (
                  <div key={m.id} style={{ padding: "0.6rem", borderRadius: 8, background: m.sender_type === "admin" ? "rgba(99,102,241,0.16)" : "var(--card-2)", fontSize: "0.84rem" }}>
                    <strong>{m.sender_type}:</strong> {m.body}
                  </div>
                ))}
              </div>
              <textarea className="input" rows={4} value={adminReplyText} onChange={(e) => setAdminReplyText(e.target.value)} style={{ marginBottom: "0.65rem" }} />
              <div className="grid-2" style={{ marginBottom: "0.65rem" }}>
                <select className="input" value={adminLabel} onChange={(e) => setAdminLabel(e.target.value)}>
                  {adminTicket.intents.map((i) => <option key={i} value={i}>{i}</option>)}
                </select>
                <input className="input" value={adminNote} onChange={(e) => setAdminNote(e.target.value)} placeholder="Internal note / guidance for Gemini..." />
              </div>

              {adminReplyText && (
                <div className="saas-card" style={{ background: "var(--card-2)", marginBottom: "0.75rem", padding: "0.8rem" }}>
                  <div className="kpi-label" style={{ marginBottom: "0.3rem" }}>Customer Reply Preview</div>
                  <div style={{ fontSize: "0.86rem" }}>{adminReplyText}</div>
                </div>
              )}

              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <button
                  className="btn"
                  onClick={async () => {
                    setAdminNotice("Generating polished reply via Gemini...");
                    try {
                      const r = await api(`/api/admin/tickets/${adminTicket.ticket.id}/generate-reply`, {
                        method: "POST",
                        body: JSON.stringify({ manager_label: adminLabel, manager_note: adminNote }),
                      });
                      setAdminReplyText(r.reply);
                      setAdminNotice(
                        r.used_gemini
                          ? "Generated fresh Gemini reply! Review the preview above and click Send Response."
                          : `Gemini unavailable (${r.error || "using FAQ fallback"}). Review and edit before sending.`
                      );
                    } catch (e) {
                      setAdminNotice(e.message);
                    }
                  }}
                >
                  Generate Better Reply (Gemini)
                </button>
                <button
                  className="btn btn-admin"
                  onClick={async () => {
                    const d = await api(`/api/admin/tickets/${adminTicket.ticket.id}/reply`, {
                      method: "POST",
                      body: JSON.stringify({
                        final_reply: adminReplyText,
                        manager_label: adminLabel,
                        manager_note: adminNote,
                        mark_resolved: true,
                      }),
                    });
                    setAdminTicket((prev) => ({ ...prev, ticket: d.ticket, messages: d.messages }));
                    setAdminNotice("Response sent to customer and ticket marked Resolved.");
                  }}
                >
                  Approve, Send Response &amp; Mark Resolved
                </button>
              </div>
            </div>

            <div className="saas-card" style={{ height: "fit-content" }}>
              <h3 style={{ marginTop: 0 }}>AI Confidence &amp; FAQs</h3>
              <SemicircleGauge pct={adminTicket.ticket.confidence * 100} thresholdPct={adminTicket.threshold * 100} />
              <div style={{ textAlign: "center", marginBottom: "0.85rem" }}><span className="badge badge-indigo">{adminTicket.ticket.intent}</span></div>
              <div style={{ fontSize: "0.82rem", marginBottom: "0.85rem" }}><strong>Masked:</strong> {adminTicket.ticket.text_masked}</div>
              {(adminTicket.faqs || []).map((f) => (
                <div key={f.faq_id} style={{ padding: "0.55rem", background: "var(--card-2)", border: "1px solid var(--border)", borderRadius: 8, marginBottom: "0.45rem", fontSize: "0.78rem" }}>
                  <strong>#{f.faq_id} {f.question}</strong>
                  <div style={{ color: "var(--muted)" }}>{f.answer}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 13. ADMIN STUDIO */}
        {route === "/admin/studio" && isAdmin && studioData && (
          <>
            <h2 style={{ marginTop: 0 }}>Agent Studio</h2>
            {adminNotice && <div className="badge badge-indigo" style={{ display: "block", padding: "0.55rem", marginBottom: "0.85rem", borderRadius: 8 }}>{adminNotice}</div>}
            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", flexWrap: "wrap" }}>
              {[["controls", "Controls"], ["prompts", "Prompt Editor"], ["playground", "Playground"], ["models", "Model Results"]].map(([id, lbl]) => (
                <button key={id} className={`btn ${studioTab === id ? "btn-admin" : ""}`} onClick={() => setStudioTab(id)}>{lbl}</button>
              ))}
            </div>

            {studioTab === "controls" && (
              <div className="grid-2">
                <div className="saas-card">
                  <h3 style={{ marginTop: 0 }}>Global Agent Controls</h3>
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
                    <div>
                      <label className="kpi-label" style={{ display: "block", marginBottom: "0.3rem" }}>FAQ Retriever Engine</label>
                      <select className="input" value={ctrlRet} onChange={(e) => setCtrlRet(e.target.value)}>
                        <option value="tfidf">TF-IDF Cosine (Fast, Lexical)</option>
                        <option value="embed">Embeddings — all-MiniLM-L6-v2 (Semantic)</option>
                      </select>
                      <div style={{ fontSize: "0.76rem", color: "var(--muted)", marginTop: "0.25rem" }}>
                        {ctrlRet === "tfidf"
                          ? "Matches by shared keywords and bigrams. Instant startup and low memory."
                          : "Matches by semantic meaning and phrasing. Better for slang or paraphrased queries."}
                      </div>
                    </div>

                    <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.86rem" }}>
                      <input type="checkbox" checked={ctrlGem} onChange={(e) => setCtrlGem(e.target.checked)} />
                      Enable Gemini API for RAG Replies
                    </label>

                    <div>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.25rem" }}>
                        <label className="kpi-label">Escalation Threshold: {ctrlTh}%</label>
                        <div style={{ display: "flex", gap: "0.3rem" }}>
                          {[[30, "Lenient (30%)"], [45, "Default (45%)"], [65, "Strict (65%)"]].map(([val, lbl]) => (
                            <button key={val} type="button" className="btn" style={{ padding: "2px 7px", fontSize: "0.72rem" }} onClick={() => setCtrlTh(val)}>{lbl}</button>
                          ))}
                        </div>
                      </div>
                      <input type="range" min="10" max="90" step="5" value={ctrlTh} onChange={(e) => setCtrlTh(Number(e.target.value))} style={{ width: "100%" }} />
                    </div>

                    <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.86rem" }}>
                      <input type="checkbox" checked={ctrlEscOther} onChange={(e) => setCtrlEscOther(e.target.checked)} />
                      Always escalate &ldquo;other&rdquo; intent to human queue
                    </label>

                    <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                      <button
                        className="btn btn-admin"
                        onClick={async () => {
                          await api("/api/admin/studio/settings", {
                            method: "POST",
                            body: JSON.stringify({ retriever: ctrlRet, use_gemini: ctrlGem, threshold_pct: ctrlTh, escalate_other: ctrlEscOther }),
                          });
                          setAdminNotice("Global settings saved & audit-logged.");
                        }}
                      >
                        Save Global Settings
                      </button>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => {
                          setCtrlRet("tfidf");
                          setCtrlGem(true);
                          setCtrlTh(45);
                          setCtrlEscOther(false);
                        }}
                      >
                        Reset Defaults
                      </button>
                    </div>
                  </div>
                </div>

                <div className="saas-card" style={{ height: "fit-content" }}>
                  <h3 style={{ marginTop: 0 }}>Confidence Zone Guide</h3>
                  <div style={{ display: "grid", gap: "0.6rem", fontSize: "0.82rem" }}>
                    <div style={{ padding: "0.65rem", borderRadius: 8, background: "rgba(239,68,68,0.1)", borderLeft: "4px solid #EF4444" }}>
                      <strong>&lt; {ctrlTh}% — Escalate to Human</strong>
                      <div style={{ color: "var(--muted)" }}>Ticket routes directly to the Admin Escalation Inbox for review.</div>
                    </div>
                    <div style={{ padding: "0.65rem", borderRadius: 8, background: "rgba(245,158,11,0.1)", borderLeft: "4px solid #F59E0B" }}>
                      <strong>{ctrlTh}% – 75% — Auto-Reply (Monitor)</strong>
                      <div style={{ color: "var(--muted)" }}>AI responds automatically; customer can flag &ldquo;Not helpful&rdquo; to escalate.</div>
                    </div>
                    <div style={{ padding: "0.65rem", borderRadius: 8, background: "rgba(13,148,136,0.1)", borderLeft: "4px solid #0D9488" }}>
                      <strong>&gt; 75% — Confident Auto-Reply</strong>
                      <div style={{ color: "var(--muted)" }}>High-confidence intent match grounded in Top-3 FAQs.</div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {studioTab === "prompts" && (
              <div className="grid-2">
                <div className="saas-card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem", flexWrap: "wrap", gap: "0.4rem" }}>
                    <h3 style={{ margin: 0 }}>RAG Prompt Editor</h3>
                    <span style={{ fontSize: "0.76rem", color: "var(--muted)" }}>{promptDraft.length} chars &bull; {promptDraft.trim() ? promptDraft.trim().split(/\s+/).length : 0} words</span>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", marginBottom: "0.55rem" }}>
                    {["{ticket}", "{intent}", "{faqs}"].map((ph) => {
                      const ok = promptDraft.includes(ph);
                      return (
                        <span key={ph} className={`badge ${ok ? "badge-teal" : "badge-red"}`}>
                          {ok ? "✓" : "✗"} {ph}
                        </span>
                      );
                    })}
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", marginBottom: "0.55rem" }}>
                    <button type="button" className="btn" style={{ padding: "2px 8px", fontSize: "0.74rem" }} onClick={() => setPromptDraft((p) => p + "\nKeep the tone warm, empathetic, and concise.")}>+ Empathetic Tone</button>
                    <button type="button" className="btn" style={{ padding: "2px 8px", fontSize: "0.74rem" }} onClick={() => setPromptDraft((p) => p + "\nFormat actionable steps as short bullet points.")}>+ Bullet Steps</button>
                    <button type="button" className="btn" style={{ padding: "2px 8px", fontSize: "0.74rem" }} onClick={() => setPromptDraft((p) => p + "\nDo not invent policies outside the FAQ context.")}>+ Strict Grounding</button>
                  </div>
                  {promptWarn && <div className="badge badge-amber" style={{ display: "block", padding: "0.5rem", marginBottom: "0.65rem", borderRadius: 8 }}>{promptWarn}</div>}
                  <textarea className="input" rows={8} value={promptDraft} onChange={(e) => setPromptDraft(e.target.value)} style={{ fontFamily: "monospace", fontSize: "0.78rem", marginBottom: "0.65rem" }} />
                  <input className="input" value={promptNote} onChange={(e) => setPromptNote(e.target.value)} placeholder="Version note..." style={{ marginBottom: "0.5rem" }} />
                  <input className="input" value={sampleTicket} onChange={(e) => setSampleTicket(e.target.value)} placeholder="Sample ticket for testing..." style={{ marginBottom: "0.65rem" }} />
                  <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                    <button
                      className="btn"
                      onClick={async () => {
                        try {
                          const r = await api("/api/admin/studio/prompt", {
                            method: "POST",
                            body: JSON.stringify({ template: promptDraft, sample_ticket: sampleTicket, action: "test" }),
                          });
                          setPromptWarn(r.warning);
                          setPromptTestRes(r.test_result);
                        } catch (e) { setAdminNotice(e.message); }
                      }}
                    >
                      Test
                    </button>
                    <button
                      className="btn btn-admin"
                      onClick={async () => {
                        try {
                          const r = await api("/api/admin/studio/prompt", {
                            method: "POST",
                            body: JSON.stringify({ template: promptDraft, note: promptNote, action: "publish" }),
                          });
                          setPromptWarn(r.warning);
                          setStudioData((s) => ({ ...s, prompt_versions: r.prompt_versions }));
                          setAdminNotice(`Published v${r.version}.`);
                        } catch (e) { setAdminNotice(e.message); }
                      }}
                    >
                      Publish
                    </button>
                    <button
                      className="btn"
                      onClick={async () => {
                        const r = await api("/api/admin/studio/prompt", { method: "POST", body: JSON.stringify({ action: "reset" }) });
                        setStudioData((s) => ({ ...s, prompt_versions: r.prompt_versions }));
                        setAdminNotice("Reset to default prompt.");
                      }}
                    >
                      Reset Default
                    </button>
                  </div>
                  {promptTestRes && <div className="saas-card" style={{ marginTop: "0.8rem", background: "var(--card-2)" }}><strong>Test Reply:</strong> {promptTestRes.reply}</div>}
                </div>

                <div className="saas-card">
                  <h3 style={{ marginTop: 0 }}>Version History</h3>
                  {studioData.prompt_versions.map((pv) => (
                    <div key={pv.version} style={{ padding: "0.55rem", border: "1px solid var(--border)", borderRadius: 8, marginBottom: "0.45rem", fontSize: "0.8rem" }}>
                      <div style={{ display: "flex", justifyContent: "space-between" }}>
                        <strong>v{pv.version}</strong>
                        {pv.is_active ? (
                          <span className="badge badge-indigo">Active</span>
                        ) : (
                          <button
                            className="btn"
                            style={{ padding: "2px 8px", fontSize: "0.72rem" }}
                            onClick={async () => {
                              const r = await api("/api/admin/studio/prompt/rollback", { method: "POST", body: JSON.stringify({ version: pv.version }) });
                              setStudioData((s) => ({ ...s, prompt_versions: r.prompt_versions }));
                              setAdminNotice(`Rolled back to v${pv.version}.`);
                            }}
                          >
                            Rollback
                          </button>
                        )}
                      </div>
                      <div>{pv.note}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {studioTab === "playground" && (
              <div className="saas-card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
                  <h3 style={{ margin: 0 }}>Pipeline Playground</h3>
                  <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Test any query step-by-step with optional overrides</span>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", marginBottom: "0.65rem", flexWrap: "wrap" }}>
                  {Object.entries(studioData.presets || {}).map(([k, p]) => (
                    <button key={k} className="btn" onClick={() => setPlayInput(p.text)}>{p.label}</button>
                  ))}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "0.5rem", marginBottom: "0.65rem" }}>
                  <select className="input" value={playRetOverride} onChange={(e) => setPlayRetOverride(e.target.value)}>
                    <option value="global">Retriever: Global ({ctrlRet.toUpperCase()})</option>
                    <option value="tfidf">Override: TF-IDF</option>
                    <option value="embed">Override: Embeddings</option>
                  </select>
                  <select className="input" value={playGemOverride} onChange={(e) => setPlayGemOverride(e.target.value)}>
                    <option value="global">Gemini: Global ({ctrlGem ? "On" : "Off"})</option>
                    <option value="on">Override: Gemini On</option>
                    <option value="off">Override: FAQ Fallback Only</option>
                  </select>
                  <input
                    className="input"
                    type="number"
                    min="5"
                    max="95"
                    placeholder={`Threshold % (Global ${ctrlTh}%)`}
                    value={playThOverride}
                    onChange={(e) => setPlayThOverride(e.target.value)}
                  />
                </div>
                <textarea className="input" rows={3} value={playInput} onChange={(e) => setPlayInput(e.target.value)} placeholder="Type any ticket (e.g. include an email or phone number to test PII masking)..." style={{ marginBottom: "0.65rem" }} />
                {playErr && <div className="badge badge-red" style={{ display: "block", padding: "0.5rem", marginBottom: "0.65rem", borderRadius: 8 }}>{playErr}</div>}
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                  <button
                    className="btn btn-admin"
                    disabled={playLoading}
                    onClick={async () => {
                      setPlayErr(null);
                      setPlayLoading(true);
                      try {
                        const payload = { raw_text: playInput };
                        if (playRetOverride !== "global") payload.retriever = playRetOverride;
                        if (playGemOverride !== "global") payload.use_gemini = playGemOverride === "on";
                        if (playThOverride !== "") payload.threshold_pct = Number(playThOverride);
                        const r = await api("/api/admin/studio/playground", {
                          method: "POST",
                          body: JSON.stringify(payload),
                        });
                        setPlayTrace(r.trace);
                      } catch (e) {
                        setPlayErr(e.message || "Failed to run playground trace.");
                      } finally {
                        setPlayLoading(false);
                      }
                    }}
                  >
                    {playLoading ? "Running Trace..." : "Run Trace"}
                  </button>
                  {playTrace && <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Latency: {playTrace.latency_ms} ms &bull; Retriever: {String(playTrace.retriever || ctrlRet).toUpperCase()}</span>}
                </div>

                {playTrace && (
                  <div style={{ marginTop: "1rem", fontSize: "0.84rem", display: "grid", gap: "0.75rem" }}>
                    {playTrace.error && <div className="badge badge-amber" style={{ padding: "0.45rem", borderRadius: 8 }}>Note: {playTrace.error}</div>}
                    <div className="grid-2">
                      <div style={{ padding: "0.75rem", background: "var(--card-2)", borderRadius: 8, border: "1px solid var(--border)" }}>
                        <div className="kpi-label">1. PII Masked</div>
                        <div>{playTrace.masked_text || "(empty)"}</div>
                      </div>
                      <div style={{ padding: "0.75rem", background: "var(--card-2)", borderRadius: 8, border: "1px solid var(--border)" }}>
                        <div className="kpi-label">2. Cleaned Tokens</div>
                        <div>{playTrace.cleaned_text || "(empty)"}</div>
                      </div>
                    </div>

                    <div style={{ padding: "0.75rem", background: "var(--card-2)", borderRadius: 8, border: "1px solid var(--border)", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
                      <div>
                        <div className="kpi-label">3. Intent Classification</div>
                        <strong>{playTrace.intent || "other"}</strong> &bull; Confidence: <strong>{((playTrace.confidence || 0) * 100).toFixed(1)}%</strong>
                      </div>
                      <span className={`badge ${playTrace.escalate ? "badge-red" : "badge-teal"}`}>
                        {playTrace.escalate ? "Escalates to Human" : "Auto-Replied"}
                      </span>
                    </div>

                    <div style={{ padding: "0.75rem", background: "var(--card-2)", borderRadius: 8, border: "1px solid var(--border)" }}>
                      <div className="kpi-label" style={{ marginBottom: "0.4rem" }}>4. Top-3 Retrieved FAQs</div>
                      {(playTrace.faqs || []).length === 0 ? (
                        <div style={{ color: "var(--muted)" }}>No FAQs retrieved.</div>
                      ) : (
                        (playTrace.faqs || []).map((f) => (
                          <div key={f.faq_id} style={{ padding: "0.45rem 0", borderBottom: "1px solid var(--border)" }}>
                            <div style={{ display: "flex", justifyContent: "space-between" }}>
                              <strong>#{f.faq_id} {f.question}</strong>
                              <span className="badge badge-indigo">Score: {(f.score * 100).toFixed(1)}%</span>
                            </div>
                            <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{f.answer}</div>
                          </div>
                        ))
                      )}
                    </div>

                    <div style={{ padding: "0.75rem", background: "var(--card-2)", borderRadius: 8, border: "1px solid var(--border)" }}>
                      <div className="kpi-label" style={{ marginBottom: "0.25rem" }}>5. Generated Reply ({playTrace.used_gemini ? "Gemini RAG" : "Fallback / Escalation"})</div>
                      <div>{playTrace.reply}</div>
                    </div>

                    <details style={{ fontSize: "0.78rem" }}>
                      <summary style={{ cursor: "pointer", color: "var(--muted)" }}>View Final RAG Prompt Sent to Model</summary>
                      <pre style={{ whiteSpace: "pre-wrap", background: "var(--card-2)", padding: "0.7rem", borderRadius: 8, marginTop: "0.4rem" }}>{playTrace.final_prompt}</pre>
                    </details>
                  </div>
                )}
              </div>
            )}

            {studioTab === "models" && studioData.eval_results && (
              <div style={{ display: "grid", gap: "1rem" }}>
                <div className="grid-2">
                  <div className="saas-card">
                    <h3 style={{ marginTop: 0 }}>Classifier Comparison (Best: {studioData.eval_results.best_model_name})</h3>
                    <table>
                      <thead><tr><th>Model</th><th>Accuracy</th><th>Macro-F1</th><th>Weighted-F1</th></tr></thead>
                      <tbody>
                        {studioData.eval_results.model_comparison.map((r) => (
                          <tr key={r.Model}>
                            <td><strong>{r.Model}</strong> {r.Model === studioData.eval_results.best_model_name && <span className="badge badge-teal">Best</span>}</td>
                            <td>{(r.Accuracy * 100).toFixed(2)}%</td>
                            <td>{(r["Macro-F1"] * 100).toFixed(2)}%</td>
                            <td>{(r["Weighted-F1"] * 100).toFixed(2)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="saas-card">
                    <h3 style={{ marginTop: 0 }}>FAQ Retrieval Hit Rates ({studioData.eval_results.retrieval_test_count} queries)</h3>
                    <table>
                      <thead><tr><th>Retriever</th><th>Top-1 Hit Rate</th><th>Top-3 Hit Rate</th></tr></thead>
                      <tbody>
                        {(studioData.eval_results.retrieval_comparison || []).map((r) => (
                          <tr key={r.Retriever}>
                            <td><strong>{r.Retriever}</strong></td>
                            <td>{(r["Top-1 Hit Rate"] * 100).toFixed(2)}%</td>
                            <td>{(r["Top-3 Hit Rate"] * 100).toFixed(2)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {studioData.eval_results.classification_report && (
                  <div className="saas-card" style={{ overflowX: "auto" }}>
                    <h3 style={{ marginTop: 0 }}>Per-Intent Classification Report ({studioData.eval_results.total_test} test tickets)</h3>
                    <table>
                      <thead><tr><th>Intent</th><th>Precision</th><th>Recall</th><th>F1-Score</th><th>Support</th></tr></thead>
                      <tbody>
                        {Object.entries(studioData.eval_results.classification_report)
                          .filter(([k]) => !["accuracy", "macro avg", "weighted avg"].includes(k))
                          .map(([intent, metrics]) => (
                            <tr key={intent}>
                              <td><strong>{intent}</strong></td>
                              <td>{(metrics.precision * 100).toFixed(2)}%</td>
                              <td>{(metrics.recall * 100).toFixed(2)}%</td>
                              <td>{(metrics["f1-score"] * 100).toFixed(2)}%</td>
                              <td>{metrics.support}</td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {/* 14. ADMIN AUDIT LOG */}
        {route === "/admin/audit" && isAdmin && (
          <div className="saas-card" style={{ overflowX: "auto" }}>
            <h2 style={{ marginTop: 0 }}>Audit Log</h2>
            <table>
              <thead><tr><th>Timestamp</th><th>User</th><th>Action</th><th>Detail</th></tr></thead>
              <tbody>
                {auditLogs.map((l) => (
                  <tr key={l.id}><td>{l.at}</td><td>{l.user}</td><td><span className="badge badge-indigo">{l.action}</span></td><td>{l.detail}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>

      <footer className="footer">
        <div className="footer-inner">
          <span><strong>ReelDesk</strong> &bull; Support Desk Agent</span>
          <span>Demo only. Do not enter real personal data.</span>
        </div>
      </footer>
    </div>
  );
}
