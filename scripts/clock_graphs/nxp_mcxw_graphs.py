"""Write the clock graphs of the NXP wireless Cortex-M33 families (clock_graphs/nxp_mcxw/*.json).

KW47 / MCX W71 / W72 / K32W148 (gen_nxpm_w7x.py, system/src/nxp/mcxw7x): SIRC 6 MHz or FIRC 48 / 64 / 96 MHz, / DIVCORE,
bus and flash clocks from the core clock. MCX W235 / W236 (gen_nxpm_w23.py, mcxw23x): FRO 12 / 24 / 32 MHz, / AHBCLKDIV.
Sources: MCUXpresso SDK 26.12 (fsl_clock.c, clock_config.c of the KW47-EVK, MCXW72-EVK, MCXW71-EVK, MCXW23-EVK), data sheets
KW47, MCXW71, MCXW72, K32W1480 and MCXW23. Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_mcxw_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span


def scg(ident, title, source, devices):
    nodes = [
        fixed('sirc', 'Slow IRC 6 MHz', 0, 0, 6 * MHZ),
        *[fixed(f'firc{m}', f'FIRC {m} MHz', 0, i + 1, m * MHZ) for i, m in enumerate((48, 64, 96))],
        mux('firc', 'Fast IRC frequency (RANGE)', 1, 2, 'SCG_FIRCCFG.RANGE', [(str(m), f'{m} MHz', f'firc{m}', i) for i, m in enumerate((48, 64, 96))]),
        mux('scs', 'System clock source (SCS)', 2, 1, 'SCG_RCCR.SCS', [('sirc', 'Slow IRC', 'sirc', 2 << 24), ('firc', 'Fast IRC', 'firc', 3 << 24)]),
        span('core', 'Core / system (DIVCORE)', 3, 1, 'scs', 'SCG_RCCR.DIVCORE', 16, 1, 16, 'div', offset=-1, max=96 * MHZ, consumer=True),
        span('bus', 'Bus (DIVBUS)', 4, 1, 'core', 'SCG_RCCR.DIVBUS', 4, 1, 16, 'div', offset=-1, max=96 * MHZ, consumer=True),
        span('slow', 'Flash (DIVSLOW)', 4, 2, 'core', 'SCG_RCCR.DIVSLOW', 0, 1, 16, 'div', offset=-1, max=24 * MHZ, consumer=True),
    ]
    g = graph(ident, title, source, devices, 'core', {}, nodes)
    g['vendor'] = 'NXP'
    g['notes'] = ['SystemInit sets VDD_CORE to 1.1 V and the flash wait states for 96 MHz.', 'The radio core has its own clock and runs the NXP radio firmware.']
    return g


def w23():
    nodes = [
        fixed('fro12', 'FRO 12 MHz', 0, 0, 12 * MHZ), fixed('fro32', 'FRO 32 MHz', 0, 1, 32 * MHZ), fixed('fro24', 'FRO 24 MHz', 0, 2, 24 * MHZ),
        mux('sela', 'Main clock source A', 1, 0, 'SYSCON_MAINCLKSELA.SEL', [('fro12', 'FRO 12 MHz', 'fro12', 0), ('fro32', 'FRO 32 MHz', 'fro32', 3)]),
        mux('main', 'Main clock', 2, 1, 'SYSCON_MAINCLKSELB.SEL', [('a', 'Source A', 'sela', 0), ('fro24', 'FRO 24 MHz', 'fro24', 1)]),
        span('core', 'System clock (AHBCLKDIV)', 3, 1, 'main', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 256, 'div', offset=-1, max=32 * MHZ, consumer=True),
    ]
    g = graph('mcxw23x', 'NXP MCX W235 / W236 (32 MHz)', 'Data sheet MCXW23 rev. 3.1; MCUXpresso SDK 26.12 MCXW236 fsl_clock.c, MCXW23-EVK clock_config.c',
              [r'^MCXW23[56][AB]I(HN|UK)AR$'], 'core', {}, nodes)
    g['vendor'] = 'NXP'
    g['notes'] = ['The 32 MHz crystal is needed by the radio only; the core runs from the FRO.']
    return g


GRAPHS = [scg('mcxw7x', 'NXP KW47 / MCX W71 / MCX W72 / K32W148 SCG clock tree',
              'Data sheets KW47, MCXW71, MCXW72, K32W1480 (96 MHz at VDD_CORE 1.1 V); MCUXpresso SDK 26.12 clock_config.c of the evaluation boards',
              [r'^KW47[BZ]', r'^MCXW7[12][67]', r'^K32W148']), w23()]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nxp_mcxw/{item["id"]}.json'))
