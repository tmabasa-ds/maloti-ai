/** Shape of record.json (schema maloti.record/1), as written by the Python engine. */
export type CheckState = "pass" | "inconclusive" | "worse" | "unavailable";
export type Interval = [number, number];

export interface ModelMetrics {
  brier: number;
  roc_auc: number;
  skill_vs_reference?: number;
  skill_95pct?: Interval;
}

export interface Check {
  id: "vs_reference" | "vs_weather_only" | "unseen_vs_weather_only";
  label: string;
  unit: string;
  interval: Interval | null;
  state: CheckState;
}

export interface Verdict {
  status: "supported" | "not_supported" | "inconclusive" | "underpowered";
  plain: string;
  checks: Check[];
  context: { terrain_vs_site_effects: Interval | null };
}

export interface SkillRow {
  skill_vs_reference?: number;
  skill_95pct?: Interval;
}

export interface StageResult {
  synthetic: boolean;
  stage: string;
  role: string;
  train_years: number[];
  test_year: number;
  events_test: number;
  reference: string;
  candidate: string;
  secondary: string[];
  controls: string[];
  holdout_status: string;
  metrics: Record<string, ModelMetrics>;
  unseen_site: { status: string; buffer_km?: number; held_out_sites?: number; models?: Record<string, SkillRow> };
  ifs_cycle_split: Record<string, { n: number; events: number; skill: number | null }>;
  reliability: { model: string; mean_p: number; event_rate: number; n: number }[];
  verdict: Verdict;
}

export interface Stage {
  name: string;
  role: "primary" | "robustness";
  train_years: number[];
  test_year: number;
  state: "sealed" | "opened" | "errored";
  result: StageResult | null;
}

export interface BlockedCv {
  status: string;
  held_out_sites?: number;
  gap_days?: number;
  models?: Record<string, SkillRow>;
}

export interface Development {
  power: { min_events: number; events: number; ok: boolean };
  blocked_cv: BlockedCv;
}

export interface Site {
  site_id: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  development_events: number | null;
  rows: number | null;
}

export interface BinRow {
  forecast_snowfall_bin: string;
  rows: number;
  eligible_share: number | null;
}

export interface Attestation {
  value: string;
  note?: string;
}

export interface MalotiRecord {
  schema: "maloti.record/1";
  maloti_version: string;
  generated_utc: string;
  synthetic: boolean;
  protocol: { version: string; sha256: string; question: string; decision_rule: { otherwise?: string } };
  lock: { state: "valid" | "invalid" | "none"; frozen_utc?: string; code_sha256?: string; input_sha256?: Record<string, string> };
  attestations: Record<string, Attestation | null>;
  required_attestations: string[];
  development: Development | null;
  stages: Stage[];
  audit: { forecast_snowfall?: BinRow[] };
  sites: Site[];
  ledger: { event: string; stage: string; utc: string }[];
}
