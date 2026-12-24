"""Write the clock graph of the TI AM13E230x (clock_graphs/ti/am13e230x.json).

SYSOSC 32 MHz, crystal / clock input and SYSPLL (CLK0 / CLK1 = VCO / (2 (RDIV + 1))). Limits: AM13E23019 data sheet SPRSPC3
(VCO 160-500 MHz, flash wait states 1 / 2 / 3 / 4 up to 100 / 150 / 200 / 250 MHz, crystal 4-25 MHz, HFCLK_IN 4-48 MHz),
register fields: TI AM13E MCU SDK hw_sysctl.h.

Run:  python scripts/clock_graphs/ti_am13_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, span


def pll_output(node_id, label, y, lsb, field, bit):
    return factors(node_id, label, 4, y, 'vco', f'SYSPLLCFG0.{field}', lsb, [(2 * n, n - 1) for n in range(1, 17)],
                   max=250 * MHZ, enable=en(f"SYSPLLCFG0.ENABLE{field[4:]}", bit))


GRAPH = graph('am13e230x', 'AM13E230x clock tree', 'AM13E23019 data sheet SPRSPC3, TI AM13E MCU SDK', ['^AM13E2301'], 'mclk',
              {'xtal': {'label': 'Crystal frequency', 'default': 20 * MHZ, 'min': 4 * MHZ, 'max': 25 * MHZ}}, [
    fixed('sysosc', 'SYSOSC 32 MHz', 0, 0, 32 * MHZ, tooltip='Internal oscillator.'),
    external('xtal', 'XTAL (HFCLK)', 0, 1, en('XTALCR.OSCOFF', 0, off=1), tooltip='Crystal oscillator, 4-25 MHz.'),
    mux('pllref', 'SYSPLL reference', 1, 0, 'SYSPLLCFG0.SYSPLLREF', [('sysosc', 'SYSOSC', 'sysosc', 0), ('hfclk', 'HFCLK', 'xtal', 1)]),
    factors('pdiv', 'SYSPLL /PDIV', 2, 0, 'pllref', 'SYSPLLCFG1.PDIV', 0, [(1, 0), (2, 1), (4, 2), (8, 3)], min=4 * MHZ, max=48 * MHZ),
    span('vco', 'SYSPLL xQDIV (VCO)', 3, 0, 'pdiv', 'SYSPLLCFG1.QDIV', 8, 2, 127, 'mul', offset=-1, min=160 * MHZ, max=500 * MHZ,
         enable=en('HSCLKEN.SYSPLLEN', 1 << 8), tooltip='VCO: 160-500 MHz.'),
    pll_output('clk0', 'SYSPLLCLK0', 0, 8, 'RDIVCLK0', 1 << 4),
    pll_output('clk1', 'SYSPLLCLK1', 1, 12, 'RDIVCLK1', 1 << 5),
    mux('hsclk', 'HSCLK', 5, 0, 'HSCLKCFG.HSCLKSEL', [('syspll', 'SYSPLLCLK0', 'clk0', 0), ('hfclk', 'HFCLK', 'xtal', 1)]),
    mux('mclk', 'MCLK (CPU clock)', 6, 0, 'MCLKCFG.USEHSCLK', [('sysosc', 'SYSOSC', 'sysosc', 0), ('hsclk', 'HSCLK', 'hsclk', 1 << 16)], max=250 * MHZ, consumer=True),
    factors('mclk2', 'MCLK/2 domain', 7, 0, 'mclk', 'MCLKCFG.MCLKDIVCFG', 24, [(2, 7)], max=125 * MHZ, consumer=True),
    factors('mclk4', 'MCLK/4 domain, ULPCLK', 7, 1, 'mclk', 'MCLKCFG.MCLKDIVCFG', 24, [(4, 7)], max=62500000, consumer=True),
], settings=['XTALCR.SE', 'HSCLKEN.USEEXTHFCLK'], derive=[
    {'field': 'FRDCNTL.RWAIT', 'cases': [{'when': f'f.mclk <= {mhz * MHZ}', 'value': hexv(n << 8)} for n, mhz in ((1, 100), (2, 150), (3, 200))], 'default': hexv(4 << 8)}])
GRAPH['vendor'] = 'Texas Instruments'


def main():
    problems = check_graph(GRAPH)
    for problem in problems:
        print(f'{GRAPH["id"]}: {problem}')
    print(f'wrote {write_graph(GRAPH, "ti/am13e230x.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    main()
