"""Mede o acoplamento de um pacote Python: Ca, Ce, I, A e D por componente.

Uso: python metrics/measure.py <caminho do pacote> --name <nome> [--out metrics/results]

Régua (requisito 3 do desafio):
- componente: cada módulo .py do pacote (subpastas incluídas), exceto __init__.py;
- dependência: import, relativo ou absoluto, que resolve para outro componente;
- I = Ce / (Ce + Ca), ou 0 quando os dois são zero;
- A = classes abstratas (Protocol ou ABC) / total de classes, ou 0 sem classes;
- D = |A + I - 1|; tudo com 2 casas.
"""

import argparse
import ast
import csv
from pathlib import Path
from typing import NamedTuple

ABSTRACT_BASES = {"Protocol", "ABC"}
HEADER = ["component", "ca", "ce", "i", "a", "d"]


class Metric(NamedTuple):
    component: str
    ca: int
    ce: int
    i: float
    a: float
    d: float


def find_components(package: Path) -> dict[str, Path]:
    files = (path for path in package.rglob("*.py") if path.name != "__init__.py")
    return {".".join(path.relative_to(package).with_suffix("").parts): path for path in files}


def imported_names(node: ast.AST, component: str, package_name: str) -> list[list[str]]:
    """Para cada nome importado, os candidatos a componente, do mais específico ao mais geral."""
    if isinstance(node, ast.Import):
        return [internal(alias.name, package_name) for alias in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    if node.level:
        parents = component.split(".")[:-1]
        if node.level - 1 > len(parents):
            return []
        base = parents[: len(parents) - (node.level - 1)]
        base += node.module.split(".") if node.module else []
    else:
        parts = (node.module or "").split(".")
        if parts[0] != package_name:
            return []
        base = parts[1:]
    # "from x import y": y pode ser um módulo (x.y) ou um símbolo definido em x.
    return [[".".join(base + [alias.name]), ".".join(base)] for alias in node.names]


def internal(dotted: str, package_name: str) -> list[str]:
    parts = dotted.split(".")
    return [".".join(parts[1:])] if parts[0] == package_name else []


def dependencies(tree: ast.AST, component: str, components: set[str], package_name: str) -> set[str]:
    found = set()
    for node in ast.walk(tree):
        for candidates in imported_names(node, component, package_name):
            target = next((name for name in candidates if name in components), None)
            if target and target != component:
                found.add(target)
    return found


def base_name(base: ast.expr) -> str:
    if isinstance(base, ast.Subscript):
        base = base.value
    if isinstance(base, ast.Attribute):
        return base.attr
    return base.id if isinstance(base, ast.Name) else ""


def abstractness(tree: ast.AST) -> float:
    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    if not classes:
        return 0.0
    abstract = [c for c in classes if any(base_name(b) in ABSTRACT_BASES for b in c.bases)]
    return len(abstract) / len(classes)


def measure(package: Path) -> list[Metric]:
    components = find_components(package)
    trees = {name: ast.parse(path.read_text(encoding="utf-8-sig")) for name, path in components.items()}
    deps = {name: dependencies(tree, name, set(components), package.name) for name, tree in trees.items()}
    result = []
    for name in sorted(components):
        ce = len(deps[name])
        ca = sum(name in targets for targets in deps.values())
        i = ce / (ce + ca) if ce + ca else 0.0
        a = abstractness(trees[name])
        result.append(Metric(name, ca, ce, round(i, 2), round(a, 2), round(abs(a + i - 1), 2)))
    return result


def in_pain_zone(metric: Metric) -> bool:
    return metric.a < 0.5 and metric.i < 0.5 and metric.d >= 0.5


def write_csv(metrics: list[Metric], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(HEADER)
        for m in metrics:
            writer.writerow([m.component, m.ca, m.ce, f"{m.i:.2f}", f"{m.a:.2f}", f"{m.d:.2f}"])


def render_svg(metrics: list[Metric], title: str) -> str:
    """Gráfico A x I: I no eixo horizontal, A no vertical, com a Main Sequence (A + I = 1)."""
    left, top, side = 60, 40, 400
    x = lambda value: left + value * side
    y = lambda value: top + (1 - value) * side
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="500" font-family="sans-serif" font-size="12">',
        '<rect width="760" height="500" fill="white"/>',
        f'<text x="{left}" y="22" font-size="15">A × I — {title}</text>',
        f'<rect x="{left}" y="{y(0.5)}" width="{side / 2}" height="{side / 2}" fill="#fde2e2"/>',
        f'<text x="{left + 6}" y="{y(0) - 8}" fill="#a33">zona de dor</text>',
        f'<rect x="{left}" y="{top}" width="{side}" height="{side}" fill="none" stroke="#333"/>',
        f'<line x1="{x(0)}" y1="{y(1)}" x2="{x(1)}" y2="{y(0)}" stroke="#2a7" stroke-width="2"/>',
        f'<text x="{x(0.5) + 8}" y="{y(0.5) - 8}" fill="#2a7">Main Sequence</text>',
        f'<text x="{x(0.5) - 40}" y="{top + side + 38}">I (instabilidade)</text>',
        f'<text transform="rotate(-90 18 {y(0.5)})" x="-22" y="{y(0.5)}">A (abstração)</text>',
    ]
    for tick in (0, 0.5, 1):
        out.append(f'<text x="{x(tick) - 8}" y="{top + side + 18}">{tick}</text>')
        out.append(f'<text x="{left - 26}" y="{y(tick) + 4}">{tick}</text>')
    points: dict[tuple[float, float], list[int]] = {}
    for number, m in enumerate(metrics, 1):
        points.setdefault((m.i, m.a), []).append(number)
        color = "#c33" if in_pain_zone(m) else "#247"
        line = f"{number}. {m.component} (I={m.i:.2f}, A={m.a:.2f}, D={m.d:.2f})"
        out.append(f'<text x="{left + side + 20}" y="{top + number * 18}" fill="{color}">{line}</text>')
    for (i, a), numbers in points.items():
        color = "#c33" if in_pain_zone(metrics[numbers[0] - 1]) else "#247"
        label = ",".join(map(str, numbers))
        out.append(f'<circle cx="{x(i)}" cy="{y(a)}" r="5" fill="{color}"/>')
        out.append(f'<text x="{x(i) + 7}" y="{y(a) - 6}" fill="{color}">{label}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", type=Path, help="pasta do pacote, ex.: app/helpdesk")
    parser.add_argument("--name", required=True, help="nome dos arquivos de saída")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "results")
    args = parser.parse_args()
    if not args.package.is_dir():
        parser.error(f"pasta não encontrada: {args.package}")

    metrics = measure(args.package.resolve())
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(metrics, args.out / f"{args.name}.csv")
    (args.out / f"{args.name}.svg").write_text(render_svg(metrics, args.name), encoding="utf-8", newline="\n")

    for m in metrics:
        mark = "  <- zona de dor" if in_pain_zone(m) else ""
        print(f"{m.component:24} ca={m.ca} ce={m.ce} i={m.i:.2f} a={m.a:.2f} d={m.d:.2f}{mark}")


if __name__ == "__main__":
    main()
