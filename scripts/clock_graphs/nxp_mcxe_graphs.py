"""Write the clock graphs of the NXP MCX E families (clock_graphs/nxp_mcxe/*.json).

mcxe24x: MCX E245 / E246 / E247 (gen_nxpm_mcxe24.py, system/src/nxp/mcxe24x): SCG system clock = SOSC, SIRC 8 MHz,
         FIRC 48 MHz or SPLL (SOSC / PREDIV x MULT / 2); core = system clock / DIVCORE, bus and flash from the core clock.
Source: MCUXpresso SDK MCXE247 fsl_clock.c, data sheet MCXEP144M112F70 rev. 2 (SPLL table 24, operating frequencies).
mcxe31x_120 / mcxe3xx_160: MCX E315 / E316 / E317 (120 MHz) and E31B / E327 / E32B (160 MHz) (gen_nxpm_mcxe3.py,
         system/src/nxp/mcxe3xx): MC_CGM MUX_0 = FIRC 48 MHz or PLL PHI0 = FXOSC / RDIV x MFI / ODIV2 / (DIV + 1).
Source: MCUXpresso SDK MCXE31B fsl_clock.c, clock_config.c; data sheet MCXEP172M160FB0 rev. 5.1 (tables 40, 41, clocking options A, B).
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_mcxe_graphs.py
"""

from graphlib import check_graph, hexv, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span


def mcxe24x():
    nodes = [
        {'id': 'sosc', 'label': 'SOSC', 'kind': 'source', 'x': 0, 'y': 0, 'input': 'sosc'},
        fixed('sirc', 'SIRC (8 MHz)', 0, 1, 8 * MHZ),
        fixed('firc', 'FIRC (48 MHz)', 0, 2, 48 * MHZ),
        span('prediv', 'SPLL / PREDIV', 1, 0, 'sosc', 'SCG_SPLLCFG.PREDIV', 8, 1, 8, 'div', offset=-1, min=8 * MHZ, max=16 * MHZ),
        span('vco', 'SPLL x MULT (VCO)', 2, 0, 'prediv', 'SCG_SPLLCFG.MULT', 16, 16, 47, 'mul', offset=-16, min=180 * MHZ, max=320 * MHZ),
        {'id': 'spll', 'label': 'SPLL / 2', 'kind': 'divider', 'x': 3, 'y': 0,
         'options': [{'id': '2', 'label': '/ 2', 'from': 'vco', 'div': 2}]},
        mux('sys', 'System clock (SCS)', 4, 1, 'SCG_RCCR.SCS',
            [('sosc', 'SOSC', 'sosc', 1 << 24), ('sirc', 'SIRC', 'sirc', 2 << 24), ('firc', 'FIRC', 'firc', 3 << 24), ('spll', 'SPLL', 'spll', 6 << 24)]),
        span('core', 'Core (DIVCORE)', 5, 1, 'sys', 'SCG_RCCR.DIVCORE', 16, 1, 16, 'div', offset=-1, max=112 * MHZ, consumer=True),
        span('bus', 'Bus (DIVBUS)', 6, 1, 'core', 'SCG_RCCR.DIVBUS', 4, 1, 16, 'div', offset=-1, max=56 * MHZ, consumer=True),
        span('flash', 'Flash (DIVSLOW)', 6, 2, 'core', 'SCG_RCCR.DIVSLOW', 0, 1, 8, 'div', offset=-1, max=28 * MHZ, consumer=True),
    ]
    g = graph('mcxe24x', 'NXP MCX E245 / E246 / E247 (SCG, 112 MHz)',
              'MCUXpresso SDK MCXE247 fsl_clock.c; data sheet MCXEP144M112F70 rev. 2', [r'^MCXE24[567]V[A-Z]{2}$'], 'core',
              {'sosc': {'label': 'SOSC', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 40 * MHZ}}, nodes,
              settings=['SCG_SOSCCFG.EREFS', 'SCG_SOSCCFG.HGO'],
              derive=[{'field': 'SCG_SOSCCFG.RANGE', 'cases': [{'when': 'in.sosc <= 8000000', 'value': hexv(0x20)}], 'default': hexv(0x30)}],
              constraints=[{'expr': 'f.core > 80000000 || f.bus <= 48000000', 'message': 'Bus clock is at most 48 MHz in RUN mode (core up to 80 MHz)'},
                           {'expr': 'f.core <= 48000000 || f.core > 80000000 || f.bus <= 40000000', 'message': 'Bus clock is at most 40 MHz in RUN mode with a core clock above 48 MHz'},
                           {'expr': 'f.core > 80000000 || f.flash <= 26700000', 'message': 'Flash clock is at most 26.67 MHz in RUN mode'}])
    g['vendor'] = 'NXP'
    g['notes'] = ['The SPLL runs from the SOSC only: more than 48 MHz needs a crystal or an external clock.',
                  'Above 80 MHz SystemInit enters HSRUN (no flash programming there, 105 C ambient at most).']
    return g


