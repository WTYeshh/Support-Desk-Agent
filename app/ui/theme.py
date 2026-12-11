"""ReelDesk Design System: palette, typography, components, and motion CSS."""

import streamlit as st

BRAND_NAME = "ReelDesk"
BRAND_TAGLINE = "Cinema Ticketing & AI Support Desk"

LOGO_SVG = """
<svg width="36" height="36" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="ReelDesk logo">
  <defs>
    <linearGradient id="rdGrad" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#8B5CF6"/>
      <stop offset="100%" stop-color="#FF6B6B"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="32" height="32" rx="10" fill="url(#rdGrad)"/>
  <path d="M10 13.5C10 12.1193 11.1193 11 12.5 11H23.5C24.8807 11 26 12.1193 26 13.5V15.5C24.8954 15.5 24 16.3954 24 17.5C24 18.6046 24.8954 19.5 26 19.5V22.5C26 23.8807 24.8807 25 23.5 25H12.5C11.1193 25 10 23.8807 10 22.5V19.5C11.1046 19.5 12 18.6046 12 17.5C12 16.3954 11.1046 15.5 10 15.5V13.5Z" fill="#0A0D14" fill-opacity="0.9"/>
  <circle cx="18" cy="18" r="2.6" fill="url(#rdGrad)"/>
</svg>
""".strip()

THEME_CSS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet">

