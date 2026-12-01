"""Write the Nuvoton clock graphs (clock_graphs/nuvoton/*.json).

M2354: hand-written from the M2354 technical reference manual (Clock Controller) for the fields the NECTO
definitions expose and the core SystemInit applies: the core always runs the PLL from HIRC, and
HXT/LXT are left out (their enable bits are not in the definitions).
FOUT = FIN x 2 (FBDIV + 2) / ((INDIV + 1) NO), NO = 1, 2, 2, 4 for OUTDIV 0..3.
Register values are absolute bit values (see clock_graphs/README.md).

Classic NuMicro Cortex-M0 clock controller (NUC100/120/130/140, NUC122, NUC123, NUC200/220,
NUC2201, NUC230/240, NUC131/1311, NUC029xAN/xDE/xEE, M051/M058S, M0518, M0519, NM1330, NM1500,
M071M, M071R/S): written from the OpenNuvoton BSPs (device header, clk.c CLK_EnablePLL /
CLK_SetCoreClock) for the fields core_packages' gen_nuc1xx system library applies
(CLK_PWRCON oscillator enables, CLK_CLKSEL0.HCLK_S, CLK_CLKDIV.HCLK_N, CLK_PLLCON).
FOUT = FIN x NF / (NR x NO), NF = FB_DV + 2, NR = IN_DV + 2, NO = 1, 2, 4.

Run:  python scripts/clock_graphs/nuvoton_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ, en, external, factors, fixed, fixed_div, graph, mux, rule, span

M2354 = graph(
    'm2354', 'M2354 clock tree', 'M2354 technical reference manual, Clock Controller', ['^M2354'], 'hclk', {},
    [
        fixed('hirc', 'HIRC 12 MHz', 0, 0, 12 * MHZ, en('CLK_PWRCTL.HIRCEN', 1 << 2, auto='on')),
        fixed('hirc48', 'HIRC48 48 MHz', 0, 2, 48 * MHZ, en('CLK_PWRCTL.HIRC48EN', 1 << 18)),
        fixed('mirc', 'MIRC 4 MHz', 0, 3, 4 * MHZ, en('CLK_PWRCTL.MIRC', 1 << 21)),
        fixed('lirc', 'LIRC 32 kHz', 0, 4, 32000, en('CLK_PWRCTL.LIRCEN', 1 << 3)),
        span('indiv', 'PLL /NR (INDIV)', 1, 0, 'hirc', 'CLK_PLLCTL.INDIV', 9, 1, 32, 'div', offset=-1),
        {'id': 'fbdiv', 'label': 'PLL x2NF (FBDIV)', 'kind': 'multiplier', 'x': 2, 'y': 0,
         'options': [{'id': str(n), 'label': f'x2x{n}', 'from': 'indiv', 'mul': 2 * n, 'set': {'CLK_PLLCTL.FBDIV': hexv(n - 2)}}
                     for n in range(2, 514)]},
        factors('pll', 'PLL /NO (OUTDIV)', 3, 0, 'fbdiv', 'CLK_PLLCTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
        mux('hclksrc', 'HCLK source', 4, 1, 'CLK_CLKSEL0.HCLKSEL', [('pll', 'PLL', 'pll', 2), ('hirc', 'HIRC', 'hirc', 7),
                                                                 ('hirc48', 'HIRC48', 'hirc48', 5), ('mirc', 'MIRC', 'mirc', 6),
                                                                 ('lirc', 'LIRC', 'lirc', 3)]),
        span('hclk', 'HCLK (HCLKDIV)', 5, 1, 'hclksrc', 'CLK_CLKDIV0.HCLKDIV', 0, 1, 16, 'div', offset=-1, max=96 * MHZ, consumer=True),
    ])
M2354['vendor'] = 'Nuvoton'



# ---------------------------------------------------------------------------------------------
# Classic NuMicro Cortex-M0 (PWRCON / CLKSTATUS / CLKSEL0 / CLKDIV / PLLCON at 0x50000200)
# ---------------------------------------------------------------------------------------------
HIRC22 = 22118400


def nuc1xx(graph_id, title, source, devices, hclk_max, lxt=True, pll2=False, fco500=False, fatcon=False):
    fco_max = 500 * MHZ if fco500 else 200 * MHZ
    fref_max = 16 * MHZ if fco500 else 15 * MHZ
    nodes = [
        external('hxt', 'HXT crystal', 0, 0, en('CLK_PWRCON.XTL12M_EN', 1 << 0),
                 tooltip='External 4~24 MHz crystal on XT1_IN/XT1_OUT'),
        fixed('hirc', 'HIRC 22.1184 MHz', 0, 1, HIRC22, en('CLK_PWRCON.OSC22M_EN', 1 << 2, auto='on')),
        fixed('lirc', 'LIRC 10 kHz', 0, 3, 10000, en('CLK_PWRCON.OSC10K_EN', 1 << 3)),
        mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCON.PLL_SRC', [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)]),
        span('nr', 'PLL /NR (IN_DV)', 2, 0, 'pllsrc', 'CLK_PLLCON.IN_DV', 9, 2, 33, 'div', offset=-2,
             min=1600001, max=fref_max - 1, tooltip='FIN / NR must be 1.6~%d MHz' % (fref_max // MHZ)),
        span('nf', 'PLL xNF (FB_DV)', 3, 0, 'nr', 'CLK_PLLCON.FB_DV', 0, 2, 513, 'mul', offset=-2,
             min=100 * MHZ, max=fco_max, tooltip='FCO = FIN x NF / NR must be 100~%d MHz' % (fco_max // MHZ)),
        factors('pll', 'PLL /NO (OUT_DV)', 4, 0, 'nf', 'CLK_PLLCON.OUT_DV', 14, [(1, 0), (2, 1), (4, 3)]),
    ]
    choices = [('hxt', 'HXT', 'hxt', 0), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)]
    if lxt:
        nodes.insert(1, external('lxt', 'LXT 32.768 kHz', 0, 2, en('CLK_PWRCON.XTL32K_EN', 1 << 1),
                                 tooltip='External 32.768 kHz crystal on X32I/X32O'))
        choices.insert(1, ('lxt', 'LXT', 'lxt', 1))
    if pll2:
        nodes.append(fixed_div('pll2', 'PLL / 2', 5, 0, 'pll', 2))
        choices.insert(1, ('pll2', 'PLL / 2', 'pll2', 1))
    nodes += [
        mux('hclksrc', 'HCLK source', 6, 1, 'CLK_CLKSEL0.HCLK_S', choices),
        span('hclk', 'HCLK (HCLK_N)', 7, 1, 'hclksrc', 'CLK_CLKDIV.HCLK_N', 0, 1, 16, 'div', offset=-1,
             max=hclk_max, consumer=True),
    ]
    inputs = {'hxt': {'label': 'HXT crystal frequency', 'default': 12 * MHZ, 'min': 4 * MHZ, 'max': 24 * MHZ}}
    if lxt:
        inputs['lxt'] = {'label': 'LXT crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768}
    derive = []
    if fco500:
        derive.append({'field': 'CLK_PLLCON.FCO_SEL', 'cases': [{'when': 'f.nf > 200e6', 'value': hexv(1 << 20)}],
                       'default': hexv(0)})
    constraints = [rule('f.nr > 1.6e6 && f.nr < %de6' % (fref_max // MHZ), 'PLL reference FIN / NR must be 1.6~%d MHz' % (fref_max // MHZ)),
                   rule('f.nf >= 100e6 && f.nf <= %de6' % (fco_max // MHZ), 'PLL FCO must be 100~%d MHz' % (fco_max // MHZ))]
    if fatcon:
        source += '; above 50 MHz the core sets FMC FATCON.FOMSEL0/1 itself'
    item = graph(graph_id, title, source, devices, 'hclk', inputs, nodes, constraints=constraints, derive=derive)
    item['vendor'] = 'Nuvoton'
    return item


NUC1XX = [
    nuc1xx('nuc100', 'NUC100/120/130/140 clock tree', 'NUC100BSP (NUC100Series.h, clk.c)', ['^NUC1[0234]0[A-Z]'], 50 * MHZ),
    nuc1xx('nuc122', 'NUC122 clock tree', 'NUC122BSP (NUC122.h, clk.c)', ['^NUC122'], 60 * MHZ),
    nuc1xx('nuc123', 'NUC123 clock tree', 'NUC123BSP (NUC123.h, clk.c)', ['^NUC123'], 72 * MHZ, lxt=False, pll2=True),
    nuc1xx('nuc200', 'NUC200/220 clock tree', 'NUC200_220BSP (NUC200Series.h, clk.c)', ['^NUC2[02]0[A-Z]'], 50 * MHZ),
    nuc1xx('nuc2201', 'NUC2201 clock tree', 'NUC2201BSP (NUC2201.h, clk.c)', ['^NUC2201'], 72 * MHZ, fatcon=True),
    nuc1xx('nuc230_240', 'NUC230/240 clock tree', 'NUC230_240BSP (NUC230_240.h, clk.c)', ['^NUC2[34]0[A-Z]'], 72 * MHZ, fatcon=True),
    nuc1xx('nuc131', 'NUC131/NUC1311 clock tree', 'NUC131BSP, nuc1311bsp (clk.c)', ['^NUC131'], 50 * MHZ, lxt=False),
    nuc1xx('nuc029an', 'NUC029xAN clock tree', 'NUC029xANBSP (NUC029xAN.h, clk.c)', ['^NUC029[A-Z]AN$', '^NUC029TAE$'], 50 * MHZ, lxt=False),
    nuc1xx('nuc029de', 'NUC029xDE clock tree', 'NUC029xDE BSP (NUC029xDE.h, clk.c)', ['^NUC029[A-Z]DE$'], 50 * MHZ, lxt=False),
    nuc1xx('nuc029ee', 'NUC029xEE clock tree', 'NUC029xEE BSP (NUC029xEE.h, clk.c)', ['^NUC029[A-Z]EE$'], 72 * MHZ, fatcon=True),
    nuc1xx('m051', 'M051/M058S clock tree', 'M051BSP, M058S BSP (clk.c)', ['^M05(1[56]|[248])[A-Z]'], 50 * MHZ, lxt=False),
    nuc1xx('m0518', 'M0518 clock tree', 'M0518BSP (M0518.h, clk.c)', ['^M0518'], 50 * MHZ, lxt=False),
    nuc1xx('m0519', 'M0519 clock tree', 'M0519BSP (M0519.h, clk.c)', ['^M0519'], 72 * MHZ, lxt=False, fco500=True),
    nuc1xx('nm1330', 'NM1330 clock tree', 'NuMicroM0_DFP NM1330Series.h (M051 compatible)', ['^NM1330'], 50 * MHZ, lxt=False),
    nuc1xx('nm1500', 'NM1500 clock tree', 'NuMicroM0_DFP NM1500.h (M0519 compatible)', ['^NM15'], 50 * MHZ, lxt=False, fco500=True),
    nuc1xx('m071m', 'M071M clock tree', 'M071M_BSP (M071M.h, clk.c)', ['^M071M'], 50 * MHZ, lxt=False),
    nuc1xx('m071rs', 'M071R/M071S clock tree', 'M071R_M071S_BSP (clk.c)', ['^M071[RS]'], 72 * MHZ, fatcon=True),
]



# ---------------------------------------------------------------------------------------------
# Mini51/52/54, NUC029FAE, Mini55, Mini57, Mini58: one crystal (HXT or LXT on the same pins)
# ---------------------------------------------------------------------------------------------
def xtal_nodes(pwr, xtl_field):
    return [
        # no enable: the crystal select (one field for both crystals) switches them
        {'id': 'hxt', 'label': 'HXT crystal', 'kind': 'source', 'x': 0, 'y': 0, 'input': 'hxt',
         'tooltip': '4~24 MHz crystal on XT1 (enabled by the crystal select)'},
        {'id': 'lxt', 'label': 'LXT crystal', 'kind': 'source', 'x': 0, 'y': 1, 'input': 'lxt',
         'tooltip': '32.768 kHz crystal on XT1 (enabled by the crystal select)'},
        mux('xtal', 'Crystal select', 1, 0, f'{pwr}.{xtl_field}',
            [('off', 'Off', 'hxt', 0), ('hxt', 'HXT', 'hxt', 1), ('lxt', 'LXT', 'lxt', 2)]),
    ]


def mini(graph_id, title, source, devices, hclk_max, hirc_hz, hirc_label, names, hclk_choices, pll=False, hirc_tip=None):
    pwr, sel, div, xtl, hirc_en, lirc_en, hclk_s, hclk_n = names
    nodes = xtal_nodes(pwr, xtl)
    nodes[2]['options'][0]['mul'] = 0
    nodes += [
        fixed('hirc', hirc_label, 0, 2, hirc_hz, en(f'{pwr}.{hirc_en}', 1 << 2, auto='on'), tooltip=hirc_tip),
        fixed('lirc', 'LIRC 10 kHz', 0, 3, 10000, en(f'{pwr}.{lirc_en}', 1 << 3)),
    ]
    constraints = []
    if pll:
        nodes += [
            mux('pllsrc', 'PLL source', 2, 0, 'CLK_PLLCTL.PLLSRC', [('xtal', 'HXT', 'xtal', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)]),
            span('nr', 'PLL /NR (INDIV)', 3, 0, 'pllsrc', 'CLK_PLLCTL.INDIV', 9, 2, 33, 'div', offset=-2, min=1600001, max=14999999),
            span('nf', 'PLL xNF (FBDIV)', 4, 0, 'nr', 'CLK_PLLCTL.FBDIV', 0, 2, 513, 'mul', offset=-2, min=100 * MHZ, max=200 * MHZ),
            factors('pll', 'PLL /NO (OUTDIV)', 5, 0, 'nf', 'CLK_PLLCTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
        ]
        constraints = [rule('f.nr > 1.6e6 && f.nr < 15e6', 'PLL reference FIN / NR must be 1.6~15 MHz'),
                       rule('f.nf >= 100e6 && f.nf <= 200e6', 'PLL FCO must be 100~200 MHz')]
    nodes += [
        mux('hclksrc', 'HCLK source', 6, 1, f'{sel}.{hclk_s}', hclk_choices),
        span('hclk', 'HCLK', 7, 1, 'hclksrc', f'{div}.{hclk_n}', 0, 1, 16, 'div', offset=-1, max=hclk_max, consumer=True),
    ]
    inputs = {'hxt': {'label': 'HXT crystal frequency', 'default': 12 * MHZ, 'min': 4 * MHZ, 'max': 24 * MHZ},
              'lxt': {'label': 'LXT crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768}}
    item = graph(graph_id, title, source, devices, 'hclk', inputs, nodes, constraints=constraints)
    item['vendor'] = 'Nuvoton'
    return item


OLD = ('CLK_PWRCON', 'CLK_CLKSEL0', 'CLK_CLKDIV', 'XTLCLK_EN', 'OSC22M_EN', 'OSC10K_EN', 'HCLK_S', 'HCLK_N')
NEW = ('CLK_PWRCTL', 'CLK_CLKSEL0', 'CLK_CLKDIV', 'XTLEN', 'HIRCEN', 'LIRCEN', 'HCLKSEL', 'HCLKDIV')
X_L_H = [('xtal', 'Crystal', 'xtal', 0), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)]
MINI = [
    mini('mini51', 'Mini51/52/54 clock tree', 'Mini51BSP (Mini51Series.h, clk.c)', ['^MINI5[124]'],
         24 * MHZ, HIRC22, 'HIRC 22.1184 MHz', OLD, X_L_H),
    mini('nuc029fae', 'NUC029FAE clock tree', 'NUC029FAE_BSP (NUC029FAE.h, clk.c)', ['^NUC029FAE$'],
         24 * MHZ, HIRC22, 'HIRC 22.1184 MHz', OLD, X_L_H),
    mini('mini55', 'Mini55, NM1100/NM1200, NM1810 clock tree', 'Mini55BSP (Mini55Series.h, system_Mini55Series.c); NM1100/NM1200/NM1810: NuMicroM0_DFP (Mini55 compatible)',
         ['^MINI55', '^NM1[12]00', '^NM181'],
         48 * MHZ, HIRC22, 'HIRC (CONFIG0)', NEW, X_L_H,
         hirc_tip='The HIRC frequency is set by the CONFIG0 user configuration (22.1184 MHz factory setting; 24, 44.2368 or 48 MHz possible): enter the clock value to match'),
    mini('mini57', 'Mini57, NM1120/NM1220/NM1230/NM1240 clock tree', 'Mini57BSP (Mini57Series.h, clk.c); NM112x/NM12[234]x: NuMicroM0_DFP (Mini57 compatible)',
         ['^MINI57', '^NM112', '^NM12[234]', '^NM18[34]'],
         48 * MHZ, 48 * MHZ, 'HIRC 48 MHz', NEW, [('xtal', 'Crystal', 'xtal', 0), ('lirc', 'LIRC', 'lirc', 1), ('hirc', 'HIRC', 'hirc', 3)]),
    mini('mini58', 'Mini58 clock tree', 'Mini58BSP (Mini58Series.h, clk.c CLK_EnablePLL)', ['^MINI58[A-PR-Z]'],
         50 * MHZ, HIRC22, 'HIRC 22.1184 MHz', NEW,
         [('xtal', 'Crystal', 'xtal', 0), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)], pll=True),
]


# ---------------------------------------------------------------------------------------------
# Nano100A/B, Nano102/112, Nano103 (low power): CLK PWRCTL / CLKSEL0 / CLKDIV0 / PLLCTL
# ---------------------------------------------------------------------------------------------
def nano(graph_id, title, source, devices, hclk_max, kind):
    n103 = kind == 'nano103'
    k = (lambda a, b: b) if n103 else (lambda a, b: a)
    nodes = [
        external('hxt', 'HXT crystal', 0, 0, en('CLK_PWRCTL.' + k('HXT_EN', 'HXTEN'), 1 << 0)),
        external('lxt', 'LXT crystal', 0, 1, en('CLK_PWRCTL.' + k('LXT_EN', 'LXTEN'), 1 << 1)),
        fixed('hirc', k('HIRC 12 MHz', 'HIRC0 12 MHz'), 0, 2, 12 * MHZ, en('CLK_PWRCTL.' + k('HIRC_EN', 'HIRC0EN'), 1 << 2, auto='on')),
        fixed('lirc', 'LIRC 10 kHz', 0, 3, 10000, en('CLK_PWRCTL.' + k('LIRC_EN', 'LIRCEN'), 1 << 3)),
    ]
    if n103:
        nodes += [fixed('hirc1', 'HIRC1 36 MHz', 0, 4, 36 * MHZ, en('CLK_PWRCTL.HIRC1EN', 1 << 24)),
                  fixed('mirc', 'MIRC 4 MHz', 0, 5, 4 * MHZ, en('CLK_PWRCTL.MIRCEN', 1 << 25))]
    if kind == 'nano100':
        nodes += [
            mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLL_SRC', [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 17)]),
            factors('nr', 'PLL /NR (IN_DV)', 2, 0, 'pllsrc', 'CLK_PLLCTL.IN_DV', 8, [(2, 0), (4, 1), (8, 2), (16, 3)]),
            span('nf', 'PLL xNF (FB_DV)', 3, 0, 'nr', 'CLK_PLLCTL.FB_DV', 0, 32, 95, 'mul', offset=-32),
            factors('pll', 'PLL /NO (OUT_DV)', 4, 0, 'nf', 'CLK_PLLCTL.OUT_DV', 12, [(1, 0), (2, 1)], min=48 * MHZ, max=120 * MHZ),
        ]
        constraints = [rule('f.pll >= 48e6 && f.pll <= 120e6', 'PLL output must be 48~120 MHz')]
        sel, div = 'CLK_CLKSEL0.HCLK_S', 'CLK_CLKDIV0.HCLK_N'
        choices = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)]
    elif kind == 'nano1x2':
        nodes += [
            mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLL_SRC', [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 17)]),
            span('pln', 'PLL /N (PLL_SRC_N)', 2, 0, 'pllsrc', 'CLK_PLLCTL.PLL_SRC_N', 8, 1, 16, 'div', offset=-1),
            span('pll', 'PLL xM (PLL_MLP)', 3, 0, 'pln', 'CLK_PLLCTL.PLL_MLP', 0, 1, 63, 'mul', min=16 * MHZ, max=32 * MHZ),
        ]
        constraints = [rule('f.pll >= 16e6 && f.pll <= 32e6', 'PLL output must be 16~32 MHz')]
        sel, div = 'CLK_CLKSEL0.HCLK_S', 'CLK_CLKDIV0.HCLK_N'
        choices = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)]
    else:
        nodes += [
            mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLLSRC', [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC0', 'hirc', 1 << 17), ('mirc', 'MIRC', 'mirc', 2 << 17)]),
            span('pln', 'PLL /N (INDIV)', 2, 0, 'pllsrc', 'CLK_PLLCTL.INDIV', 8, 1, 64, 'div', offset=-1),
            span('pll', 'PLL xM (PLLMLP)', 3, 0, 'pln', 'CLK_PLLCTL.PLLMLP', 0, 1, 63, 'mul', min=16 * MHZ, max=36 * MHZ),
        ]
        constraints = [rule('f.pll >= 16e6 && f.pll <= 36e6', 'PLL output must be 16~36 MHz')]
        sel, div = 'CLK_CLKSEL0.HCLKSEL', 'CLK_CLKDIV0.HCLKDIV'
        choices = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3),
                   ('hirc', 'HIRC0', 'hirc', 4), ('mirc', 'MIRC', 'mirc', 5), ('hirc1', 'HIRC1', 'hirc1', 0xC)]
    nodes += [
        mux('hclksrc', 'HCLK source', 5, 1, sel, choices),
        span('hclk', 'HCLK', 6, 1, 'hclksrc', div, 0, 1, 16, 'div', offset=-1, max=hclk_max, consumer=True),
    ]
    inputs = {'hxt': {'label': 'HXT crystal frequency', 'default': 12 * MHZ, 'min': 4 * MHZ, 'max': 24 * MHZ},
              'lxt': {'label': 'LXT crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768}}
    item = graph(graph_id, title, source, devices, 'hclk', inputs, nodes, constraints=constraints)
    item['vendor'] = 'Nuvoton'
    return item


NANO = [
    nano('nano100a', 'Nano100/120 (AN) clock tree', 'Nano100A_BSP (Nano100Series.h, clk.c)', ['^NANO1[0-3]0[A-Z]+[0-9]AN$'], 32 * MHZ, 'nano100'),
    nano('nano100b', 'Nano100/110/120/130 (BN) clock tree', 'Nano100B_BSP (Nano100Series.h, clk.c)', ['^NANO1[0-3]0[A-Z]+[0-9]BN$'], 42 * MHZ, 'nano100'),
    nano('nano1x2', 'Nano102/112 clock tree', 'Nano102_112BSP (Nano1X2Series.h, clk.c)', ['^NANO1[01]2'], 32 * MHZ, 'nano1x2'),
    nano('nano103', 'Nano103 clock tree', 'Nano103BSP (Nano103.h, clk.c)', ['^NANO103'], 36 * MHZ, 'nano103'),
]



# ---------------------------------------------------------------------------------------------
# Newer NuMicro Cortex-M0 (PWRCTL / STATUS / CLKSEL0 / CLKDIV0 / PLLCTL): M0564, NUC126, NUC1261,
# NUC029xGE, M071Q/V, NUC121/125, M031/M032, M031G, M030G/M029G, M091, M0A21/M0A23
# ---------------------------------------------------------------------------------------------
def m0new(graph_id, title, source, devices, hclk_max, hirc_hz, hirc_label, lirc_hz, oscs, hclk_choices,
          pll=None, variants=(), hclk_div_field='CLK_CLKDIV0.HCLKDIV', hclk_div_max=16, pwr_reg='CLK_PWRCTL',
          sel_field='CLK_CLKSEL0.HCLKSEL'):
    """oscs: (node id, label, PWRCTL field, enable bit, Hz or None for a crystal input).
    pll: {'sources': [(id, label, node, value, mul, div)] or None, 'fixed': (node, mul, div), 'mask': ..,
          'fref_max': .., 'fco_min': .., 'fco_max': ..}"""
    nodes, inputs = [], {}
    for y, (nid, label, field, bit, hz) in enumerate(oscs):
        # HIRC: the core runs from it; XTLEN: one field selects HXT (1) or LXT (2), never write it off
        auto = 'on' if nid == 'hirc' or field == 'XTLEN' else 'both'
        enable = en(f'{pwr_reg}.{field}', 1 << bit, auto=auto) if field else None
        if hz is None:
            node = {'id': nid, 'label': label, 'kind': 'source', 'x': 0, 'y': y, 'input': nid}
            if enable:
                node['enable'] = enable
            nodes.append(node)
            inputs[nid] = ({'label': 'HXT crystal frequency', 'default': 12 * MHZ, 'min': 4 * MHZ, 'max': 24 * MHZ}
                           if nid == 'hxt' else {'label': 'LXT crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768})
        else:
            nodes.append(fixed(nid, label, 0, y, hz, enable))
    constraints = []
    if pll:
        if pll.get('sources'):
            src = {'id': 'pllsrc', 'label': 'PLL source', 'kind': 'mux', 'x': 1, 'y': 0, 'options': []}
            for oid, label, node, value, mul, div in pll['sources']:
                src['options'].append({'id': oid, 'label': label, 'from': node, 'mul': mul, 'div': div,
                                       'set': {'CLK_PLLCTL.PLLSRC': hexv(value)}})
            nodes.append(src)
        else:
            node, mul, div = pll['fixed']
            nodes.append({'id': 'pllsrc', 'label': 'PLL input (HIRC / 4)', 'kind': 'divider', 'x': 1, 'y': 0,
                          'options': [{'id': 'fixed', 'label': '/%d' % div, 'from': node, 'mul': mul, 'div': div}]})
        fref, fmin, fmax = pll['fref_max'], pll['fco_min'], pll['fco_max']
        nodes += [
            span('nr', 'PLL /NR (INDIV)', 2, 0, 'pllsrc', 'CLK_PLLCTL.INDIV', 9, 2, 33, 'div', offset=-2, min=1600001, max=fref - 1),
            span('nf', 'PLL xNF (FBDIV)', 3, 0, 'nr', 'CLK_PLLCTL.FBDIV', 0, 2, 513, 'mul', offset=-2, min=fmin, max=fmax),
            factors('pll', 'PLL /NO (OUTDIV)', 4, 0, 'nf', 'CLK_PLLCTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
        ]
        constraints = [rule('f.nr > 1.6e6 && f.nr < %de6' % (fref // MHZ), 'PLL reference FIN / NR must be 1.6~%d MHz' % (fref // MHZ)),
                       rule('f.nf >= %de6 && f.nf <= %de6' % (fmin // MHZ, fmax // MHZ), 'PLL FCO must be %d~%d MHz' % (fmin // MHZ, fmax // MHZ))]
        if any(c[2] == 'pll2' for c in hclk_choices):
            nodes.append(fixed_div('pll2', 'PLL / 2', 5, 0, 'pll', 2))
    if any(c[2] == 'hirc2' for c in hclk_choices):
        nodes.append(fixed_div('hirc2', 'HIRC / 2', 1, 2, 'hirc', 2))
    nodes += [
        mux('hclksrc', 'HCLK source', 6, 1, sel_field, hclk_choices),
        span('hclk', 'HCLK', 7, 1, 'hclksrc', hclk_div_field, 0, 1, hclk_div_max, 'div', offset=-1, max=hclk_max, consumer=True),
    ]
    item = graph(graph_id, title, source, devices, 'hclk', inputs, nodes, constraints=constraints, variants=variants)
    item['vendor'] = 'Nuvoton'
    return item


XTALS = [('hxt', 'HXT crystal', 'HXTEN', 0, None), ('lxt', 'LXT crystal', 'LXTEN', 1, None)]
STD_PLL = dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc', 'HIRC', 'hirc', 1 << 19, 1, 1)],
               fref_max=15 * MHZ, fco_min=100 * MHZ, fco_max=200 * MHZ)
NUC126_OSC = XTALS + [('hirc', 'HIRC 22.1184 MHz', 'HIRCEN', 2, HIRC22), ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000),
                      ('hirc48', 'HIRC48 48 MHz', 'HIRC48EN', 13, 48 * MHZ)]
NUC126_SEL = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3),
              ('hirc48', 'HIRC48', 'hirc48', 4), ('hirc', 'HIRC', 'hirc', 7)]
M031_OSC = XTALS + [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400)]
INT_OSC = [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400)]
VCO500_HIRC4 = dict(fixed=('hirc', 1, 4), fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ)

M0NEW = [
    m0new('nuc126', 'M0564/NUC126/NUC1261/NUC029xGE/M071Q/V clock tree',
          'M0564BSP, NUC126BSP, NUC1261BSP, NUC029xGE_BSP, M071Q_M071V_BSP (device headers, clk.c)',
          ['^M0564', '^NUC126[0-1]?[A-Z]', '^NUC029[A-Z]GE$', '^M071[QV]'], 72 * MHZ, HIRC22, 'HIRC 22.1184 MHz', 10000,
          NUC126_OSC, NUC126_SEL, STD_PLL, hclk_div_field='CLK_CLKDIV0.HCLKDIV'),
    m0new('nuc121', 'NUC121/NUC125 clock tree', 'NUC121_125BSP (NUC121.h, clk.c)', ['^NUC12[15]'], 50 * MHZ,
          48 * MHZ, 'HIRC 48 MHz', 10000,
          [('hxt', 'HXT crystal', 'XTLEN', 0, None), ('lxt', 'LXT crystal', 'XTLEN', 1, None),
           ('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000)],
          [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3),
           ('hirc', 'HIRC', 'hirc', 4), ('pll2', 'PLL / 2', 'pll2', 5), ('hirc2', 'HIRC / 2', 'hirc2', 7)],
          dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc2', 'HIRC / 2', 'hirc', 0x00880000, 1, 2)],
               fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ)),
    # M031G* are M030G dies; m031 excludes them with (?!G) (index.json is sorted by file name, first match wins)
    m0new('m031g', 'M031G clock tree', 'M030GBSP (CLK_SetCoreClock / CLK_EnablePLL, PLL fixed from HIRC / 4)',
          ['^M031G'], 72 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400, INT_OSC,
          [('pll', 'PLL', 'pll', 2), ('hirc', 'HIRC', 'hirc', 7)], VCO500_HIRC4),
    m0new('m030g', 'M030G/M029G clock tree', 'M030GBSP (CLK_SetCoreClock: HIRC only for M030G/M029G)',
          ['^M030G', '^M029G'], 48 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400, INT_OSC, [('hirc', 'HIRC', 'hirc', 7)]),
    m0new('m091', 'M091 clock tree', 'M091BSP (CLK_SetCoreClock / CLK_EnablePLL, PLL fixed from HIRC / 4)',
          ['^M091'], 72 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400, INT_OSC,
          [('pll', 'PLL', 'pll', 2), ('hirc', 'HIRC', 'hirc', 7)], VCO500_HIRC4),
    m0new('m031', 'M031/M032 clock tree', 'M031BSP (M031Series.h, clk.c CLK_SetCoreClock / CLK_EnablePLL)',
          ['^M03[012](?!G)'], 48 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400, M031_OSC,
          [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)],
          dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc4', 'HIRC / 4', 'hirc', 1 << 19, 1, 4)],
               fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ),
          variants=[{'devices': ['^M03[12]([KLS][GI]|BTA[GI])'], 'limits': {'hclk': {'max': 72 * MHZ}}}]),
    m0new('m0a21', 'M0A21/M0A23 clock tree', 'M0A21BSP (M0A21.h, clk.c)', ['^M0A2'], 48 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400,
          M031_OSC, [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)]),
]



# ---------------------------------------------------------------------------------------------
# Cortex-M23 part 1: M251/M252/M253/M254/M256/M258, M261/M262/M263, M2351, NUC1262/NUC1263
# ---------------------------------------------------------------------------------------------
def m23_pll(item, src_choices, fin_note):
    """M261/M2351 PLL: FOUT = FIN / NR x 2 x NF / NO, NR = INDIV + 1, NF = FBDIV + 2."""
    pll_nodes = [
        mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLLSRC', src_choices),
        span('nr', 'PLL /NR (INDIV)', 2, 0, 'pllsrc', 'CLK_PLLCTL.INDIV', 9, 1, 32, 'div', offset=-1,
             min=2 * MHZ, max=8 * MHZ, tooltip='FREF = FIN / NR must be 2~8 MHz'),
        {'id': 'nf', 'label': 'PLL x2NF (FBDIV)', 'kind': 'multiplier', 'x': 3, 'y': 0,
         'min': 96 * MHZ, 'max': 200 * MHZ, 'tooltip': 'FVCO = FREF x 2 x NF must be 96~200 MHz',
         'options': [{'id': str(n), 'label': f'x2x{n}', 'from': 'nr', 'mul': 2 * n,
                      'set': {'CLK_PLLCTL.FBDIV': hexv(n - 2)}} for n in range(2, 514)]},
        factors('pll', 'PLL /NO (OUTDIV)', 4, 0, 'nf', 'CLK_PLLCTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
    ]
    at = next(i for i, n in enumerate(item['nodes']) if n['id'] == 'hclksrc')
    item['nodes'][at:at] = pll_nodes
    item['constraints'] = [rule('f.nr >= 2e6 && f.nr <= 8e6', 'PLL FREF (FIN / NR) must be 2~8 MHz'),
                           rule('f.nf >= 96e6 && f.nf <= 200e6', 'PLL FVCO must be 96~200 MHz')]
    item['source'] += fin_note
    return item


M251_OSC = XTALS + [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400),
                    ('mirc', 'MIRC 4.032 MHz', 'MIRCEN', 19, 4032000)]
M261_OSC = XTALS + [('hirc', 'HIRC 12 MHz', 'HIRCEN', 2, 12 * MHZ), ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000),
                    ('hirc48', 'HIRC48 48 MHz', 'HIRC48EN', 18, 48 * MHZ)]
M261_SEL = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3),
            ('hirc48', 'HIRC48', 'hirc48', 5), ('hirc', 'HIRC', 'hirc', 7)]
NUC126X_OSC = XTALS + [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000)]
NUC126X_SEL = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll2', 'PLL / 2', 'pll2', 2), ('lirc', 'LIRC', 'lirc', 3),
               ('hirc', 'HIRC', 'hirc', 4), ('hirc2', 'HIRC / 2', 'hirc2', 7)]

M23A = [
    m0new('m251', 'M251/M252/M253/M254/M256/M258 clock tree', 'M251BSP, M253BSP (device headers, clk.c); the PLL is not used: HIRC already gives the 48 MHz maximum',
          ['^M25[1-8]'], 48 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400, M251_OSC,
          [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('lirc', 'LIRC', 'lirc', 3), ('mirc', 'MIRC', 'mirc', 5), ('hirc', 'HIRC', 'hirc', 7)]),
    m23_pll(m0new('m261', 'M261/M262/M263 clock tree', 'M261BSP (M261.h, clk.c CLK_EnablePLL / CLK_SetHCLK)', ['^M26[123]'],
                  64 * MHZ, 12 * MHZ, 'HIRC 12 MHz', 10000, M261_OSC, M261_SEL),
            [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)], '; max 64 MHz at power level PL0'),
    m23_pll(m0new('m2351', 'M2351 clock tree', 'M2351BSP (M2351.h, clk.c CLK_EnablePLL / CLK_SetHCLK)', ['^M2351'],
                  64 * MHZ, 12 * MHZ, 'HIRC 12 MHz', 10000, M261_OSC, M261_SEL),
            [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)], '; max 64 MHz at power level PL0'),
    m0new('nuc1262', 'NUC1262/NUC1263 clock tree', 'NUC1262BSP, nuc1263bsp (device headers, clk.c)', ['^NUC126[23]', '^NSPD5'],
          72 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 10000, NUC126X_OSC, NUC126X_SEL,
          dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc2', 'HIRC / 2', 'hirc', 1 << 19, 1, 2)],
               fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ)),
]

M23A[0]['devices'].append('^CM205')
M23A[0]['title'] = 'M251/M252/M253/M254/M256/M258, CM2052/CM2053 clock tree'


# ---------------------------------------------------------------------------------------------
# Cortex-M23 part 2: M2003, CM2003, M2A23, M2L31, M2U51/M2U54 (+ CM2U5x), M2003xI/xJ
# ---------------------------------------------------------------------------------------------
def m2l31():
    item = m0new('m2l31', 'M2L31 clock tree', 'M2L31BSP (M2L31.h, clk.c CLK_EnablePLL / CLK_SetHCLK)', ['^M2L31'],
                 72 * MHZ, 12 * MHZ, 'HIRC 12 MHz', 32000,
                 XTALS + [('hirc', 'HIRC 12 MHz', 'HIRCEN', 2, 12 * MHZ), ('lirc', 'LIRC 32 kHz', 'LIRCEN', 3, 32000),
                          ('hirc48', 'HIRC48M 48 MHz', 'HIRC48MEN', 18, 48 * MHZ), ('mirc', 'MIRC 4 MHz', 'MIRCEN', 26, 4 * MHZ)],
                 [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3),
                  ('mirc', 'MIRC', 'mirc', 5), ('hirc48', 'HIRC48M', 'hirc48', 6), ('hirc', 'HIRC', 'hirc', 7)],
                 hclk_div_field='CLK_CLKDIV0.HCLK0DIV', sel_field='CLK_CLKSEL0.HCLK0SEL')
    pll_nodes = [
        mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLLSRC', [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)]),
        span('nr', 'PLL /NR (INDIV)', 2, 0, 'pllsrc', 'CLK_PLLCTL2.INDIV', 9, 1, 32, 'div', offset=-1, min=1 * MHZ, max=8 * MHZ),
        {'id': 'nf', 'label': 'PLL x2NF (FBDIV)', 'kind': 'multiplier', 'x': 3, 'y': 0, 'min': 144 * MHZ, 'max': 500 * MHZ,
         'options': [{'id': str(n), 'label': f'x2x{n}', 'from': 'nr', 'mul': 2 * n,
                      'set': {'CLK_PLLCTL2.FBDIV': hexv(n - 2)}} for n in range(12, 256)]},
        factors('pll', 'PLL /NO (OUTDIV)', 4, 0, 'nf', 'CLK_PLLCTL2.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
    ]
    at = next(i for i, n in enumerate(item['nodes']) if n['id'] == 'hclksrc')
    item['nodes'][at:at] = pll_nodes
    item['constraints'] = [rule('f.nr >= 1e6 && f.nr <= 8e6', 'PLL FREF (FIN / NR) must be 1~8 MHz'),
                           rule('f.nf >= 144e6 && f.nf <= 500e6', 'PLL FVCO must be 144~500 MHz')]
    return item


def m2u5():
    item = m0new('m2u5', 'M2U51/M2U54, CM2U51/CM2U54 clock tree', 'M2U51BSP (M2U51.h, clk.c CLK_SetCoreClock / CLK_EnableMIRC)',
                 ['^C?M2U5'], 40 * MHZ, 16 * MHZ, 'HIRC 16 MHz', 38400,
                 [('lxt', 'LXT crystal', 'LXTEN', 1, None), ('hirc', 'HIRC 16 MHz', 'HIRCEN', 2, 16 * MHZ),
                  ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400)],
                 [('mirc', 'MIRC', 'mirc', 0), ('hirc', 'HIRC', 'hirc', 1), ('lirc', 'LIRC', 'lirc', 2), ('lxt', 'LXT', 'lxt', 3)],
                 hclk_div_field='CLK_HCLKDIV.HCLKDIV')
    mirc = {'id': 'mirc', 'label': 'MIRC (MIRCFSEL)', 'kind': 'source', 'x': 0, 'y': 4,
            'enable': en('CLK_PWRCTL.MIRCEN', 1 << 26),
            'options': [{'id': '%dm' % f, 'label': 'MIRC %d MHz' % f, 'mul': f * MHZ,
                         'set': {'CLK_PWRCTL.MIRCFSEL': hexv(v << 28)}}
                        for v, f in enumerate([1, 2, 4, 8, 12, 16, 24, 32, 40])]}
    at = next(i for i, n in enumerate(item['nodes']) if n['id'] == 'hclksrc')
    item['nodes'].insert(at, mirc)
    return item


M2003_OSC = [('hxt', 'HXT crystal', 'HXTEN', 0, None), ('hirc', 'HIRC 24 MHz', 'HIRCEN', 2, 24 * MHZ),
             ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000)]
M2003_SEL = [('hxt', 'HXT', 'hxt', 0), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 5)]
M23B = [
    m0new('m2003', 'M2003 (xC/xD/xE/xG) clock tree', 'M2003BSP (M2003.h, system_M2003.c TrimHIRC, clk.c); HIRC trimmed to 24 MHz by the core',
          ['^M2003[A-Z]1?[CDEG]'], 24 * MHZ, 24 * MHZ, 'HIRC 24 MHz', 10000, M2003_OSC, M2003_SEL, hclk_div_max=256),
    m0new('cm2003', 'CM2003 clock tree', 'CM2003BSP (CM2003.h, clk.c)', ['^CM2003'], 24 * MHZ, 24 * MHZ, 'HIRC 24 MHz', 10000,
          M2003_OSC, M2003_SEL, hclk_div_max=256),
    m0new('m2003j', 'M2003xI/M2003xJ clock tree', 'M2003BSP M2003xI_M2003xJ_Series (M2003J.h, clk.c); the PLL (HXT only) is not used',
          ['^M2003[A-Z]1?[IJ]7'], 40 * MHZ, 40 * MHZ, 'HIRC 40 MHz', 32000,
          [('lirc', 'LIRC 32 kHz', 'LIRCEN', 0, 32000), ('lxt', 'LXT crystal', 'LXTEN', 1, None),
           ('hxt', 'HXT crystal', 'HXTEN', 2, None), ('hirc', 'HIRC 40 MHz', 'HIRCEN', 3, 40 * MHZ)],
          [('hirc', 'HIRC', 'hirc', 0), ('lirc', 'LIRC', 'lirc', 1), ('lxt', 'LXT', 'lxt', 2), ('hxt', 'HXT', 'hxt', 3)],
          hclk_div_field='CLK_HCLKDIV.HCLKDIV', pwr_reg='CLK_SRCCTL', sel_field='CLK_HCLKSEL.HCLKSEL'),
    m0new('m2a23', 'M2A23 clock tree', 'm2a23bsp (m2a23.h, clk.c); the core sets FMC FTCTL.FOM for the HCLK', ['^M2A23'],
          72 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400,
          XTALS + [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400)],
          [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll2', 'PLL / 2', 'pll2', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)],
          dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc2', 'HIRC / 2', 'hirc', 1 << 19, 1, 2)],
               fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ)),
    m2l31(),
    m2u5(),
]



# ---------------------------------------------------------------------------------------------
# Cortex-M4F: M451/M452/M453/M4TK, M4521, M471M/R1/S, NUC472/442, M480, M433, M460, M471, NUC505
# ---------------------------------------------------------------------------------------------
def m480_pll(item, src_choices, note):
    """M480/M433/M460 PLL: FOUT = FIN / NR x 2 x NF / NO, FREF 4~8 MHz, FVCO 200~500 MHz."""
    pll_nodes = [
        mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLLSRC', src_choices),
        span('nr', 'PLL /NR (INDIV)', 2, 0, 'pllsrc', 'CLK_PLLCTL.INDIV', 9, 1, 32, 'div', offset=-1, min=4 * MHZ, max=8 * MHZ),
        {'id': 'nf', 'label': 'PLL x2NF (FBDIV)', 'kind': 'multiplier', 'x': 3, 'y': 0, 'min': 200 * MHZ, 'max': 500 * MHZ,
         'options': [{'id': str(n), 'label': f'x2x{n}', 'from': 'nr', 'mul': 2 * n,
                      'set': {'CLK_PLLCTL.FBDIV': hexv(n - 2)}} for n in range(2, 514)]},
        factors('pll', 'PLL /NO (OUTDIV)', 4, 0, 'nf', 'CLK_PLLCTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
    ]
    at = next(i for i, n in enumerate(item['nodes']) if n['id'] == 'hclksrc')
    item['nodes'][at:at] = pll_nodes
    item['constraints'] = [rule('f.nr >= 4e6 && f.nr <= 8e6', 'PLL FREF (FIN / NR) must be 4~8 MHz'),
                           rule('f.nf >= 200e6 && f.nf <= 500e6', 'PLL FVCO must be 200~500 MHz')]
    item['source'] += note
    return item


def nuc505():
    nodes = [
        external('hxt', 'HXT 12 MHz crystal', 0, 0, None, tooltip='The NUC505 always runs from its 12 MHz crystal'),
        span('pm', 'PLL /M (INDIV)', 1, 0, 'hxt', 'CLK_PLLCTL.INDIV', 7, 1, 64, 'div', offset=-1),
        span('pn', 'PLL xN (FBDIV)', 2, 0, 'pm', 'CLK_PLLCTL.FBDIV', 0, 1, 128, 'mul', offset=-1, min=300 * MHZ, max=1000 * MHZ),
        span('pll', 'PLL /P (OUTDIV)', 3, 0, 'pn', 'CLK_PLLCTL.OUTDIV', 13, 1, 8, 'div', offset=-1),
        mux('hclksrc', 'HCLK source', 4, 1, 'CLK_CLKDIV0.HCLKSEL', [('hxt', 'HXT', 'hxt', 0), ('pll', 'PLL', 'pll', 1 << 7)]),
        span('hclk', 'HCLK (HCLKDIV)', 5, 1, 'hclksrc', 'CLK_CLKDIV0.HCLKDIV', 0, 1, 16, 'div', offset=-1, max=100 * MHZ, consumer=True),
    ]
    del nodes[0]['enable']
    item = graph('nuc505', 'NUC505 clock tree', 'NUC505BSP (NUC505Series.h, clk.c CLK_SetCoreClock / PLL_calculate)',
                 ['^NUC505'], 'hclk', {'hxt': {'label': 'HXT crystal frequency', 'default': 12 * MHZ, 'min': 12 * MHZ, 'max': 12 * MHZ}},
                 nodes, constraints=[rule('f.pn >= 300e6 && f.pn <= 1000e6', 'PLL FVCO must be 300~1000 MHz')])
    item['vendor'] = 'Nuvoton'
    return item


M4_SEL = [('hxt', 'HXT', 'hxt', 0), ('lxt', 'LXT', 'lxt', 1), ('pll', 'PLL', 'pll', 2), ('lirc', 'LIRC', 'lirc', 3), ('hirc', 'HIRC', 'hirc', 7)]
HIRC22_OSC = XTALS + [('hirc', 'HIRC 22.1184 MHz', 'HIRCEN', 2, HIRC22), ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000)]
HIRC12_OSC = XTALS + [('hirc', 'HIRC 12 MHz', 'HIRCEN', 2, 12 * MHZ), ('lirc', 'LIRC 10 kHz', 'LIRCEN', 3, 10000),
                      ('hirc48', 'HIRC48 48 MHz', 'HIRC48MEN', 18, 48 * MHZ)]
VCO500_STD = dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc', 'HIRC', 'hirc', 1 << 19, 1, 1)],
                  fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ)
M4 = [
    m0new('m451', 'M451/M452/M453/M4TK, M4521, M471M/R1/S clock tree',
          'M451BSP, M4521BSP, M471M_R1_S_BSP (device headers, clk.c CLK_EnablePLL)',
          ['^M45[123]', '^M4TK', '^M4LED', '^M471(M|R1|S)'], 72 * MHZ, HIRC22, 'HIRC 22.1184 MHz', 10000, HIRC22_OSC, M4_SEL, VCO500_STD),
    m0new('nuc472', 'NUC472/NUC442 clock tree', 'NUC472_442BSP (NUC472_442.h, clk.c); the USB PLL2 HCLK source is not offered',
          ['^NUC4[47]2'], 84 * MHZ, HIRC22, 'HIRC 22.1184 MHz', 10000, HIRC22_OSC, M4_SEL, VCO500_STD),
    m0new('m471', 'M471 clock tree', 'M471BSP (M471.h, clk.c CLK_SetHCLK / CLK_EnablePLL); the core sets the FMC/DFMC access cycles',
          ['^M471[CKV]'], 120 * MHZ, 48 * MHZ, 'HIRC 48 MHz', 38400,
          XTALS + [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400)], M4_SEL,
          dict(sources=[('hxt', 'HXT', 'hxt', 0, 1, 1), ('hirc4', 'HIRC / 4', 'hirc', 1 << 19, 1, 4)],
               fref_max=16 * MHZ, fco_min=200 * MHZ, fco_max=500 * MHZ)),
    m480_pll(m0new('m480', 'M480 clock tree', 'M480BSP (M480.h, system_M480.c, clk.c CLK_EnablePLL)', ['^M48[1-7]'],
                   192 * MHZ, 12 * MHZ, 'HIRC 12 MHz', 10000, HIRC12_OSC, M4_SEL),
             [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)], ''),
    m480_pll(m0new('m433', 'M433 clock tree', 'M433BSP (M433.h, system_M433.c, clk.c CLK_EnablePLL)', ['^M433'],
                   144 * MHZ, 12 * MHZ, 'HIRC 12 MHz', 10000, HIRC12_OSC, M4_SEL),
             [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)], ''),
    m480_pll(m0new('m460', 'M460 clock tree', 'm460bsp (m460.h, system_m460.c, clk.c CLK_SetHCLK / CLK_EnablePLL)', ['^M46[0-7]'],
                   200 * MHZ, 12 * MHZ, 'HIRC 12 MHz', 10000, HIRC12_OSC, M4_SEL),
             [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 1 << 19)], '; the core sets power level and flash access cycle'),
    nuc505(),
]



# ---------------------------------------------------------------------------------------------
# Cortex-M33: M3331 (M3333/M3334), CM3031 (CM3033/CM3034), M3351
# ---------------------------------------------------------------------------------------------
def m33(graph_id, title, source, devices, hclk_max):
    item = m0new(graph_id, title, source, devices, hclk_max, 48 * MHZ, 'HIRC 48 MHz', 38400,
                 XTALS + [('hirc', 'HIRC 48 MHz', 'HIRCEN', 2, 48 * MHZ), ('lirc', 'LIRC 38.4 kHz', 'LIRCEN', 3, 38400)], M4_SEL)
    pll_nodes = [
        mux('pllsrc', 'PLL source', 1, 0, 'CLK_PLLCTL.PLLSRC', [('hxt', 'HXT', 'hxt', 0), ('hirc4', 'HIRC / 4', 'hirc', 1 << 19)]),
        span('nr', 'PLL /NR (INDIV)', 2, 0, 'pllsrc', 'CLK_PLLCTL.INDIV', 9, 1, 32, 'div', offset=-1, min=1 * MHZ, max=8 * MHZ),
        {'id': 'nf', 'label': 'PLL x2NF (FBDIV)', 'kind': 'multiplier', 'x': 3, 'y': 0, 'min': 200 * MHZ, 'max': 500 * MHZ,
         'options': [{'id': str(n), 'label': f'x2x{n}', 'from': 'nr', 'mul': 2 * n,
                      'set': {'CLK_PLLCTL.FBDIV': hexv(n - 2)}} for n in range(12, 514)]},
        factors('pll', 'PLL /NO (OUTDIV)', 4, 0, 'nf', 'CLK_PLLCTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)]),
    ]
    # HIRC / 4 as PLL input: the mux option divides by 4
    pll_nodes[0]['options'][1]['div'] = 4
    at = next(i for i, n in enumerate(item['nodes']) if n['id'] == 'hclksrc')
    item['nodes'][at:at] = pll_nodes
    item['constraints'] = [rule('f.nr >= 1e6 && f.nr <= 8e6', 'PLL FREF (FIN / NR) must be 1~8 MHz'),
                           rule('f.nf >= 200e6 && f.nf <= 500e6', 'PLL FVCO must be 200~500 MHz')]
    return item


M33 = [
    m33('m3331', 'M3331 (M3333/M3334) clock tree', 'm3331bsp (m3331.h, clk.c CLK_EnablePLL / CLK_SetHCLK); the core sets power level and flash cycle',
        ['^M333[34]'], 180 * MHZ),
    m33('cm3031', 'CM3031 (CM3033/CM3034) clock tree', 'CM3031H-CM3031G-BSP (cm3031.h, clk.c); the core sets power level and flash cycle',
        ['^CM303[34]'], 180 * MHZ),
    m33('m3351', 'M3351 clock tree', 'M3351BSP (M3351.h, clk.c); the core sets the flash cycle and APB0/APB1 = HCLK / 2 above 72 MHz',
        ['^M3351'], 144 * MHZ),
]

# ---------------------------------------------------------------------------------------------
# NuMicro M55M1 / M5531 (Cortex-M55): CLK_SRCCTL / CLK_APLL0CTL / CLK_APLL0SEL / CLK_SCLKSEL / CLK_SCLKDIV
# (written from the M55M1BSP / M5531BSP clk.c CLK_SetCoreClock / CLK_EnableAPLL / CLK_SystemClockUpdate;
#  core_packages system/src/nuvoton/m55m1 and m5531 apply power level, flash cycle and HCLK2/PCLK dividers)
# ---------------------------------------------------------------------------------------------
def m55(graph_id, title, source, devices):
    nodes = [
        external('hxt', 'HXT crystal', 0, 0, en('CLK_SRCCTL.HXTEN', 1 << 4), tooltip='External 4~24 MHz crystal on XT1_IN/XT1_OUT'),
        fixed('hirc', 'HIRC 12 MHz', 0, 1, 12 * MHZ, en('CLK_SRCCTL.HIRCEN', 1 << 3, auto='on')),
        fixed('hirc48', 'HIRC48M 48 MHz', 0, 2, 48 * MHZ, en('CLK_SRCCTL.HIRC48MEN', 1 << 5)),
        fixed_div('hirc48d4', 'HIRC48M / 4', 1, 2, 'hirc48', 4),
        mux('pllsrc', 'APLL0 source', 2, 0, 'CLK_APLL0SEL.APLLSRC',
            [('hxt', 'HXT', 'hxt', 0), ('hirc', 'HIRC', 'hirc', 2), ('hirc48d4', 'HIRC48M / 4', 'hirc48d4', 3)]),
        span('nr', 'APLL0 /NR (INDIV)', 3, 0, 'pllsrc', 'CLK_APLL0CTL.INDIV', 9, 1, 32, 'div', offset=-1,
             min=4 * MHZ, max=8 * MHZ, tooltip='FREF = FIN / NR must be 4~8 MHz'),
        {'id': 'nf', 'label': 'APLL0 x2NF (FBDIV)', 'kind': 'multiplier', 'x': 4, 'y': 0, 'min': 144 * MHZ, 'max': 500 * MHZ,
         'tooltip': 'FVCO = FREF x 2 x NF must be 144~500 MHz',
         'options': [{'id': str(n), 'label': f'x2x{n}', 'from': 'nr', 'mul': 2 * n,
                      'set': {'CLK_APLL0CTL.FBDIV': hexv(n - 2)}} for n in range(12, 256)]},
        factors('pll', 'APLL0 /NO (OUTDIV)', 5, 0, 'nf', 'CLK_APLL0CTL.OUTDIV', 14, [(1, 0), (2, 1), (4, 3)],
                min=36 * MHZ, max=500 * MHZ),
        mux('sclksrc', 'SCLK source', 6, 1, 'CLK_SCLKSEL.SCLKSEL',
            [('hirc', 'HIRC', 'hirc', 0), ('hirc48', 'HIRC48M', 'hirc48', 2), ('hxt', 'HXT', 'hxt', 3), ('pll', 'APLL0', 'pll', 4)]),
        span('sclk', 'SCLK / core clock (SCLKDIV)', 7, 1, 'sclksrc', 'CLK_SCLKDIV.SCLKDIV', 0, 1, 16, 'div', offset=-1,
             max=220 * MHZ, consumer=True),
    ]
    item = graph(graph_id, title, source, devices, 'sclk',
                 {'hxt': {'label': 'HXT crystal frequency', 'default': 24 * MHZ, 'min': 4 * MHZ, 'max': 24 * MHZ}}, nodes,
                 constraints=[rule('f.nr >= 4e6 && f.nr <= 8e6', 'APLL0 FREF (FIN / NR) must be 4~8 MHz'),
                              rule('f.nf >= 144e6 && f.nf <= 500e6', 'APLL0 FVCO must be 144~500 MHz'),
                              rule('f.pll >= 36e6', 'APLL0 output must be at least 36 MHz')])
    item['vendor'] = 'Nuvoton'
    return item


M55 = [
    m55('m55m1', 'M55M1 / M5531 clock tree',
        'M55M1BSP / M5531BSP (clk_reg.h, clk.c CLK_SetCoreClock / CLK_EnableAPLL); the core sets power level, '
        'flash access cycle and HCLK2/PCLK dividers', ['^M55M1', '^M5531']),
]

GRAPHS = [M2354] + NUC1XX + MINI + NANO + M0NEW + M23A + M23B + M4 + M33 + M55


# ---------------------------------------------------------------------------------------------
# Check: HCLK of a graph for an MCU definition's default register values == definition clock
# ---------------------------------------------------------------------------------------------
def definition_values(data):
    out = {}
    for register in data.get('config_registers') or []:
        for field in register['fields']:
            out[f'{register["key"]}.{field["key"]}'] = int(field['init'], 16)
    return out


def evaluate(item, values, inputs=None):
    nodes = {n['id']: n for n in item['nodes']}
    inputs = inputs or {k: v['default'] for k, v in item.get('inputs', {}).items()}
    cache = {}

    def freq(node_id):
        if node_id in cache:
            return cache[node_id]
        node = nodes[node_id]
        if 'input' in node:
            result = inputs[node['input']]
        elif 'range' in node:
            r = node['range']
            raw = values[r['field']] >> r['lsb']
            n = (raw - r.get('offset', 0)) / r.get('scale', 1)
            base = freq(r['from'])
            result = base * n if r['op'] == 'mul' else base / n
        else:
            chosen = None
            for option in node['options']:
                if all(values.get(k) == int(v, 16) for k, v in option.get('set', {}).items()):
                    chosen = option
                    break
            if chosen is None:
                raise ValueError(f'{node_id}: no option matches the definition')
            base = freq(chosen['from']) if 'from' in chosen else 1
            result = base * chosen.get('mul', 1) / chosen.get('div', 1)
        cache[node_id] = result
        return result

    return freq(item['fosc'])


def check_definitions(def_dir):
    problems = []
    checked = 0
    for path in sorted(Path(def_dir).glob('*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            continue
        data = json.loads(path.read_text())
        if not data.get('config_registers'):
            problems.append(f'{mcu}: matched by {item["id"]} but has no config_registers')
            continue
        hz = evaluate(item, definition_values(data))
        if int(hz // 1000) != int(round(float(data['clock']) * 1000)):
            problems.append(f'{mcu}: graph {item["id"]} gives {hz / 1e6:.4f} MHz, definition clock {data["clock"]}')
        checked += 1
    return checked, problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--defs')
    args = parser.parse_args()
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"nuvoton/{item["id"]}.json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
