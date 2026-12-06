// The App route: land on the tool. One selected case, the stage, the drawings a planner reads, and
// the numbers that say how far this plan is from the certified bound.

import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { Callout, CaseWorkbench, Cite, Readout, SubTabs, Tabs, useWorkbenchState, type CaseDef } from '@fasl-work/caos-app-shell';
import { fmtDuration, fmtInt, fmtMoney, fmtTonnes, dec, exp, overrunText, resourceLabel } from '../lib/artifacts.ts';
import { largestOverrun } from '../lib/feasibility.ts';
import { loadManifest } from '../lib/artifacts.ts';
import { stageLabel, useCase } from '../lib/useCase.ts';
import { hasComparableCpitBound, methodDisplayName } from '../lib/frontierPolicy.ts';
import { ScheduleView3D, type StageMode } from '../viz/ScheduleView3D.tsx';
import { BenchPlan, PitProfile } from '../viz/SectionViews.tsx';
import { CapacityChart, CoherenceChart, GradeStripChart, MethodBars, ProductionChart } from '../viz/Charts.tsx';
import { periodCss } from '../viz/colormap.ts';
import { BoundPanel, LearnedPanel, RiskPanel } from '../viz/Ladder.tsx';
import { DegeneracyCollapse } from '../viz/Diagrams.tsx';
import { Absent, PanelBoundary } from '../viz/PanelBoundary.tsx';
import { SensitivitySurface } from '../viz/Sensitivity.tsx';
import { EngineText } from '../lib/EngineText.tsx';
import { resolveStorySelection } from '../lib/storySelection.ts';
import { FrontierPolicyPanel } from '../viz/FrontierPolicyPanel.tsx';
import type { TraceMethod } from '../lib/contract.types.ts';

function SelectionReadout({ method, period, share, infeasible, provenance }: {
  method: Pick<TraceMethod, 'method' | 'npv' | 'gapPct' | 'rung'>;
  period: { minedTonnes: number } | undefined;
  share: number;
  infeasible: number | null;
  provenance: 'real' | 'synthetic';
}) {
  const state = useWorkbenchState();
  return <Readout
    title={{ en: 'Selected result', es: 'Resultado seleccionado' }}
    lane="replay"
    provenance={provenance}
    dataKey={state?.stateKey}
    items={[
      { label: { en: 'Net present value', es: 'Valor presente neto' }, text: { en: fmtMoney(method.npv), es: fmtMoney(method.npv) }, unitless: true, hint: { en: 'Committed result for the selected method and case.', es: 'Resultado comprometido del método y caso seleccionados.' } },
      { label: { en: infeasible == null ? 'Gap to bound' : 'Capacity overrun', es: infeasible == null ? 'Brecha a la cota' : 'Exceso de capacidad' }, text: { en: infeasible != null ? `+${dec(infeasible, 1)}%` : !hasComparableCpitBound(method) ? 'another bound' : `${dec(method.gapPct, 2)}%`, es: infeasible != null ? `+${dec(infeasible, 1)}%` : !hasComparableCpitBound(method) ? 'otra cota' : `${dec(method.gapPct, 2)}%` }, unitless: true, hint: { en: 'A gap is reported only for a feasible schedule against its matching CPIT bound; other problem families use another bound.', es: 'La brecha solo se informa para un plan factible frente a su cota CPIT; otras familias de problemas usan otra cota.' }, tone: infeasible == null ? 'neutral' : 'warn' },
      { label: { en: 'Mined this period', es: 'Extraído este período' }, text: { en: fmtTonnes(period?.minedTonnes ?? 0), es: fmtTonnes(period?.minedTonnes ?? 0) }, unitless: true, hint: { en: 'Material assigned to the current period in the committed schedule.', es: 'Material asignado al período actual en el plan comprometido.' } },
      { label: { en: 'Largest connected component (%)', es: 'Componente conexa mayor (%)' }, text: { en: dec(share * 100, 0), es: dec(share * 100, 0) }, unitless: true, hint: { en: 'Share of this period’s mined blocks in its largest connected component, expressed as a percentage.', es: 'Proporción de los bloques extraídos del período que pertenece a su componente conexa mayor, expresada como porcentaje.' } },
    ]}
  />;
}

