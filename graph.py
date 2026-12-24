"""List every module needed to build an endpoint, including patched dependencies."""
from pathlib import Path
import re

def check(ok, message):
    if not ok:
        raise ValueError(message)


def source(name):
    check(re.fullmatch(r"[\w.']+", name) and '..' not in name, name)
    return Path(*name.split('.')).with_suffix('.lean')


def imports(text):
    # Headers can begin with multiline or nested comments, including /-! ... -/.
    depth = 0
    for line in text.splitlines():
        pos = 0
        kept = []
        for mark in re.finditer(r'/-|-/|--', line):
            tag = mark.group()
            if tag == '--' and depth:
                continue
            if depth == 0:
                kept.append(line[pos:mark.start()])
                if tag == '--':
                    pos = len(line)
                    break
            depth += 1 if tag == '/-' else -1
            pos = mark.end()
        if depth == 0:
            kept.append(line[pos:])
        item = ''.join(kept).strip()
        if not item or item in ('prelude', 'module', 'public section'):
            continue
        found = re.fullmatch(r'(?:(?:public|private|meta|all)\s+)*import\s+(?:all\s+)?([\w.\']+)', item)
        if not found:
            if re.match(r'^(?:(?:public|private|meta)\s+)*import\b',item):
                raise ValueError('Unrecognized import: ' + item)
            break
        yield found.group(1)


def make_graph(roots, entries):
    graph, packages, files = {}, set(), {}
    active = set()

    def visit(name):
        prefix = name.split('.')[0]
        if prefix not in roots:
            packages.add(name)
            return
        if name in graph:
            return
        check(name not in active, "Circular dependency " + name)
        active.add(name)
        file = roots[prefix] / source(name)
        files[name] = file
        names = set(imports(file.read_text(encoding="utf-8")))
        for key in sorted(names):
            visit(key)
        graph[name] = names - packages
        active.remove(name)

    for name in entries:
        visit(name)
    return graph, sorted(packages), files
