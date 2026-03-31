"use client";
import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft, Download, ExternalLink, Copy, Check,
  Loader2, FileText, Database
} from "lucide-react";
import Header from "@/components/common/Header";
import Viewer3D from "@/components/molecule/Viewer3D";
import PropertyTable from "@/components/molecule/PropertyTable";
import { api, type DetailResponse, type StructureInfo } from "@/lib/api";
import { getApiBase } from "@/lib/runtime-config";

const FORMAT_LABELS: Record<string, string> = {
  sdf: "SDF (V2000)", xyz: "XYZ", mol: "MOL", pdb: "PDB",
};
const METHOD_LABELS: Record<string, { label: string; color: string }> = {
  "pubchem-3d": { label: "PubChem 3D Conformer", color: "bg-blue-100 text-blue-700" },
  "conforge":   { label: "CONFORGE (CDPKit)", color: "bg-purple-100 text-purple-700" },
  "rdkit":      { label: "RDKit ETKDGv3 + MMFF94", color: "bg-green-100 text-green-700" },
  "rdkit-uff":  { label: "RDKit ETKDGv3 + UFF", color: "bg-green-100 text-green-700" },
  "xtb-gfn2":   { label: "xTB GFN2-xTB Optimized", color: "bg-cyan-100 text-cyan-700" },
};

