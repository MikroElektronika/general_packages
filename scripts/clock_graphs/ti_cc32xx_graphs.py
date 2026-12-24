"""Write the clock graph of the TI CC32xx (clock_graphs/ti/cc32xx.json).

Sources: CC3220 / CC3230 / CC3235 data sheets, CC3220 technical reference manual SWRU465. The ROM boot loader starts the
PLL from the 40 MHz crystal, the application core always runs at 80 MHz and there is no register to change it.

Run:  python scripts/clock_graphs/ti_cc32xx_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph

HCLK = {'id': 'hclk', 'label': 'Application core clock', 'kind': 'divider', 'x': 1, 'y': 0,
        'options': [{'id': '1', 'label': '/1', 'from': 'pll', 'div': 1}], 'max': 80 * MHZ, 'consumer': True}
GRAPH = graph('cc32xx', 'CC3220 / CC3230 / CC3235 clock tree', 'CC32xx data sheets, SWRU465', ['^CC32[23]'], 'hclk', {}, [
    fixed('pll', 'PLL 80 MHz', 0, 0, 80 * MHZ, tooltip='Set by the ROM boot loader from the 40 MHz crystal.'),
    HCLK,
])
GRAPH['vendor'] = 'Texas Instruments'


def main():
    problems = check_graph(GRAPH)
    for problem in problems:
        print(f'{GRAPH["id"]}: {problem}')
    print(f'wrote {write_graph(GRAPH, "ti/cc32xx.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    main()
