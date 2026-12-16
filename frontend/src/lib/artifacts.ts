// Loaders for the committed artifacts. Every fetch is cache-busted with the app version, because a
// GitHub Pages CDN happily serves a stale JSON next to a fresh bundle and the result is an app that
// shows last release's numbers with this release's labels.

import type { BoundSummary, CaseIndex, CaseManifest, ScheduleTrace } from './contract.types.ts';
import type { CapacityOverrun } from './feasibility.ts';
import { INDEX_SCHEMA, MANIFEST_SCHEMA, TRACE_SCHEMA } from './contract.types.ts';
import { evaluateGuardEligibility, type GuardReceipt } from './guardEligibility.ts';
import { loadPublicJSON as loadVersionedPublicJSON } from './publicJson.ts';
import { useLangStore } from '@fasl-work/caos-app-shell';

export const APP_VERSION = import.meta.env.VITE_APP_VERSION as string;

// ROOT-relative. A bare `data/...` resolves against the CURRENT path, so every fetch from
// `/focus/<case>` went to `/focus/data/...`, hit the SPA fallback, and parsed index.html as JSON:
// "Unexpected token '<'". It never showed up while the gate clicked through from `/` with a warm
// cache, and it broke every deep link, which must work when opened directly.
const BASE = '/data';
const cache = new Map<string, unknown>();

/** Share one in-flight static-artifact request between the workbench and reading panels. */
export function loadPublicJSON<T>(path: string): Promise<T> {
  return loadVersionedPublicJSON<T>(path, APP_VERSION);
}

async function getJSON<T>(rel: string): Promise<T> {
  const hit = cache.get(rel);
  if (hit) return hit as T;
  const res = await fetch(`${BASE}/${rel}?v=${APP_VERSION}`);
  if (!res.ok) throw new Error(`${rel}: HTTP ${res.status}`);
  const data = (await res.json()) as T;
  cache.set(rel, data);
  return data;
}

function expect(actual: string, wanted: string, what: string): void {
  if (actual !== wanted) throw new Error(`${what}: schema ${actual}, expected ${wanted}`);
}

export async function loadIndex(): Promise<CaseIndex> {
  const idx = await getJSON<CaseIndex>('manifests/index.json');
  expect(idx.schema, INDEX_SCHEMA, 'case index');
  return idx;
}

export async function loadManifest(caseId: string): Promise<CaseManifest> {
  const m = await getJSON<CaseManifest>(`manifests/${caseId}.json`);
  expect(m.schema, MANIFEST_SCHEMA, `manifest ${caseId}`);
  return m;
}

export async function loadTrace(caseId: string): Promise<ScheduleTrace> {
  const t = await getJSON<ScheduleTrace>(`${caseId}/trace.json`);
  expect(t.schema, TRACE_SCHEMA, `trace ${caseId}`);
  try {
    const [model, receipt] = await Promise.all([
      loadPublicJSON<{ metrics?: Record<string, unknown> }>('/data/models/expected-time.json'),
      loadPublicJSON<GuardReceipt>('/data/models/guard-validation.json'),
    ]);
    const rule = String(model.metrics?.failure_rule ?? '');
    const status = evaluateGuardEligibility(rule, receipt);
    t.learned ??= {};
    t.learned.guard = {
      ...(t.learned.guard ?? {}), rule,
      failure_below: receipt.failure_below as number | undefined,
      validation_n: receipt.n as number | undefined,
      validation_recall: receipt.recall as number | undefined,
      validation_precision: receipt.precision as number | undefined,
      validation_worst_unflagged: receipt.worst_unflagged as number | undefined,
      live_available: status.available, live_unavailable_reason: status.reason,
    };
    if (!status.available) t.methods = t.methods.map((m) => m.rung === 'learned'
      ? { ...m, flaggedByRule: false, unreliable: m.measuredVsExact != null && m.unreliable }
      : m);
  } catch (error) {
    t.learned ??= {};
    t.learned.guard = { ...(t.learned.guard ?? {}), live_available: false,
      live_unavailable_reason: error instanceof Error ? error.message : 'current guard evidence is unavailable' };
    t.methods = t.methods.map((m) => m.rung === 'learned'
      ? { ...m, flaggedByRule: false, unreliable: m.measuredVsExact != null && m.unreliable }
      : m);
  }
  return t;
}

/**
 * A decimal by the APP's language: 5,20 in Spanish, 5.20 in English. `toFixed` always writes a
 * point, so a Spanish page printed 292.8 M and 5.20%, which a Spanish reader parses differently.
 * Nullish passes through, so `dec(x?.y, 2) ?? '-'` still falls back.
 */
export function dec(v: number, digits: number): string;
export function dec(v: number | null | undefined, digits: number): string | undefined;
export function dec(v: number | null | undefined, digits: number): string | undefined {
  if (v == null) return undefined;
  const s = v.toFixed(digits);
  return useLangStore.getState().lang === 'es' ? s.replace('.', ',') : s;
}

