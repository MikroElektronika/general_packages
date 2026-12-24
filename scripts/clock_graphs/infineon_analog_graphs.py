#!/usr/bin/env python3
"""Clock graphs of the Infineon parts outside the PSOC 4 / XMC / FM name families of infineon_graphs.py:
EZ-PD PMG1/CCG and WLC1 (CAT2), MOTIX TLE98xx, iMOTION IMC300A/IMD70xA, and the original PSoC 4 families
(4000, 4100/4200, M, L, BLE). The names of the last ones also match ^CY8C4 of psoc4.json, the graph of the
newer PSOC 4 parts: the files cy8c40.json and cy8c4_srssv2.json sort before it and are found first."""
from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ, external, factors, fixed, graph, mux, rule, span
from infineon_graphs import BINARY, finish, xmc1400


def pmg1():
    nodes = [
        {'id': 'imo', 'label': 'IMO', 'kind': 'source', 'x': 0, 'y': 0,
         'tooltip': 'Internal main oscillator, factory trimmed (24-48 MHz in 4 MHz steps).',
         'options': [{'id': str(24 + 4 * code), 'label': f'{24 + 4 * code} MHz', 'mul': (24 + 4 * code) * MHZ,
                      'set': {'CLK_IMO_SELECT.FREQ': hexv(code)}} for code in range(7)]},
        external('extclk', 'EXTCLK', 0, 1, None, tooltip='External clock on the EXTCLK pin.'),
        mux('hfsel', 'HFCLK source', 1, 0, 'CLK_SELECT.HFCLK_SEL', [('imo', 'IMO', 'imo', 0), ('ext', 'EXTCLK', 'extclk', 1)]),
        factors('hfclk', 'HFCLK', 2, 0, 'hfsel', 'CLK_SELECT.HFCLK_DIV', 2, BINARY, max=48 * MHZ, consumer=True),
        factors('sysclk', 'SYSCLK (CPU)', 3, 0, 'hfclk', 'CLK_SELECT.SYSCLK_DIV', 6, BINARY, max=48 * MHZ, consumer=True),
    ]
    nodes[1].pop('enable', None)
    return finish(graph('pmg1', 'EZ-PD PMG1 / CCG, WLC1 clock tree', 'mtb-pdl-cat2 cy_sysclk and device headers (SRSSLT)',
                        ['^CYPM', '^CYPD', '^WLC'], 'sysclk',
                        {'extclk': {'label': 'EXTCLK frequency', 'default': 24 * MHZ, 'min': 1 * MHZ, 'max': 48 * MHZ}}, nodes))


TLE984_N = (48, 50, 51, 52, 54, 60, 67, 72, 75, 78, 80, 88, 90, 94, 100, 160)
TLE987_N = (8, 9, 10, 12, 14, 15, 16, 18, 20, 21, 22, 24, 25, 26, 27, 28)
TLE_K2 = [(k, code) for code, k in enumerate((2, 3, 4, 5))]
XTAL_TIP = 'External crystal on XTAL1/XTAL2. Its frequency is not stored in the definition.'


def tle_input():
    return [fixed('intosc', 'Internal oscillator 5 MHz', 0, 0, 5 * MHZ, tooltip='PLL input oscillator (precision oscillator, trimmed).'),
            {k: v for k, v in external('xtal', 'Crystal', 0, 1, None, tooltip=XTAL_TIP).items() if k != 'enable'},
            mux('oscss', 'fOSC', 1, 0, 'SCU_OSC_CON.OSCSS', [('int', 'Internal', 'intosc', 0), ('xtal', 'Crystal', 'xtal', 1)])]


