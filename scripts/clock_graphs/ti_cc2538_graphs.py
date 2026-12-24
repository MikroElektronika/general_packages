"""Write the clock graph of the TI CC2538 (clock_graphs/ti/cc2538.json).

Sources: CC2538 data sheet SWRS096D, TI register header hw_sys_ctrl.h (SYS_CTRL_CLOCK_CTRL). SYS_DIV and IO_DIV select a
frequency (32 MHz / 2^n), which cannot be higher than the one of the selected oscillator.

Run:  python scripts/clock_graphs/ti_cc2538_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ, fixed, graph, mux


def rate(node_id, label, y, field, lsb):
    options = []
    for osc, first in (('xosc', 0), ('rcosc', 1)):
        options += [{'id': f'{osc[0]}{1 << n - first}', 'label': f'/{1 << n - first}', 'from': 'osc', 'div': 1 << n - first,
                     'when': f"sel.osc == '{osc}'", 'set': {f'CLOCK_CTRL.{field}': hexv(n << lsb)}} for n in range(first, 8)]
    return {'id': node_id, 'label': label, 'kind': 'divider', 'x': 2, 'y': y, 'options': options, 'max': 32 * MHZ, 'consumer': True}


GRAPH = graph('cc2538', 'CC2538 clock tree', 'CC2538 data sheet SWRS096D, TI hw_sys_ctrl.h', ['^CC2538'], 'sysclk', {}, [
    fixed('rcosc', 'HF RCOSC 16 MHz', 0, 0, 16 * MHZ, tooltip='Internal 16 MHz RC oscillator.'),
    fixed('xosc', 'XOSC 32 MHz', 0, 1, 32 * MHZ, tooltip='External 32 MHz crystal (needed for the radio and USB).'),
    mux('osc', 'System clock oscillator', 1, 0, 'CLOCK_CTRL.OSC', [('rcosc', '16 MHz RC oscillator', 'rcosc', 1 << 16), ('xosc', '32 MHz crystal', 'xosc', 0)]),
    rate('sysclk', 'System clock', 0, 'SYS_DIV', 0),
    rate('ioclk', 'I/O clock', 1, 'IO_DIV', 8),
], settings=['CLOCK_CTRL.AMP_DET', 'CLOCK_CTRL.OSC_PD', 'CLOCK_CTRL.OSC32K', 'CLOCK_CTRL.OSC32K_CALDIS'])
GRAPH['vendor'] = 'Texas Instruments'


def main():
    problems = check_graph(GRAPH)
    for problem in problems:
        print(f'{GRAPH["id"]}: {problem}')
    print(f'wrote {write_graph(GRAPH, "ti/cc2538.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    main()
