"""Build the mirrored, executable frontier-state and feasibility-mask notebook pair."""
from __future__ import annotations

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
TOPIC = "04-learned-surrogates"

TEXT = {
    "en": {
        "title": "Construct and inspect a feasible mining frontier",
        "sections": [
            ("Objectives", "Follow one generated block graph from its seeded source through admissible actions to an independently checked schedule. By the end, you can explain why a precedence frontier alone is insufficient, inspect the two resource limits separately, and distinguish a complete horizon from a deliberate early stop. This is an implementation notebook: the calls below import the same product modules used by the planned offline runner. The generated values are synthetic method-development data. They are not MineLib observations, a trained result, or an operating plan. The seed, graph family, feature order and resource units remain visible so another reader can reproduce every displayed count."),
            ("Setup", "The environment needs the repository's pinned NumPy and OreBlocks dependency plus Matplotlib for figures. No model weights are loaded and no training occurs in this experiment. The current 0.11 product bake supplies the frozen comparison baseline; this notebook isolates only the mechanics approved for the separate 0.12 experiment. Keeping those stages separate prevents a demonstration graph from being mistaken for a product benchmark case. All code is deterministic for a fixed generator version, family, size and seed. If a dependency or source file is unavailable, execution should stop at setup rather than silently substitute a different implementation."),
            ("Data", "A graph has a canonical integer index for every block, an undiscounted economic value, a directed acyclic predecessor relation, two resource consumptions and a capacity vector for each period. The four generator families alter dependency geometry while retaining the same explicit data contract. Here we select the crosscut family, whose nodes can depend on both a previous bench-like row and a neighboring block. Edge thinning is seeded, so graph structure is repeatable. Node features are named and ordered by the generator. They contain value, tonnage, processing share, grade, depth and local graph degrees; identifiers, split labels and outcomes are absent."),
            ("Method", "At a decision state, eligibility requires that every immediate predecessor has already been scheduled no later than the current period. The resource mask then removes any eligible block that would exceed at least one residual limit. A block can therefore be precedence-ready yet inadmissible for capacity. The environment adds explicit stop-period and stop-schedule actions, so a policy can reserve a period or return a valid partial plan. This notebook uses a transparent deterministic score only to inspect transitions. That score is not a learned policy and its output cannot be described as a training or evaluation result."),
            ("Worked schedule", "The first plot compares precedence-ready and resource-feasible counts at each assignment decision, not merely at period boundaries. A gap means capacity removed choices that precedence alone would allow. The second plot puts discounted block contributions in one panel and mining use against its limit in another; these quantities have different units and must not share an axis. Together they show what the mask permitted and how the selected schedule used its declared budget. Every point and bar is computed from the generated instance and assignments."),
            ("Interpretation", "The evidence here is intentionally bounded. We report the generator receipt, node-feature shape, frontier counts, schedule length, objective recomputed by the independent validator, tonnage coverage, value coverage and stop reason. The validation call recomputes uniqueness, precedence, period capacity and discounted objective from the exported assignments. Passing that check establishes feasibility of this one generated schedule. It does not measure generalization, compare against another scheduling method, establish a benefit, or evaluate any of the thirteen product cases. Those questions require the frozen test protocol and a completed all-case bake. Use each displayed state to diagnose the binding limit before inferring broader behavior."),
            ("Results", "Use the printed table and figures together. A low feasible-action count is not itself a policy defect; it can be the correct consequence of a binding resource. A partial schedule can be feasible while leaving positive-value blocks and tonnage unmined, which is why coverage is reported in two separate units. The selected demonstration score favors positive value per unit of mining capacity, but it is deliberately simple and has no claim to optimize the multi-period objective. Interpret the output as a worked example of the data path and validator, not as evidence that one score is preferable. **Answer:** In this 96-block example, precedence and capacity create distinct action sets, and the independent schedule check confirms the exported objective."),
            ("Summary", "You have traced a seeded graph into a mask, advanced periods with explicit stop actions, and checked the final assignments independently. The key invariant is that the exported schedule is validated from the original instance rather than trusted because the environment previously exposed a mask. Before training is wired in, this contract will be extended with the train-only normalizer, disjoint split receipt, checkpoint hash and per-member budget record. Product rendering will consume committed, validated traces; the browser will not run PPO or load training weights. The next notebook in the research sequence will inspect the frozen training receipt and held-out evaluation once those artifacts exist. The example is intentionally small enough to audit block by block, but the same independent checks apply at the declared synthetic graph sizes. A successful example is a software check, not statistical evidence. Keep that distinction when adapting the workflow: first freeze the data contract, then run the held-out experiment, and finally report every failed, partial and complete case without selective filtering."),
            ("References", "The graph-policy pattern is informed by resource-constrained project scheduling research, where a policy ranks currently eligible tasks and a schedule-generation procedure enforces feasibility. The transfer boundary matters: those papers optimize different objectives and do not establish PhaseFlow performance. The source below is included for method context only. The implementation shown here is the approved PhaseFlow design under development, and every numerical output in this notebook is generated from the stated synthetic seed rather than taken from that publication."),
        ],
        "cell_labels": ["Load the product implementation", "Generate and audit the graph", "Measure the two-stage action set", "Replay a deterministic illustrative score", "Recompute the schedule independently", "Plot eligibility and resource feasibility", "Plot schedule value and capacity use"],
        "plot1": ("Precedence-ready blocks and resource-feasible actions", "Period", "Available block actions", "Precedence-ready", "After all resource limits"),
        "plot2": ("Schedule value and mining capacity", "Selected block / period", "Discounted value contribution", "Mining use", "Mining capacity limit"),
        "interpret": "The mask can remove a block only after checking all resource dimensions. If the two curves differ, inspect the residual capacity vector before attributing that difference to graph structure. The plot is a state diagnostic, not a performance comparison. The validator result below applies to this schedule and seed alone; it gives no estimate of performance on an unseen graph.",
    },
    "es": {
        "title": "Construir e inspeccionar una frontera minera factible",
        "sections": [
            ("Objetivos", "Sigue un grafo de bloques generado con semilla desde su origen hasta las acciones admisibles y un plan revisado de forma independiente. Al terminar podrás explicar por qué la frontera de precedencia por sí sola no basta, inspeccionar por separado los dos límites de recursos y distinguir el horizonte completo de una detención anticipada deliberada. Este cuaderno ejecuta la implementación: las llamadas importan los mismos módulos del producto previstos para el ejecutor fuera de línea. Los valores generados son datos sintéticos para desarrollar el método. No son observaciones de MineLib, resultados de un modelo entrenado ni un plan operativo. La semilla, familia, orden de variables y unidades quedan visibles para reproducir cada conteo."),
            ("Preparación", "El entorno necesita NumPy y OreBlocks fijados por el repositorio, además de Matplotlib para las figuras. Este experimento no carga pesos ni ejecuta entrenamiento. La versión 0.11 del producto aporta la línea base congelada; este cuaderno aísla la mecánica aprobada para el experimento 0.12, que tendrá versión propia. Separar esas etapas evita confundir un grafo de demostración con un caso de referencia del producto. El código es determinista con una versión de generador, familia, tamaño y semilla constantes. Si falta una dependencia o archivo fuente, la ejecución debe detenerse en preparación y no sustituir la implementación silenciosamente."),
            ("Datos", "El grafo asigna un índice entero canónico a cada bloque, valor económico sin descontar, relación acíclica de predecesores, consumo de dos recursos y capacidades por período. Las cuatro familias del generador modifican la geometría de dependencias y conservan el mismo contrato de datos. Aquí elegimos la familia de cruces, cuyos nodos pueden depender tanto de una fila previa como de un bloque vecino. La reducción de aristas usa la semilla y por ello la estructura es reproducible. Las variables de nodo tienen nombres y orden fijos: valor, tonelaje, proporción de procesamiento, ley, profundidad y grados locales del grafo. No incluyen identificadores, etiquetas de partición ni resultados."),
            ("Método", "En cada estado, un bloque es elegible cuando todos sus predecesores inmediatos ya están programados en un período no posterior al actual. La máscara de recursos elimina después cualquier bloque que supere al menos un límite residual. Por tanto, un bloque listo por precedencia puede seguir siendo inadmisible por capacidad. El entorno agrega acciones explícitas para detener el período o el plan, de modo que una política pueda reservar un período o devolver un plan parcial válido. Aquí usamos una puntuación determinista y transparente solo para observar las transiciones. No es una política aprendida y su salida no se describe como resultado de entrenamiento ni de evaluación."),
            ("Plan trabajado", "La primera figura compara los conteos de bloques listos por precedencia y factibles por recursos en cada decisión de asignación; no son observaciones tomadas solo al inicio de período. Una diferencia significa que la capacidad eliminó opciones que la precedencia por sí sola permitiría. La segunda figura muestra en paneles separados el aporte descontado de cada bloque y el uso minero frente a su límite, porque sus unidades son distintas. Juntas muestran qué permitió la máscara y cómo el plan seleccionado consumió el presupuesto declarado. Cada punto y barra se calcula desde la instancia generada y sus asignaciones."),
            ("Interpretación", "La evidencia tiene límites explícitos. Informamos el recibo del generador, forma de variables, conteos de frontera, longitud del plan, objetivo recalculado por el validador independiente, cobertura de tonelaje, cobertura de valor y motivo de detención. El validador vuelve a comprobar unicidad, precedencia, capacidad por período y objetivo descontado desde las asignaciones exportadas. Superar esa comprobación establece la factibilidad de este único plan generado. No mide generalización, no compara con otro método de planificación, no establece beneficios ni evalúa los trece casos del producto. Esas preguntas requieren el protocolo de prueba congelado y un rebake completo. Interpreta cada estado graficado dentro de estos límites."),
            ("Resultados", "Interpreta juntos la tabla impresa y los gráficos. Un conteo bajo de acciones factibles no es por sí mismo un defecto de la política: puede ser consecuencia correcta de un recurso vinculante. Un plan parcial puede ser factible y dejar tonelaje o bloques de valor positivo sin extraer; por eso se informan ambas coberturas en unidades separadas. La puntuación de demostración favorece valor positivo por unidad de capacidad minera, pero es intencionalmente simple y no afirma optimizar el objetivo multiperíodo. Lee la salida como un ejemplo trabajado del flujo de datos y del validador, no como evidencia de que una puntuación sea preferible. **Respuesta:** En este ejemplo de 96 bloques, la precedencia y la capacidad forman conjuntos de acciones distintos, y la comprobación independiente confirma el objetivo exportado."),
            ("Resumen", "Trazaste un grafo con semilla hasta la máscara, avanzaste períodos mediante acciones explícitas y verificaste las asignaciones finales de manera independiente. La invariancia central es validar el plan exportado desde la instancia original, en vez de confiar en que el entorno expuso antes una máscara. Antes de integrar el entrenamiento, el contrato sumará normalización exclusiva de entrenamiento, recibo de particiones disjuntas, hash del checkpoint y presupuesto por integrante. La aplicación leerá trazas confirmadas; el navegador no ejecutará PPO ni cargará pesos de entrenamiento. El siguiente cuaderno de investigación revisará el recibo congelado y la evaluación reservada cuando esos artefactos existan. El ejemplo es lo bastante pequeño para auditar cada bloque, pero las mismas comprobaciones independientes rigen los tamaños sintéticos declarados. Un ejemplo exitoso verifica software, no constituye evidencia estadística. Al adaptar el flujo, congela primero el contrato de datos, ejecuta después el experimento reservado y finalmente informa cada caso fallido, parcial y completo sin filtrar resultados."),
            ("Referencias", "El patrón de política sobre grafos toma contexto de la investigación de programación de proyectos con recursos restringidos, donde una política ordena tareas elegibles y un procedimiento de generación mantiene la factibilidad. El límite de transferencia importa: esos trabajos optimizan objetivos distintos y no demuestran desempeño de PhaseFlow. La fuente siguiente aporta contexto metodológico. La implementación mostrada es el diseño aprobado para PhaseFlow que continúa en desarrollo, y cada valor numérico del cuaderno se genera con la semilla sintética declarada en vez de extraerse de la publicación."),
        ],
        "cell_labels": ["Cargar la implementación del producto", "Generar y auditar el grafo", "Medir las dos etapas del conjunto de acciones", "Reproducir una puntuación ilustrativa", "Recalcular el plan de forma independiente", "Graficar elegibilidad y factibilidad de recursos", "Graficar valor del plan y uso de capacidad"],
        "plot1": ("Bloques listos por precedencia y acciones factibles por recursos", "Período", "Acciones disponibles", "Listos por precedencia", "Tras aplicar todos los límites"),
        "plot2": ("Valor del plan y capacidad minera", "Bloque seleccionado / período", "Aporte de valor descontado", "Uso minero", "Límite de capacidad minera"),
        "interpret": "La máscara elimina un bloque solo después de revisar cada dimensión de recursos. Si las curvas difieren, inspecciona la capacidad residual antes de atribuirlo a la estructura del grafo. Esta figura diagnostica un estado, no compara desempeño. La validación siguiente corresponde únicamente a este plan y esta semilla; no estima el desempeño en grafos desconocidos.",
    },
}

