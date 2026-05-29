// Centralized test IDs
export const HOME = { emergentLink: "home-emergent-link" };

export const AUTH = {
  emailInput: "auth-email-input",
  passwordInput: "auth-password-input",
  nameInput: "auth-name-input",
  submitBtn: "auth-submit-btn",
  toggleBtn: "auth-toggle-btn",
  errorMsg: "auth-error-msg",
};

export const NAV = {
  sidebar: "app-sidebar",
  link: (key) => `nav-link-${key}`,
  logoutBtn: "nav-logout-btn",
  aiToggleBtn: "nav-ai-toggle-btn",
};

export const TICKER = {
  strip: "ticker-strip",
  item: (sym) => `ticker-${sym.toLowerCase()}`,
};

export const DASH = {
  root: "dashboard-root",
  marketWatch: "market-watch-panel",
  positions: "positions-panel",
  pnlCard: "pnl-summary-card",
};

export const OPTION = {
  symbolSelect: "option-symbol-select",
  table: "option-chain-table",
  refreshBtn: "option-refresh-btn",
};

export const SCANNER = {
  tabs: "scanner-tabs",
  runBtn: "scanner-run-btn",
};

export const STRATEGY = {
  newBtn: "strategy-new-btn",
  saveBtn: "strategy-save-btn",
  nameInput: "strategy-name-input",
  symbolSelect: "strategy-symbol-select",
  backtestBtn: (id) => `strategy-backtest-${id}`,
  toggleBtn: (id) => `strategy-toggle-${id}`,
  deleteBtn: (id) => `strategy-delete-${id}`,
};

export const BROKER = {
  connectBtn: (id) => `broker-connect-${id}`,
  apiKeyInput: "broker-api-key-input",
  apiSecretInput: "broker-api-secret-input",
  saveBtn: "broker-save-btn",
};

export const RISK = {
  saveBtn: "risk-save-btn",
  killSwitch: "risk-kill-switch-btn",
};

export const AI = {
  input: "ai-chat-input",
  sendBtn: "ai-chat-send-btn",
  signalBtn: "ai-generate-signal-btn",
  history: "ai-history",
};

export const CHART = {
  container: "chart-container",
  tfButton: (tf) => `chart-tf-${tf}`,
  symbolSelect: "chart-symbol-select",
};

export const ORDER = {
  buyBtn: "order-buy-btn",
  sellBtn: "order-sell-btn",
  qtyInput: "order-qty-input",
  symbolInput: "order-symbol-input",
};
