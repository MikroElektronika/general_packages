"""Write the clock graphs of the NXP S32K families (clock_graphs/nxp_s32k/*.json).

s32k1xx: S32K116 .. S32K148, S32K14xW (system/src/nxp/s32k1xx): SCG system clock = SOSC, SIRC 8 MHz, FIRC 48 MHz or
         SPLL (SOSC / PREDIV x MULT / 2, S32K14x only); core = system clock / DIVCORE, bus and flash from the core clock.
Source: NXP S32K1xx data sheet (table 26 device clocks, SPLL and SOSC tables), S32K1xx device headers.
s32k3: S32K310 .. S32K358 (system/src/nxp/s32k3xx): MC_CGM MUX_0 = FIRC 48 MHz or PLL PHI0 = FXOSC / RDIV x MFI / ODIV2 / (DIV + 1).
Source: NXP S32K3xx data sheet rev. 14, S32K3xx device headers, MCUXpresso SDK MCXE31B fsl_clock.c (same clock module).
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_s32k_graphs.py
"""

from graphlib import check_graph, hexv, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span


def s32k1(ident, title, devices, core_max):
    pll = core_max > 48
    low_flash = 20 if ident.endswith('w') else 26.7
    nodes = [
        {'id': 'sosc', 'label': 'SOSC', 'kind': 'source', 'x': 0, 'y': 0, 'input': 'sosc'},
        fixed('sirc', 'SIRC (8 MHz)', 0, 1, 8 * MHZ),
        fixed('firc', 'FIRC (48 MHz)', 0, 2, 48 * MHZ)]
    if pll:
        nodes += [
            span('prediv', 'SPLL / PREDIV', 1, 0, 'sosc', 'SCG_SPLLCFG.PREDIV', 8, 1, 8, 'div', offset=-1, min=8 * MHZ, max=16 * MHZ),
            span('vco', 'SPLL x MULT (VCO)', 2, 0, 'prediv', 'SCG_SPLLCFG.MULT', 16, 16, 47, 'mul', offset=-16, min=180 * MHZ, max=320 * MHZ),
            {'id': 'spll', 'label': 'SPLL / 2', 'kind': 'divider', 'x': 3, 'y': 0, 'options': [{'id': '2', 'label': '/ 2', 'from': 'vco', 'div': 2}]}]
    nodes += [
        mux('sys', 'System clock (SCS)', 4, 1, 'SCG_RCCR.SCS',
            [('sosc', 'SOSC', 'sosc', 1 << 24), ('sirc', 'SIRC', 'sirc', 2 << 24), ('firc', 'FIRC', 'firc', 3 << 24)] + ([('spll', 'SPLL', 'spll', 6 << 24)] if pll else [])),
        span('core', 'Core (DIVCORE)', 5, 1, 'sys', 'SCG_RCCR.DIVCORE', 16, 1, 16, 'div', offset=-1, max=core_max * MHZ, consumer=True),
        span('bus', 'Bus (DIVBUS)', 6, 1, 'core', 'SCG_RCCR.DIVBUS', 4, 1, 16, 'div', offset=-1, max=(56 if core_max > 80 else 48) * MHZ, consumer=True),
        span('flash', 'Flash (DIVSLOW)', 6, 2, 'core', 'SCG_RCCR.DIVSLOW', 0, 1, 8, 'div', offset=-1, max={112: 28, 80: 26.7, 48: 24}[core_max] * MHZ, consumer=True)]
    rules = []
    if core_max > 80:
        rules += [{'expr': 'f.core > 80000000 || f.bus <= 48000000', 'message': 'Bus clock is at most 48 MHz in RUN mode (core up to 80 MHz)'},
                  {'expr': 'f.core > 80000000 || f.flash <= 26700000', 'message': 'Flash clock is at most 26.67 MHz in RUN mode'}]
    if pll:
        rules.append({'expr': 'f.core <= 48000000 || f.core > 80000000 || f.bus <= 40000000', 'message': 'Bus clock is at most 40 MHz in RUN mode with a core clock above 48 MHz'})
    if low_flash == 20:
        rules.append({'expr': 'sel.sys != "spll" || f.flash <= 20000000', 'message': 'Flash clock is at most 20 MHz when the SPLL is the system clock (S32K14xW)'})
    g = graph(ident, title, 'NXP S32K1xx data sheet (table 26, SPLL and SOSC specifications)', devices, 'core',
              {'sosc': {'label': 'SOSC', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 40 * MHZ}}, nodes,
              settings=['SCG_SOSCCFG.EREFS', 'SCG_SOSCCFG.HGO'],
              derive=[{'field': 'SCG_SOSCCFG.RANGE', 'cases': [{'when': 'in.sosc <= 8000000', 'value': hexv(0x20)}], 'default': hexv(0x30)}],
              constraints=rules)
    g['vendor'] = 'NXP'
    g['notes'] = (['The SPLL runs from the SOSC only: more than 48 MHz needs a crystal or an external clock.'] if pll else ['These MCUs have no SPLL.']) + \
                 (['Above 80 MHz SystemInit enters HSRUN (no flash programming there, 105 C ambient at most).'] if core_max > 80 else [])
    return g


