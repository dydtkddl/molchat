'use client';

import { useState, useCallback } from 'react';
import { apiClient } from '@/lib/api';
import type { MoleculeRecord, DetailResponse } from '@/lib/api';

export function useMolecule() {
  const [results, setResults] = useState<MoleculeRecord[]>([]);
  const [detail, setDetail] = useState<DetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const search = useCallback(async (query: string, limit = 10) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.searchMolecules(query, limit);
      setResults(data.results || []);
      return data;
    } catch (e: any) {
      setError(e.message);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const getDetail = useCallback(async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getMoleculeDetail(id);
      setDetail(data);
      return data;
    } catch (e: any) {
      setError(e.message);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  return { results, detail, loading, error, search, getDetail };
}