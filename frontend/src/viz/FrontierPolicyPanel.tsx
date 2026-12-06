import { Callout } from '@fasl-work/caos-app-shell';
import type { ScheduleTrace } from '../lib/contract.types.ts';
import { dec, fmtDuration, fmtInt, fmtMoney } from '../lib/artifacts.ts';
import { frontierOutcome } from '../lib/frontierPolicy.ts';
import { EngineText } from '../lib/EngineText.tsx';

function stopLabel(reason: string | null, es: boolean): string | null {
  if (!reason) return null;
  if (reason === 'stop-schedule') return es ? 'detuvo el programa' : 'stopped the schedule';
  if (reason === 'stop-period') return es ? 'avanzó al período siguiente' : 'advanced to the next period';
  if (reason === 'complete') return es ? 'completó el programa' : 'completed the schedule';
  if (reason === 'horizon-complete') return es ? 'alcanzó el horizonte' : 'reached the horizon';
  return reason;
}

function shortHash(value: string): string {
  return value.slice(0, 12);
}

/** Case-specific, bilingual evidence for the committed frontier-policy result. */
export function FrontierPolicyPanel({ trace, es }: { trace: ScheduleTrace; es: boolean }) {
  const outcome = frontierOutcome(trace);
  if (!outcome) return null;

  const meta = trace.frontierPolicy!;
  const complete = outcome.status === 'complete';
  const failed = outcome.status === 'failed';
  const unavailable = outcome.status === 'unavailable';
  const method = outcome.method;
  const checkpoints = 'checkpointSha256' in meta ? meta.checkpointSha256 : [];
  const trainingCommit = 'trainingSourceCommit' in meta ? meta.trainingSourceCommit : null;
  const evaluationCommit = 'evaluationSourceCommit' in meta ? meta.evaluationSourceCommit : null;
  const trainingReceipt = 'trainingReceiptSha256' in meta ? meta.trainingReceiptSha256 : null;
  const featureContract = 'featureContractSha256' in meta ? meta.featureContractSha256 : null;

  return (
    <section className="pf-panel" data-testid="frontier-policy-panel">
      <h4>{es ? 'Política de frontera' : 'Frontier policy'}</h4>
      {failed ? (
        <Callout variant="honest" title={es ? 'Sin programa para este caso' : 'No schedule for this case'}>
          <p>
            {es
              ? 'La entrada no cumple el contrato declarado del método. No se generó un programa; por eso no se informa NPV, cobertura ni brecha.'
              : 'The input does not meet the method’s declared contract. No schedule was produced, so NPV, coverage and gap are not reported.'}
          </p>
          {outcome.reason && <p className="pf-cap"><EngineText text={outcome.reason} lang={es ? 'es' : 'en'} /></p>}
        </Callout>
      ) : unavailable ? (
        <Callout variant="honest" title={es ? 'Replay no disponible' : 'Replay unavailable'}>
          <p>{es
            ? 'No hay una fila de programa reproducible para este resultado. No se informa NPV, cobertura ni brecha.'
            : 'There is no replayable schedule row for this outcome. NPV, coverage and gap are not reported.'}</p>
          {outcome.reason && <p className="pf-cap"><EngineText text={outcome.reason} lang={es ? 'es' : 'en'} /></p>}
        </Callout>
      ) : (
        <>
          <Callout variant={complete ? 'note' : 'honest'} title={complete
            ? (es ? 'Programa completo en este caso' : 'Complete schedule for this case')
            : (es ? 'Programa factible parcial' : 'Feasible partial schedule')}>
            <p>{complete
              ? (es
                ? 'Esta vista reproduce el resultado completo guardado para este caso. Los pesos entrenados no se ejecutan en el navegador.'
                : 'This replay shows the committed complete result for this case. It does not run trained weights in the browser.')
              : (es
                ? 'Queda material sin programar: el NPV y la brecha describen este programa parcial, no un plan completo. Esta vista reproduce el resultado guardado; los pesos entrenados no se ejecutan en el navegador.'
                : 'Material remains unscheduled: NPV and gap describe this partial schedule, not a complete plan. This view replays the committed result; trained weights do not run in the browser.')}</p>
          </Callout>
          {method && (
            <dl className="pf-kv" data-testid="frontier-policy-metrics">
              {outcome.positiveValueCoverage != null && <div>
                <dt>{es ? 'cobertura de valor positivo' : 'positive-value coverage'}</dt>
                <dd>{dec(outcome.positiveValueCoverage * 100, 2)}%</dd>
              </div>}
              {outcome.tonnageCoverage != null && <div>
                <dt>{es ? 'cobertura de tonelaje' : 'tonnage coverage'}</dt>
                <dd>{dec(outcome.tonnageCoverage * 100, 2)}%</dd>
              </div>}
              <div>
                <dt>{es ? 'NPV' : 'NPV'}</dt>
                <dd>{fmtMoney(method.npv)}</dd>
              </div>
              <div>
                <dt>{es ? 'brecha a la cota CPIT certificada' : 'gap to certified CPIT bound'}</dt>
                <dd>{dec(method.gapPct, 2)}%</dd>
              </div>
              <div>
                <dt>{es ? 'tiempo de inferencia' : 'inference time'}</dt>
                <dd>{fmtDuration(method.runtimeMs)}</dd>
              </div>
              {outcome.stopReason && <div>
                <dt>{es ? 'decisión de término' : 'terminal decision'}</dt>
                <dd>{stopLabel(outcome.stopReason, es)}</dd>
              </div>}
              {outcome.peakMemoryBytes != null && <div>
                <dt>{es ? 'memoria máxima registrada' : 'sampled peak memory'}</dt>
                <dd>{dec(outcome.peakMemoryBytes / (1024 * 1024), 1)} MB</dd>
              </div>}
              <div>
                <dt>{es ? 'bloques programados' : 'scheduled blocks'}</dt>
                <dd>{fmtInt(method.minedBlocks, es ? 'es' : 'en')}</dd>
              </div>
            </dl>
          )}
          {!method && <p className="pf-cap pf-muted">
            {es ? 'El recibo declara un resultado, pero no trae una fila de programa que se pueda reproducir.' : 'The receipt declares an outcome but contains no schedule row to replay.'}
          </p>}
        </>
      )}

      {(trainingCommit || evaluationCommit || trainingReceipt || featureContract || checkpoints.length > 0) && (
        <details className="pf-frontier-provenance" data-testid="frontier-policy-provenance">
          <summary>{es ? 'Proveniencia del resultado' : 'Result provenance'}</summary>
          <dl className="pf-kv">
            {trainingCommit && <div><dt>{es ? 'commit de entrenamiento' : 'training source commit'}</dt><dd><code title={trainingCommit}>{shortHash(trainingCommit)}</code></dd></div>}
            {evaluationCommit && <div><dt>{es ? 'commit de evaluación' : 'evaluation source commit'}</dt><dd><code title={evaluationCommit}>{shortHash(evaluationCommit)}</code></dd></div>}
            {trainingReceipt && <div><dt>{es ? 'SHA-256 del recibo de entrenamiento' : 'training receipt SHA-256'}</dt><dd><code title={trainingReceipt}>{shortHash(trainingReceipt)}</code></dd></div>}
            {featureContract && <div><dt>{es ? 'SHA-256 del contrato de rasgos' : 'feature contract SHA-256'}</dt><dd><code title={featureContract}>{shortHash(featureContract)}</code></dd></div>}
            {checkpoints.length > 0 && <div><dt>{es ? 'checkpoints del conjunto' : 'ensemble checkpoints'}</dt><dd>{checkpoints.length}</dd></div>}
          </dl>
        </details>
      )}
      <p className="pf-cap pf-muted">
        {es
          ? 'Resultado offline del conjunto de casos declarado. Las coberturas se calculan frente al pit último; un resultado parcial no se presenta como programa completo ni como recomendación operativa.'
          : 'Offline result on the declared case set. Coverage is measured against the ultimate pit; a partial result is not presented as a complete schedule or an operating recommendation.'}
      </p>
    </section>
  );
}