export default function MoleculeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();

  const [detail, setDetail] = useState<DetailResponse | null>(null);
  const [structures, setStructures] = useState<StructureInfo[]>([]);
  const [sdfData, setSdfData] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [sdfLoading, setSdfLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState<string | null>(null);
  const [selectedMethod, setSelectedMethod] = useState<string>("");
  const [viewerStyle, setViewerStyle] = useState<"stick" | "ballAndStick" | "sphere">("stick");

  // Fetch detail FIRST (triggers enrich), THEN fetch structures & SDF
  useEffect(() => {
    if (!id) return;
    let cancelled = false;

    (async () => {
      setLoading(true);
      setError("");
      try {
        // Step 1: Get detail (this triggers _enrich_l1 on backend)
        const det = await api.getMoleculeDetail(id);
        if (cancelled) return;
        setDetail(det);

        // Step 2: Now fetch structures (enrich has completed)
        const structs = await api.getStructures(id).catch(() => []);
        if (cancelled) return;
        console.log("[PAGE] Structures loaded:", structs?.length, structs?.map((s: any) => s.generation_method));
        setStructures(structs);

        // Step 3: Download primary SDF
        const primary = structs.find((s) => s.is_primary) || structs[0];
        if (primary) {
          setSelectedMethod(primary.generation_method);
          setSdfLoading(true);
          try {
            const data = await api.downloadStructure(id, primary.format);
            console.log("[PAGE] SDF loaded:", data?.length, "chars");
            if (!cancelled && data && data.length > 20) {
              setSdfData(data);
            } else {
              console.warn("[PAGE] SDF empty, trying generate-3d fallback");
              if (det.molecule.canonical_smiles) {
                const genCtrl = new AbortController();
                  const genTimeout = setTimeout(() => genCtrl.abort(), 15000);
                  const genResp = await fetch(
                    getApiBase() + "/api/v1/molecules/generate-3d",
                    { method: "POST", headers: {"Content-Type":"application/json"},
                      body: JSON.stringify({ smiles: det.molecule.canonical_smiles, format: "sdf" }),
                      signal: genCtrl.signal }
                  );
                  clearTimeout(genTimeout);
                if (genResp.ok) {
                  const gd = await genResp.json();
                  if (!cancelled && gd.structure_data?.length > 20) setSdfData(gd.structure_data);
                }
              }
            }
          } catch (e) {
            console.warn("[PAGE] SDF download failed:", e);
          } finally {
            if (!cancelled) setSdfLoading(false);
          }
        } else {
          // No structures at all — try generate from SMILES
          if (det.molecule.canonical_smiles) {
            setSdfLoading(true);
            try {
              const genResp = await fetch(
                getApiBase() + "/api/v1/molecules/generate-3d",
                { method: "POST", headers: {"Content-Type":"application/json"},
                  body: JSON.stringify({ smiles: det.molecule.canonical_smiles, format: "sdf" }) }
              );
              if (genResp.ok) {
                const gd = await genResp.json();
                if (!cancelled && gd.structure_data?.length > 20) setSdfData(gd.structure_data);
              }
            } catch (e) { console.warn("[PAGE] generate-3d fallback failed:", e); }
            finally { if (!cancelled) setSdfLoading(false); }
          }
        }
      } catch (err: any) {
        if (!cancelled) setError(err.message || "Failed to load molecule");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => { cancelled = true; };
  }, [id]);

  // Switch structure source
  const handleSourceChange = useCallback(async (method: string) => {
    if (!id) return;
    setSelectedMethod(method);
    setSdfLoading(true);
    try {
      // Find the structure entry for this method
      const struct = structures.find(s => s.generation_method === method);
      if (struct) {
        const data = await api.downloadStructure(id, struct.format);
        setSdfData(data);
      }
    } catch {
      // fallback: just download sdf
      try {
        const data = await api.downloadStructure(id, "sdf");
        setSdfData(data);
      } catch {}
    } finally {
      setSdfLoading(false);
    }
  }, [id, structures]);

  // Download handler
  const handleDownload = useCallback(async (format: string) => {
    if (!id) return;
    try {
      const data = await api.downloadStructure(id, format);
      const mol = detail?.molecule;
      const filename = `${(mol?.name || mol?.cid || id).toString().replace(/[^a-zA-Z0-9_-]/g, "_")}.${format}`;
      const blob = new Blob([data], { type: "chemical/x-mdl-sdfile" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename; a.click();
      URL.revokeObjectURL(url);
    } catch {
      alert(`Download failed for format: ${format}`);
    }
  }, [id, detail]);

  // Copy to clipboard
  const copyText = useCallback((text: string, label: string) => {
    navigator.clipboard.writeText(text);
    setCopied(label);
    setTimeout(() => setCopied(null), 2000);
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen bg-white">
        <Header />
        <div className="flex flex-col items-center justify-center gap-3 py-32">
          <Loader2 size={32} className="animate-spin text-navy-400" />
          <p className="text-sm text-navy-500">Loading molecule data & generating 3D structures...</p>
        </div>
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="min-h-screen bg-white">
        <Header />
        <div className="mx-auto max-w-2xl py-20 text-center">
          <p className="text-red-600 font-medium">{error || "Molecule not found"}</p>
          <p className="text-sm text-navy-400 mt-2">The molecule may have been removed. Please search again.</p>
          <button onClick={() => router.push("/")} className="btn-secondary mt-4">
            <ArrowLeft size={16} /> Back to search
          </button>
        </div>
      </div>
    );
  }

  const mol = detail.molecule;
  const props = mol.properties || {};
  const source = props._source || "unknown";

  return (
    <div className="min-h-screen bg-navy-50/30">
      <Header />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {/* Back */}
        <button onClick={() => router.back()} className="btn-icon mb-4 -ml-2">
          <ArrowLeft size={18} />
          <span className="text-sm text-navy-600 ml-1">Back</span>
        </button>

        {/* Title bar */}
        <div className="mb-6">
          <div className="flex flex-wrap items-center gap-3 mb-2">
            <h1 className="text-2xl font-bold text-navy-900">{mol.name || "Unknown"}</h1>
            {mol.cid && <span className="badge-blue font-mono">CID {mol.cid}</span>}
            <span className={`${source === "pubchem" ? "badge-blue" : source === "chembl" ? "badge-green" : "badge-gray"}`}>
              {source}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-sm text-navy-500">
            {mol.molecular_formula && <span>{mol.molecular_formula}</span>}
            {mol.molecular_weight && <span>MW {mol.molecular_weight.toFixed(2)} g/mol</span>}
            {mol.cid && (
              <a href={`https://pubchem.ncbi.nlm.nih.gov/compound/${mol.cid}`}
                 target="_blank" rel="noopener noreferrer"
                 className="inline-flex items-center gap-1 text-accent-blue hover:underline">
                PubChem <ExternalLink size={12} />
              </a>
            )}
            {props._source === "chembl" && props._source_id && (
              <a href={`https://www.ebi.ac.uk/chembl/compound_report_card/${props._source_id}`}
                 target="_blank" rel="noopener noreferrer"
                 className="inline-flex items-center gap-1 text-accent-green hover:underline">
                ChEMBL <ExternalLink size={12} />
              </a>
            )}
          </div>
        </div>

        {/* Main grid */}
        <div className="grid gap-6 lg:grid-cols-5">
          {/* LEFT: Viewer + Download */}
          <div className="lg:col-span-3 space-y-4">
            <div className="card">
              <div className="card-header flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-3">
                  <h2 className="text-sm font-semibold text-navy-900">3D Structure</h2>
                  {/* Source selector */}
                  {structures.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {structures.map((s) => {
                        const info = METHOD_LABELS[s.generation_method] || 
                          { label: s.generation_method, color: "bg-gray-100 text-gray-700" };
                        const active = selectedMethod === s.generation_method;
                        return (
                          <button
                            key={s.id}
                            onClick={() => handleSourceChange(s.generation_method)}
                            className={`text-xs rounded-md px-2.5 py-1 font-medium transition-all ${
                              active
                                ? "bg-navy-800 text-white shadow-sm"
                                : `${info.color} hover:opacity-80`
                            }`}
                          >
                            {info.label}
                            {s.is_primary && <span className="ml-1 opacity-60">★</span>}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
                {/* Viewer style */}
                <div className="flex gap-1">
                  {(["stick", "ballAndStick", "sphere"] as const).map((s) => (
                    <button
                      key={s}
                      onClick={() => setViewerStyle(s)}
                      className={`text-[11px] rounded px-2 py-0.5 transition-colors ${
                        viewerStyle === s
                          ? "bg-navy-800 text-white"
                          : "text-navy-500 hover:bg-navy-100"
                      }`}
                    >
                      {s === "ballAndStick" ? "Ball & Stick" : s.charAt(0).toUpperCase() + s.slice(1)}
                    </button>
                  ))}
                </div>
              </div>
              {/* Viewer */}
              <div className="p-4">
                {sdfLoading ? (
                  <div className="flex flex-col items-center justify-center gap-2 rounded-xl bg-navy-50" style={{ height: "420px" }}>
                    <Loader2 size={24} className="animate-spin text-navy-400" />
                    <p className="text-sm text-navy-400">Loading structure...</p>
                  </div>
                ) : (
                  <Viewer3D sdfData={sdfData} style={viewerStyle} height="420px" />
                )}
                {/* Source label */}
                {selectedMethod && (
                  <div className="mt-2 flex items-center gap-2 text-xs text-navy-400">
                    <Database size={12} />
                    <span>
                      Source: {(METHOD_LABELS[selectedMethod]?.label) || selectedMethod}
                      {structures.find(s => s.generation_method === selectedMethod)?.data_length &&
                        ` (${(structures.find(s => s.generation_method === selectedMethod)!.data_length / 1024).toFixed(1)} KB)`}
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* Download panel */}
            <div className="card">
              <div className="card-body">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <Download size={15} /> Download Structure
                  </h3>
                  {structures.length > 1 && (
                    <span className="text-xs text-navy-400">
                      {structures.length} sources available
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  {(detail.available_formats.length > 0 ? detail.available_formats : ["sdf"]).map((fmt) => (
                    <button key={fmt} onClick={() => handleDownload(fmt)} className="btn-secondary py-2 px-4">
                      <FileText size={14} />
                      {FORMAT_LABELS[fmt] || fmt.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* RIGHT: Info panels */}
          <div className="lg:col-span-2 space-y-4">
            {/* Identifiers */}
            <div className="card">
              <div className="card-header">
                <h3 className="text-sm font-semibold text-navy-900">Identifiers</h3>
              </div>
              <div className="card-body space-y-2.5">
                {[
                  { label: "InChIKey", value: mol.inchikey },
                  { label: "SMILES", value: mol.canonical_smiles },
                  { label: "InChI", value: mol.inchi },
                  { label: "CID", value: mol.cid?.toString() },
                ].filter(x => x.value).map(({ label, value }) => (
                  <div key={label} className="group">
                    <p className="text-[11px] font-medium text-navy-400 uppercase tracking-wider mb-0.5">{label}</p>
                    <div className="flex items-start gap-2">
                      <p className="font-mono text-xs text-navy-700 break-all flex-1 leading-relaxed">{value}</p>
                      <button
                        onClick={() => copyText(value!, label)}
                        className="btn-icon p-1 opacity-0 group-hover:opacity-100 transition-opacity shrink-0"
                      >
                        {copied === label ? <Check size={12} className="text-emerald-500" /> : <Copy size={12} />}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Properties */}
            <div className="card">
              <div className="card-header">
                <h3 className="text-sm font-semibold text-navy-900">Physicochemical Properties</h3>
              </div>
              <div className="card-body">
                <PropertyTable properties={props} weight={mol.molecular_weight} formula={mol.molecular_formula} />
              </div>
            </div>

            {/* External References */}
            <div className="card">
              <div className="card-header">
                <h3 className="text-sm font-semibold text-navy-900">External References</h3>
              </div>
              <div className="card-body space-y-2">
                {mol.cid && (
                  <a href={`https://pubchem.ncbi.nlm.nih.gov/compound/${mol.cid}`}
                     target="_blank" rel="noopener noreferrer"
                     className="flex items-center justify-between rounded-lg border border-navy-100 px-3 py-2 text-sm hover:bg-navy-50 transition-colors">
                    <span className="text-navy-700">PubChem</span>
                    <span className="flex items-center gap-1 text-accent-blue font-mono text-xs">
                      CID {mol.cid} <ExternalLink size={12} />
                    </span>
                  </a>
                )}
                {props._source === "chembl" && props._source_id && (
                  <a href={`https://www.ebi.ac.uk/chembl/compound_report_card/${props._source_id}`}
                     target="_blank" rel="noopener noreferrer"
                     className="flex items-center justify-between rounded-lg border border-navy-100 px-3 py-2 text-sm hover:bg-navy-50 transition-colors">
                    <span className="text-navy-700">ChEMBL</span>
                    <span className="flex items-center gap-1 text-accent-green font-mono text-xs">
                      {props._source_id} <ExternalLink size={12} />
                    </span>
                  </a>
                )}
                {mol.inchikey && (
                  <a href={`https://scholar.google.com/scholar?q=${mol.inchikey}`}
                     target="_blank" rel="noopener noreferrer"
                     className="flex items-center justify-between rounded-lg border border-navy-100 px-3 py-2 text-sm hover:bg-navy-50 transition-colors">
                    <span className="text-navy-700">Google Scholar</span>
                    <span className="flex items-center gap-1 text-navy-500 text-xs">
                      Search <ExternalLink size={12} />
                    </span>
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