def tle984x():
    nodes = tle_input() + [
        factors('pdiv', 'PLL /P', 2, 0, 'oscss', 'SCU_CMCON1.PDIV', 8, [(4, 0), (5, 1), (6, 2)], min=800000, max=1250000, tooltip='PLL reference: 0.8-1.25 MHz.'),
        factors('vco', 'VCO xN', 3, 0, 'pdiv', 'SCU_PLL_CON.NDIV', 4, [(n, c) for c, n in enumerate(TLE984_N)], op='mul', min=75 * MHZ, max=160 * MHZ),
        factors('fsys', 'fSYS (CPU)', 4, 0, 'vco', 'SCU_CMCON1.K2DIV', 4, TLE_K2, max=40 * MHZ, consumer=True),
    ]
    return finish(graph('tle984x', 'MOTIX TLE984x clock tree', 'TLE984x user manual, SCU (PLL)', ['^TLE984'], 'fsys',
                        {'xtal': {'label': 'Crystal frequency', 'default': 5 * MHZ, 'min': 4 * MHZ, 'max': 6 * MHZ}}, nodes,
                        variants=[{'devices': ['^TLE984[234]QX'], 'limits': {'fsys': {'max': 25 * MHZ}}}]))


def tle985x():
    nodes = [{'id': 'fsys', 'label': 'fSYS (CPU)', 'kind': 'source', 'x': 0, 'y': 0, 'consumer': True, 'max': 40 * MHZ,
              'tooltip': 'Internal oscillator fINTOSC, the only precise clock source of the TLE985x.',
              'options': [{'id': 'intosc', 'label': 'fINTOSC 40 MHz', 'mul': 40 * MHZ, 'set': {'SCU_SYSCON0.SYSCLKSEL': hexv(0xC0)}}]}]
    return finish(graph('tle985x', 'MOTIX TLE985x clock tree', 'TLE985x user manual, SCU', ['^TLE985'], 'fsys', {}, nodes))


def tle987x():
    nodes = tle_input() + [
        factors('vco', 'VCO xN', 2, 0, 'oscss', 'SCU_PLL_CON.NDIV', 4, [(n, c) for c, n in enumerate(TLE987_N)], op='mul', min=48 * MHZ, max=160 * MHZ),
        mux('vcosel', 'VCO range', 3, 0, 'SCU_CMCON1.VCOSEL', [('low', '48-112 MHz', 'vco', 0), ('high', '96-160 MHz', 'vco', 0x80)]),
        factors('fsys', 'fSYS (CPU)', 4, 0, 'vcosel', 'SCU_CMCON1.K2DIV', 4, TLE_K2, max=40 * MHZ, consumer=True),
    ]
    limits = [rule("sel.vcosel != 'low' || f.vco <= 112000000", 'The low VCO range ends at 112 MHz.'),
              rule("sel.vcosel != 'high' || f.vco >= 96000000", 'The high VCO range starts at 96 MHz.')]
    return finish(graph('tle987x', 'MOTIX TLE986x/TLE987x clock tree', 'TLE986x and TLE987x user manuals, SCU (PLL)', ['^TLE98[67]'], 'fsys',
                        {'xtal': {'label': 'Crystal frequency', 'default': 5 * MHZ, 'min': 4 * MHZ, 'max': 16 * MHZ}}, nodes, constraints=limits,
                        variants=[{'devices': ['^TLE9868'], 'limits': {'fsys': {'max': 20 * MHZ}}},
                                  {'devices': ['^TLE98[67][1-79].*20$'], 'limits': {'fsys': {'max': 24 * MHZ}}}]))


