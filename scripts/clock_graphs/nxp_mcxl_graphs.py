"""Write the clock graphs of the NXP MCX L families (clock_graphs/nxp_mcxl/*.json).

MCX L14x (48 MHz) / L25x (96 MHz) (gen_nxpm_mcxl.py, system/src/nxp/mcxl): main clock = SIRC 12 MHz or FIRC (/ 1, / 2);
CPU clock = main clock / AHBCLKDIV, slow clock = CPU clock / 4. The Cortex-M0+ of the always-on domain runs from the LPIRC.
Source: MCUXpresso SDK 26.12 MCXL255 / MCXL144 fsl_clock.c, clock_config.c, PERI_SCG.h; fact sheet MCXLFS rev. 3.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_mcxl_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, fixed, fixed_div, graph, mux, span

FREQ = {36: 0, 40: 2, 48: 3, 72: 4, 80: 6, 96: 7}


def mcxl(ident, title, devices, core_max):
    f = {m: v for m, v in FREQ.items() if m * MHZ <= core_max}
    nodes = [fixed('sirc', 'SIRC (12 MHz)', 0, 0, 12 * MHZ)]
    nodes += [fixed(f'firc{m}', f'FIRC {m} MHz', 0, i + 1, m * MHZ) for i, m in enumerate(f)]
    nodes += [
        fixed('lpirc', 'LPIRC (10 MHz)', 0, len(f) + 1, 10 * MHZ),
        mux('firc', 'FIRC frequency', 1, 1, 'SCG_FIRCCFG.FREQ_SEL', [(f'f{m}', f'{m} MHz', f'firc{m}', v << 1) for m, v in f.items()]),
        {'id': 'fircdiv', 'label': 'FIRC divider (DIV2_SEL)', 'kind': 'divider', 'x': 2, 'y': 1,
         'options': [{'id': '1', 'label': '/ 1', 'from': 'firc', 'div': 1, 'set': {'SCG_FIRCCFG.DIV2_SEL': '00000000'}},
                     {'id': '2', 'label': '/ 2', 'from': 'firc', 'div': 2, 'set': {'SCG_FIRCCFG.DIV2_SEL': '00000010'}}]},
        mux('main', 'Main clock (SCS)', 3, 1, 'SCG_RCCR.SCS', [('sirc', 'SIRC', 'sirc', 2 << 24), ('firc', 'FIRC', 'fircdiv', 3 << 24)]),
        span('core', 'CPU clock (AHBCLKDIV)', 4, 1, 'main', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 256, 'div', offset=-1, max=core_max, consumer=True),
        {**fixed_div('slow', 'Slow clock', 5, 1, 'core', 4), 'consumer': True},
        {**fixed_div('aon', 'AON core (Cortex-M0+)', 4, 3, 'lpirc', 1), 'consumer': True},
    ]
    g = graph(ident, title, 'MCUXpresso SDK 26.12 fsl_clock.c, clock_config.c, PERI_SCG.h; fact sheet MCXLFS rev. 3', devices, 'core', {}, nodes)
    g['vendor'] = 'NXP'
    g['notes'] = ['SystemInit sets the core supply (1.0 V up to 48 MHz, 1.1 V above) and the flash wait states from the main clock.',
                  'The Cortex-M0+ always runs from the LPIRC (10 MHz).']
    return g


GRAPHS = [mcxl('mcxl14x', 'NXP MCX L142 / L143 / L144 (SCG, 48 MHz)', [r'^MCXL14[234]V[A-Z]{2}$'], 48 * MHZ),
          mcxl('mcxl25x', 'NXP MCX L253 / L254 / L255 (SCG, 96 MHz)', [r'^MCXL25[345]V[A-Z]{2}$'], 96 * MHZ)]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nxp_mcxl/{item["id"]}.json'))
