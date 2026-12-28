"""Write the clock graphs of the Sonix sub-series added in December 2026 (clock_graphs/sonix/*.json). SN32F220 has the clock tree of the SN32F230 / F240,
SN32F710 / F720 that of the SN32F700, SN32F710B that of the SN32F700B and SN32F730 / F740 that of the SN32F750 (one device header and one user manual for
each group: SN32F2_DFP 1.2.3 and SN32F7_DFP 1.2.2).

Run:  python scripts/clock_graphs/sonix_new_graphs.py
"""
import copy

from graphlib import REPO_ROOT, check_graph, write_graph
from sonix_graphs import GRAPHS as OLD

NEW = [('sn32f220', 'SN32F235J', 'SN32F220', '^SN32F22[5-9][FJ]$', 'SN32F2_DFP 1.2.3, SN32F240 user manual V1.4'),
       ('sn32f710', 'SN32F705J', 'SN32F710/SN32F720', '^SN32F7[12][5-7][FJ]$', 'SN32F7_DFP 1.2.2, SN32F700 user manual V2.5R'),
       ('sn32f710b', 'SN32F705BJ', 'SN32F710B', '^SN32F71[5-7]B[FJ]$', 'SN32F7_DFP 1.2.2, SN32F700B user manual V1.2R'),
       ('sn32f730', 'SN32F755J', 'SN32F730/SN32F740', '^SN32F7[34][5-7][FJ]$', 'SN32F7_DFP 1.2.2, SN32F760 user manual V1.5R')]


if __name__ == '__main__':
    bad = False
    for graph_id, like, title, regex, source in NEW:
        item = copy.deepcopy(next(g for g in OLD if f'^{like}$' in g['devices']))
        item.update({'id': graph_id, 'title': title + ' clock tree', 'devices': [regex], 'source': 'SONiX ' + source})
        problems = check_graph(item)
        for problem in problems:
            print(f'{graph_id}: {problem}')
        bad = bad or bool(problems)
        print('wrote', write_graph(item, f'sonix/{graph_id}.json').relative_to(REPO_ROOT))
    raise SystemExit(1 if bad else 0)