def tle989x():
    nodes = [
        fixed('hp40', 'HP40_CLK 40 MHz', 0, 1, 40 * MHZ, tooltip='Internal high-precision oscillator.'),
        {k: v for k, v in external('xtal', 'Crystal', 0, 0, None, tooltip=XTAL_TIP.replace('XTAL1/XTAL2', 'XTALI/XTALO')).items() if k != 'enable'},
        {'id': 'insel', 'label': 'PLL0 input', 'kind': 'mux', 'x': 1, 'y': 0,
         'options': [{'id': 'hp', 'label': 'HP40_CLK / 8', 'from': 'hp40', 'div': 8, 'set': {'PLL_CON0.INSEL': hexv(2 << 20)}},
                     {'id': 'xtal', 'label': 'Crystal', 'from': 'xtal', 'set': {'PLL_CON0.INSEL': hexv(1 << 20)}}]},
        span('pdiv', 'PLL0 /P', 2, 0, 'insel', 'PLL_CON0.PDIV', 8, 4, 50, 'div', min=800000, max=1270000, tooltip='PLL reference: 0.8-1.27 MHz.'),
        span('vco', 'PLL0 xN', 3, 0, 'pdiv', 'PLL_CON0.NDIV', 0, 39, 200, 'mul', min=48 * MHZ, max=160 * MHZ, tooltip='VCO: 48-160 MHz.'),
        factors('pll0', 'PLL0_CLK /K2', 4, 0, 'vco', 'PLL_CON0.K2DIV', 16, [(k, k - 2) for k in range(2, 10)], min=5 * MHZ, max=80 * MHZ),
        mux('sys0', 'SYS0_CLK', 5, 1, 'SCU_CLKSEL.SELSYS0', [('hp40', 'HP40_CLK', 'hp40', 0), ('xtal', 'Crystal', 'xtal', 1), ('pll0', 'PLL0', 'pll0', 2)],
            min=5 * MHZ, max=60 * MHZ),
        factors('cpu', 'CPU_CLK', 6, 1, 'sys0', 'SCU_CLKCON.PRECPU', 0, [(1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (8, 5), (16, 6), (20, 7)], consumer=True),
    ]
    return finish(graph('tle989x', 'MOTIX TLE988x/TLE989x clock tree', 'TLE989x/TLE988x user manual, SCU; data sheet P_SCU_03, P_GEN_09_12', ['^TLE98[89]'], 'cpu',
                        {'xtal': {'label': 'Crystal frequency', 'default': 16 * MHZ, 'min': 4 * MHZ, 'max': 16 * MHZ}}, nodes))


def imotion():
    item = xmc1400()
    item.update(id='imotion', title='iMOTION IMC300A / IMD70xA clock tree (XMC1400 MCU)', devices=['^IMC30', '^IMD70'])
    return item


def cy8c40():
    nodes = [
        {'id': 'imo', 'label': 'IMO', 'kind': 'source', 'x': 0, 'y': 0, 'tooltip': 'Internal main oscillator, factory trimmed.',
         'options': [{'id': str(24 + 4 * code), 'label': f'{24 + 4 * code} MHz', 'mul': (24 + 4 * code) * MHZ, 'set': {'CLK_IMO_SELECT.FREQ': hexv(code)}} for code in (0, 2, 6)]},
        factors('hfclk', 'HFCLK', 1, 0, 'imo', 'CLK_SELECT.HFCLK_DIV', 2, BINARY, max=16 * MHZ, consumer=True),
        factors('sysclk', 'SYSCLK (CPU)', 2, 0, 'hfclk', 'CLK_SELECT.SYSCLK_DIV', 6, BINARY, max=16 * MHZ, consumer=True),
    ]
    return finish(graph('cy8c40', 'PSoC 4000 clock tree', 'PSoC 4000 architecture TRM 001-89309, registers TRM 001-90002', ['^CY8C401[34]'], 'sysclk', {}, nodes))


def imo_code(mhz):
    """CLK_IMO_TRIM2.FREQ (registers TRM): the code runs ahead of the frequency in five steps."""
    return mhz + (0 if mhz < 13 else 1 if mhz < 25 else 2 if mhz < 34 else 3 if mhz < 41 else 5)


def cy8c4_srssv2():
    nodes = [
        {'id': 'imo', 'label': 'IMO', 'kind': 'source', 'x': 0, 'y': 0, 'tooltip': 'Internal main oscillator, factory trimmed (3-48 MHz in 1 MHz steps).',
         'options': [{'id': str(m), 'label': f'{m} MHz', 'mul': m * MHZ, 'set': {'CLK_IMO_TRIM2.FREQ': hexv(imo_code(m))}} for m in range(3, 49)]},
        external('extclk', 'EXTCLK', 0, 1, None, tooltip='External clock on the EXTCLK pin (P0.6, BLE parts P0.4).'),
        mux('hfclk', 'HFCLK', 1, 0, 'CLK_SELECT.DIRECT_SEL', [('imo', 'IMO', 'imo', 0), ('ext', 'EXTCLK', 'extclk', 1)], max=48 * MHZ, consumer=True),
        factors('sysclk', 'SYSCLK (CPU)', 2, 0, 'hfclk', 'CLK_SELECT.SYSCLK_DIV', 19, [(1 << i, i) for i in range(8)], max=48 * MHZ, consumer=True),
    ]
    nodes[1].pop('enable', None)
    return finish(graph('cy8c4_srssv2', 'PSoC 4100/4200, M, L and BLE clock tree', 'PSoC 4 architecture TRMs 001-85634, 001-95223, 001-97952, 001-92738 (clocking system)',
                        ['^CY8C4[12][0-9][0-9][A-Z][A-Z][A-Z]-(4|M|DM|L|BL)'], 'sysclk',
                        {'extclk': {'label': 'EXTCLK frequency', 'default': 24 * MHZ, 'min': 1 * MHZ, 'max': 48 * MHZ}}, nodes,
                        variants=[{'devices': ['^CY8C41'], 'limits': {'sysclk': {'max': 24 * MHZ}}}]))


def cyw20829():
    """FLL reference dividers: Cy_SysClk_FllConfigure() of the Infineon PDL for the 48 MHz IHO (init_clock.c holds the other FLL values)."""
    nodes = [
        {'id': 'iho', 'label': 'IHO', 'kind': 'source', 'x': 0, 'y': 0, 'tooltip': 'Internal high-speed oscillator, 48 MHz.', 'options': [{'id': 'on', 'label': '48 MHz', 'mul': 48 * MHZ}]},
        {'id': 'imo', 'label': 'IMO', 'kind': 'source', 'x': 0, 'y': 1, 'tooltip': 'Internal main oscillator, 8 MHz.', 'options': [{'id': 'on', 'label': '8 MHz', 'mul': 8 * MHZ}]},
        {'id': 'fll', 'label': 'FLL', 'kind': 'multiplier', 'x': 1, 'y': 0, 'tooltip': 'Frequency locked loop: IHO x FLL_MULT / FLL_REF_DIV / 2.', 'max': 96 * MHZ,
         'options': [{'id': str(f), 'label': f'{f} MHz', 'from': 'iho', 'mul': f, 'div': 48, 'set': {'CLK_FLL_CONFIG2.FLL_REF_DIV': hexv(ref)}}
                     for f, ref in ((96, 125), (80, 150), (75, 160), (72, 167), (60, 200))]},
        mux('hfsel', 'CLK_HF0 source', 2, 0, 'CLK_ROOT_SELECT0.ROOT_MUX', [('fll', 'FLL', 'fll', 0), ('iho', 'IHO', 'iho', 1), ('imo', 'IMO', 'imo', 3)], max=96 * MHZ),
        factors('hf0', 'CLK_HF0 (CPU)', 3, 0, 'hfsel', 'CLK_ROOT_SELECT0.ROOT_DIV', 4, BINARY, max=96 * MHZ, consumer=True),
    ]
    return finish(graph('cyw20829', 'AIROC CYW20829 / CYW89829 clock tree', 'Infineon mtb-pdl-cat1 (cy_sysclk, cyw20829.svd)', ['^CYW20829', '^CYW89829'], 'hf0', {}, nodes))


GRAPHS = [pmg1(), tle984x(), tle985x(), tle987x(), tle989x(), imotion(), cy8c40(), cy8c4_srssv2(), cyw20829()]


def main():
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"infineon/{item["id"]}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
