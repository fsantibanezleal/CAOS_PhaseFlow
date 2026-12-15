import type { ScheduleTrace, TraceMethod } from './contract.types.ts';

export type FrontierOutcome = {
  status: 'complete' | 'partial' | 'failed' | 'unavailable';
  method: TraceMethod | null;
  reason: string | null;
  tonnageCoverage: number | null;
  positiveValueCoverage: number | null;
  stopReason: string | null;
  peakMemoryBytes: number | null;
};

function finiteNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function text(value: unknown): string | null {
  return typeof value === 'string' && value.trim() ? value : null;
}

/** Read the baked policy result without inventing a schedule when the method abstained or failed. */
export function frontierOutcome(trace: ScheduleTrace): FrontierOutcome | null {
  const metadata = trace.frontierPolicy;
  if (!metadata) return null;

  const method = trace.methods.find((row) => row.method === 'frontier-policy') ?? null;
  const extra = method?.extra ?? {};
  const reason = 'reason' in metadata
    ? metadata.reason
    : !method
      ? 'The receipt declares an outcome but has no schedule row to replay.'
      : null;
  const status = !method && (metadata.status === 'complete' || metadata.status === 'partial')
    ? 'unavailable'
    : metadata.status;

  return {
    status,
    method,
    reason,
    tonnageCoverage: finiteNumber(extra.tonnageCoverage),
    positiveValueCoverage: finiteNumber(extra.positiveValueCoverage),
    stopReason: text(extra.stopReason),
    peakMemoryBytes: finiteNumber(extra.peakMemoryBytes),
  };
}

export function methodDisplayName(method: string, lang: 'en' | 'es'): string {
  if (method === 'frontier-policy') return lang === 'es' ? 'Política de frontera' : 'Frontier policy';
  if (method === 'khan-sequential') {
    return lang === 'es' ? 'CPIT secuencial (procedimiento de Khan)' : 'Sequential CPIT (Khan procedure)';
  }
  return method;
}

export function hasComparableCpitBound(method: Pick<TraceMethod, 'method' | 'rung'>): boolean {
  return method.rung !== 'beyond' || method.method === 'frontier-policy';
}
