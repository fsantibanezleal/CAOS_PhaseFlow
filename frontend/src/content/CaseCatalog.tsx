import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';
import { useShellLang } from '@fasl-work/caos-app-shell';
import { dec, fmtInt, loadIndex, loadManifest } from '../lib/artifacts.ts';
import { buildCaseCatalog, type CaseCatalogCard } from '../lib/caseCatalog.ts';

const T = {
  title: { en: 'Explore the case evidence', es: 'Explora los casos y su evidencia' },
  intro: {
    en: 'Every registered case, with its data origin and the result boundary shown before you open the workbench.',
    es: 'Cada caso registrado, con el origen de sus datos y el límite de sus resultados antes de abrir el banco de trabajo.',
  },
  total: { en: 'cases', es: 'casos' },
  real: { en: 'real-data cases', es: 'casos con datos reales' },
  synthetic: { en: 'synthetic studies', es: 'estudios sintéticos' },
  filter: { en: 'Filter cases by data origin', es: 'Filtrar casos por origen de datos' },
  all: { en: 'All cases', es: 'Todos los casos' },
  realFilter: { en: 'Real data', es: 'Datos reales' },
  syntheticFilter: { en: 'Synthetic', es: 'Sintéticos' },
  published: { en: 'Real data · published benchmark', es: 'Datos reales · benchmark publicado' },
  declared: { en: 'Real data · declared scenario', es: 'Datos reales · escenario declarado' },
  syntheticTag: { en: 'Synthetic study', es: 'Estudio sintético' },
  liveLane: { en: 'Browser-run inputs', es: 'Datos ejecutables en el navegador' },
  replayLane: { en: 'Committed offline results', es: 'Resultados fuera de línea guardados' },
  blocks: { en: 'Blocks', es: 'Bloques' },
  periods: { en: 'Periods', es: 'Períodos' },
  comparableResult: { en: 'Best comparable schedule gap', es: 'Brecha del mejor plan comparable' },
  noResult: { en: 'No comparable schedule result recorded', es: 'No hay un resultado comparable registrado' },
  openCase: { en: 'Open this case', es: 'Abrir este caso' },
  loadError: {
    en: 'The case catalog could not be loaded. The case selector remains available in the App.',
    es: 'No se pudo cargar el catálogo de casos. El selector sigue disponible en la aplicación.',
  },
  loading: { en: 'Loading the case inventory…', es: 'Cargando el inventario de casos…' },
  empty: { en: 'No cases match this filter.', es: 'Ningún caso coincide con este filtro.' },
  category: {
    en: { published: 'Published benchmark', declared: 'Declared scenario', control: 'Control', deposit: 'Deposit study', regime: 'Operating regime' },
    es: { published: 'Benchmark publicado', declared: 'Escenario declarado', control: 'Control', deposit: 'Estudio de yacimiento', regime: 'Régimen operativo' },
  },
} as const;
type TextKey = Exclude<keyof typeof T, 'category'>;

type Filter = 'all' | 'real' | 'synthetic';

