"""Write the clock graph of the NXP K32L3A60 (clock_graphs/nxp_k32l3/k32l3a60.json).

SIRC 8 MHz, FIRC 48 - 60 MHz or LPFLL 48 / 72 MHz, / DIVCORE = core clock of the Cortex-M4 and the Cortex-M0+; ext, bus and
slow (flash) clocks from the core clock. 48 MHz in RUN, 72 MHz in HSRUN (system/src/nxp/k32l3a6, gen_nxpm_k32l3.py).
Sources: MCUXpresso SDK 26.12 K32L3A60 fsl_clock.c, FRDM-K32L3A6 clock_config.c; data sheet K32L3A rev. 1 table 72.

Run:  python scripts/clock_graphs/nxp_k32l3_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span

FIRC = (48, 52, 56, 60)
NODES = [
    fixed('sirc', 'Slow IRC 8 MHz', 0, 0, 8 * MHZ),
    *[fixed(f'firc{m}', f'FIRC {m} MHz', 0, i + 1, m * MHZ) for i, m in enumerate(FIRC)],
    fixed('fll48', 'LPFLL 48 MHz', 0, 5, 48 * MHZ), fixed('fll72', 'LPFLL 72 MHz', 0, 6, 72 * MHZ),
    mux('firc', 'Fast IRC frequency (RANGE)', 1, 2, 'SCG_FIRCCFG.RANGE', [(str(m), f'{m} MHz', f'firc{m}', i) for i, m in enumerate(FIRC)]),
    mux('lpfll', 'LPFLL frequency (FSEL)', 1, 5, 'SCG_LPFLLCFG.FSEL', [('48', '48 MHz', 'fll48', 0), ('72', '72 MHz', 'fll72', 1)]),
    mux('scs', 'System clock source (SCS)', 2, 2, 'SCG_RCCR.SCS', [('sirc', 'Slow IRC', 'sirc', 2 << 24), ('firc', 'Fast IRC', 'firc', 3 << 24), ('lpfll', 'LPFLL', 'lpfll', 5 << 24)]),
    span('core', 'Core clock (DIVCORE), both cores', 3, 2, 'scs', 'SCG_RCCR.DIVCORE', 16, 1, 16, 'div', offset=-1, max=72 * MHZ, consumer=True),
    span('ext', 'External clock (DIVEXT)', 4, 1, 'core', 'SCG_RCCR.DIVEXT', 8, 1, 16, 'div', offset=-1, max=72 * MHZ, consumer=True),
    span('bus', 'Bus clock (DIVBUS)', 4, 2, 'core', 'SCG_RCCR.DIVBUS', 4, 1, 16, 'div', offset=-1, max=72 * MHZ, consumer=True),
    span('slow', 'Slow / flash clock (DIVSLOW)', 4, 3, 'core', 'SCG_RCCR.DIVSLOW', 0, 2, 16, 'div', offset=-1, max=24 * MHZ, consumer=True),
]
GRAPH = graph('k32l3a60', 'NXP K32L3A60 SCG clock tree', 'MCUXpresso SDK 26.12 K32L3A60 fsl_clock.c, FRDM-K32L3A6 clock_config.c; data sheet K32L3A rev. 1',
              [r'^K32L3A60V'], 'core', {}, NODES)
GRAPH['vendor'] = 'NXP'
GRAPH['notes'] = ['Above 48 MHz the core runs in HSRUN mode: the core supply must be 1.33 - 1.47 V (data sheet table 60).']

if __name__ == '__main__':
    for problem in check_graph(GRAPH) or []:
        print(GRAPH['id'], problem)
    print(write_graph(GRAPH, 'nxp_k32l3/k32l3a60.json'))