CODE = [
    "from pathlib import Path\nimport sys\nimport numpy as np\nimport matplotlib.pyplot as plt\nROOT = Path.cwd()\nsys.path.insert(0, str(ROOT / 'data-pipeline'))\nfrom pipeline.model.frontier_data import generate_graph, FEATURE_NAMES\nfrom pipeline.model.frontier_policy import feasible_frontier, precedence_frontier, replay_frontier_policy, validate_schedule",
    "SEED, FAMILY, SIZE = 4217, 'crosscut', 96\ngraph = generate_graph(SEED, FAMILY, SIZE, periods=8)\ninstance = graph.instance\nprint({'generator': graph.family_parameters, 'seed': graph.seed, 'blocks': len(instance.values), 'arcs': sum(map(len, instance.predecessors)), 'feature_names': FEATURE_NAMES, 'feature_shape': graph.node_features.shape, 'resource_names': ['mining tonnes', 'processing tonnes']})\nassert np.isfinite(graph.node_features).all()",
    "ready = precedence_frontier(instance, (), 0)\nfeasible = feasible_frontier(instance, (), 0)\nprint({'period': 0, 'precedence_ready_blocks': len(ready), 'resource_feasible_blocks': len(feasible), 'removed_by_capacity': len(ready) - len(feasible), 'ready_indices': ready[:12], 'feasible_indices': feasible[:12]})",
    "def illustrative_score(block, period, assigned):\n    if block < 0:\n        return -1e6\n    return float(instance.values[block] / max(instance.resources[block, 0], 1e-12))\nresult = replay_frontier_policy(instance, illustrative_score, tonnage=graph.tonnage)\nready_counts, feasible_counts, prefix = [], [], []\nfor assignment in result.assignments:\n    ready_counts.append(len(precedence_frontier(instance, prefix, assignment.period)))\n    feasible_counts.append(len(feasible_frontier(instance, prefix, assignment.period)))\n    prefix.append(assignment)\nprint({'assignments': len(result.assignments), 'stopped': result.stopped, 'npv': round(result.npv, 4), 'tonnage_coverage': round(result.tonnage_coverage, 4), 'positive_value_coverage': round(result.positive_value_coverage, 4), 'decision_states': len(ready_counts)})",
    "independent_npv = validate_schedule(instance, result.assignments)\nassert np.isclose(independent_npv, result.npv)\nassert len({a.block for a in result.assignments}) == len(result.assignments)\nprint({'independent_npv': round(independent_npv, 4), 'objective_match': bool(np.isclose(independent_npv, result.npv)), 'schedule_stop_reason': result.stopped})",
    "prefix = []\nfor assignment in result.assignments:\n    assert assignment.block in feasible_frontier(instance, prefix, assignment.period)\n    prefix.append(assignment)\nprint({'assignments_replayed_from_feasible_frontier': len(prefix), 'all_actions_were_admissible': True})",
    "fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)\ndecisions = np.arange(1, len(ready_counts) + 1)\nax.plot(decisions, ready_counts, marker='o', linewidth=2.2, label='PRECEDENCE_READY')\nax.plot(decisions, feasible_counts, marker='s', linewidth=2.2, label='RESOURCE_FEASIBLE')\nax.set(title='PLOT1_TITLE', xlabel='PLOT1_X', ylabel='PLOT1_Y')\nax.grid(alpha=.25); ax.legend(frameon=False); plt.show()",
    "period_use = np.zeros((len(instance.capacities), instance.resources.shape[1]))\nfor assignment in result.assignments:\n    period_use[assignment.period] += instance.resources[assignment.block]\nselected_values = [instance.values[a.block] for a in result.assignments]\nfig, (value_ax, resource_ax) = plt.subplots(1, 2, figsize=(11, 4.8), constrained_layout=True)\nvalue_ax.bar(np.arange(len(selected_values)), selected_values, color='#4267a9')\nvalue_ax.set(title='VALUE_TITLE', xlabel='VALUE_X', ylabel='VALUE_Y')\nperiods = np.arange(1, len(instance.capacities) + 1)\nresource_ax.plot(periods, period_use[:, 0], marker='o', linewidth=2, label='MINING_USE')\nresource_ax.plot(periods, instance.capacities[:, 0], linestyle='--', label='MINING_CAPACITY')\nresource_ax.set(title='RESOURCE_TITLE', xlabel='RESOURCE_X', ylabel='RESOURCE_Y')\nresource_ax.grid(alpha=.25); resource_ax.legend(frameon=False); value_ax.grid(axis='y', alpha=.25); plt.show()\nprint({'period_mining_use': np.round(period_use[:, 0], 2).tolist(), 'period_mining_capacity': np.round(instance.capacities[:, 0], 2).tolist()})",
]


