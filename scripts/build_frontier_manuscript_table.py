from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

def build(root: Path) -> None:
    root = root.resolve()
    sys.path.insert(0, str(root / 'data-pipeline'))
    from pipeline.model.frontier_evidence import validate_frontier_evaluation_summary

    source = root / 'notebooks/data/frontier-evaluation-summary.json'
    data = json.loads(source.read_text(encoding='utf-8'))
    audit = validate_frontier_evaluation_summary(data)
    synthetic = data['synthetic_cases']
    product = [row for row in data['product_cases'] if row['status'] in {'partial', 'complete'}]
    synthetic_summary = data['synthetic_summary']
    paired_interval = synthetic_summary['frontier_minus_classical_normalized_npv_seed_clustered_interval']
    differences = [row['frontier_minus_classical_normalized_npv'] for row in synthetic]
    mean_difference = sum(differences) / len(differences)
    wins = sum(row['normalized_npv'] > row['classical_normalized_npv'] for row in synthetic)

    def product_wins(method: str) -> tuple[int, int]:
        comparisons = [
            pair for row in product for pair in row['paired_baseline_methods']
            if pair['method'] == method
        ]
        return sum(pair['frontier_minus_baseline_npv'] > 0 for pair in comparisons), len(comparisons)

    greedy_wins, greedy_n = product_wins('toposort-greedy')
    expected_wins, expected_n = product_wins('toposort-expected')
    local_wins, local_n = product_wins('cpitD-local-search')
    ss = synthetic_summary
    rows = [
        ('Registered synthetic cases', str(len(synthetic))),
        ('Schedule outcomes', f"{ss['partial']} partial; {ss['failed']} failed"),
        ('Mean normalized NPV among valid schedules', f"{ss['mean_normalized_npv_feasible']:.6f}"),
        ('Median normalized NPV among valid schedules', f"{ss['median_normalized_npv_feasible']:.3f}"),
        ('Paired mean difference vs greedy TopoSort',
         f"{mean_difference:.3f} [{paired_interval['lower']:.3f}, {paired_interval['upper']:.3f}]"),
        ('Seeds where frontier NPV exceeds greedy', f"{wins}/{len(synthetic)}"),
    ]
    product_rows = [
        ('Greedy TopoSort', greedy_wins, greedy_n),
        ('Exact expected-time TopoSort', expected_wins, expected_n),
        ('CPIT-D local search', local_wins, local_n),
    ]
    table = [
        '% Generated from notebooks/data/frontier-evaluation-summary.json after contract validation.',
        f"% Retained case audit: {audit}",
        r'\begin{table}[ht]',
        r'\centering\small',
        r'\caption{State-conditioned policy outcomes on the frozen synthetic test. All 500 registered cases enter the reported denominators.}',
        r'\label{tab:frontier-measured-summary}',
        r'\begin{tabular}{>{\raggedright\arraybackslash}p{0.62\linewidth}>{\raggedleft\arraybackslash}p{0.28\linewidth}}',
        r'\toprule Measure & Result \\',
        r'\midrule',
    ]
    for label, value in rows:
        table.append(f"{label} & {value}" + r' \\')
    table += [
        r'\bottomrule',
        r'\end{tabular}',
        r'\vspace{2pt}',
        r'\parbox{0.98\linewidth}{\footnotesize The paired interval is a 95\% seed-cluster interval. Positive mean difference is reported alongside the zero median NPV and limited coverage; it does not establish practical schedule utility.}',
        r'\end{table}',
        r'\begin{table}[ht]',
        r'\centering\small',
        r'\caption{Frontier-policy pairwise wins on the eleven supported fixed product cases. These counts are descriptive and are not a population estimate.}',
        r'\label{tab:frontier-product-comparisons}',
        r'\begin{tabular}{>{\raggedright\arraybackslash}p{0.58\linewidth}>{\centering\arraybackslash}p{0.24\linewidth}}',
        r'\toprule Comparator & Frontier wins / scored cases \\',
        r'\midrule',
    ]
    for method, method_wins, method_n in product_rows:
        table.append(f"{method} & {method_wins}/{method_n}" + r' \\')
    table += [
        r'\bottomrule',
        r'\end{tabular}',
        r'\vspace{2pt}',
        r'\parbox{0.98\linewidth}{\footnotesize Two additional registered product cases failed closed and are excluded from pairwise scoring. Eleven partial schedules are included.}',
        r'\end{table}',
    ]
    out = root / 'manuscripts/state-conditioned-frontier-policy/generated_frontier_summary.tex'
    out.write_text('\n'.join(table) + '\n', encoding='utf-8', newline='\n')
    print(f'Wrote {out.relative_to(root)} from {len(synthetic)} synthetic rows and {len(data["product_cases"])} product rows; audit={audit}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    build(parser.parse_args().root)