<style>
:root {
  --rd-bg: #0A0D14;
  --rd-surface: #121722;
  --rd-surface-2: #19202E;
  --rd-glass: rgba(18, 23, 34, 0.72);
  --rd-border: rgba(255, 255, 255, 0.09);
  --rd-text: #F1F5F9;
  --rd-muted: #94A3B8;
  --rd-violet: #8B5CF6;
  --rd-coral: #FF6B6B;
  --rd-teal: #14B8A6;
  --rd-amber: #F59E0B;
  --rd-red: #EF4444;
  --rd-green: #22C55E;
  --rd-grad: linear-gradient(135deg, #8B5CF6 0%, #FF6B6B 100%);
  --rd-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}

html, body, [class*="css"], .stApp {
  background-color: var(--rd-bg) !important;
  color: var(--rd-text) !important;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

h1, h2, h3, h4, .rd-display {
  font-family: 'Space Grotesk', sans-serif !important;
  letter-spacing: -0.025em !important;
  color: var(--rd-text) !important;
}

@keyframes rdFadeSlide {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}

@keyframes rdShimmer {
  0%   { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}

.block-container {
  padding-top: 1.2rem !important;
  padding-bottom: 2.5rem !important;
  max-width: 1240px !important;
  animation: rdFadeSlide 0.28s ease-out;
}

/* Top bar */
.rd-brand-wrap {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.rd-brand-name {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 1.3rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  background: var(--rd-grad);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  line-height: 1.1;
}
.rd-brand-sub {
  font-size: 0.78rem;
  color: var(--rd-muted);
}

/* Hero Banner */
.rd-hero {
  position: relative;
  background:
    radial-gradient(circle at 88% 18%, rgba(255, 107, 107, 0.22), transparent 46%),
    radial-gradient(circle at 12% 85%, rgba(139, 92, 246, 0.26), transparent 50%),
    linear-gradient(135deg, #131926 0%, #191F30 100%);
  border: 1px solid var(--rd-border);
  border-radius: 18px;
  padding: 2rem 2.2rem;
  margin-bottom: 1.4rem;
  box-shadow: var(--rd-shadow);
  overflow: hidden;
}
.rd-hero-eyebrow {
  display: inline-block;
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #C4B5FD;
  background: rgba(139, 92, 246, 0.16);
  border: 1px solid rgba(139, 92, 246, 0.35);
  padding: 0.25rem 0.75rem;
  border-radius: 999px;
  margin-bottom: 0.85rem;
}
.rd-hero-title {
  font-family: 'Space Grotesk', sans-serif;
  font-size: clamp(1.75rem, 3.2vw, 2.55rem);
  font-weight: 700;
  line-height: 1.12;
  letter-spacing: -0.03em;
  margin: 0 0 0.65rem 0;
  color: var(--rd-text);
}
.rd-hero-sub {
  font-size: 1rem;
  color: var(--rd-muted);
  max-width: 680px;
  margin: 0;
  line-height: 1.55;
}

/* Cards & Glass Panels */
.rd-card, .sda-card {
  background: var(--rd-surface);
  border: 1px solid var(--rd-border);
  border-radius: 14px;
  padding: 1.05rem 1.2rem;
  margin-bottom: 0.9rem;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.24);
  transition: transform 0.18s ease, border-color 0.18s ease;
}
.rd-card:hover, .sda-card:hover {
  transform: translateY(-2px);
  border-color: rgba(139, 92, 246, 0.35);
}
.rd-glass {
  background: var(--rd-glass);
  backdrop-filter: blur(12px);
  border: 1px solid var(--rd-border);
  border-radius: 14px;
  padding: 1.1rem 1.25rem;
}
.rd-card-title, .sda-card-title {
  font-size: 0.76rem;
  font-weight: 700;
  color: var(--rd-muted);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  margin-bottom: 0.45rem;
}

/* Connected Horizontal Stepper */
.rd-stepper {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 0.75rem;
  position: relative;
  margin: 0.9rem 0 1.4rem 0;
}
@media (max-width: 1000px) {
  .rd-stepper {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 600px) {
  .rd-stepper {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.rd-step-card {
  background: var(--rd-surface);
  border: 1px solid var(--rd-border);
  border-radius: 14px;
  padding: 1rem 0.85rem;
  text-align: center;
  position: relative;
  transition: transform 0.18s ease, border-color 0.18s ease;
}
.rd-step-card:hover {
  transform: translateY(-2px);
  border-color: rgba(255, 107, 107, 0.4);
}
.rd-step-badge {
  width: 34px;
  height: 34px;
  border-radius: 999px;
  background: var(--rd-grad);
  color: #FFFFFF;
  font-family: 'Space Grotesk', sans-serif;
  font-weight: 700;
  font-size: 0.92rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 0.55rem;
  box-shadow: 0 4px 14px rgba(139, 92, 246, 0.35);
}
.rd-step-icon {
  font-size: 1.15rem;
  margin-bottom: 0.25rem;
}
.rd-step-title {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 0.92rem;
  font-weight: 700;
  color: var(--rd-text);
  margin-bottom: 0.3rem;
}
.rd-step-desc {
  font-size: 0.8rem;
  color: var(--rd-muted);
  line-height: 1.4;
}

/* Status Pills & Chips */
.rd-pill, .sda-intent-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.24rem 0.72rem;
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 600;
}
.rd-pill-teal {
  background: rgba(20, 184, 166, 0.15);
  color: #5EEAD4;
  border: 1px solid rgba(20, 184, 166, 0.4);
}
.rd-pill-red {
  background: rgba(239, 68, 68, 0.15);
  color: #FCA5A5;
  border: 1px solid rgba(239, 68, 68, 0.4);
}
.rd-pill-green {
  background: rgba(34, 197, 94, 0.15);
  color: #86EFAC;
  border: 1px solid rgba(34, 197, 94, 0.4);
}
.rd-pill-amber {
  background: rgba(245, 158, 11, 0.15);
  color: #FCD34D;
  border: 1px solid rgba(245, 158, 11, 0.4);
}
.sda-intent-pill {
  background: rgba(139, 92, 246, 0.16);
  color: #C4B5FD;
  border: 1px solid rgba(139, 92, 246, 0.42);
}

/* Buttons */
[data-testid="stBaseButton-primary"] {
  background: var(--rd-grad) !important;
  border: none !important;
  color: #FFFFFF !important;
  border-radius: 999px !important;
  font-weight: 600 !important;
  box-shadow: 0 4px 16px rgba(139, 92, 246, 0.32) !important;
  transition: transform 0.15s ease, box-shadow 0.15s ease !important;
}
[data-testid="stBaseButton-primary"]:hover {
  transform: translateY(-1px) !important;
  box-shadow: 0 6px 22px rgba(255, 107, 107, 0.38) !important;
}
[data-testid="stBaseButton-secondary"] {
  background: var(--rd-surface-2) !important;
  border: 1px solid var(--rd-border) !important;
  color: var(--rd-text) !important;
  border-radius: 999px !important;
}
[data-testid="stBaseButton-secondary"]:hover {
  border-color: rgba(139, 92, 246, 0.5) !important;
}

/* Inputs & Textareas with focus glow */
textarea, input[type="text"], input[type="password"], [data-baseweb="select"] > div {
  background-color: var(--rd-surface) !important;
  border-color: var(--rd-border) !important;
  border-radius: 10px !important;
  color: var(--rd-text) !important;
}
textarea:focus, input:focus {
  border-color: var(--rd-violet) !important;
  box-shadow: 0 0 0 2px rgba(139, 92, 246, 0.25) !important;
}

/* Sidebar Cards */
[data-testid="stSidebar"] {
  background-color: #0D111A !important;
  border-right: 1px solid var(--rd-border) !important;
}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {
  background-color: var(--rd-surface) !important;
  border: 1px solid var(--rd-border) !important;
  border-radius: 12px !important;
  padding: 0.75rem 0.85rem !important;
  margin-bottom: 0.65rem !important;
}
.sda-side-heading {
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--rd-muted);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  margin-bottom: 0.35rem;
}
.sda-zone-legend {
  font-size: 0.79rem;
  color: var(--rd-muted);
  line-height: 1.55;
  margin-top: 0.35rem;
}
.sda-status-row {
  display: flex;
  justify-content: space-between;
  font-size: 0.78rem;
  color: var(--rd-muted);
  padding-top: 0.4rem;
  border-top: 1px solid var(--rd-border);
  margin-top: 0.45rem;
}

/* Skeleton shimmer */
.rd-skeleton {
  height: 16px;
  border-radius: 8px;
  background: linear-gradient(90deg, #121722 25%, #1E2636 50%, #121722 75%);
  background-size: 200% 100%;
  animation: rdShimmer 1.4s infinite;
}

/* Footer */
.rd-footer {
  margin-top: 2.5rem;
  padding-top: 1rem;
  border-top: 1px solid var(--rd-border);
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
  font-size: 0.8rem;
  color: var(--rd-muted);
}
</style>
"""


def inject_theme() -> None:
    """Inject Google Fonts and ReelDesk CSS once per page render."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)