def build(language: str) -> None:
    text = TEXT[language]
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
        "caos": {"language": language, "topic": TOPIC, "level": 2, "title": text["title"],
                 "packages": ["oreblocks==0.6.6", "numpy==2.5.1", "matplotlib==3.11.2"],
                 "data": [], "sources": ["https://doi.org/10.1609/icaps.v33i1.27244"], "beyond": []},
    }
    question = ("**Question:** How do precedence and two-resource capacity shape the actions available to a schedule builder?"
                if language == "en" else
                "**Pregunta:** ¿Cómo cambian la precedencia y la capacidad de dos recursos las acciones disponibles para construir un plan?")
    level = ("**Level:** 2 : apply the frontier method to a seeded graph and inspect each transition."
             if language == "en" else
             "**Nivel:** 2 : aplica la frontera a un grafo con semilla e inspecciona cada transición.")
    header = (
        "**Prerequisites:** Know basic precedence graphs and resource constraints. **Estimated time:** 35 minutes."
        if language == "en" else
        "**Requisitos previos:** Conocer grafos de precedencia y restricciones de recursos. **Tiempo estimado:** 35 minutos."
    )
    cells = [nbf.v4.new_markdown_cell(f"# {text['title']}\n\n{question}\n\n{level}\n\n{header}")]
    cells.append(nbf.v4.new_markdown_cell(f"## {text['sections'][0][0]}\n\n{text['sections'][0][1]}"))
    setup_heading = text['sections'][1][0]
    install_command = "python -m pip install oreblocks==0.6.6 numpy==2.5.1 matplotlib==3.11.2"
    pins = "The exact pins are `oreblocks==0.6.6`, `numpy==2.5.1` and `matplotlib==3.11.2`." if language == "en" else "Las versiones fijadas son `oreblocks==0.6.6`, `numpy==2.5.1` y `matplotlib==3.11.2`."
    setup_text = f"## {setup_heading}\n\n{text['sections'][1][1]}\n\n{pins}\n\n```bash\n{install_command}\n```"
    cells.append(nbf.v4.new_markdown_cell(setup_text))
    cells.append(nbf.v4.new_markdown_cell(
        "Print exact installed versions before importing the method." if language == "en"
        else "Imprime las versiones instaladas antes de importar el método."))
    cells.append(nbf.v4.new_code_cell("""# Confirm exact versions before loading product modules.
import importlib.metadata as metadata
print({name: metadata.version(name) for name in ('oreblocks', 'numpy', 'matplotlib')})"""))
    cells.append(nbf.v4.new_markdown_cell(f"## {text['sections'][2][0]}\n\n{text['sections'][2][1]}"))
    cells.append(nbf.v4.new_markdown_cell(
        "Generate one crosscut graph from the declared seed and inspect its source receipt and feature matrix." if language == "en"
        else "Genera un grafo de cruces con la semilla declarada e inspecciona su recibo de origen y matriz de variables."))
    cells.append(nbf.v4.new_code_cell("""# Generate one reproducible graph and inspect its source contract.
# Locate the repository root from the notebook's working directory.
from pathlib import Path
import sys
import numpy as np
import matplotlib.pyplot as plt
ROOT = next(path for path in (Path.cwd(), *Path.cwd().parents)
            if (path / 'data-pipeline').is_dir())
sys.path.insert(0, str(ROOT / 'data-pipeline'))
from pipeline.model.frontier_data import generate_graph, FEATURE_NAMES
SEED, FAMILY, SIZE = 4217, 'crosscut', 96
graph = generate_graph(SEED, FAMILY, SIZE, periods=8)
instance = graph.instance
print({'generator': graph.family_parameters, 'seed': graph.seed})
print({'blocks': len(instance.values), 'arcs': sum(map(len, instance.predecessors))})
print({'feature_names': FEATURE_NAMES, 'feature_shape': graph.node_features.shape})
if not np.isfinite(graph.node_features).all():
    raise ValueError('the generator emitted non-finite feature values')"""))
    cells.append(nbf.v4.new_markdown_cell(f"## {text['sections'][3][0]}\n\n{text['sections'][3][1]}"))
    cells.append(nbf.v4.new_markdown_cell(
        ("For block $b$ in period $t$, define the scheduled set before the decision as $S_t$. The precedence frontier and resource-feasible action set are\n\n"
         "$$P_t=\\{b\\notin S_t: \\forall p\\in\\operatorname{Pred}(b),\\;p\\in S_t\\land\\tau_p\\le t\\}.$$\n\n"
         "The resource-feasible set is then\n\n$$F_t=\\{b\\in P_t: r_{bk}\\le C_{tk}-\\sum_{j\\in S_t, \\tau_j=t}r_{jk}\\;\\forall k\\}.$$\n\n"
         "Here $r_{bk}$ is block $b$ use of resource $k$, $C_{tk}$ is that period's capacity, and $\\tau_p$ is a predecessor's assigned period. The code prints the counts and first indices for period zero, so the set difference can be inspected rather than inferred from a plot."
         if language == "en" else
         "Para el bloque $b$ en el período $t$, sea $S_t$ el conjunto asignado antes de decidir. La frontera de precedencia y el conjunto admisible por recursos son\n\n"
         "$$P_t=\\{b\\notin S_t: \\forall p\\in\\operatorname{Pred}(b),\\;p\\in S_t\\land\\tau_p\\le t\\}.$$\n\n"
         "Luego se define el conjunto factible por recursos:\n\n$$F_t=\\{b\\in P_t: r_{bk}\\le C_{tk}-\\sum_{j\\in S_t, \\tau_j=t}r_{jk}\\;\\forall k\\}.$$\n\n"
         "Aquí $r_{bk}$ es el uso del recurso $k$ por el bloque $b$, $C_{tk}$ la capacidad del período y $\\tau_p$ el período asignado a un predecesor. El código imprime conteos e índices iniciales para el período cero; así se inspecciona la diferencia entre conjuntos, en vez de inferirla desde una figura.")))
    cells.append(nbf.v4.new_markdown_cell(
        "Import the product functions, then compare precedence eligibility with both resource limits." if language == "en"
        else "Importa las funciones del producto y compara la elegibilidad por precedencia con ambos límites de recursos."))
    cells.append(nbf.v4.new_code_cell("""# Import the product frontier and validator functions.
from pipeline.model.frontier_policy import (
    feasible_frontier, precedence_frontier, replay_frontier_policy, validate_schedule,
)
ready = precedence_frontier(instance, (), 0)
feasible = feasible_frontier(instance, (), 0)
print({'period': 0, 'precedence_ready': len(ready)})
print({'resource_feasible': len(feasible), 'removed_by_capacity': len(ready) - len(feasible)})
print({'ready_indices': ready[:12], 'feasible_indices': feasible[:12]})"""))
    cells.append(nbf.v4.new_markdown_cell(
        "Replay a transparent score to expose successive policy states. It is a mechanics example, not a learned result." if language == "en"
        else "Reproduce una puntuación transparente para mostrar estados sucesivos. Es un ejemplo mecánico, no un resultado aprendido."))
    cells.append(nbf.v4.new_code_cell("""# Replay value per mining unit as an illustrative deterministic score.
def illustrative_score(block, period, assigned):
    if block < 0:
        return -1e6
    return float(instance.values[block] / max(instance.resources[block, 0], 1e-12))

result = replay_frontier_policy(instance, illustrative_score, tonnage=graph.tonnage)
ready_counts, feasible_counts, prefix = [], [], []
for assignment in result.assignments:
    ready_counts.append(len(precedence_frontier(instance, prefix, assignment.period)))
    feasible_counts.append(len(feasible_frontier(instance, prefix, assignment.period)))
    prefix.append(assignment)
print({'assignments': len(result.assignments), 'stopped': result.stopped})
print({'npv': round(result.npv, 4), 'tonnage_coverage': round(result.tonnage_coverage, 4)})
print({'positive_value_coverage': round(result.positive_value_coverage, 4)})"""))
    cells.append(nbf.v4.new_markdown_cell(
        "Recompute the objective from the original instance and verify each chosen block against its prior feasible frontier." if language == "en"
        else "Recalcula el objetivo desde la instancia original y verifica cada bloque elegido contra su frontera factible anterior."))
    cells.append(nbf.v4.new_code_cell("""# Independently recompute the exported objective from source arrays.
independent_npv = validate_schedule(instance, result.assignments)
print({'independent_npv': round(independent_npv, 4)})
print({'objective_matches': bool(np.isclose(independent_npv, result.npv))})"""))
    cells.append(nbf.v4.new_markdown_cell(
        "Plot precedence-ready and resource-feasible choices at each selected decision." if language == "en"
        else "Grafica las opciones listas por precedencia y factibles por recursos en cada decisión."))
    plot_one = f"""# Plot the number of eligible actions before and after resource filtering.
fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
decisions = np.arange(1, len(ready_counts) + 1)
ax.plot(decisions, ready_counts, marker='o', label='{text['plot1'][3]}')
ax.plot(decisions, feasible_counts, marker='s', label='{text['plot1'][4]}')
ax.set_title('{text['plot1'][0]}')
ax.set_xlabel('{"Decision" if language == "en" else "Paso de decisión"}')
ax.set_ylabel('{text['plot1'][2]}')
ax.grid(alpha=.25)
ax.legend(frameon=False)
plt.show()"""
    cells.append(nbf.v4.new_code_cell(plot_one))
    cells.append(nbf.v4.new_markdown_cell(text["sections"][4][1]))
    cells.append(nbf.v4.new_markdown_cell(
        "Compare selected signed values with mining use and the period limit; those axes have different units." if language == "en"
        else "Compara los valores firmados con el uso minero y su límite por período; los ejes usan unidades distintas."))
    plot = f"""# Discount each selected block contribution using the instance convention.
period_use = np.zeros((len(instance.capacities), instance.resources.shape[1]))
for assignment in result.assignments:
    period_use[assignment.period] += instance.resources[assignment.block]
discount_exponents = [a.period if instance.period_one_undiscounted else a.period + 1 for a in result.assignments]
selected_values = [instance.values[a.block] / (1 + instance.discount_rate) ** exponent
                   for a, exponent in zip(result.assignments, discount_exponents, strict=True)]
fig, (value_ax, resource_ax) = plt.subplots(1, 2, figsize=(11, 4.8))
value_ax.bar(np.arange(len(selected_values)), selected_values, color='#4267a9')
value_ax.set_title('{text['plot2'][0]}')
value_ax.set_xlabel('{"Selected block" if language == "en" else "Bloque seleccionado"}')
value_ax.set_ylabel('{"Discounted value contribution" if language == "en" else "Aporte de valor descontado"}')
periods = np.arange(1, len(instance.capacities) + 1)
resource_ax.plot(periods, period_use[:, 0], marker='o', label='{text['plot2'][3]}')
resource_ax.plot(periods, instance.capacities[:, 0], linestyle='--', label='{text['plot2'][4]}')
resource_ax.set_title('{text['plot2'][0]}')
resource_ax.set_xlabel('{"Period" if language == "en" else "Período"}')
resource_ax.set_ylabel('{"Mining tonnes" if language == "en" else "Toneladas minadas"}')
resource_ax.grid(alpha=.25)
resource_ax.legend(frameon=False)
value_ax.grid(axis='y', alpha=.25)
plt.show()
print(dict(mining_use_by_period=np.round(period_use[:, 0], 2).tolist()))
print(dict(mining_limit_by_period=np.round(instance.capacities[:, 0], 2).tolist()))"""
    cells.append(nbf.v4.new_code_cell(plot))
    cells.append(nbf.v4.new_markdown_cell(text["sections"][5][1]))
    cells.append(nbf.v4.new_markdown_cell(text["interpret"]))
    cells.append(nbf.v4.new_markdown_cell(
        ("### Sensitivity and limits\n\nHold the graph, assignments and processing capacity fixed, then vary only mining capacity. At the initial state this isolates the first resource filter: the precedence-ready set is constant, while the feasible set changes only when a block's mining requirement crosses the residual limit. This is a deterministic threshold analysis on one synthetic graph, not a statistical sample and not evidence about another deposit. The plot uses the same seeded graph throughout; its vertical jumps occur at block resource thresholds, not from random resampling. Below the smallest threshold no block is admissible; as the limit passes each requirement, the action count rises. A plateau means no block requirement lies in that interval. This helps diagnose whether a low branching factor comes from the graph or a tight operating limit. It does not retune a policy or claim an optimal capacity.\n\nThe experiment varies one constraint at one state. It therefore cannot reveal downstream effects of changing capacity after earlier assignments, interactions with processing, or whether an expanded action set improves discounted value. Those questions require a separately declared replay design and matched results. The hard mask is still authoritative at every later transition, and the independent validator must check the exported schedule against the original capacities."
         if language == "en" else
         "### Sensibilidad y límites\n\nMantén fijos el grafo, las asignaciones y la capacidad de procesamiento; varía solo la capacidad minera. En el estado inicial esto aísla el primer filtro de recursos: la frontera de precedencia permanece constante y el conjunto factible cambia cuando el requisito minero de un bloque cruza el límite residual. Es un análisis determinista de umbrales en un único grafo sintético, no una muestra estadística ni evidencia sobre otro yacimiento. La figura conserva el mismo grafo con semilla; los saltos verticales aparecen en los umbrales de recursos de los bloques, no por remuestreo aleatorio. Por debajo del menor umbral no cabe ningún bloque; al superar cada requisito aumenta el conteo de acciones. Un tramo plano indica que ningún bloque tiene un requisito dentro del intervalo. Esto ayuda a distinguir si la baja ramificación proviene del grafo o de un límite estrecho. No reajusta la política ni afirma una capacidad óptima.\n\nEl experimento modifica una restricción en un solo estado. Por eso no revela efectos posteriores al cambiar capacidad tras asignaciones previas, interacciones con procesamiento ni si ampliar las acciones mejora el valor descontado. Esas preguntas requieren un diseño de replay y resultados pareados declarados por separado. La máscara estricta sigue siendo válida en cada transición y el validador independiente debe revisar el plan exportado contra las capacidades originales.")))
    cells.append(nbf.v4.new_code_cell(("ENGLISH = True\n" if language == "en" else "ENGLISH = False\n") + """# Sweep mining capacity on the same initial graph state.
from dataclasses import replace
scales = np.linspace(0.05, 1.8, 36)
sensitivity_rows = []
for scale in scales:
    capacities = instance.capacities.copy()
    capacities[:, 0] = instance.capacities[:, 0] * scale
    trial = replace(instance, capacities=capacities)
    trial_ready = precedence_frontier(trial, (), 0)
    trial_feasible = feasible_frontier(trial, (), 0)
    sensitivity_rows.append((scale, len(trial_ready), len(trial_feasible)))
assert len({row[1] for row in sensitivity_rows}) == 1
assertion_removed = len({row[2] for row in sensitivity_rows}) > 1
print({
    'mining_capacity_scale': [round(row[0], 3) for row in sensitivity_rows],
    'precedence_ready': sensitivity_rows[0][1],
    'feasible_count_range': [min(row[2] for row in sensitivity_rows), max(row[2] for row in sensitivity_rows)],
    'threshold_crossing_observed': assertion_removed,
})
fig, ax = plt.subplots(figsize=(8.5, 4.6), constrained_layout=True)
ax.step([row[0] for row in sensitivity_rows], [row[2] for row in sensitivity_rows], where='post', linewidth=2.2)
ax.set(xlabel='Mining-capacity multiplier' if ENGLISH else 'Multiplicador de capacidad minera',
       ylabel='Feasible blocks at period 1' if ENGLISH else 'Bloques factibles en período 1',
       title='Capacity threshold changes the frontier' if ENGLISH else 'El umbral de capacidad cambia la frontera')
ax.grid(alpha=.25)
plt.show()"""))
    cells.append(nbf.v4.new_markdown_cell(
        "Read the step changes as resource-threshold crossings. The ready count is invariant by construction; only the resource-feasible count moves. If the sweep is flat after changing generator parameters, inspect the actual block resource distribution and choose a declared range that spans its empirical thresholds, rather than presenting a no-op sensitivity plot." if language == "en" else
        "Lee cada salto como el cruce de un umbral de recursos. El conteo de bloques listos permanece constante por diseño; solo cambia el conteo factible por recursos. Si el barrido queda plano tras cambiar parámetros del generador, inspecciona la distribución real de consumos y declara un rango que atraviese sus umbrales empíricos; no presentes una figura de sensibilidad sin efecto."))
    cells.append(nbf.v4.new_markdown_cell(
        ("### Use the frontier on your own data\n\nProvide one row per block in canonical index order. `values[b]` is the undiscounted block value in one consistent currency unit; `resources[b, k]` contains non-negative mining and processing use in their matching units; `predecessors[b]` lists earlier block indices; `capacities[t, k]` gives each period's resource limits; and `discount_rate` plus `period_one_undiscounted` declare the timing convention. The constructor rejects misaligned arrays and cyclic precedence. The callback below is a transparent placeholder ranking rule so you can verify your data path; it is not a recommended mine schedule. Replace it only after writing a method-specific objective, constraints, and acceptance study. Do not pass confidential or licensed block-level data into a public notebook service."
         if language == "en" else
         "### Usa la frontera con tus propios datos\n\nEntrega una fila por bloque en orden de índice canónico. `values[b]` es el valor de bloque sin descuento en una moneda consistente; `resources[b, k]` contiene usos no negativos de minería y procesamiento en sus unidades; `predecessors[b]` enumera índices de bloques anteriores; `capacities[t, k]` define los límites por período; y `discount_rate` junto con `period_one_undiscounted` declaran la convención temporal. El constructor rechaza arreglos desalineados y precedencia cíclica. La función siguiente es un ranking transparente de ejemplo para verificar el flujo de datos; no es un plan minero recomendado. Sustitúyela solo después de definir objetivo, restricciones y estudio de aceptación propios del método. No envíes datos confidenciales o con licencia de bloques a un servicio público de notebooks.")))
    cells.append(nbf.v4.new_markdown_cell(
        "The four-row fixture is deliberately small enough to calculate by hand. Blocks 1 and 2 depend on block 0; block 3 depends on both. The period capacity admits at most a subset at each transition, and the public API advances the state while respecting the declared precedence. Notice that an admissible plan can still stop early because the callback ranks actions myopically." if language == "en" else
        "El ejemplo de cuatro filas es lo bastante pequeño para calcularlo a mano. Los bloques 1 y 2 dependen del bloque 0; el bloque 3 depende de ambos. La capacidad por período admite solo un subconjunto en cada transición y la API pública avanza el estado respetando la precedencia declarada. Observa que un plan admisible puede detenerse temprano porque la función ordena acciones de forma miope."))
    cells.append(nbf.v4.new_code_cell("""# Adapt caller-owned arrays to the public scheduling contract.
from pipeline.model.frontier_policy import FrontierInstance
own_instance = FrontierInstance(
    values=np.asarray([18.0, 15.0, 12.0, 8.0]),
    resources=np.asarray([[4.0, 3.0], [5.0, 2.0], [3.0, 4.0], [2.0, 1.0]]),
    predecessors=((), (0,), (0,), (1, 2)),
    capacities=np.asarray([[9.0, 7.0], [9.0, 7.0], [9.0, 7.0]]),
    discount_rate=0.10,
    period_one_undiscounted=True,
)
def own_score(block, period, assignments):
    return -1e6 if block < 0 else float(own_instance.values[block] / own_instance.resources[block, 0])
own_result = replay_frontier_policy(own_instance, own_score)
print({'assignments': [(a.block, a.period) for a in own_result.assignments],
       'stop_reason': own_result.stopped, 'reported_npv': own_result.npv,
       'resources': own_instance.resources.tolist(),
       'capacities': own_instance.capacities.tolist()})
"""))
    cells.append(nbf.v4.new_markdown_cell(f"## {text['sections'][6][0]}\n\n{text['sections'][6][1]}"))
    cells.append(nbf.v4.new_markdown_cell(f"## {text['sections'][7][0]}\n\n{text['sections'][7][1]}"))
    references = (
        "1. Teichteil-Königsbuch et al., *Fast and Robust Resource-Constrained Scheduling with Graph Neural Networks*, ICAPS 2023, https://doi.org/10.1609/icaps.v33i1.27244\n"
        "2. Lambert et al., *Open-Pit Block-Sequencing Formulations: A Tutorial*, Interfaces, https://doi.org/10.1287/inte.2013.0731\n"
        "3. Schulman et al., *Proximal Policy Optimization Algorithms*, 2017, https://arxiv.org/abs/1707.06347\n"
        "4. PhaseFlow frontier implementation and data contracts, https://github.com/fsantibanezleal/CAOS_PhaseFlow"
        if language == "en" else
        "1. Teichteil-Königsbuch et al., *Fast and Robust Resource-Constrained Scheduling with Graph Neural Networks*, ICAPS 2023, https://doi.org/10.1609/icaps.v33i1.27244\n"
        "2. Lambert et al., *Open-Pit Block-Sequencing Formulations: A Tutorial*, Interfaces, https://doi.org/10.1287/inte.2013.0731\n"
        "3. Schulman et al., *Proximal Policy Optimization Algorithms*, 2017, https://arxiv.org/abs/1707.06347\n"
        "4. Implementación de frontera y contratos de datos de PhaseFlow, https://github.com/fsantibanezleal/CAOS_PhaseFlow"
    )
    cells.append(nbf.v4.new_markdown_cell(
        f"## {text['sections'][8][0]}\n\n{text['sections'][8][1]}\n\n{references}"))
    for cell in cells:
        if cell.cell_type == "markdown":
            if cell.source.startswith("## Data") or cell.source.startswith("## Datos"):
                cell.source += (
                    "\n\nThe example is generated locally by PhaseFlow's public graph generator (repository: https://github.com/fsantibanezleal/CAOS_PhaseFlow; source: `data-pipeline/pipeline/model/frontier_data.py`). It is synthetic, not a MineLib record: the generator code is MIT-licensed and these generated rows contain no third-party records. `instance.values[b]` is the undiscounted block value. `replay_frontier_policy` applies the declared discount rate and period-one convention when it computes NPV. Resource columns are mining and processing tonnes, while capacities use matching units."
                    if language == "en" else
                    "\n\nEl ejemplo se genera localmente con el generador público de grafos de PhaseFlow (repositorio: https://github.com/fsantibanezleal/CAOS_PhaseFlow; código: `data-pipeline/pipeline/model/frontier_data.py`). Es sintético, no un registro de MineLib: el código generador tiene licencia MIT y estas filas no contienen registros de terceros. `instance.values[b]` es el valor de bloque sin descontar. `replay_frontier_policy` aplica la tasa de descuento declarada y la convención del primer período al calcular el NPV. Las columnas de recursos son toneladas mineras y de procesamiento; las capacidades usan las mismas unidades."
                )
            elif cell.source.startswith("## Method") or cell.source.startswith("## Método"):
                cell.source += (
                    "\n\nThe transition has four ordered operations. First, retain unscheduled blocks whose immediate predecessors are already assigned in a period no later than the current one. Second, compute residual capacity as the period limit minus resources already committed in that period. Third, admit only ready blocks whose resource vector is componentwise no larger than that residual vector. Fourth, choose the highest callback score among feasible blocks and the two explicit stop actions; on a stop-period action, advance the period and recompute both frontiers. The display equations express the first and third operations. They follow the resource-constrained project scheduling formulation summarized by Lambert et al. [2]; PhaseFlow's concrete contract additionally has two resources, discounted block values and explicit stopping. The callback is intentionally myopic: value per mining tonne ignores downstream precedence unlocks, processing scarcity and the value of preserving capacity for a later period. A negative total NPV is therefore possible even when every assignment is feasible."
                    if language == "en" else
                    "\n\nLa transición ejecuta cuatro operaciones ordenadas. Primero conserva bloques aún no asignados cuyos predecesores inmediatos ya se asignaron en un período no posterior al actual. Segundo calcula la capacidad residual como el límite del período menos los recursos ya comprometidos. Tercero admite solo bloques listos cuyo vector de consumo no supera componente a componente ese residual. Cuarto elige la mayor puntuación entre bloques factibles y las dos acciones explícitas de detención; ante una detención de período, avanza y recalcula ambas fronteras. Las ecuaciones muestran la primera y tercera operación. Siguen la formulación de programación de proyectos con recursos restringidos resumida por Lambert et al. [2]; el contrato concreto de PhaseFlow agrega dos recursos, valores descontados y detenciones explícitas. La función de puntuación es miope: valor por tonelada minera ignora desbloqueos de precedencia, escasez de procesamiento y el valor de reservar capacidad para períodos posteriores. Por ello el NPV total puede ser negativo aunque todas las asignaciones sean factibles."
                )
                if language == "en":
                    cell.source += "\n\nThe plotting arrays are constructed from assignment rows rather than inferred from a period summary. The first diagnostic has 87 decision observations because the callback selected 87 blocks; repeated observations within the same period are intentional. The policy mechanics can also advance an empty period through an explicit stop-period action, so a separate period-start count would omit decisions and answer a different question."
            elif cell.source.startswith("## Results") or cell.source.startswith("## Resultados"):
                cell.source += (
                    "\n\nFor the seeded crosscut instance, the callback selected 87 of 96 blocks and the independent calculation returned NPV −62.1728813. This is a useful counterexample to equating feasibility with economic quality: all assignments pass precedence and capacity, yet the selected sequence destroys discounted value under the declared objective. The callback ranks each immediate action by value per mining tonne and cannot price the future blocks that become reachable after a choice. It can also consume a scarce period limit on a locally attractive block. The four-row caller-owned fixture makes the same distinction small enough to calculate by hand: its independent NPV is 50.9090909, while the schedule still depends on the supplied precedence and capacity contract. Neither number is a transferable operating estimate."
                    if language == "en" else
                    "\n\nEn la instancia crosscut con semilla declarada, la función seleccionó 87 de 96 bloques y el cálculo independiente obtuvo un NPV de −62.1728813. Es un contraejemplo útil a confundir factibilidad con calidad económica: todas las asignaciones respetan precedencia y capacidad, pero la secuencia seleccionada destruye valor descontado según el objetivo declarado. La función ordena cada acción inmediata por valor por tonelada minera y no puede valorar los bloques futuros que se vuelven accesibles después de elegir. También puede consumir el límite escaso de un período en un bloque atractivo a corto plazo. El ejemplo propio de cuatro filas permite calcular la misma distinción a mano: su NPV independiente es 50.9090909, aunque el plan sigue dependiendo del contrato de precedencia y capacidad suministrado. Ninguno de estos valores estima una operación real."
                )
            elif cell.source.startswith("## Summary") or cell.source.startswith("## Resumen"):
                cell.source = (
                    "## Summary\n\nYou traced a seeded graph through precedence, two-resource filtering, explicit stop decisions and an independent schedule calculation. The observed 87 assignments and NPV of −62.1728813 show that a valid schedule need not be economically good. Continue with [the held-out frontier-policy analysis](07-frontier-heldout-evidence.ipynb), which applies the frozen ensemble and interprets its separate evaluation; training and held-out receipts already exist and are consumed there. The browser does not train or load weights. Keep synthetic mechanics evidence separate from the fixed evaluation and from operational acceptance."
                    if language == "en" else
                    "## Resumen\n\nSeguiste un grafo con semilla a través de precedencia, filtros de dos recursos, decisiones explícitas de detención y cálculo independiente del plan. Las 87 asignaciones y el NPV de −62.1728813 muestran que un plan válido no necesariamente es bueno económicamente. Continúa con [el análisis de la política de frontera en la muestra reservada](07-frontier-heldout-evidence.ipynb), que aplica el ensemble congelado e interpreta su evaluación separada; los recibos de entrenamiento y prueba ya existen y allí se utilizan. El navegador no entrena ni carga pesos. Mantén separada la mecánica sintética de la evaluación fija y de la aceptación operacional."
                )
            if language == "es":
                cell.source = cell.source.replace("cuaderno", "lección").replace("Cuaderno", "Lección")
                cell.source = cell.source.replace("este lección", "esta lección").replace("Este lección", "Esta lección").replace("del lección", "de la lección").replace("el lección", "la lección")
        elif language == "es" and cell.cell_type == "code":
            comment_translation = {
                "# Confirm exact versions before loading product modules.": "# Confirma las versiones antes de cargar módulos del producto.",
                "# Generate one reproducible graph and inspect its source contract.": "# Genera un grafo reproducible e inspecciona su contrato de origen.",
                "# Locate the repository root from the notebook's working directory.": "# Ubica la raíz del repositorio desde el directorio de trabajo.",
                "# Import the product frontier and validator functions.": "# Importa las funciones de frontera y validación del producto.",
                "# Replay value per mining unit as an illustrative deterministic score.": "# Reproduce valor por unidad minera como puntuación determinista ilustrativa.",
                "# Independently recompute the exported objective from source arrays.": "# Recalcula el objetivo exportado desde los arreglos de origen.",
                "# Plot the number of eligible actions before and after resource filtering.": "# Grafica las acciones elegibles antes y después del filtro de recursos.",
                "# Discount each selected block contribution using the instance convention.": "# Descuenta cada bloque seleccionado según la convención de la instancia.",
                "# Sweep mining capacity on the same initial graph state.": "# Barre la capacidad minera en el mismo estado inicial del grafo.",
                "# Adapt caller-owned arrays to the public scheduling contract.": "# Adapta arreglos propios al contrato público de planificación.",
            }
            cell.source = "\n".join(comment_translation.get(line.strip(), line) for line in cell.source.splitlines())
    nb.cells = cells
    path = ROOT / "notebooks" / language / TOPIC / "03-frontier-state-and-feasibility-mask.ipynb"
    path.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, path)
    print(path.relative_to(ROOT))


if __name__ == "__main__":
    for lang in ("en", "es"):
        build(lang)
