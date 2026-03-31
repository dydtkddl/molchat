export interface DrugLikenessResult {
  rule_name: string;
  passed: boolean;
  violations: string[];
  details: string;
}

export interface GHSSafety {
  signal_word: string | null;
  pictograms: string[];
  pictogram_urls: string[];
  h_statements: string[];
  p_statements: string[];
  ld50: string | null;
}

export interface SimilarMolecule {
  cid: number;
  name: string;
  similarity: number;
  molecular_formula: string;
  thumbnail_url: string;
}

export interface MoleculeCardData {
  id: string;
  cid: number | null;
  name: string;
  iupac_name: string | null;
  synonyms: string[];
  canonical_smiles: string;
  inchi: string | null;
  inchikey: string | null;
  image_url: string | null;
  molecular_formula: string | null;
  molecular_weight: number | null;
  xlogp: number | null;
  tpsa: number | null;
  hbond_donor: number | null;
  hbond_acceptor: number | null;
  rotatable_bonds: number | null;
  heavy_atom_count: number | null;
  complexity: number | null;
  exact_mass: string | null;
  charge: number | null;
  drug_likeness: DrugLikenessResult[];
  ghs_safety: GHSSafety | null;
  similar_molecules: SimilarMolecule[];
  ai_summary: string | null;
  source: string | null;
  source_url: string | null;
  elapsed_ms: number;
  cached: boolean;
}
