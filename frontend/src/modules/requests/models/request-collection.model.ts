export type RequestCollectionState =
  | 'available'
  | 'disabled'
  | 'not_configured'
  | 'missing'
  | 'inaccessible'
  | 'empty';

export interface RequestCollectionMetadata {
  availability: {
    state: RequestCollectionState;
    message: string;
  };
  telemetry_status: 'active' | 'disabled' | 'unavailable' | 'not_configured';
  source_exists: boolean | null;
  source_readable: boolean | null;
  coverage_start: string | null;
  coverage_end: string | null;
  last_ingest_at: string | null;
  events_loaded: number;
  truncated: boolean;
}
