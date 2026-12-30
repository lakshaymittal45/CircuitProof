export type Bounds = {
  minimum_load_pct: number;
  maximum_load_pct: number;
  voltage_delta_pu: number;
  samples: number;
};
export interface Sample {
  load_pct: number;
  voltage_delta_pu: number;
  scenario_hash: string;
  outcome: "VIOLATION" | "INCONCLUSIVE" | "NO_VIOLATION_OBSERVED";
  solver_status: string;
  min_pu?: number;
  max_pu?: number;
  tx_pct?: number;
  feeder_pct?: number;
  losses_kw?: number;
  demand_kw?: number;
  violations: {
    rule: string;
    component: string;
    value: number;
    relation: string;
    limit: number;
    unit: string;
    investigate: string;
  }[];
  unknowns: string[];
  trial_note?: string;
  trials?: {
    instruction: string;
    cost_delta: number;
    before_pct: number;
    limit_pct: number;
    after_pct: number | null;
    outcome: Sample["outcome"];
    violations: Sample["violations"];
    unknowns: string[];
    min_pu?: number;
    losses_kw?: number;
  }[];
  measurements: {
    bus_voltages: { bus_id: string; vm_pu: number }[];
    engine_version: string;
    limitations: string[];
  };
}
export interface StudyHeader {
  id: string;
  status: string;
  created_at: string;
  version: number;
  version_id: string;
  current: boolean;
  counts: Record<string, number>;
  error?: string;
}
export interface Study extends StudyHeader {
  config: {
    bounds: Bounds;
    points: unknown[];
    architecture_id: string;
    engine_version: string;
    model_hash: string;
    spec_hash: string;
    limitations: string[];
    assumptions: string[];
  };
  cases: Sample[];
}
export interface Review {
  state: string;
  instruction: string;
  version: number;
  base_version_id: string;
  base_hash: string;
  spec_hash: string;
  before: Sample;
  after?: Sample;
  new_version?: number;
  new_version_id?: string;
  cost_delta?: number;
  reference?: string;
  repeat_id?: string;
  delta?: { id: string; field: string; before: unknown; after: unknown }[];
  invalidated?: string[];
  proofcheck?: Record<string, number>;
  overall_verified?: boolean;
}
export interface Message {
  id: string;
  content: string;
  role: string;
  review?: Review;
}