/** Preserve the exponent while localising its mantissa for very small errors. */
export function exp(v: number, digits: number): string {
  const s = v.toExponential(digits);
  return useLangStore.getState().lang === 'es' ? s.replace('.', ',') : s;
}

/** Resource names are data keys (`mining`, `processing`); a Spanish page must not print them raw. */
const RESOURCE_ES: Record<string, string> = { mining: 'mina', processing: 'planta' };
export function resourceLabel(name: string): string {
  return useLangStore.getState().lang === 'es' ? RESOURCE_ES[name] ?? name : name;
}

/** The infeasibility label: the largest overrun, its resource and its period, in the app's language.
 *  `short` is for a select option or a table cell, where the resource and period do not fit. */
export function overrunText(o: CapacityOverrun, resources: readonly { name: string }[], short = false): string {
  const es = useLangStore.getState().lang === 'es';
  const pct = `+${dec(o.pct, 1)}%`;
  if (short) return es ? `infactible ${pct}` : `infeasible ${pct}`;
  const res = resourceLabel(resources[o.resource]?.name ?? String(o.resource));
  return es
    ? `infactible: ${pct} sobre la capacidad de ${res}, período ${o.period}`
    : `infeasible: ${pct} over ${res} capacity, period ${o.period}`;
}

export function fmtMoney(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e9) return `${dec(v / 1e9, 2)} B`;
  if (a >= 1e6) return `${dec(v / 1e6, 1)} M`;
  if (a >= 1e3) return `${dec(v / 1e3, 1)} k`;
  return dec(v, 0);
}

/**
 * Group digits by the APP's language, never by the browser's.
 *
 * A bare `toLocaleString()` asks the browser, so an English page rendered on a Spanish machine
 * printed 14,153 blocks as `14.153`, which an English reader parses as fourteen point one five
 * three. The number was right and the page said something else.
 */
export function fmtInt(v: number, lang: string): string {
  return v.toLocaleString(lang === 'es' ? 'es-CL' : 'en-US');
}

export function fmtTonnesParts(v: number): { value: string; unit: 'Mt' | 'kt' | 't' } {
  const a = Math.abs(v);
  if (a >= 1e6) return { value: dec(v / 1e6, 2), unit: 'Mt' };
  if (a >= 1e3) return { value: dec(v / 1e3, 1), unit: 'kt' };
  return { value: dec(v, 0), unit: 't' };
}

export function fmtTonnes(v: number): string {
  const parts = fmtTonnesParts(v);
  return `${parts.value} ${parts.unit}`;
}

/** A wall time in the unit a reader can hold: ms, s, min, or h above an hour. */
export function fmtDuration(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms)) return '-';
  if (ms >= 3_600_000) return `${dec(ms / 3_600_000, 2)} h`;
  if (ms >= 60_000) return `${dec(ms / 60_000, 1)} min`;
  if (ms >= 1000) return `${dec(ms / 1000, 1)} s`;
  return `${dec(ms, 0)} ms`;
}

/** Why a case has no joint bound: with one resource Algorithm 4 is already the exact LP, otherwise the
 *  time-expanded graph is over the certification budget. */
export function jointAbsentText(b: BoundSummary): string {
  const es = useLangStore.getState().lang === 'es';
  const why = (b.joint_skipped ?? '').toLowerCase();
  if (why.startsWith('one resource')) return es ? 'un recurso: Alg. 4 es exacto' : 'one resource: Alg. 4 is exact';
  if (why.includes('budget')) return es ? 'sobre presupuesto' : 'over budget';
  return es ? 'no calculada' : 'not computed';
}

/** Slack of Algorithm 4 over the joint LP. Column generation stops on a relative tolerance and can settle
 *  a few parts in ten million ABOVE Algorithm 4; that is no slack, and "-0.000%" would say otherwise. */
export function boundSlackText(pct: number | null | undefined): string {
  if (pct == null) return '-';
  if (pct < 0) return useLangStore.getState().lang === 'es' ? 'ninguna' : 'none';
  return `${dec(pct, 3)}%`;
}

/** Which method produced a case's PCPSP bound. Above the HiGHS row budget it is the Lagrangian dual by
 *  maximum closures; an absent method key is the HiGHS LP. */
export function pcpspBoundMethod(b: BoundSummary | null | undefined): string {
  if (!b || b.pcpsp_lp == null) return '-';
  const es = useLangStore.getState().lang === 'es';
  if (b.pcpsp_lp_method === 'lagrangian') {
    const it = b.pcpsp_lp_iterations ? ` (${b.pcpsp_lp_iterations} iter.)` : '';
    return es ? `dual lagrangiano${it}` : `Lagrangian dual${it}`;
  }
  return es ? 'LP con HiGHS' : 'LP by HiGHS';
}
