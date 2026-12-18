export interface ChecklistItem {
  id: string;
  category: string;
  garage_location_es: string;
  parameter_es: string;
  current_value: string;
  recommended_value: string;
  action_es: string;
  mock_apply_value: string;
  setup_path: string[];
  secondary_setup_paths?: string[][];
  status: 'matched' | 'adjust';
  priority: 'critical' | 'high' | 'medium' | 'low' | 'ok';
  reason_es: string;
}

export interface WeatherAlert {
  severity: 'tech_error' | 'tech_guard' | 'bop' | 'oval' | 'rain' | 'hot' | 'cold' | 'wind' | 'altitude' | 'fixed';
  title: string;
  detail: string;
}

export interface FuelPlan {
  estimated_lap_time_s: number;
  lap_time_source_es?: string;
  race_source_es?: string;
  track_length_km?: number;
  fuel_per_lap_liters: number;
  estimated_laps: number;
  total_fuel_needed_liters: number;
  recommended_start_liters: number;
  tank_capacity_liters: number;
  effective_tank_liters?: number;
  max_fuel_pct?: number;
  bop_limited?: boolean;
  needs_pit_stop: boolean;
}

export interface TireTargets {
  is_oval?: boolean;
  min_cold_kpa: number;
  target_hot_min_kpa: number;
  target_hot_max_kpa: number;
  target_hot_min_psi: number;
  target_hot_max_psi: number;
  oval_left_hot_kpa?: [number, number];
  oval_right_hot_kpa?: [number, number];
}

export interface TireCornerTelemetry {
  cold_kpa: number;
  last_hot_kpa: number;
  temps_omi_c: number[];
  raw_starting: string;
}

export interface StoVaultEntry {
  car_path: string;
  track_id: string;
  track_name: string;
  track_temp_c: number;
  is_wet: boolean;
  balance_style: string;
  filename: string;
  saved_at: string;
}

export interface StoStatus {
  auto_inject_enabled: boolean;
  iracing_car_folder: string;
  iracing_folder_exists: boolean;
  has_iracing_current_file: boolean;
  setuponks_subfolder: string;
  injected_files: string[];
  vault_count_for_car: number;
  vault_entries_for_car: StoVaultEntry[];
  last_inject: {
    ok: boolean;
    filename: string;
    game_relative_path: string;
    full_path: string;
    reason: string;
  } | null;
}

export interface IbtReport {
  ok: boolean;
  message?: string;
  filename?: string;
  car_name?: string;
  track_display?: string;
  loaded_setup_name?: string;
  track_temp_c?: number;
  laps_recorded?: number;
  duration_seconds?: number;
  measured_fuel_per_lap_liters?: number;
  detected_symptoms?: string[];
  findings_es?: string[];
}

export interface SavedComboProfile {
  car_id: string;
  car_name?: string;
  raw_car_path: string;
  track_id: string;
  track_name?: string;
  balance_style: 'safe' | 'balanced' | 'esports' | 'agile';
  kerb_absorption: 'soft' | 'normal' | 'stiff';
  brake_stability: 'high_stability' | 'normal' | 'trail_rotation';
  session_goal: 'qualy' | 'sprint' | 'endurance';
  race_minutes: number;
  use_official_race_duration?: boolean;
  formation_lap: boolean;
  respect_sto_chassis?: boolean;
  active_symptoms: string[];
  saved_track_temp_c: number;
  saved_is_wet: boolean;
  sto_filename: string;
  saved_at: string;
}

export interface SavedComboInfo {
  exists: boolean;
  decision: 'none' | 'pending_choice' | 'loaded_saved' | 'new_adapted';
  profile: SavedComboProfile | null;
}

export interface DriverProfile {
  name: string;
  email: string;
  accepted_terms: boolean;
  accepted_terms_version: string;
  newsletter_opt_in: boolean;
  registered_at: string;
}