export default function CaseCatalog() {
  const lang = useShellLang() as 'en' | 'es';
  const [cards, setCards] = useState<CaseCatalogCard[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [filter, setFilter] = useState<Filter>('all');

  useEffect(() => {
    let current = true;
    void loadIndex()
      .then(async (index) => {
        const manifests = await Promise.all(index.cases.map((entry) => loadManifest(entry.case_id)));
        return buildCaseCatalog(index, manifests);
      })
      .then((result) => { if (current) setCards(result); })
      .catch(() => { if (current) setFailed(true); });
    return () => { current = false; };
  }, []);

  const counts = useMemo(() => ({
    real: cards?.filter((card) => card.evidenceClass !== 'synthetic').length ?? 0,
    synthetic: cards?.filter((card) => card.evidenceClass === 'synthetic').length ?? 0,
  }), [cards]);
  const visible = cards?.filter((card) => filter === 'all'
    || (filter === 'real' ? card.evidenceClass !== 'synthetic' : card.evidenceClass === 'synthetic')) ?? [];
  const label = (key: TextKey) => T[key][lang];

  return (
    <section className="pf-case-catalog" aria-labelledby="pf-case-catalog-title" data-testid="case-catalog">
      <header className="pf-case-catalog-header">
        <div>
          <h2 id="pf-case-catalog-title">{label('title')}</h2>
          <p>{label('intro')}</p>
        </div>
        {cards && <p className="pf-case-catalog-count" data-testid="case-catalog-count" aria-live="polite">
          <strong>{fmtInt(cards.length, lang)}</strong> {label('total')} · <strong>{fmtInt(counts.real, lang)}</strong> {label('real')} · <strong>{fmtInt(counts.synthetic, lang)}</strong> {label('synthetic')}
        </p>}
      </header>

      {cards === null && !failed && <p role="status">{label('loading')}</p>}
      {failed && <div className="pf-case-catalog-error" role="alert">
        <p>{label('loadError')}</p>
        <Link to="/app">{lang === 'es' ? 'Abrir la aplicación' : 'Open the App'}</Link>
      </div>}

      {cards && <>
        <div className="pf-case-catalog-filters" role="group" aria-label={label('filter')}>
          {(['all', 'real', 'synthetic'] as const).map((key) => {
            const count = key === 'all' ? cards.length : counts[key];
            const filterLabel = key === 'all' ? label('all') : key === 'real' ? label('realFilter') : label('syntheticFilter');
            return <button key={key} type="button" aria-pressed={filter === key} data-case-filter={key}
              onClick={() => setFilter(key)}>
              {filterLabel} <span>({fmtInt(count, lang)})</span>
            </button>;
          })}
        </div>
        <p className="pf-case-catalog-visible" data-testid="case-catalog-visible-count" aria-live="polite">
          {fmtInt(visible.length, lang)} {label('total')}
        </p>
        {visible.length === 0 ? <p role="status">{label('empty')}</p> :
          <div className="pf-case-catalog-grid" data-testid="case-catalog-grid">
            {visible.map((card) => <CaseCard key={card.id} card={card} lang={lang} />)}
          </div>}
      </>}
    </section>
  );
}

function CaseCard({ card, lang }: { card: CaseCatalogCard; lang: 'en' | 'es' }) {
  const provenance = T[card.evidenceClass === 'synthetic' ? 'syntheticTag' : card.evidenceClass][lang];
  const category = (T.category[lang] as Record<string, string>)[card.category]
    ?? (lang === 'es' ? 'Caso sintético' : 'Synthetic case');
  const lane = T[card.lane === 'live' ? 'liveLane' : 'replayLane'][lang];
  return (
    <article className="pf-case-card" data-case-id={card.id} data-evidence-class={card.evidenceClass} data-lane={card.lane}>
      <div className="pf-case-card-badges">
        <span className={`pf-case-badge is-${card.evidenceClass}`}>{provenance}</span>
        <span className="pf-case-badge">{category}</span>
        <span className="pf-case-badge is-lane">{lane}</span>
      </div>
      <h3>{card.title[lang]}</h3>
      <p className="pf-case-card-role">{card.role[lang]}</p>
      <dl className="pf-case-card-scale">
        <div><dt>{T.blocks[lang]}</dt><dd>{fmtInt(card.blocks, lang)}</dd></div>
        <div><dt>{T.periods[lang]}</dt><dd>{fmtInt(card.periods, lang)}</dd></div>
      </dl>
      <p className="pf-case-card-result">
        <span>{T.comparableResult[lang]}</span>
        <strong>{card.bestGapPct === null ? T.noResult[lang] : `${dec(card.bestGapPct, 2)}%`}</strong>
      </p>
      <Link className="pf-case-card-link" to={`/app?case=${encodeURIComponent(card.id)}`}>
        {T.openCase[lang]} <span aria-hidden="true">→</span>
      </Link>
    </article>
  );
}
