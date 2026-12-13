import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import type { CaseIndex, CaseIndexEntry, CaseManifest } from '../src/lib/contract.types.ts';
import { buildCaseCatalog } from '../src/lib/caseCatalog.ts';

function entry(id: string, category: string, lane: 'live' | 'replay' = 'replay'): CaseIndexEntry {
  return { case_id: id, category, manifest_path: `manifests/${id}.json`, default: false, lane,
    title: { en: id, es: id }, role: { en: `Evidence for ${id}`, es: `Evidencia de ${id}` } };
}

function manifest(id: string, category: string, data: 'real' | 'synthetic', lane: 'live' | 'replay' = 'replay', best: CaseManifest['best'] = { method: 'sliding-window', gap_pct: 2.5 }): CaseManifest {
  return {
    schema: 'phaseflow.manifest/v1', case_id: id, category, real_or_synthetic: data,
    engine: { product: 'phaseflow', version: '0.12.000', solver: 'test' },
    scenario: { periods: 6, discount_rate: 0.08, period_one_undiscounted: true, n_resources: 2,
      declared: false, limit_per_period: [1, 1], resource_names: ['mining', 'processing'] },
    instance: { n_blocks: 100, n_precedence_arcs: 200, upit_value: 1, upit_blocks: 100 },
    artifact: { path: `${id}/trace.json`, format: 'json', trace_schema: 'phaseflow.schedule-trace/v1', bytes: 1 },
    lane, gate: { lane, n_blocks: 100, n_arcs: 200, trace_bytes: 1, offline_ms: 1,
      budgets: { blocks: 1000, arcs: 1000, trace_bytes: 1000 }, reasons: [] },
    flags: [], controls: { allPass: true }, best, scoreboard: [], published: {},
  } as CaseManifest;
}

function index(cases: CaseIndexEntry[]): CaseIndex {
  return { schema: 'phaseflow.index/v1', engine_version: '0.12.000', n_cases: cases.length, cases } as CaseIndex;
}

describe('public case catalog', () => {
  it('test_adversarial_catalog derives data class and scale from matched manifests', () => {
    const cases = [entry('synthetic', 'deposit', 'live'), entry('declared', 'declared'), entry('published', 'published')];
    const manifests = [manifest('synthetic', 'deposit', 'synthetic', 'live'), manifest('declared', 'declared', 'real'),
      manifest('published', 'published', 'real', 'replay', null)];
    const rows = buildCaseCatalog(index(cases), manifests);
    assert.deepEqual(rows.map((row) => [row.id, row.evidenceClass]), [
      ['published', 'published'], ['declared', 'declared'], ['synthetic', 'synthetic'],
    ]);
    assert.equal(rows[0].blocks, 100);
    assert.equal(rows[0].periods, 6);
    assert.equal(rows[0].bestGapPct, null);
    assert.equal(rows[1].bestGapPct, 2.5);
    assert.equal(rows[2].lane, 'live');
  });

  it('test_adversarial_refuses index/manifest identity, category and lane conflicts', () => {
    const item = entry('newman1', 'published', 'replay');
    assert.throws(() => buildCaseCatalog(index([item]), [manifest('other', 'published', 'real')]), /manifest identity/);
    assert.throws(() => buildCaseCatalog(index([item]), [manifest('newman1', 'declared', 'real')]), /manifest identity/);
    assert.throws(() => buildCaseCatalog(index([item]), [manifest('newman1', 'published', 'real', 'live')]), /manifest identity/);
  });

  it('test_adversarial_never labels synthetic data as a published or declared real-data case', () => {
    const item = entry('planted', 'published');
    assert.throws(() => buildCaseCatalog(index([item]), [manifest('planted', 'published', 'synthetic')]), /real-data category/);
  });

  it('test_adversarial_scenario assumption flag does not infer publication status', () => {
    const item = entry('declared', 'declared');
    const row = manifest('declared', 'declared', 'real');
    row.scenario.declared = false;
    assert.equal(buildCaseCatalog(index([item]), [row])[0].evidenceClass, 'declared');
    row.scenario.declared = true;
    assert.equal(buildCaseCatalog(index([item]), [row])[0].evidenceClass, 'declared');
  });

  it('test_adversarial_rejects repeated identities, count drift and invalid scale', () => {
    const repeated = entry('same', 'deposit', 'live');
    assert.throws(() => buildCaseCatalog(index([repeated, repeated]), [manifest('same', 'deposit', 'synthetic', 'live')]), /repeats a case identity/);
    const wrongCount = { ...index([entry('one', 'deposit', 'live')]), n_cases: 2 } as CaseIndex;
    assert.throws(() => buildCaseCatalog(wrongCount, [manifest('one', 'deposit', 'synthetic', 'live')]), /count does not match/);
    const badScale = manifest('bad', 'deposit', 'synthetic', 'live');
    badScale.instance.n_blocks = 0;
    assert.throws(() => buildCaseCatalog(index([entry('bad', 'deposit', 'live')]), [badScale]), /invalid scale metadata/);
  });
});
