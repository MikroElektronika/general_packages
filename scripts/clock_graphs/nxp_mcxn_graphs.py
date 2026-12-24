"""Write the clock graphs of the NXP MCX N families (clock_graphs/nxp_mcxn/*.json).

Follows system/src/nxp/mcxn/init_clock.c of core_packages (gen_nxpm_mcxn.py). Internal sources only.
Main clock = FRO12M (SIRC), FRO_HF (FIRC 48 / 144 MHz) or PLL0 (FIRC 48 MHz / N x M / (2 x P)); system clock of both
cores = main clock / AHBCLKDIV, 150 MHz at most.
Source: MCUXpresso SDK MCXN947 / MCXN236 fsl_clock.c (PLL_MIN/MAX_CCO_FREQ_MHZ, CLOCK_SetPLL0Freq,
CLOCK_SetFLASHAccessCyclesForFreq), clock_config.c (BOARD_BootClockPLL150M), data sheet MCXNP184M150F70 rev. 9.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_mcxn_graphs.py
"""

from graphlib import check_graph, hexv, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span

DEVICES = [r'^MCXN(23[56]|24[67]T?|5[2-5][67][ST]?|94[67]T?)[VC][A-Z]{2}$']

NODES = [
    fixed('sirc', 'FRO12M (SIRC 12 MHz)', 0, 0, 12 * MHZ),
    {'id': 'firc', 'label': 'FRO_HF (FIRC)', 'kind': 'source', 'x': 0, 'y': 1,
     'options': [{'id': '48', 'label': '48 MHz', 'mul': 48 * MHZ, 'set': {'SCG_FIRCCFG.RANGE': hexv(0)}},
                 {'id': '144', 'label': '144 MHz', 'mul': 144 * MHZ, 'set': {'SCG_FIRCCFG.RANGE': hexv(1)}}]},
    fixed('fro48', 'CLK_48M (FIRC 48 MHz output)', 0, 2, 48 * MHZ),
    span('plln', 'PLL0 / N', 1, 2, 'fro48', 'SCG_APLLNDIV.NDIV', 0, 1, 16, 'div'),
    span('vco', 'PLL0 x M (VCO)', 2, 2, 'plln', 'SCG_APLLMDIV.MDIV', 0, 4, 255, 'mul', min=275 * MHZ, max=550 * MHZ),
    {'id': 'pll0', 'label': 'PLL0 / (2 x P)', 'kind': 'divider', 'x': 3, 'y': 2,
     'options': [{'id': f'{2 * p}', 'label': f'/ {2 * p}', 'from': 'vco', 'div': 2 * p, 'set': {'SCG_APLLPDIV.PDIV': hexv(p)}}
                 for p in range(1, 32)]},
    mux('main', 'Main clock (SCG RCCR.SCS)', 4, 0, 'SCG_RCCR.SCS',
        [('sirc', 'FRO12M', 'sirc', 2 << 24), ('firc', 'FRO_HF', 'firc', 3 << 24), ('pll0', 'PLL0', 'pll0', 5 << 24)]),
    span('core', 'CPU / system (AHBCLKDIV)', 5, 0, 'main', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 16, 'div', offset=-1,
         max=150 * MHZ, consumer=True),
]

GRAPH = graph('mcxn', 'NXP MCX N23x / N24x / N52x-N55x / N94x (FRO12M / FRO_HF / PLL0, 150 MHz)',
              'MCUXpresso SDK MCXN947 / MCXN236 fsl_clock.c, clock_config.c (BOARD_BootClockPLL150M); data sheet MCXNP184M150F70 rev. 9',
              DEVICES, 'core', {}, NODES)
GRAPH['vendor'] = 'NXP'
GRAPH['notes'] = ['SystemInit sets the core voltage (1.0 V up to 50 MHz, 1.1 V up to 100 MHz, 1.2 V above) and the flash wait '
                  'states for the system clock.', 'Dual-core parts: both Cortex-M33 cores run from the system clock.']


if __name__ == '__main__':
    check_graph(GRAPH)
    print(write_graph(GRAPH, 'nxp_mcxn/mcxn.json'))
