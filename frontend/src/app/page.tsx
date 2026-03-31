"use client";
import { useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { Search, Loader2, AlertCircle, Database, Clock, Beaker } from "lucide-react";
import NProgress from "nprogress";
import Header from "@/components/common/Header";
import MoleculeCard from "@/components/molecule/MoleculeCard";
import { api, type SearchResponse } from "@/lib/api";

const EXAMPLES = [
  "aspirin", "caffeine", "glucose", "ibuprofen",
  "penicillin", "dopamine", "cholesterol", "ATP",
];

export default function HomePage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const doSearch = useCallback(async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed) return;
    setQuery(trimmed);
    setLoading(true);
    setError("");
    try {
      const data = await api.searchMolecules(trimmed, 12);
      setResults(data);
    } catch (err: any) {
      setError(err.message || "Search failed");
      setResults(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleCardClick = (moleculeId: string) => {
    NProgress.start();
    router.push(`/molecule/${moleculeId}`);
  };

  return (
    <div className="min-h-screen min-h-[100dvh] bg-white">
      <Header />
      <main className="mx-auto max-w-7xl px-3 sm:px-6">
        {/* Hero */}
        <section className="pb-6 sm:pb-8 pt-8 sm:pt-16 text-center">
          <div className="mx-auto flex h-10 w-10 sm:h-12 sm:w-12 items-center justify-center rounded-2xl bg-navy-900 mb-4 sm:mb-5">
            <Beaker className="text-cyan-400" size={20} />
          </div>
          <h1 className="text-2xl sm:text-3xl lg:text-4xl font-bold text-navy-900 tracking-tight">
            Molecular Structure Explorer
          </h1>
          <p className="mx-auto mt-2 sm:mt-3 max-w-xl text-sm sm:text-base text-navy-500 px-4">
            Search by name, CID, SMILES, InChI, or formula.
          </p>
        </section>

        {/* Search bar */}
        <div className="mx-auto max-w-2xl">
          <form onSubmit={(e) => { e.preventDefault(); doSearch(query); }} className="relative">
            <Search className="absolute left-3 sm:left-4 top-1/2 -translate-y-1/2 text-navy-400" size={16} />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. aspirin, CID 2244"
              className="input-field pl-9 sm:pl-11 pr-20 sm:pr-24 py-3 sm:py-3.5 text-sm sm:text-base shadow-card"
            />
            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="btn-primary absolute right-1.5 sm:right-2 top-1/2 -translate-y-1/2 py-1.5 sm:py-2 px-3 sm:px-5 text-xs sm:text-sm"
            >
              {loading ? <Loader2 size={14} className="animate-spin" /> : "Search"}
            </button>
          </form>

          {/* Example chips */}
          <div className="mt-3 sm:mt-4 flex flex-wrap justify-center gap-1.5 sm:gap-2">
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                onClick={() => { setQuery(ex); doSearch(ex); }}
                className="rounded-full border border-navy-200 bg-white px-2.5 sm:px-3 py-1 text-[11px] sm:text-xs
                           text-navy-600 transition-colors hover:bg-navy-50 hover:border-navy-300 active:scale-95"
              >
                {ex}
              </button>
            ))}
          </div>
        </div>

        {/* Status bar */}
        {results && !loading && (
          <div className="mx-auto mt-6 sm:mt-8 max-w-7xl space-y-2 border-b border-navy-100 pb-3">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <p className="text-sm text-navy-600">
                <span className="font-semibold text-navy-900">{results.total}</span> results for{" "}
                <span className="font-medium">&quot;{results.query}&quot;</span>
              </p>
              <div className="flex items-center gap-3 text-xs text-navy-400">
                <span className="flex items-center gap-1">
                  <Database size={12} />
                  {results.sources_queried?.join(", ")}
                </span>
                <span className="flex items-center gap-1">
                  <Clock size={12} />
                  {results.elapsed_ms?.toFixed(0)}ms
                </span>
                {results.cache_hit && <span className="badge-green">cached</span>}
              </div>
            </div>

            {results.resolve_method && (
              <div className="flex items-center gap-2 rounded-lg bg-blue-50 border border-blue-200 px-3 py-1.5 text-xs text-blue-700">
                <span>🔍</span>
                <span>
                  <strong>&quot;{results.original_query}&quot;</strong>
                  {" → "}
                  <strong>&quot;{results.resolved_query}&quot;</strong>
                  {" "}
                  <span className="text-blue-500">
                    ({results.resolve_method === "dictionary" ? "사전 번역" :
                      results.resolve_method === "autocomplete" ? "자동 교정" :
                      results.resolve_method === "llm" ? "AI 번역" : results.resolve_method})
                  </span>
                </span>
              </div>
            )}
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="mx-auto mt-6 flex max-w-2xl items-center gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            <AlertCircle size={16} />
            {error}
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div className="flex flex-col items-center gap-3 py-16">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-navy-200 border-t-navy-600" />
            <p className="text-sm text-navy-500">Searching databases...</p>
          </div>
        )}

        {/* Results grid */}
        {results && !loading && results.results.length > 0 && (
          <div className="mt-4 sm:mt-6 grid gap-3 sm:gap-4 pb-16 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
            {results.results.map((mol) => (
              <MoleculeCard
                key={mol.id}
                molecule={mol}
                onClick={() => handleCardClick(mol.id)}
              />
            ))}
          </div>
        )}

        {/* Empty state */}
        {results && !loading && results.results.length === 0 && (
          <div className="py-16 text-center">
            <p className="text-navy-500">No molecules found. Try a different search term.</p>
          </div>
        )}
      </main>
    </div>
  );
}