def s32k3(ident, title, devices, core_max, hse_max, more=()):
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
        span('slow', 'AIPS_SLOW_CLK', 6, 2, 'sys', 'MC_CGM_MUX_0_DC_2.DIV', 16, 1, 16, 'div', offset=-1, max=min(core_max // 4, 60 * MHZ), consumer=True),
        span('hse', 'HSE_CLK', 6, 3, 'sys', 'MC_CGM_MUX_0_DC_3.DIV', 16, 1, 8, 'div', offset=-1, max=hse_max, consumer=True),
    ]
    g = graph(ident, title, 'NXP S32K3xx data sheet rev. 14 (PLL, FXOSC, flash and clock tables), S32K3xx device headers', devices, 'core',
              {'fxosc': {'label': 'FXOSC', 'default': 16 * MHZ, 'min': 8 * MHZ, 'max': 40 * MHZ}}, nodes,
              settings=['FXOSC_CTRL.MODE', 'FXOSC_CTRL.GM_SEL', 'FXOSC_CTRL.EOCV'],
              constraints=[{'expr': 'f.plat >= f.slow', 'message': 'AIPS_SLOW_CLK must not be faster than AIPS_PLAT_CLK'}])
    g['vendor'] = 'NXP'
    g['notes'] = ['The PLL runs from the FXOSC only: more than 48 MHz needs a crystal or an external clock.',
                  'FXOSC transconductance and start-up counter defaults are those of the NXP board with a 16 MHz crystal.', *more]
    return g


GRAPHS = [s32k1('s32k11x', 'NXP S32K116 / S32K118 (SCG, 48 MHz)', [r'^S32K11[68]L[AFI]T0[VM](FM|LF|LH)$'], 48),
          s32k1('s32k14x_80', 'NXP S32K142 / K144 / K146 / K148 (SCG, 80 MHz)', [r'^S32K14[2468]H[AEF]T0[VM](LF|LH|LL|LQ|LU|MH)$'], 80),
          s32k1('s32k14x_112', 'NXP S32K142 / K144 / K146 / K148 (SCG, 112 MHz)', [r'^S32K14[2468]U[AGIJL]T0V(LF|LH|LL|LQ|LU|MH)$'], 112),
          s32k1('s32k14xw', 'NXP S32K142W / S32K144W (SCG, 80 MHz)', [r'^S32K14[24]W[AF]T0[MW](LF|LH)$'], 80),
          s32k3('s32k31x_120', 'NXP S32K310 / S32K311 / S32K312 (MC_CGM, 120 MHz)', [r'^S32K31[012]NHT0[MV](LF|LL|PA|PB)[SI]$'], 120 * MHZ, 120 * MHZ),
          s32k3('s32k3xx_160', 'NXP S32K314 / S32K32x / S32K34x (MC_CGM, 160 MHz)', [r'^S32K3(14|22|24|41|42|44)[EN]HT[01][MV](LL|MM|PA|PB)[SI]$'], 160 * MHZ, 80 * MHZ),
          s32k3('s32k3x8', 'NXP S32K348 / S32K356 / S32K358 (MC_CGM, up to 160 MHz)', [r'^S32K3(48|56|58)[GN]HT1[MV](JB|PC)[SI]$'], 160 * MHZ, 80 * MHZ,
                ['The data sheet allows 240 MHz with a V11 supply for it (SMPS or external regulator, PMC setup of the board): up to 160 MHz is offered, as in the NXP S32K356 example.'])]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nxp_s32k/{item["id"]}.json'))
