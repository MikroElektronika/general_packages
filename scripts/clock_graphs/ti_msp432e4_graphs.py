"""Write the clock graph of the TI MSP432E4 (clock_graphs/ti/msp432e4.json).

The MSP432E401Y / MSP432E411Y have the clock system of the TM4C129 (SLAU723, System Control), so the graph is a copy of
the TM4C129 model of ti_graphs.py. The PLL input has to be 5 MHz or more.

Run:  python scripts/clock_graphs/ti_msp432e4_graphs.py
"""

import copy

from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import rule
from ti_graphs import TM4C129

GRAPH = copy.deepcopy(TM4C129)
GRAPH.update(id='msp432e4', title='MSP432E4 system clock tree', source='MSP432E4 technical reference manual SLAU723, System Control (RSCLKCFG, PLLFREQ0/1)',
             devices=['^MSP432E4'])
GRAPH['constraints'].append(rule("sel.sysclk != 'pll' || sel.pllsrc != 'mosc' || in.mosc >= 5000000", 'The PLL needs a main oscillator of at least 5 MHz.'))


def main():
    problems = check_graph(GRAPH)
    for problem in problems:
        print(f'{GRAPH["id"]}: {problem}')
    print(f'wrote {write_graph(GRAPH, "ti/msp432e4.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    main()