export default function Tool() {
  const [params] = useSearchParams();
  const queryCase = params.get('case') ?? undefined;
  const st = useCase(queryCase);
  const appliedSelection = useRef('');
  useEffect(() => {
    if (st.loading || !st.trace || (queryCase && st.caseId !== queryCase)) return;
    const key = `${st.caseId}|${params.get('method') ?? ''}|${params.get('period') ?? ''}`;
    if (key === appliedSelection.current) return;
    appliedSelection.current = key;
    const selection = resolveStorySelection(st.trace, params);
    if (selection.methodId && st.methodId !== selection.methodId) st.setMethodId(selection.methodId);
    if (selection.period != null && st.cursor !== selection.period) st.setCursor(selection.period);
  }, [st.trace, st.loading, st.caseId, st.methodId, st.cursor, st.setMethodId, st.setCursor, queryCase, params]);
  const [mode, setMode] = useState<StageMode>('schedule');
  // null means "not chosen yet", so the defaults can come from the DATA once it lands. Starting both
  // at zero put the profile on the outermost slice and the bench plan on the deepest bench, which is
  // entirely outside the pit: the panel drew a correct and completely empty rectangle.
  const [northing, setNorthing] = useState<number | null>(null);
  const [bench, setBench] = useState<number | null>(null);
  const [caseDefs, setCaseDefs] = useState<CaseDef[]>([]);
  const [viewportHeight, setViewportHeight] = useState(() => window.innerHeight);
  const [viewportWidth, setViewportWidth] = useState(() => window.innerWidth);
  useEffect(() => {
    const resize = () => {
      setViewportHeight(window.innerHeight);
      setViewportWidth(window.innerWidth);
    };
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, []);
  useEffect(() => {
    let active = true;
    if (!st.index) return () => { active = false; };
    Promise.all(st.index.cases.map(async (entry) => {
      const manifest = await loadManifest(entry.case_id);
      return {
        id: entry.case_id,
        name: entry.title[st.lang],
        category: entry.category,
        kind: manifest.real_or_synthetic,
        anchor: manifest.published.best_known != null
          ? `published ${manifest.published.problem ?? 'objective'} ${fmtMoney(manifest.published.best_known)}`
          : undefined,
      } satisfies CaseDef;
    })).then((cases) => { if (active) setCaseDefs(cases); }).catch(() => { if (active) setCaseDefs([]); });
    return () => { active = false; };
  }, [st.index, st.lang]);
  // Static scenario facts begin folded in the viewport-locked workbench, so all actions can fit
  // without rail scrolling. They begin open in the vertically scrolling phone/tablet layout.
  const [scenarioOpen, setScenarioOpen] = useState(() => window.matchMedia('(max-width: 900px)').matches);
  useEffect(() => {
    const stacked = window.matchMedia('(max-width: 900px)');
    const resize = () => setScenarioOpen(stacked.matches);
    stacked.addEventListener('change', resize);
    return () => stacked.removeEventListener('change', resize);
  }, []);
  const es = st.lang === 'es';
  // The aggregate chart is the only instrument available for cases whose source licence prohibits
  // per-block replay. Scale it with the viewport height so it remains a legible, dominant drawing on
  // a tall display without taking an unbounded height from its own ResizeObserver.
  const compactChartHeight = Math.max(250, viewportHeight - 380);
  const tabletChartHeight = Math.max(300, viewportHeight - 500);
  const replayChartHeight = viewportWidth <= 760
    ? compactChartHeight
    : viewportWidth <= 900
      ? tabletChartHeight
    : Math.min(900, Math.max(610, Math.round(viewportHeight * 0.6)));
  const productionChartHeight = viewportWidth <= 760
    ? compactChartHeight
    : viewportWidth <= 900
      ? tabletChartHeight
    : viewportHeight >= 1200
      ? Math.min(960, Math.round(viewportHeight * 0.64))
      : Math.min(760, Math.max(360, viewportHeight - 260));

  const dims = useMemo<[number, number, number]>(
    () => (st.trace ? [st.trace.instance.dims[0], st.trace.instance.dims[1], st.trace.instance.dims[2]] : [1, 1, 1]),
    [st.trace],
  );

  // the slice through the middle of the model, and the bench where the most rock is actually moved
  const defaultNorthing = Math.floor(dims[1] / 2);
  const defaultBench = useMemo(() => {
    const pob = st.method?.periodOfBlock;
    const lv = st.trace?.blocks?.level;
    if (!pob || !lv) return Math.max(0, dims[2] - 1);
    const perLevel = new Array<number>(dims[2]).fill(0);
    for (let b = 0; b < lv.length; b++) if (pob[b] >= 0) perLevel[lv[b]]++;
    let best = 0;
    for (let i = 1; i < perLevel.length; i++) if (perLevel[i] > perLevel[best]) best = i;
    return best;
  }, [st.method, st.trace, dims]);

  if (st.error) return <div data-instrument="" className="pf-tool-loading"><Callout variant="honest" title="Data">{st.error}</Callout></div>;
  if (!st.trace || !st.manifest || !st.method) return <div data-instrument="" className="pf-tool-loading" role="status">{es ? 'Cargando...' : 'Loading...'}</div>;

  const { trace, manifest, method } = st;
  const guardAvailable = trace.learned?.guard?.live_available === true;
  // The baked controls in older releases included the PCPSP and operability
  // rows in this envelope. Derive the displayed range from comparable CPIT
  // schedules so a stale artifact cannot repeat that misleading comparison.
  const comparableGaps = trace.methods.filter(hasComparableCpitBound).map((m) => m.gapPct);
  const bestGap = comparableGaps.length ? Math.min(...comparableGaps) : null;
  const worstGap = comparableGaps.length ? Math.max(...comparableGaps) : null;
  const northingAt = northing ?? defaultNorthing;
  const benchAt = bench ?? defaultBench;
  const T = trace.scenario.periods;
  const p = method.periods[st.cursor];
  const label = stageLabel(trace, method, st.cursor, st.lang);
  const hasBlocks = Boolean(trace.blocks);
  const lastMining = [...method.periods].reverse().find((r) => r.blocks > 0)?.t ?? 0;
  // A plan that runs over a capacity has no gap: the bound prices feasible plans only. Read from the
  // record, so the label follows the data rather than the method's name (see lib/feasibility.ts).
  const resources = trace.scenario.resources;
  const overrun = largestOverrun(method.periods);
  const optionSuffix = (m: typeof method): string => {
    const over = largestOverrun(m.periods);
    if (over) return ` (${overrunText(over, resources, true)})`;
    return hasComparableCpitBound(m) ? ` (${dec(m.gapPct, 2)}%)` : '';
  };

  const stage = hasBlocks ? (
    <div className="pf-stagewrap">
      <ScheduleView3D
        x={trace.blocks!.x}
        y={trace.blocks!.y}
        level={trace.blocks!.level}
        grade={trace.blocks!.grade}
        inPit={trace.blocks!.inPit}
        periodOfBlock={method.periodOfBlock!}
        dims={dims}
        nPeriods={T}
        cursor={st.cursor}
        mode={mode}
        theme={st.theme}
        lang={st.lang}
      />
      <div className="pf-hud">
        <div className="pf-hud-label">
          <div className="pf-hud-title">{label.title}</div>
          <div className="pf-hud-sub">{label.sub}</div>
        </div>
        <div className="pf-hud-grid">
          <div className="pf-hud-row"><span className="pf-hud-val">{fmtMoney(p?.cumNpv ?? 0)}</span><span className="pf-hud-key">{es ? 'NPV acum' : 'cum NPV'}</span></div>
          <div className="pf-hud-row"><span className="pf-hud-val">{hasComparableCpitBound(method) ? fmtMoney(method.bound) : '-'}</span><span className="pf-hud-key">{hasComparableCpitBound(method) ? (es ? 'cota CPIT' : 'CPIT bound') : (es ? 'cota del problema' : 'problem bound')}</span></div>
          {overrun ? (
            <div className="pf-hud-row pf-warn" data-testid="hud-infeasible"><span className="pf-hud-val">+{dec(overrun.pct, 1)}%</span><span className="pf-hud-key">{es ? 'sobre capacidad' : 'over capacity'}</span></div>
          ) : (
            <div className="pf-hud-row"><span className="pf-hud-val">{hasComparableCpitBound(method) ? `${dec(method.gapPct, 2)}%` : '-'}</span><span className="pf-hud-key">{es ? 'brecha' : 'gap'}</span></div>
          )}
          <div className="pf-hud-row"><span className="pf-hud-val">{p?.components ?? 0}</span><span className="pf-hud-key">{es ? 'fragmentos' : 'components'}</span></div>
        </div>
      </div>
    </div>
  ) : (
    <div className="pf-panel pf-replay-summary">
      <h3>{es ? 'Programa agregado del caso publicado' : 'Aggregate schedule for the published case'}</h3>
      <ProductionChart periods={method.periods} bound={method.bound} theme={st.theme} height={replayChartHeight} />
      <Callout variant="note" title={es ? 'Sin replay 3D para esta instancia' : 'No 3D replay for this instance'}>
        {es
          ? 'MineLib concede descarga académica y no redistribución, así que ningún plan por bloque de una instancia publicada entra en este repositorio. Este caso muestra números y gráficos reales, no un depósito distinto disfrazado.'
          : 'MineLib grants an academic download and not redistribution, so no per-block schedule of a published instance enters this repository. This case shows real numbers and charts, not a different deposit dressed up as this one.'}
        <div style={{ marginTop: 6 }}>{trace.instance.licence}</div>
      </Callout>
      <p className="pf-cap pf-muted">{es ? 'Se muestran los agregados comprometidos por período; no se reconstruyen bloques que no se pueden redistribuir.' : 'Committed period aggregates are shown; blocks that cannot be redistributed are not reconstructed.'}</p>
    </div>
  );

  const tabs = [
    {
      id: 'stage',
      label: es ? 'Rajo 3D' : '3D pit',
      content: (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%', minHeight: 0 }}>
          <div className="pf-row">
            {(['schedule', 'grade', 'mined'] as StageMode[]).map((m) => (
              <button key={m} className={`pf-chip${mode === m ? ' on' : ''}`} onClick={() => setMode(m)}>
                {m === 'schedule' ? (es ? 'paredes por año' : 'walls by year') : m === 'grade' ? (es ? 'ley' : 'grade') : (es ? 'material extraído' : 'mined material')}
              </button>
            ))}
            <span className="pf-cap pf-muted">
              {mode === 'schedule'
                ? (es ? 'Cada bloque en pie junto a uno ya extraído toma el período del vecino que lo expuso.' : 'Each standing block next to an already mined one takes the period of the neighbour that exposed it.')
                : mode === 'grade'
                  ? (es ? 'El remanente sin extraer, coloreado por ley.' : 'The unmined remainder, coloured by grade.')
                  : (es ? 'El sólido extraído. Es la vista honesta del volumen, y no es un rajo.' : 'The extracted solid. An honest view of the volume, and not a pit.')}
            </span>
          </div>
          {stage}
        </div>
      ),
    },
    {
      id: 'sections',
      label: es ? 'Perfil y planta' : 'Profile and plan',
      content: !hasBlocks ? stage : (
        <div className="pf-split" style={{ height: '100%' }}>
          <div className="pf-panel">
            <h4>{es ? 'Perfil del rajo' : 'Pit profile'}</h4>
            <label className="pf-ctl">
              <span>{es ? 'norte' : 'northing'} <b>{northingAt}</b></span>
              <input type="range" min={0} max={dims[1] - 1} value={northingAt} onChange={(e) => setNorthing(+e.target.value)} />
            </label>
            <div style={{ flex: '1 1 auto', minHeight: 220 }}>
              <PitProfile {...trace.blocks!} periodOfBlock={method.periodOfBlock!} dims={dims} nPeriods={T} cursor={st.cursor} theme={st.theme} northing={northingAt} />
            </div>
            <p className="pf-cap pf-muted">
              {es ? 'Elevación contra este, con la topografía y la superficie del rajo por período. Es el dibujo que la disciplina lee' : 'Elevation against easting, with the topography and the pit surface per period. This is the drawing the discipline reads'} <Cite id="morales2015" />.
            </p>
          </div>
          <div className="pf-panel">
            <h4>{es ? 'Planta del banco' : 'Bench plan'}</h4>
            <label className="pf-ctl">
              <span>{es ? 'banco' : 'bench'} <b>{benchAt}</b></span>
              <input type="range" min={0} max={dims[2] - 1} value={benchAt} onChange={(e) => setBench(+e.target.value)} />
            </label>
            <div style={{ flex: '1 1 auto', minHeight: 220 }}>
              <BenchPlan {...trace.blocks!} periodOfBlock={method.periodOfBlock!} dims={dims} nPeriods={T} cursor={st.cursor} theme={st.theme} bench={benchAt} />
            </div>
            <p className="pf-cap pf-muted">
              {es ? 'Un banco desde arriba, por período. Aquí se ve si un año es un volumen operable o fragmentos sueltos' : 'One bench from above, by period. This is where a year is visibly one workable volume or loose fragments'} <Cite id="bai2018" />.
            </p>
          </div>
        </div>
      ),
    },
    {
      id: 'production',
      label: es ? 'Producción y NPV' : 'Production and NPV',
      content: (
        <SubTabs ariaLabel={es ? 'Vistas de producción' : 'Production views'} tabs={[
          {
            id: 'volumes-value', label: es ? 'Volúmenes y valor' : 'Volumes and value',
            content: <div className="pf-panel">
              <h4>{es ? 'Producción y NPV acumulado' : 'Production and cumulative NPV'}</h4>
              <ProductionChart periods={method.periods} bound={method.bound} theme={st.theme} height={productionChartHeight} />
              <p className="pf-cap pf-muted">
                {es ? 'Barras de mineral y lastre por período, NPV acumulado en el eje derecho, y la cota certificada como referencia' : 'Ore and waste bars per period, cumulative NPV on the right axis, and the certified bound as the reference'} <Cite id="morales2015" />.
              </p>
            </div>,
          },
          {
            id: 'capacity', label: es ? 'Capacidad' : 'Capacity',
            content: <div className="pf-panel">
              <h4>{es ? 'Uso de capacidad' : 'Capacity utilisation'}</h4>
              <CapacityChart periods={method.periods} names={trace.scenario.resources.map((r) => resourceLabel(r.name))} theme={st.theme} height={productionChartHeight} />
              <p className="pf-cap pf-muted">
                {es ? 'La línea muestra el uso; 100% indica una capacidad vinculante.' : 'The line shows capacity use; 100% is the binding limit.'}
              </p>
            </div>,
          },
          {
            id: 'grade-strip', label: es ? 'Ley y razón' : 'Grade and strip ratio',
            content: <div className="pf-panel">
              <h4>{trace.instance.gradeSource
                ? (es ? 'Ley de cabeza y razón lastre-mineral' : 'Head grade and strip ratio')
                : (es ? 'Razón lastre-mineral' : 'Strip ratio')}</h4>
              <GradeStripChart periods={method.periods} theme={st.theme} gradeAvailable={Boolean(trace.instance.gradeSource)} height={productionChartHeight} />
              <p className="pf-cap pf-muted">
                {trace.instance.gradeSource
                  ? (es ? 'La ley procede del modelo de bloques o de la semilla sintética. El descuento puede adelantar mineral de mayor ley; la curva permite verificarlo.' : `Source grade: ${trace.instance.gradeSource}. Discounting can pull higher grade forward; the curve lets you check.`)
                  : (es ? 'La fuente MineLib no proporciona ley por bloque para este caso. Se muestra solo la razón lastre-mineral.' : 'The MineLib source has no block grade for this case. Only strip ratio is shown.')}
              </p>
            </div>,
          },
          {
            id: 'spatial-coherence', label: es ? 'Coherencia espacial' : 'Spatial coherence',
            content: <div className="pf-panel">
              <h4>{es ? 'Coherencia espacial' : 'Spatial coherence'}</h4>
              <CoherenceChart periods={method.periods} theme={st.theme} height={productionChartHeight} />
              <p className="pf-cap pf-muted">
                {es ? 'Componentes conexas por período y la fracción en la mayor. Chicoisne et al. predicen que un plan por bloque se dispersa; esto lo mide en vez de suponerlo' : 'Connected components per period and the share in the largest. Chicoisne et al. predict a block-level schedule scatters; this measures it instead of assuming'} <Cite id="chicoisne2012" />.
              </p>
            </div>,
          },
        ]} />
      ),
    },
    {
      id: 'methods',
      label: es ? 'Métodos' : 'Methods',
      content: (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <FrontierPolicyPanel trace={trace} es={es} />
          <MethodBars rows={trace.methods.filter((m) => !m.method.startsWith('destination-')).map((m) => ({ method: methodDisplayName(m.method, st.lang), gapPct: m.gapPct, npv: m.npv, runtimeMs: m.runtimeMs, comparable: hasComparableCpitBound(m) }))} />
          <Callout variant="note" title={es ? 'Como leer esto' : 'How to read this'}>
            {es
              ? 'La pista es la cota certificada CPIT usada para este caso y el relleno es el NPV capturado por cada plan CPIT. Lo rayado muestra la brecha a la misma escala. La cota no es un plan: BZ aproxima el óptimo LP dentro de su tolerancia cuando converge; en otros casos puede usarse la cota más holgada del Algoritmo 4. min-width es el mejor plan suavizado hacia un ancho operable con las mismas capacidades: un plan CPIT factible, dibujado con su brecha, que por regla no compite por el mejor: suavizar casi siempre cuesta valor y puede ganar un poco donde un bloque absorbido pasa a un período anterior. Los planes con destino resuelven PCPSP contra su propia cota y aparecen solo en la tabla.'
              : 'The track is the certified CPIT bound for this case; the fill is the NPV captured by each CPIT plan, and hatching shows its gap on the same scale. The bound is not a plan: BZ approximates the LP optimum within tolerance when it converges; otherwise the looser Algorithm 4 bound may be used. min-width is the best plan smoothed toward a workable width under the same capacities: a feasible CPIT plan, drawn with its gap, that by rule does not compete for the best: smoothing almost always costs value and can gain a little where an absorbed block moves to an earlier period. The destination plans solve PCPSP against their own bound and appear in the table only.'}{' '}
            <Cite id="chicoisne2012" /> <Cite id="munoz2017" />
          </Callout>
          <div className="pf-scroll-x">
            <table className="pf-table">
              <thead>
                <tr>
                  <th>{es ? 'método' : 'method'}</th><th>NPV</th><th>{es ? 'cota' : 'bound'}</th>
                  <th>{es ? 'brecha' : 'gap'}</th><th>{es ? 'tiempo' : 'time'}</th><th>{es ? 'bloques' : 'blocks'}</th><th>{es ? 'notas' : 'notes'}</th>
                </tr>
              </thead>
              <tbody>
                {trace.methods.map((m) => {
                  const over = largestOverrun(m.periods);
                  return (
                    <tr key={m.method} data-infeasible={over ? 'true' : undefined}>
                      <td>{methodDisplayName(m.method, st.lang)}</td><td>{fmtMoney(m.npv)}</td><td>{hasComparableCpitBound(m) ? fmtMoney(m.bound) : '-'}</td>
                      <td className={over ? 'pf-warn' : undefined}>{over ? overrunText(over, resources, true) : hasComparableCpitBound(m) ? `${dec(m.gapPct, 2)}%` : '-'}</td><td>{fmtDuration(m.runtimeMs)}</td><td>{fmtInt(m.minedBlocks, st.lang)}</td>
                      <td style={{ textAlign: 'left' }} className="pf-cap pf-muted"><EngineText text={m.notes} lang={st.lang} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ),
    },
    {
      id: 'analysis',
      label: es ? 'Análisis' : 'Analysis',
      content: (
        <div className="pf-split pf-split--wide">
          <PanelBoundary title={es ? 'Superficie de sensibilidad' : 'Sensitivity surface'}>
            <SensitivitySurface trace={trace} theme={st.theme} es={es} />
          </PanelBoundary>
          {!hasBlocks && (
            <PanelBoundary title={es ? 'Capacidad por período' : 'Capacity by period'}>
              <CapacityChart
                periods={method.periods}
                names={resources.map((r) => resourceLabel(r.name))}
                theme={st.theme}
                height={productionChartHeight}
              />
              <p className="pf-cap pf-muted">
                {es
                  ? 'Diagnóstico construido con agregados comprometidos; no reconstruye bloques que la licencia no permite redistribuir.'
                  : 'A diagnostic from committed aggregates; it does not reconstruct blocks the licence does not allow us to redistribute.'}
              </p>
            </PanelBoundary>
          )}
          <PanelBoundary title={es ? 'Las dos cotas' : 'The two bounds'}>
            {trace.bound
              ? <BoundPanel bound={trace.bound} best={trace.methods.filter((m) => m.method !== 'beyond').reduce((a, b) => (a.npv >= b.npv ? a : b))} es={es} />
              : <Absent title={es ? 'Las dos cotas' : 'The two bounds'} what={es ? 'la cota conjunta' : 'the joint bound'} es={es} />}
          </PanelBoundary>
          <PanelBoundary title={es ? 'El carril aprendido' : 'The learned lane'}>
            {trace.learned
              ? <LearnedPanel learned={trace.learned} methods={trace.methods} es={es} />
              : <Absent title={es ? 'El carril aprendido' : 'The learned lane'} what={es ? 'el carril aprendido' : 'the learned lane'} es={es} />}
          </PanelBoundary>
          <PanelBoundary title={es ? 'Riesgo' : 'Risk'}>
            {trace.ensemble
              ? <RiskPanel ensemble={trace.ensemble} es={es} />
              : <Absent title={es ? 'Riesgo' : 'Risk'} what={es ? 'el ensemble de incertidumbre' : 'the uncertainty ensemble'} es={es} />}
          </PanelBoundary>
          <div className="pf-panel">
            <h4>{es ? 'Métodos' : 'Methods'}</h4>
            {Object.entries(trace.bound?.skipped_methods ?? {}).map(([name, why]) => (
              <p className="pf-cap pf-warn" key={name}>
                <strong>{name}</strong>{' '}
                {es ? 'no corrió en este caso: ' : 'did not run on this case: '}
                <EngineText text={String(why)} />
              </p>
            ))}
            <p className="pf-cap pf-muted">
              {es
                ? 'La tabla nombra cada método y muestra sus resultados. Los planes con elección de destino resuelven PCPSP y se miden contra su cota LP; min-width cambia valor por un ancho operable con las mismas capacidades, así que su diferencia respecto del mejor plan CPIT mide el costo de ese cambio.'
                : 'The table names each method and shows its results. Destination-choice plans solve PCPSP and are measured against its LP bound; min-width trades value for workable width under the same capacities, so its difference from the best CPIT schedule measures the cost of that change.'}
            </p>
          </div>
        </div>
      ),
    },
    {
      id: 'evidence',
      label: es ? 'Controles' : 'Controls',
      content: (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <DegeneracyCollapse
            setMatches={trace.controls.dualitySetMatches}
            relativeError={exp(trace.controls.dualityBoundError, 1)}
          />
          {/* A row of PASS chips is a CLAIM. This tab has to be where the claim is backed, so each
              control now states what it asserts, what was actually measured on THIS case, and only then
              the verdict. The four chips read PASS, 0.0e+0, PASS, PASS, with nothing tying the number to
              the assertion it belonged to and no way to tell what had been compared with what. */}
          <div className="pf-scroll-x">
            <table className="pf-table pf-ctrl-table">
              <thead>
                <tr>
                  <th>{es ? 'control' : 'control'}</th>
                  <th className="wrap">{es ? 'qué afirma' : 'what it asserts'}</th>
                  <th className="wrap">{es ? 'medido en este caso' : 'measured on this case'}</th>
                  <th>{es ? 'veredicto' : 'verdict'}</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><code>duality-set</code></td>
                  <td className="wrap">{es
                    ? 'con tasa cero y capacidad ilimitada, el conjunto que CPIT extrae es exactamente el pit final de Lerchs-Grossmann'
                    : 'at rate zero with unlimited capacity, the set CPIT mines is exactly the Lerchs-Grossmann ultimate pit'}</td>
                  <td className="wrap">{es ? 'diferencia simétrica de conjuntos' : 'symmetric set difference'}:{' '}
                    <b>{trace.controls.dualitySetMatches ? '0' : '\u2260 0'}</b> {es ? 'bloques' : 'blocks'}</td>
                  <td><span className={'pf-badge ' + (trace.controls.dualitySetMatches ? 'pass' : 'fail')}>{trace.controls.dualitySetMatches ? 'PASS' : 'FAIL'}</span></td>
                </tr>
                <tr>
                  <td><code>duality-value</code></td>
                  <td className="wrap">{es
                    ? 'en ese mismo límite la cota certificada iguala el valor del pit final'
                    : 'in that same limit the certified bound equals the value of the ultimate pit'}</td>
                  <td className="wrap">{es ? 'error relativo' : 'relative error'}: <b>{exp(trace.controls.dualityBoundError, 1)}</b></td>
                  <td><span className={'pf-badge ' + (trace.controls.dualityBoundError < 1e-6 ? 'pass' : 'fail')}>{trace.controls.dualityBoundError < 1e-6 ? 'PASS' : 'FAIL'}</span></td>
                </tr>
                <tr>
                  <td><code>bound-dominates</code></td>
                  <td className="wrap">{es
                    ? 'ningún plan factible supera la cota. Un plan que la supera no es un plan mejor: es una cota rota o un plan infactible'
                    : 'no feasible schedule beats the bound. A schedule that beats it is not a better schedule: it is a broken bound or an infeasible plan'}</td>
                  <td className="wrap">{es ? 'mejor brecha' : 'best gap'}: <b>{dec(trace.controls.bestGapPct, 3) ?? '-'}%</b> ({es ? 'debe ser no negativa' : 'must be non-negative'})</td>
                  <td><span className={'pf-badge ' + (trace.controls.boundGeqFeasible ? 'pass' : 'fail')}>{trace.controls.boundGeqFeasible ? 'PASS' : 'FAIL'}</span></td>
                </tr>
                <tr>
                  <td><code>order-invariance</code></td>
                  <td className="wrap">{es
                    ? 'permutar el orden de entrada de los bloques no cambia el resultado. Si lo cambiara, el motor estaría leyendo el orden del archivo como si fuera información'
                    : 'permuting the input order of the blocks does not change the result. If it did, the engine would be reading file order as though it were information'}</td>
                  <td className="wrap">{es ? 'deriva de NPV bajo permutación' : 'NPV drift under permutation'}: <b>{exp(trace.controls.orderInvarianceError ?? 0, 1)}</b></td>
                  <td><span className={'pf-badge ' + (trace.controls.orderInvariant ? 'pass' : 'fail')}>{trace.controls.orderInvariant ? 'PASS' : 'FAIL'}</span></td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="pf-split pf-split--wide">
            <div className="pf-panel">
              <h4>{es ? 'Brechas CPIT comparables en este caso' : 'Comparable CPIT gaps on this case'}</h4>
              <p className="pf-cap">
                {es ? 'mejor' : 'best'} <b>{dec(bestGap, 2) ?? '-'}%</b> {' · '}
                {es ? 'peor' : 'worst'} <b>{dec(worstGap, 2) ?? '-'}%</b> {' · '}
                {es ? 'dispersión' : 'spread'}{' '}
                <b>{worstGap != null && bestGap != null
                  ? dec((worstGap - bestGap), 2)
                  : '-'}%</b>
              </p>
              <p className="pf-cap pf-muted">
                {trace.caseId === 'ctrl-abundant'
                  ? (es
                    ? 'La capacidad holgada no elimina las diferencias de período con descuento positivo. La planificación banco a banco y la secuencia de cáscaras anidadas siguen por detrás del mejor plan. ctrl-degenerate, con tasa cero y un período, es el control donde las brechas sí colapsan.'
                    : 'Loose capacity does not erase timing differences with positive discounting. Bench-by-bench and nested-shell schedules still trail the best schedule. The zero-rate, one-period ctrl-degenerate case is the control whose gaps collapse.')
                  : (es
                    ? 'Solo entran en este rango los planes CPIT que compiten por el mejor. Los planes con destino resuelven otro problema y min-width cambia valor por operabilidad a propósito, así que quedan fuera.'
                    : 'Only the CPIT plans that compete for the best enter this range. The destination plans solve another problem and min-width trades value for workability on purpose, so both are left out.')}
              </p>
            </div>

            <div className="pf-panel">
              <h4>{es ? 'Hechos del contrato de datos' : 'Data-contract facts'}</h4>
              <table className="pf-table pf-facts">
                <tbody>
                  {Object.entries(trace.contract.facts ?? {}).map(([k, v]) => (
                    <tr key={k}><td><code>{k}</code></td><td>{fmtInt(Number(v), st.lang)}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="pf-cap pf-muted">
                {es
                  ? 'Un modelo de bloques se vuelve instancia solo si pasa el contrato de ingesta. Estos son los números con los que pasó, no los que se esperaban.'
                  : 'A block model becomes an instance only if it passes the ingestion contract. These are the numbers it passed with, not the ones that were expected.'}
              </p>
            </div>
          </div>

          {trace.contract.flags.length > 0 && (
            <div className="pf-panel">
              <h4>{es ? 'Marcas del contrato de datos' : 'Data-contract flags'}</h4>
              <p className="pf-cap pf-muted">
                {es
                  ? 'Legales pero notables: el caso se acepta y la condición viaja hasta la pantalla en vez de quedarse en un log.'
                  : 'Legal but notable: the case is accepted and the condition rides all the way to the screen instead of staying in a log.'}
              </p>
              <ul className="pf-cap">
                {trace.contract.flags.map((f) => <li key={f.code}><code>{f.code}</code>: <EngineText text={f.detail} /></li>)}
              </ul>
            </div>
          )}

          <div className="pf-panel">
            <h4>{es ? 'Carril' : 'Lane'}</h4>
            <p className="pf-cap">
              <span className={'pf-badge ' + manifest.lane}>{manifest.lane}</span>{' '}
              {fmtInt(manifest.gate.n_blocks, st.lang)} {es ? 'bloques' : 'blocks'} {' · '}
              {fmtInt(manifest.gate.n_arcs, st.lang)} {es ? 'arcos' : 'arcs'} {' · '}
              {dec((manifest.gate.trace_bytes / 1024), 0)} kB {' · '}
              {dec((manifest.gate.offline_ms / 1000), 1)} s {es ? 'offline' : 'offline'}
            </p>
            {manifest.gate.reasons.length > 0 && (
              <ul className="pf-cap pf-muted">{manifest.gate.reasons.map((r) => <li key={r}><EngineText text={r} /></li>)}</ul>
            )}
          </div>

          <Callout variant="note" title={es ? 'Por qué estos y no una suite de tests' : 'Why these and not a test suite'}>
            {es
              ? 'Un test afirma que el código hace lo que su autor creyó. Estos controles afirman algo que se sabe con independencia del código: en el límite degenerado la respuesta es el pit final, calculado por otro algoritmo. Es la única clase de verificación que sobrevive a que el autor se equivoque en los dos lados a la vez.'
              : 'A test asserts that the code does what its author believed. These controls assert something known independently of the code: in the degenerate limit the answer is the ultimate pit, computed by a different algorithm. That is the only class of check that survives the author being wrong on both sides at once.'}{' '}
            <Cite id="lerchs1965" />
          </Callout>
        </div>
      ),
    },
  ];

  const labels: Record<string, { en: string; es: string }> = {
    stage: { en: '3D pit', es: 'Rajo 3D' },
    sections: { en: 'Profile and plan', es: 'Perfil y planta' },
    production: { en: 'Production', es: 'Producción' },
    methods: { en: 'Methods', es: 'Métodos' },
    analysis: { en: 'Analysis', es: 'Análisis' },
    evidence: { en: 'Controls', es: 'Controles' },
  };
  const analysisTab = tabs.find((tab) => tab.id === 'analysis')!;
  const evidenceTab = tabs.find((tab) => tab.id === 'evidence')!;
  const workbenchGroups = [
    ...tabs.filter((tab) => tab.id !== 'analysis' && tab.id !== 'evidence')
      .map((tab) => ({
        id: tab.id,
        label: labels[tab.id],
        content: <div className="pf-workbench-view">{tab.content}</div>,
      })),
    {
      id: 'diagnostics',
      label: { en: 'Diagnostics', es: 'Diagnóstico' },
      content: (
        <div className="pf-workbench-view">
          <div className="pf-diagnostics-tabs">
            <Tabs density="compact" ariaLabel={es ? 'Análisis y controles' : 'Analysis and controls'} tabs={[
              { id: analysisTab.id, label: labels.analysis[st.lang], content: analysisTab.content },
              { id: evidenceTab.id, label: labels.evidence[st.lang], content: evidenceTab.content },
            ]} />
          </div>
        </div>
      ),
    },
  ];
  const rail = [
    {
      id: 'period',
      label: { en: 'Period', es: 'Período' },
      content: (
        <div className="pf-rail">
        <div className="pf-group">
          <Link className="pf-story-entry" to={`/story/deposit?case=${encodeURIComponent(st.caseId)}&method=${encodeURIComponent(st.methodId)}&period=${st.cursor}`}>
            {es ? 'Recorrido guiado del caso' : 'Guided case story'}
          </Link>
        </div>
        <div className="pf-group">
          <h4>{es ? 'Reloj de períodos' : 'Period clock'}</h4>
          <label className="pf-ctl">
            <span>{es ? 'período' : 'period'} <b>{st.cursor + 1} / {T}</b></span>
            <input type="range" min={0} max={T - 1} value={st.cursor} onChange={(e) => { st.setPlaying(false); st.setCursor(+e.target.value); }} data-testid="cursor" data-control="period" />
          </label>
          <div className="pf-row">
            <button className="pf-chip" onClick={() => st.setPlaying(!st.playing)} data-testid="play">
              {st.playing ? (es ? 'pausa' : 'pause') : (es ? 'reproducir' : 'play')}
            </button>
            <button className="pf-chip" onClick={() => { st.setPlaying(false); st.setCursor(0); }}>{es ? 'inicio' : 'start'}</button>
            <button className="pf-chip" onClick={() => { st.setPlaying(false); st.setCursor(T - 1); }}>{es ? 'final' : 'end'}</button>
          </div>
          <div className="pf-legend">
            {Array.from({ length: T }, (_, k) => (
              <span key={k}><i style={{ background: periodCss(k, T) }} />{k + 1}</span>
            ))}
          </div>
          <p className="pf-cap pf-muted">
            {es ? `Vida efectiva: ${lastMining} de ${T} períodos con extracción.` : `Effective life: ${lastMining} of ${T} periods actually mine.`}
          </p>
        </div>

        </div>
      ),
    },
    {
      id: 'method',
      label: { en: 'Method', es: 'Método' },
      content: (
        <div className="pf-rail">
        <div className="pf-group">
          <h4>{es ? 'Método' : 'Method'}</h4>
          <select value={st.methodId} onChange={(e) => st.setMethodId(e.target.value)} aria-label={es ? 'Método' : 'Method'} data-control="method">
            {trace.methods.map((m) => (
              <option key={m.method} value={m.method} title={`${methodDisplayName(m.method, st.lang)}${optionSuffix(m)}`}>
                {m.unreliable ? '! ' : ''}{methodDisplayName(m.method, st.lang)}
              </option>
            ))}
          </select>
          {overrun && (
            <p className="pf-cap pf-warn" data-testid="method-infeasible">
              <strong>{overrunText(overrun, resources)}.</strong>{' '}
              {es
                ? 'Este plan no respeta la capacidad, así que no se puede ejecutar tal como se dibuja y su NPV no se compara con la cota certificada.'
                : 'This plan does not respect capacity, so it cannot be run as drawn and its NPV is not compared with the certified bound.'}
            </p>
          )}
          {/* The warning belongs WHERE THE METHOD IS CHOSEN. A worst case written on a methodology
              page is a caveat; the same fact next to the selector is a guard. And where the exact
              plan is in the same bake, the number shown is a MEASUREMENT of this case rather than a
              prediction about cases like it. */}
          {method.measuredVsExact != null && (
            <p className={`pf-cap ${method.unreliable ? 'pf-warn' : 'pf-muted'}`}>
              {method.unreliable && (
                <strong>{es ? 'Poco fiable en este caso. ' : 'Unreliable on this case. '}</strong>
              )}
              {es ? 'Medido aquí: ' : 'Measured here: '}
              <b>{dec((100 * method.measuredVsExact), 1)}%</b>{' '}
              {es
                ? 'del plan exacto que aproxima. No es una predicción: ambos métodos están en este mismo horneado, contra la misma cota.'
                : 'of the exact plan it approximates. Not a prediction: both methods are in this same bake, against the same bound.'}
              {guardAvailable && method.flaggedByRule && (
                <>
                  {' '}
                  {es
                    ? 'La regla validada de fallas también marca este caso.'
                    : 'The independently validated failure rule also flags this case.'}
                </>
              )}
            </p>
          )}
          {method.measuredVsExact == null && method.unreliable && (
            <p className="pf-cap pf-warn">
              <strong>{es ? 'Poco fiable en este caso.' : 'Unreliable on this case.'}</strong>{' '}
              {es
                ? 'No se horneó el plan exacto; esta advertencia viene de una regla validada y no es una medición de este caso.'
                : 'The exact plan was not baked; this warning comes from a validated rule and is not a measurement of this case.'}
            </p>
          )}
          {method.measuredVsExact == null && method.method === 'learned' && !guardAvailable && !method.unreliable && (
            <p className="pf-cap pf-muted">
              <strong>{es ? 'Guarda no disponible. ' : 'Guard unavailable. '}</strong>
              {es
                ? 'Ninguna regla superó los umbrales de validación independiente; esta vista previa no clasifica el caso como seguro. La comparación exacta sigue siendo la medida del caso.'
                : 'No rule met the independent validation thresholds; this preview does not classify the case as safe. The exact comparator remains the case-specific measurement.'}
            </p>
          )}
          <SelectionReadout method={method} period={p} share={p?.largestComponentShare ?? 0} infeasible={overrun?.pct ?? null} provenance={manifest.real_or_synthetic} />
        </div>

        </div>
      ),
    },
    {
      id: 'scenario',
      label: { en: 'Scenario', es: 'Escenario' },
      content: (
        <div className="pf-rail">
        <details className="pf-group pf-scenario" open={scenarioOpen}
          onToggle={(event) => setScenarioOpen(event.currentTarget.open)}>
          <summary>{es ? 'Escenario' : 'Scenario'}</summary>
          {/* A label/value list, not a stack of paragraphs. Each of these facts used to be its own <p>
              with its own margin, which turned four short facts into 183px of rail. They are static
              context for the case, so they should read as a compact reference block and take the space
              of one. */}
          <dl className="pf-kv">
            <div><dt>{es ? 'períodos' : 'periods'}</dt><dd>{T}</dd></div>
            <div><dt>{es ? 'tasa' : 'rate'}</dt><dd>{dec((trace.scenario.discountRate * 100), 0)}%</dd></div>
            {trace.scenario.resources.map((r) => (
              <div key={r.id}>
                <dt>{resourceLabel(r.name)}</dt>
                <dd>{fmtTonnes(r.limitPerPeriod[0])}<i>/{es ? 'período' : 'period'}</i></dd>
              </div>
            ))}
            {trace.published.best_known_gap_pct != null && (
              <div>
                <dt>{es ? 'brecha publicada' : 'published gap'}</dt>
                <dd>{dec(trace.published.best_known_gap_pct, 2)}%</dd>
              </div>
            )}
          </dl>
          {trace.scenario.declared && (
            <p className="pf-cap pf-muted pf-declared">
              <span className="pf-badge">{es ? 'escenario declarado' : 'declared scenario'}</span>
            </p>
          )}
        </details>
        </div>
      ),
    },
  ];
  return (
    <CaseWorkbench
      caseId={st.caseId}
      source={manifest.real_or_synthetic}
      controls={{ period: st.cursor, method: st.methodId, stageMode: mode, northing: northingAt, bench: benchAt }}
      cases={{ cases: caseDefs, selectedId: st.caseId, onSelect: st.setCaseId, lang: st.lang, ariaLabel: es ? 'Selector de casos' : 'Case selector', layout: 'select', deepLink: true }}
      rail={rail}
      railWidth={170}
      tabDensity="compact"
      railLabel={{ en: 'Case controls', es: 'Controles del caso' }}
      groups={workbenchGroups}
      context={{
        label: { en: 'Case context', es: 'Contexto del caso' },
        content: <div className="pf-panel"><h3>{es ? trace.title.es : trace.title.en}</h3><p>{es ? trace.role.es : trace.role.en}</p><p>{es ? 'Fuente:' : 'Source:'} {manifest.real_or_synthetic}; {fmtInt(manifest.instance.n_blocks, st.lang)} {es ? 'bloques' : 'blocks'}; {fmtInt(manifest.instance.n_precedence_arcs, st.lang)} {es ? 'arcos de precedencia' : 'precedence arcs'}.</p><p>{es ? 'Los resultados son los artefactos de este caso y sus controles declarados; los métodos que resuelven otro problema se informan por separado.' : 'Results are this case’s committed artifacts and declared controls; methods that solve a different problem are reported separately.'}</p></div>,
      }}
      noteFit
      focus={{ railLayout: 'disclosure' }}
    />
  );
}
