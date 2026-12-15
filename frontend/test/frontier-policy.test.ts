import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { frontierOutcome, hasComparableCpitBound, methodDisplayName } from '../src/lib/frontierPolicy.ts';
import type { ScheduleTrace } from '../src/lib/contract.types.ts';

const DERIVED = join(process.cwd(), '..', 'data', 'derived');

function productTraces(): ScheduleTrace[] {
  return readdirSync(DERIVED, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => join(DERIVED, entry.name, 'trace.json'))
    .filter((path) => {
      try { readFileSync(path); return true; } catch { return false; }
    })
    .map((path) => JSON.parse(readFileSync(path, 'utf8')) as ScheduleTrace);
}

test('the 0.12.000 frontier result exposes every partial and failed product case without imputing a schedule', () => {
  const traces = productTraces();
  assert.equal(traces.length, 13);

  const outcomes = traces.map((trace) => ({ trace, outcome: frontierOutcome(trace) }));
  assert.ok(outcomes.every(({ outcome }) => outcome), 'every product case has a frontier receipt');
  const partial = outcomes.filter(({ outcome }) => outcome?.status === 'partial');
  const failed = outcomes.filter(({ outcome }) => outcome?.status === 'failed');
  assert.equal(partial.length, 11);
  assert.equal(failed.length, 2);

  for (const { trace, outcome } of partial) {
    assert.ok(outcome?.method, `${trace.caseId}: partial result has a replay row`);
    assert.ok(outcome.tonnageCoverage != null && outcome.tonnageCoverage >= 0 && outcome.tonnageCoverage <= 1);
    assert.ok(outcome.positiveValueCoverage != null && outcome.positiveValueCoverage >= 0 && outcome.positiveValueCoverage <= 1);
    if (trace.instance.synthetic) {
      assert.ok(outcome.method.periodOfBlock?.length, `${trace.caseId}: redistributable synthetic replay assignments exist`);
    } else {
      assert.equal(outcome.method.periodOfBlock, undefined, `${trace.caseId}: licensed source assignments stay private`);
    }
    assert.ok(outcome.method.periods.length > 0, `${trace.caseId}: period aggregates exist`);
    assert.ok(Math.abs(((outcome.method.bound - outcome.method.npv) / outcome.method.bound * 100) - outcome.method.gapPct) < 0.001,
      `${trace.caseId}: displayed gap matches the certified CPIT bound`);
  }

  for (const { trace, outcome } of failed) {
    assert.ok(outcome?.reason, `${trace.caseId}: failed input has a reason`);
    assert.equal(outcome?.method, null, `${trace.caseId}: failed input has no replay row`);
    assert.equal(outcome?.tonnageCoverage, null, `${trace.caseId}: no tonnage is fabricated`);
    assert.equal(outcome?.positiveValueCoverage, null, `${trace.caseId}: no value coverage is fabricated`);
  }
});

test('frontier-policy has a reader-facing bilingual name', () => {
  assert.equal(methodDisplayName('frontier-policy', 'en'), 'Frontier policy');
  assert.equal(methodDisplayName('frontier-policy', 'es'), 'Política de frontera');
  assert.equal(methodDisplayName('khan-sequential', 'en'), 'Sequential CPIT (Khan procedure)');
  assert.equal(methodDisplayName('khan-sequential', 'es'), 'CPIT secuencial (procedimiento de Khan)');
  assert.equal(methodDisplayName('toposort-greedy', 'en'), 'toposort-greedy');
  assert.equal(hasComparableCpitBound({ method: 'frontier-policy', rung: 'beyond' }), true);
  assert.equal(hasComparableCpitBound({ method: 'destination-local-search', rung: 'beyond' }), false);
});
