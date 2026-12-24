"""Write the clock graph of the NXP RW610 / RW612 (clock_graphs/nxp_rw61x/rw61x.json).

Main clock = 40 MHz crystal, FFRO (T3 PLL 2560 / 53 MHz), SFRO 16 MHz or main PLL clock (TCPU PLL: 40 MHz x FBDIV / 12), system
clock = main clock / SYSCPUAHBCLKDIV, 260 MHz maximum. Used by gen_nxpm_rw61x.py and system/src/nxp/rw61x.
Sources: MCUXpresso SDK 26.12 RW612 fsl_clock.c, FRDM-RW612 clock_config.c; data sheets RW610 / RW612 rev. 10.

Run:  python scripts/clock_graphs/nxp_rw61x_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span

NODES = [
    fixed('xtal', 'Crystal 40 MHz', 0, 0, 40 * MHZ),
    fixed('lposc', 'LPOSC 1 MHz', 0, 2, 1 * MHZ),
    {'id': 'ffro', 'label': 'FFRO (T3 PLL) 48.3 MHz', 'kind': 'source', 'x': 0, 'y': 1, 'options': [{'id': 'on', 'label': '2560 / 53 MHz', 'mul': 2560 * MHZ, 'div': 53}]},
    fixed('sfro', 'SFRO 16 MHz', 0, 3, 16 * MHZ),
    {'id': 'ffro4', 'label': 'FFRO / 4', 'kind': 'divider', 'x': 1, 'y': 1, 'options': [{'id': '4', 'label': '/ 4', 'from': 'ffro', 'div': 4}]},
    span('tcpu', 'TCPU PLL (FBDIV)', 1, 4, 'xtal', 'SYSCTL2_PLL_CTRL.TCPU_FBDIV', 9, 75, 96, 'mul', offset=0, min=3000 * MHZ, max=3840 * MHZ),
    {'id': 'mci', 'label': 'TCPU MCI clock / 12', 'kind': 'divider', 'x': 2, 'y': 4, 'options': [{'id': '12', 'label': '/ 12', 'from': 'tcpu', 'div': 12}]},
    span('mainpll', 'Main PLL clock (MAINPLLCLKDIV)', 3, 4, 'mci', 'CLKCTL0_MAINPLLCLKDIV.DIV', 0, 1, 256, 'div', offset=-1),
    mux('sela', 'Main clock source A', 2, 1, 'CLKCTL0_MAINCLKSELA.SEL', [('xtal', '40 MHz crystal', 'xtal', 0), ('ffro4', 'FFRO / 4', 'ffro4', 1), ('lposc', 'LPOSC 1 MHz', 'lposc', 2), ('ffro', 'FFRO', 'ffro', 3)]),
    mux('main', 'Main clock', 4, 1, 'CLKCTL0_MAINCLKSELB.SEL', [('a', 'Source A', 'sela', 0), ('sfro', 'SFRO 16 MHz', 'sfro', 1), ('pll', 'Main PLL', 'mainpll', 2)]),
    span('core', 'CPU / AHB clock (SYSCPUAHBCLKDIV)', 5, 1, 'main', 'CLKCTL0_SYSCPUAHBCLKDIV.DIV', 0, 1, 256, 'div', offset=-1, max=260 * MHZ, consumer=True),
]
GRAPH = graph('rw61x', 'NXP RW610 / RW612 clock tree (260 MHz)', 'MCUXpresso SDK 26.12 RW612 fsl_clock.c, FRDM-RW612 clock_config.c; data sheets RW610 / RW612 rev. 10',
              [r'^RW61[02](HN|ET|UK)A2I$'], 'core', {}, NODES)
GRAPH['vendor'] = 'NXP'
GRAPH['notes'] = ['Every RW61x design has the 40 MHz crystal (boot ROM, PLLs and radio). A 38.4 MHz crystal is not covered.']

if __name__ == '__main__':
    for problem in check_graph(GRAPH) or []:
        print(GRAPH['id'], problem)
    print(write_graph(GRAPH, 'nxp_rw61x/rw61x.json'))
