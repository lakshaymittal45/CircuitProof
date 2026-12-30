export type VerificationStatus = "PASS" | "FAIL" | "UNKNOWN" | "NOT_APPLICABLE" | "PENDING";

export interface Project {
  id: string;
  name: string;
  description: string;
  installation_type: string;
  standards_jurisdiction: string;
  frequency_hz: number;
  nominal_voltage_kv: number;
  lv_voltage_kv: number;
  active_architecture_id: string | null;
  active_version_id: string | null;
  spec_hash?: string | null;
  status: string;
  architecture_count: number;
  verification_summary: Record<VerificationStatus, number>;
  latest_simulation_status: string | null;
  latest_optimization: {
    id: string;
    status: string;
    best_architecture_id: string | null;
    objective_value: number | null;
  } | null;
  created_at: string;
  updated_at: string;
}

export interface EngineeringSpecification {
  project_name: string;
  description: string;
  installation_type: string;
  standards_jurisdiction: string;
  frequency_hz: number;
  total_connected_power_kw: number | null;
  max_demand_kw: number;
  demand_factor: number;
  load_power_factor: number;
  critical_load_percent: number;
  load_growth_percent: number;
  mv_voltage_kv: number | null;
  lv_voltage_kv: number;
  sources: {
    utility_voltage_kv: number | null;
    utility_sc_mva: number | null;
    utility_rx_ratio: number | null;
    backup_generator_required: boolean;
    generator_rating_kva: number | null;
    solar_pv_kw: number | null;
    wind_kw?: number | null;
    storage_kind?: string;
    panel_watts?: number;
    initial_soc?: number;
    head_m?: number;
    bess_power_kw: number | null;
    bess_energy_kwh: number | null;
  };
  transformers: {
    transformer_count: number | null;
    selected_kva?: number | null;
    vector_group?: string;
    impedance_percent: number | null;
    max_loading_percent: number;
  };
  feeders: {
    default_feeder_length_m: number | null;
    conductor_material: "Cu" | "Al";
    max_voltage_drop_percent: number;
    max_cable_loading_percent: number;
    derating_factor: number;
  };
  protection: {
    coordination_time_margin_s: number;
  };
  reliability: {
    n_minus_1_required: boolean;
    redundant_source_required: boolean;
  };
  economics: {
    max_budget_usd: number | null;
    cost_priority: string;
  };
  constraints: {
    v_min_pu: number;
    v_max_pu: number;
    max_transformer_loading_percent: number;
    max_cable_loading_percent: number;
    min_power_factor: number;
    max_losses_percent: number | null;
  };
  explicit_assumptions: string[];
  missing_parameters: string[];
  clarification_questions: string[];
}

export interface ElectricalNetwork {
  schema_version: string;
  network_id: string;
  name: string;
  frequency_hz: number;
  architecture_type: string;
  version: number;
  buses: any[];
  grid_sources: any[];
  generators: any[];
  transformers: any[];
  cables: any[];
  lines: any[];
  loads: any[];
  static_generators: any[];
  battery_storages: any[];
  shunt_capacitors: any[];
  switches: any[];
  circuit_breakers: any[];
  protection_relays: any[];
  assumptions: string[];
}

export interface ArchitectureCandidate {
  id: string;
  project_id: string;
  model_version_id: string;
  version_number: number;
  model_hash: string;
  name: string;
  topology_type: string;
  feasibility_status: string;
  estimated_capex_usd: number;
  assumptions: string[];
  limitations: string[];
  rejection_reason: string | null;
  is_selected: boolean;
  equipment_inventory: any[];
  network: ElectricalNetwork;
  created_at: string;
}

export interface VerificationEvidenceRecord {
  db_id?: string;
  evidence_id: string;
  requirement_id: string;
  rule_code: string;
  category: string;
  title?: string;
  standard_reference?: string;
  mathematical_condition?: string;
  input_model_hash: string;
  input_parameters: Record<string, any>;
  calculation_engine: string;
  engine_version: string;
  calculated_value: string | null;
  units: string | null;
  acceptance_threshold: string | null;
  tolerance: string | null;
  numerical_margin: number | null;
  status: VerificationStatus;
  explanation: string;
  limitations: string[];
  evidence_hash: string;
}
