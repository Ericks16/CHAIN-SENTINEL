/** Mirrors backend/app/schemas. `null` always means "not provided by the data source". */

export interface PriceChanges {
  m5: number | null;
  h1: number | null;
  h6: number | null;
  h24: number | null;
}

export interface TokenMarket {
  price_usd: number | null;
  fdv_usd: number | null;
  market_cap_usd: number | null;
  volume_24h_usd: number | null;
  total_reserve_usd: number | null;
  price_change_pct: PriceChanges;
  last_trade_at: string | null;
}

export interface Transactions24h {
  buys: number | null;
  sells: number | null;
  buyers: number | null;
  sellers: number | null;
}

export type TokenRole = "base" | "quote";

export interface PoolSummary {
  address: string;
  name: string | null;
  /** Pool-level stats describe the base token; if the token is the quote asset they are not its own. */
  token_role: TokenRole | null;
  liquidity_usd: number | null;
  volume_24h_usd: number | null;
  transactions_24h: Transactions24h;
  created_at: string | null;
}

export interface TokenHolders {
  count: number | null;
  top_10_pct: number | null;
  pct_11_to_20: number | null;
  pct_21_to_40: number | null;
  rest_pct: number | null;
  last_updated: string | null;
}

export interface TokenSecurity {
  mint_authority: string | null;
  freeze_authority: string | null;
  is_honeypot: string | null;
}

export interface TokenProfile {
  address: string;
  network: string;
  name: string | null;
  symbol: string | null;
  decimals: number | null;
  image_url: string | null;
  coingecko_coin_id: string | null;
  description: string | null;
  websites: string[];
  twitter_handle: string | null;
  telegram_handle: string | null;
  discord_url: string | null;
  categories: string[];
  gt_score: number | null;
  gt_verified: boolean | null;
}

export interface DataSourceStatus {
  endpoint: string;
  available: boolean;
  note: string | null;
}

export type SignalStatus = "ok" | "caution" | "risk" | "unknown";

export interface Evidence {
  id: string;
  label: string;
  source: string;
  endpoint: string;
  field: string;
  value: string | number | boolean | null;
  fetched_at: string;
}

export interface Signal {
  id: string;
  title: string;
  status: SignalStatus;
  detail: string;
  rule: string;
  evidence_ids: string[];
}

export type RiskLevel = "low" | "moderate" | "elevated" | "high" | "insufficient_data";

export interface RiskContribution {
  signal_id: string;
  weight: number;
  status: SignalStatus;
  points: number;
}

export interface RiskIndex {
  score: number | null;
  level: RiskLevel;
  coverage_pct: number;
  contributions: RiskContribution[];
  method: string;
}

export interface TokenAnalysis {
  profile: TokenProfile;
  market: TokenMarket;
  top_pool: PoolSummary | null;
  pool_count: number;
  holders: TokenHolders | null;
  security: TokenSecurity | null;
  sources: DataSourceStatus[];
  signals: Signal[];
  evidence: Evidence[];
  risk_index: RiskIndex | null;
  fetched_at: string;
}

export type AgentStatus = "completed" | "partial" | "not_configured" | "failed";
export type AgentName = "security_analyst" | "market_analyst";

export interface Finding {
  id: string;
  agent: AgentName;
  claim: string;
  evidence_ids: string[];
  confidence: "low" | "medium" | "high";
  audit: { status: "verified" | "rejected"; reasons: string[] };
}

export interface InvestigationReport {
  address: string;
  agent_status: AgentStatus;
  status_message: string | null;
  summary: string;
  summary_source: "llm" | "deterministic";
  findings: Finding[];
  rejected_findings: Finding[];
  risk_index: RiskIndex | null;
  model: string | null;
  generated_at: string;
  saved_report_id: string | null;
}

// ---------------------------------------------------------------------- accounts

export interface Challenge {
  nonce: string;
  message: string;
  expires_at: string;
}

export interface Me {
  address: string;
}

export interface WatchlistItem {
  token_address: string;
  symbol: string | null;
  name: string | null;
  image_url: string | null;
  added_at: string;
  last_risk_score: number | null;
  last_risk_level: RiskLevel | null;
  last_signal_statuses: Record<string, string>;
  last_checked_at: string | null;
}

export interface Alert {
  id: string;
  token_address: string;
  symbol: string | null;
  kind: "risk_level_changed" | "signal_changed";
  message: string;
  created_at: string;
  read: boolean;
}

export interface AlertsSummary {
  alerts: Alert[];
  unread: number;
}

export interface RefreshResult {
  checked: number;
  alerts_created: number;
  failed: string[];
}

export interface ReportSummary {
  id: string;
  token_address: string;
  symbol: string | null;
  name: string | null;
  risk_score: number | null;
  risk_level: RiskLevel | null;
  agent_status: string;
  created_at: string;
}

export interface ReportRecord {
  summary: ReportSummary;
  analysis: TokenAnalysis;
  report: InvestigationReport;
}

export type Timeframe = "day" | "hour" | "minute";

export interface Candle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface OhlcvSeries {
  pool_address: string;
  pool_name: string | null;
  token_role: TokenRole | null;
  timeframe: Timeframe;
  aggregate: number;
  candles: Candle[];
}

export type ServiceState = "operational" | "degraded" | "not_configured" | "unreachable";

export interface ServiceStatus {
  name: string;
  state: ServiceState;
  detail: string | null;
}

export interface SystemStatus {
  services: ServiceStatus[];
}

export interface ApiErrorBody {
  error: { code: string; message: string };
}
