"""Check RH-001 documentation contracts without application dependencies."""

from collections import Counter
from graphlib import TopologicalSorter
from pathlib import Path
import re
from urllib.parse import unquote


def markdown_files():
    yield from Path().glob('*.md')
    yield from Path('docs').rglob('*.md')
    for directory in ('backend', 'database', 'frontend', 'tests'):
        yield from Path(directory).glob('*.md')


def check_links():
    count = 0
    for path in markdown_files():
        if path.parent == Path('docs/research/markdown') and path.name != 'README.md':
            continue
        content = path.read_text(encoding='utf-8')
        for href in re.findall(r'(?<!!)\[[^\]\n]+\]\(([^)\s]+)\)', content):
            if '://' in href or href.startswith('#'):
                continue
            target = path.parent / unquote(href.split('#')[0])
            assert target.exists(), (path, href)
            count += 1
    return count


def check_roadmap():
    graph = {}
    for line in Path('ROADMAP.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('| RH-'):
            task, _, dependencies, *_ = (cell.strip() for cell in line.split('|')[1:-1])
            assert task not in graph, task
            graph[task] = set(re.findall(r'RH-\d{3}', dependencies))
    assert set(graph) == {f'RH-{i:03}' for i in range(1, 28)}
    assert all(dependency in graph for deps in graph.values() for dependency in deps)
    assert len(tuple(TopologicalSorter(graph).static_order())) == 27
    return len(graph)


def check_inventories():
    dictionary = Path('docs/DATA_DICTIONARY.md').read_text(encoding='utf-8')
    tables = set(re.findall(r'^\| ([a-z_]+) \|', dictionary, re.M))
    assert len(tables) == 20
    erd = Path('docs/diagrams/03-erd.mmd').read_text(encoding='utf-8')
    edges = re.findall(r'^\s+(\w+) [|o{}-]+ (\w+) : \w+$', erd, re.M)
    assert len(edges) == len(erd.splitlines()) - 2
    assert {name for edge in edges for name in edge} == tables
    check_schema_catalog(dictionary, edges)
    diagrams = sorted(Path('docs/diagrams').glob('*.mmd'))
    assert [item.name[:2] for item in diagrams] == [f'{n:02}' for n in range(1, 11)]
    assert erd.startswith('%% RH-003 implemented foreign keys\n')
    assert all(
        path.read_text(encoding='utf-8').startswith('%% RH-001 proposed architecture\n')
        for path in diagrams if path.name != '03-erd.mmd'
    )

    objects = Path('docs/SQL_OBJECTS_PLAN.md').read_text(encoding='utf-8')
    counts = []
    for prefix, expected in [('sp', 5), ('v', 8), ('fn', 7)]:
        identifiers = re.findall(rf'^\| ({prefix}_[a-z_]+)', objects, re.M)
        assert len(identifiers) == len(set(identifiers)) == expected, (prefix, identifiers)
        counts.append(expected)
    matrix = Path('docs/ACCEPTANCE_MATRIX.md').read_text(encoding='utf-8')
    rows = re.findall(r'^\| (AC-\d+) / 10 \|.*\| (?:PLANNED|IN_PROGRESS|IMPLEMENTED|TESTED|VERIFIED|BLOCKED) \|$', matrix, re.M)
    assert rows == [f'AC-{n:02}' for n in range(1, 11)]
    adrs = sorted(Path('docs/architecture').glob('ADR-*.md'))
    assert [p.stem for p in adrs] == [f'ADR-{n:03}' for n in range(1, 12)]
    return len(tables), len(edges), len(diagrams), counts, len(rows), len(adrs)


def check_schema_catalog(dictionary, edges):
    catalog = Path("docs/evidence/RH-003/catalog.txt").read_text(encoding='utf-8')
    catalog_columns = set(re.findall(
        r"^(\w+)\|(\w+)\|([^|]+)\|(YES|NO)\|([^|]*)\|(ALWAYS|)$", catalog, re.M
    ))
    documented_columns = set()
    for section in re.split(r"^## ", dictionary, flags=re.M)[1:]:
        table = re.match(r"`(\w+)`", section)
        if table is None:
            continue
        for name, data_type, nullable, default in re.findall(
            r"^\| `(\w+)` \| `([^\n]+?)` \| (Evet|Hayır) \| (—|GENERATED ALWAYS) \|$",
            section, re.M,
        ):
            documented_columns.add((
                table[1], name, data_type, "YES" if nullable == "Evet" else "NO",
                "", "ALWAYS" if default == "GENERATED ALWAYS" else "",
            ))
    assert documented_columns == catalog_columns
    foreign_keys = re.findall(
        r"^(\w+)\|fk_\w+\|FOREIGN KEY \([^)]+\) REFERENCES (\w+)\(", catalog, re.M
    )
    assert Counter((child, parent) for parent, child in edges) == Counter(foreign_keys)


if __name__ == '__main__':
    print(f'{check_links()} local Markdown links resolve')
    print(f'{check_roadmap()} roadmap tasks, no dependency cycles')
    tables, edges, diagrams, objects, criteria, adrs = check_inventories()
    print(f'{tables} tables, {edges} ER relationships, {diagrams} diagram sources')
    print(f'{objects[0]} procedures, {objects[1]} views, {objects[2]} functions')
    print(f'{criteria} academic criteria, {adrs} ADRs')