def mcxe3(ident, title, devices, core_max, hse_max):
    nodes = [
        {'id': 'fxosc', 'label': 'FXOSC', 'kind': 'source', 'x': 0, 'y': 0, 'input': 'fxosc'},
        fixed('firc', 'FIRC (48 MHz)', 0, 2, 48 * MHZ),
        span('rdiv', 'PLL / RDIV', 1, 0, 'fxosc', 'PLL_PLLDV.RDIV', 12, 1, 7, 'div', min=8 * MHZ, max=40 * MHZ),
        span('vco', 'PLL x MFI (VCO)', 2, 0, 'rdiv', 'PLL_PLLDV.MFI', 0, 16, 160, 'mul', min=640 * MHZ, max=1280 * MHZ),
        span('odiv2', 'PLL / ODIV2', 3, 0, 'vco', 'PLL_PLLDV.ODIV2', 25, 1, 63, 'div'),
        span('phi0', 'PLL PHI0 (/ DIV)', 4, 0, 'odiv2', 'PLL_PLLODIV0.DIV', 16, 1, 16, 'div', offset=-1, min=48 * MHZ, max=320 * MHZ),
        mux('sys', 'System clock (MUX_0)', 5, 1, 'MC_CGM_MUX_0_CSC.SELCTL', [('firc', 'FIRC', 'firc', 0), ('pll', 'PLL PHI0', 'phi0', 8 << 24)]),
        span('core', 'CORE_CLK', 6, 0, 'sys', 'MC_CGM_MUX_0_DC_0.DIV', 16, 1, 8, 'div', offset=-1, max=core_max, consumer=True),
        span('plat', 'AIPS_PLAT_CLK', 6, 1, 'sys', 'MC_CGM_MUX_0_DC_1.DIV', 16, 1, 8, 'div', offset=-1, max=core_max // 2, consumer=True),
        span('slow', 'AIPS_SLOW_CLK', 6, 2, 'sys', 'MC_CGM_MUX_0_DC_2.DIV', 16, 1, 16, 'div', offset=-1, max=core_max // 4, consumer=True),
        span('hse', 'HSE_CLK', 6, 3, 'sys', 'MC_CGM_MUX_0_DC_3.DIV', 16, 1, 8, 'div', offset=-1, max=hse_max, consumer=True),
    ]
    g = graph(ident, title, 'MCUXpresso SDK MCXE31B fsl_clock.c, clock_config.c; data sheet MCXEP172M160FB0 rev. 5.1', devices, 'core',
              {'fxosc': {'label': 'FXOSC', 'default': 16 * MHZ, 'min': 8 * MHZ, 'max': 40 * MHZ}}, nodes,
              settings=['FXOSC_CTRL.MODE', 'FXOSC_CTRL.GM_SEL', 'FXOSC_CTRL.EOCV'],
              constraints=[{'expr': 'f.plat >= f.slow', 'message': 'AIPS_SLOW_CLK must not be faster than AIPS_PLAT_CLK'}])
    g['vendor'] = 'NXP'
    g['notes'] = ['The PLL runs from the FXOSC only: more than 48 MHz needs a crystal or an external clock.',
                  'FXOSC transconductance and start-up counter defaults are those of the NXP board with a 16 MHz crystal.']
    return g


GRAPHS = [mcxe24x(),
          mcxe3('mcxe31x_120', 'NXP MCX E315 / E316 / E317 (MC_CGM, 120 MHz)', [r'^MCXE31[567]M[A-Z]{2}$'], 120 * MHZ, 120 * MHZ),
          mcxe3('mcxe3xx_160', 'NXP MCX E31B / E327 / E32B (MC_CGM, 160 MHz)', [r'^MCXE(31B|327|32B)M[A-Z]{2}$'], 160 * MHZ, 80 * MHZ)]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nxp_mcxe/{item["id"]}.json'))