export interface UpdateInfo {
  current_version: string;
  latest_version: string;
  latest_tag?: string;
  update_available: boolean;
  release_url: string;
  installer_download_url: string;
  installer_filename: string;
  release_notes: string;
  checked: boolean;
  error: string;
}

export interface AppState {
  session: {
    source: 'iracing_live' | 'simulator';
    connected: boolean;
    force_mock: boolean;
    in_garage: boolean;
    is_fixed_setup: boolean;
    use_imperial_units?: boolean;
    loaded_setup_name: string;
    setup_update_count: number;
    car: {
      car_id: string;
      raw_car_path: string;
      name: string;
      category: string;
      layout: string;
      has_aero: boolean;
      has_abs: boolean;
      has_tc: boolean;
      has_wet_tire_compound: boolean;
      quirks_es: string[];
      local_sto_files: string[];
    };
    track: {
      track_id: string;
      name: string;
      track_type?: string;
      is_oval?: boolean;
      oval_subtype?: string;
      length_km: number;
      altitude_m: number;
      downforce_level: string;
      kerb_severity: string;
      bumpiness: string;
      braking_severity: string;
      loaded_side: string;
      notes_es: string;
    };
    conditions: {
      track_temp_c: number;
      air_temp_c: number;
      wind_speed_kmh: number;
      wind_dir_deg: number;
      humidity_pct: number;
      track_wetness: number;
      track_wetness_label: string;
      precipitation_pct: number;
    };
    telemetry: {
      fuel_level_liters: number;
      measured_fuel_per_lap_liters: number;
      tires: Record<'LeftFront' | 'RightFront' | 'LeftRear' | 'RightRear', TireCornerTelemetry>;
    };
  };
  comfort: {
    balance_style: 'safe' | 'balanced' | 'esports' | 'agile';
    kerb_absorption: 'soft' | 'normal' | 'stiff';
    brake_stability: 'high_stability' | 'normal' | 'trail_rotation';
    session_goal: 'qualy' | 'sprint' | 'endurance';
    race_minutes: number;
    use_official_race_duration?: boolean;
    formation_lap: boolean;
    respect_sto_chassis?: boolean;
    active_symptoms: string[];
  };
  driver_profile: DriverProfile;
  saved_combo: SavedComboInfo;
  update_info: UpdateInfo;
  plan: {
    recommended_base_sto: string;
    tech_inspection_passed?: boolean;
    tech_failures_es?: string[];
    comfort_score: number;
    matched_count: number;
    total_count: number;
    alerts: WeatherAlert[];
    fuel_plan: FuelPlan;
    tire_targets: TireTargets;
    checklist: ChecklistItem[];
    driver_tips_es: string[];
  };
  window: {
    preference: 'auto' | 'dashboard' | 'overlay';
    foreground_process: string;
    real_iracing_focused: boolean;
    simulated_iracing_focus: boolean;
    iracing_focused: boolean;
    target_view: 'dashboard' | 'overlay';
  };
  sto_status: StoStatus;
  telemetry_ibt: {
    local_files: Array<{ filename: string; full_path: string; size_mb: number }>;
    last_report: IbtReport | null;
  };
  note: string;
}

export interface CatalogData {
  cars: Array<{
    car_id: string;
    name: string;
    category: string;
    has_aero: boolean;
    has_abs: boolean;
    has_tc: boolean;
  }>;
  tracks: Array<{
    track_id: string;
    name: string;
    length_km: number;
    downforce_level: string;
    altitude_m: number;
    is_oval?: boolean;
  }>;
  symptoms: Array<{
    id: string;
    label: string;
    phase: string;
    description: string;
  }>;
}

declare global {
  interface Window {
    setuponksDesktop?: {
      isElectron: boolean;
      setOverlayMode: (isOverlay: boolean) => void;
      notifyOverlayClick: () => void;
      minimize?: () => void;
      toggleMaximize?: () => void;
      closeApp?: () => void;
    };
  }
}
