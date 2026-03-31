export interface MoleculeRecord {
  id: string;
  cid: number | null;
  name: string;
  canonical_smiles: string;
  inchi?: string | null;
  inchikey?: string | null;
  molecular_formula?: string | null;
  molecular_weight?: number | null;
  properties?: Record<string, any>;
  structures?: any[];
  computed_properties?: any[];
}

export interface MoleculeDetail {
  molecule: MoleculeRecord;
  available_formats: string[];
  calculation_status?: string | null;
}

export interface MoleculeSearchResult {
  query: string;
  total: number;
  limit: number;
  offset: number;
  results: MoleculeRecord[];
  sources_queried: string[];
  cache_hit: boolean;
  elapsed_ms: number;
}
