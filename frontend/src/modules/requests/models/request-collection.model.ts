export type RequestCollectionState =
  | 'available'
  | 'disabled'
  | 'missing'
  | 'inaccessible'
  | 'empty';

export interface RequestCollectionMetadata {
  availability: {
    state: RequestCollectionState;
    message: string;
  };
  coverage_start: string | null;
  coverage_end: string | null;
  events_loaded: number;
  truncated: boolean;
}
