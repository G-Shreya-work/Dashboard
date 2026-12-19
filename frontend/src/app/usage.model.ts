export interface UsageSummary {
  requests: number;
  errors: number;
  error_rate: number | null;
  avg_p95_ms: number | null;
  cost_usd: number;
  record_count: number;
  p95_record_count: number;
  cost_record_count: number;
}

export interface ServiceUsage extends UsageSummary {
  service: string;
  trend: {
    worsening: boolean;
    comparison_available: boolean;
    baseline_p95_ms?: number;
    recent_p95_ms?: number;
    baseline_error_rate?: number;
    recent_error_rate?: number;
  };
}

export interface UsageRecord {
  date: string | null;
  service: string | null;
  service_original: string | null;
  region: string | null;
  requests: number | null;
  errors: number | null;
  p95_ms: number | null;
  cost_usd: number | null;
  quality_flags: string[];
  included_in_rollups: boolean;
}

export interface DataWarning {
  code: string;
  count: number;
  message: string;
}

export interface UsageDashboard {
  summary: UsageSummary;
  services: ServiceUsage[];
  records: UsageRecord[];
  warnings: DataWarning[];
  source_record_count: number;
  rollup_record_count: number;
}