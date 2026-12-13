import type { CaseIndex, CaseIndexEntry, CaseManifest } from './contract.types.ts';

export type CaseEvidenceClass = 'published' | 'declared' | 'synthetic';
export type CaseCatalogCard = {
  id: string;
  title: CaseIndexEntry['title'];
  role: CaseIndexEntry['role'];
  category: string;
  evidenceClass: CaseEvidenceClass;
  lane: 'live' | 'replay';
  blocks: number;
  periods: number;
  resultCount: number;
  bestGapPct: number | null;
};

/** Join only matching, versioned index/manifest records; fail closed on a split identity. */
export function buildCaseCatalog(index: CaseIndex, manifests: readonly CaseManifest[]): CaseCatalogCard[] {
  if (!Array.isArray(index.cases) || index.n_cases !== index.cases.length || index.cases.length === 0) {
    throw new Error('case index count does not match its inventory');
  }
  if (new Set(index.cases.map((entry) => entry.case_id)).size !== index.cases.length) {
    throw new Error('case index repeats a case identity');
  }
  const byId = new Map(manifests.map((manifest) => [manifest.case_id, manifest]));
  if (byId.size !== manifests.length || byId.size !== index.cases.length) {
    throw new Error('case manifests do not match the index inventory');
  }

  const rank: Record<CaseEvidenceClass, number> = { published: 0, declared: 1, synthetic: 2 };
  return index.cases.map((entry) => {
    const manifest = byId.get(entry.case_id);
    if (!manifest || manifest.case_id !== entry.case_id || manifest.category !== entry.category || manifest.lane !== entry.lane) {
      throw new Error(`case ${entry.case_id} does not match its manifest identity`);
    }
    if (!Number.isInteger(manifest.instance.n_blocks) || manifest.instance.n_blocks < 1
      || !Number.isInteger(manifest.scenario.periods) || manifest.scenario.periods < 1) {
      throw new Error(`case ${entry.case_id} has invalid scale metadata`);
    }
    let evidenceClass: CaseEvidenceClass;
    if (manifest.real_or_synthetic === 'synthetic') {
      if (entry.category === 'published' || entry.category === 'declared') {
        throw new Error(`synthetic case ${entry.case_id} has a real-data category`);
      }
      evidenceClass = 'synthetic';
    } else if (manifest.real_or_synthetic === 'real' && entry.category === 'published') {
      evidenceClass = 'published';
    } else if (manifest.real_or_synthetic === 'real' && entry.category === 'declared') {
      evidenceClass = 'declared';
    } else {
      throw new Error(`case ${entry.case_id} has an unsupported evidence classification`);
    }
    const bestGapPct = manifest.best?.gap_pct ?? null;
    if (bestGapPct !== null && !Number.isFinite(bestGapPct)) {
      throw new Error(`case ${entry.case_id} has an invalid comparable result`);
    }
    return {
      id: entry.case_id,
      title: entry.title,
      role: entry.role,
      category: entry.category,
      evidenceClass,
      lane: entry.lane,
      blocks: manifest.instance.n_blocks,
      periods: manifest.scenario.periods,
      resultCount: manifest.scoreboard.length,
      bestGapPct,
    };
  }).sort((a, b) => rank[a.evidenceClass] - rank[b.evidenceClass]
    || index.cases.findIndex((entry) => entry.case_id === a.id) - index.cases.findIndex((entry) => entry.case_id === b.id));
}
