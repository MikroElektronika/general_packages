"""Write the clock graphs of the MindMotion MCUs added in December 2026 (clock_graphs/mindmotion/*.json). The register map of each series (MindMotion SVD
files) is the same as the one of the existing series named below, so the clock tree of that series is used.

Run:  python scripts/clock_graphs/mindmotion_new_graphs.py
"""
import copy

from graphlib import REPO_ROOT, check_graph, write_graph
from mindmotion_graphs import GRAPHS as OLD

NEW = [('mm32spin023c', 'mm32spin0230', 'MM32SPIN023C / 030C / 080C / 080G', ['^MM32SPIN023C$', '^MM32SPIN030CN?$', '^MM32SPIN080[CG]N?$']),
       ('mm32spin040', 'mm32f0010', 'MM32SPIN040C', ['^MM32SPIN040C$']),
       ('mm32spin160', 'mm32spin05', 'MM32SPIN160C', ['^MM32SPIN160C$']),
       ('mm32spin360', 'mm32f103', 'MM32SPIN360C', ['^MM32SPIN360C$']),
       ('mm32spin560', 'mm32spin0280', 'MM32SPIN560C / 580C', ['^MM32SPIN5[68]0C$']),
       ('mm32f0020', 'mm32g0020', 'MM32F0020', ['^MM32F0020'])]


if __name__ == '__main__':
    bad = False
    for graph_id, like, title, regexes in NEW:
        item = copy.deepcopy(next(g for g in OLD if g['id'] == like))
        item.update({'id': graph_id, 'title': title + ' clock tree', 'devices': regexes})
        item['source'] += ' (same register map in the MindMotion SVD files)'
        problems = check_graph(item)
        for problem in problems:
            print(f'{graph_id}: {problem}')
        bad = bad or bool(problems)
        print('wrote', write_graph(item, f'mindmotion/{graph_id}.json').relative_to(REPO_ROOT))
    raise SystemExit(1 if bad else 0)
