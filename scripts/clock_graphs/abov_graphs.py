"""Write the ABOV clock graphs (clock_graphs/abov/*.json).

F-type SCU (A31G11x/12x, A31L12x/21x/22x, A31S13x, A31G33x/34x): written from the ABOV A31xxxx_DFP
(Platform/HAL/SCU/Fx hal_scu_f1x.h / hal_scu_f2x.h SCUCLK_SetMClk, ProductConfig/<family>/SVD) for the
fields the core_packages system library applies:
  MCLK = HSI / 2^HSISEL (CLKSRCR), HSE, LSE or LSI (SCCR.MCLKSEL)
  HCLK = MCLK / 2^(4 - SCDIVR1.HDIV), PCLK = HCLK / 2^SCDIVR2.PDIV
The A31G33x/34x PLL is not used (its VCO limits are not in the ABOV pack). Register values are absolute bit
values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/abov_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import re
from pathlib import Path

from graphlib import check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, span

HSE_RANGE = {'label': 'HSE crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 16 * MHZ}
LSE_INPUT = {'label': 'LSE crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768}


def ftype(graph_id, title, devices, hsi_hz, hclk_max, f2=False):
    """F-type SCU: SCUCG_CLKSRCR (oscillator enables, HSI divider), SCUCG_SCCR.MCLKSEL, SCDIVR1.HDIV, SCDIVR2.PDIV."""
    names = dict(hsien='HSIEN', lsien='LSIEN', hseen='HSEEN', lseen='LSEEN', hsisel='HSISEL') if f2 else \
        dict(hsien='HIRCEN', lsien='WDTRCEN', hseen='XMOSCEN', lseen='XSOSCEN', hsisel='HIRCSEL')
    mhz = hsi_hz // MHZ
    nodes = [
        fixed('hsi', f'HSI {mhz} MHz', 0, 0, hsi_hz, en(f'SCUCG_CLKSRCR.{names["hsien"]}', 1 << 2, auto='on')),
        external('hse', 'HSE crystal', 0, 1, en(f'SCUCG_CLKSRCR.{names["hseen"]}', 1 << 1),
                 tooltip='External main crystal on XIN/XOUT'),
        external('lse', 'LSE 32.768 kHz', 0, 2, en(f'SCUCG_CLKSRCR.{names["lseen"]}', 1 << 0),
                 tooltip='External 32.768 kHz crystal on SXIN/SXOUT'),
        fixed('lsi', 'LSI 40 kHz', 0, 3, 40000, en(f'SCUCG_CLKSRCR.{names["lsien"]}', 1 << 3)),
        factors('hsidiv', 'HSI divider (HSISEL)', 1, 0, 'hsi', f'SCUCG_CLKSRCR.{names["hsisel"]}', 12,
                [(1, 0), (2, 1), (4, 2), (8, 3)]),
        mux('mclk', 'MCLK source', 2, 1, 'SCUCG_SCCR.MCLKSEL',
            [('hsi', 'HSI', 'hsidiv', 0), ('hse', 'HSE', 'hse', 1), ('lse', 'LSE', 'lse', 2), ('lsi', 'LSI', 'lsi', 3)]),
        factors('hclk', 'HCLK / core clock (HDIV)', 3, 1, 'mclk', 'SCUCG_SCDIVR1.HDIV', 0,
                [(1, 4), (2, 3), (4, 2), (8, 1), (16, 0)], max=hclk_max, consumer=True),
        factors('pclk', 'PCLK (PDIV)', 4, 1, 'hclk', 'SCUCG_SCDIVR2.PDIV', 0, [(1, 0), (2, 1), (4, 2), (8, 3)],
                consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV A31xxxx_DFP 1.0.13 (hal_scu_%s.h SCUCLK_SetMClk, %s SVD)' %
                 ('f2x' if f2 else 'f1x', title.split(' ')[0]), devices, 'hclk',
                 {'hse': dict(HSE_RANGE), 'lse': dict(LSE_INPUT)}, nodes)
    item['vendor'] = 'ABOV'
    return item


def v1type(graph_id, title, devices, hsi_hz, lsi_hz, mclk_max):
    """V-type SCU 1.x (A31G21x/22x/31x/32x, A31T21x): SCU_CSCR (oscillator enables and dividers), SCU_SCCR (FINSEL,
    MCLKSEL), SCU_PLLCON: PLL = FIN x N1 x D / (R x N2 x P), VCO = FIN / R x N1 <= 200 MHz, VCO x D <= 250 MHz
    (ABOV A31G22x Clock Setting Guide). MCLK is the core clock (no HCLK divider)."""
    mhz = hsi_hz // MHZ
    div4 = [(1, 0), (2, 1), (4, 2), (8, 3)]
    nodes = [
        fixed('hsi', f'HSI {mhz} MHz', 0, 0, hsi_hz, en('SCU_CSCR.HSIEN', 1 << 7, auto='on')),
        external('hse', 'HSE crystal', 0, 1, en('SCU_CSCR.HSEEN', 1 << 3), tooltip='External main crystal on XIN/XOUT'),
        fixed('lsi', f'LSI {lsi_hz // 1000} kHz', 0, 2, lsi_hz, en('SCU_CSCR.LSIEN', 1 << 11)),
        external('lse', 'LSE 32.768 kHz', 0, 3, en('SCU_CSCR.LSEEN', 1 << 15), tooltip='External 32.768 kHz crystal on SXIN/SXOUT'),
        factors('hsidiv', 'HSI divider (HSIDIV)', 1, 0, 'hsi', 'SCU_CSCR.HSIDIV', 4, div4),
        factors('hsediv', 'HSE divider (HSEDIV)', 1, 1, 'hse', 'SCU_CSCR.HSEDIV', 0, div4),
        mux('fin', 'FIN (FINSEL)', 2, 0, 'SCU_SCCR.FINSEL', [('hsi', 'HSI', 'hsidiv', 0), ('hse', 'HSE', 'hsediv', 4)]),
        span('r', 'PLL / R (PREDIV)', 3, 0, 'fin', 'SCU_PLLCON.PREDIV', 16, 1, 8, 'div', offset=-1),
        span('vco', 'PLL VCO x N1 (POSTDIV1)', 4, 0, 'r', 'SCU_PLLCON.POSTDIV1', 8, 1, 256, 'mul', offset=-1,
             max=200 * MHZ, tooltip='VCO = FIN / R x N1 must be 200 MHz or less'),
        factors('dbl', 'PLL x D (PLLMODE)', 5, 0, 'vco', 'SCU_PLLCON.PLLMODE', 20, [(1, 0), (2, 1)], op='mul',
                max=250 * MHZ, tooltip='VCO x D must be 250 MHz or less'),
        span('n2', 'PLL / N2 (POSTDIV2)', 6, 0, 'dbl', 'SCU_PLLCON.POSTDIV2', 4, 1, 16, 'div', offset=-1),
        span('pll', 'PLL / P (OUTDIV)', 7, 0, 'n2', 'SCU_PLLCON.OUTDIV', 0, 1, 16, 'div', offset=-1),
        mux('mclk', 'MCLK / core clock (MCLKSEL)', 8, 1, 'SCU_SCCR.MCLKSEL',
            [('lsi', 'LSI', 'lsi', 0), ('lse', 'LSE', 'lse', 1), ('fin', 'FIN', 'fin', 2), ('pll', 'PLL', 'pll', 3)],
            max=mclk_max, consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV A31xxxx_DFP 1.0.13 (hal_scu_v1x.h SCUCLK_SetMClk / SetPLLConfig, %s SVD); '
                 'PLL limits from the ABOV A31G22x Clock Setting Guide' % title.split(' ')[0], devices, 'mclk',
                 {'hse': dict(HSE_RANGE), 'lse': dict(LSE_INPUT)}, nodes)
    item['vendor'] = 'ABOV'
    return item


def v4type(graph_id, title, devices, ext=True):
    """V-type SCU 4.x (A31C11x/12x/14x): SCU_CSCR (oscillator enables), SCU_SCCR (MCLKSEL, HCLKDIV, PCLKDIV);
    HSI 32 MHz, LSI 32 kHz, no PLL (A31C11x: no HSE / LSE, LSI usable as MCLK)."""
    nodes = [
        fixed('hsi', 'HSI 32 MHz', 0, 0, 32 * MHZ, en('SCU_CSCR.HSIEN', 1 << 3, auto='on')),
        fixed('lsi', 'LSI 32 kHz', 0, 2, 32000, en('SCU_CSCR.LSIEN', 1 << 5)),
    ]
    inputs = {}
    if ext:
        nodes += [external('hse', 'HSE crystal', 0, 1, en('SCU_CSCR.HSEEN', 1 << 1), tooltip='External main crystal on XIN/XOUT'),
                  external('lse', 'LSE 32.768 kHz', 0, 3, en('SCU_CSCR.LSEEN', 1 << 7),
                           tooltip='External 32.768 kHz crystal on SXIN/SXOUT')]
        inputs = {'hse': dict(HSE_RANGE), 'lse': dict(LSE_INPUT)}
        choices = [('lse', 'LSE', 'lse', 1), ('hsi', 'HSI', 'hsi', 2), ('hse', 'HSE', 'hse', 6)]
    else:
        choices = [('lsi', 'LSI', 'lsi', 0), ('hsi', 'HSI', 'hsi', 2)]
    nodes += [
        mux('mclk', 'MCLK source', 1, 1, 'SCU_SCCR.MCLKSEL', choices),
        factors('hclk', 'HCLK / core clock (HCLKDIV)', 2, 1, 'mclk', 'SCU_SCCR.HCLKDIV', 24,
                [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)], max=32 * MHZ, consumer=True),
        factors('pclk', 'PCLK (PCLKDIV)', 3, 1, 'hclk', 'SCU_SCCR.PCLKDIV', 16, [(1, 0), (2, 1), (4, 2), (8, 3)],
                consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV A31xxxx_DFP 1.0.13 (hal_scu_v4x.h SCUCLK_SetMClk, %s SVD)' % title.split(' ')[0],
                 devices, 'hclk', inputs, nodes)
    item['vendor'] = 'ABOV'
    return item


def v2type(graph_id, title, devices, lsi_hz, hclk_max, lse=True, vco_max=280 * MHZ, hsi_hz=32 * MHZ, pll=True):
    """V-type SCU 2.x (A33M11x, A34M41x/42x, A34L71x): SCU_CSCR (oscillator enables), SCU_SCCR (MCLKSEL, PLLCLKSEL,
    PLLPREDIV, HCLKDIV, PCLKDIV), SCU_PLLCON: PLL = (HSI or HSE) / PLLPREDIV / R x N1 x D / (N2 x P).
    The VCO limit is not documented in the ABOV packs: 280 MHz is the highest VCO the ABOV examples use (A34M456)."""
    div4 = [(1, 0), (2, 1), (4, 2), (8, 3)]
    nodes = [
        fixed('hsi', f'HSI {hsi_hz // MHZ} MHz', 0, 0, hsi_hz, en('SCU_CSCR.HSIEN', 1 << 3, auto='on')),
        external('hse', 'HSE crystal', 0, 1, en('SCU_CSCR.HSEEN', 1 << 1), tooltip='External main crystal on XIN/XOUT'),
        fixed('lsi', f'LSI {lsi_hz // 1000} kHz', 0, 2, lsi_hz, en('SCU_CSCR.LSIEN', 1 << 5)),
    ]
    inputs = {'hse': dict(HSE_RANGE)}
    choices = [('lsi', 'LSI', 'lsi', 0)]
    if lse:
        nodes.append(external('lse', 'LSE 32.768 kHz', 0, 3, en('SCU_CSCR.LSEEN', 1 << 7),
                              tooltip='External 32.768 kHz crystal on SXIN/SXOUT'))
        inputs['lse'] = dict(LSE_INPUT)
        choices.append(('lse', 'LSE', 'lse', 1))
    choices += [('hsi', 'HSI', 'hsi', 2), ('hse', 'HSE', 'hse', 6)] + ([('pll', 'PLL', 'pll', 7)] if pll else [])
    pll_nodes = [
        mux('pllin', 'PLL input (PLLCLKSEL)', 1, 0, 'SCU_SCCR.PLLCLKSEL', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1 << 12)]),
        factors('fin', 'PLL input / n (PLLPREDIV)', 2, 0, 'pllin', 'SCU_SCCR.PLLPREDIV', 8, div4),
        span('r', 'PLL / R (PREDIV)', 3, 0, 'fin', 'SCU_PLLCON.PREDIV', 16, 1, 8, 'div', offset=-1),
        span('vco', 'PLL VCO x N1 (POSTDIV1)', 4, 0, 'r', 'SCU_PLLCON.POSTDIV1', 8, 1, 256, 'mul', offset=-1,
             max=vco_max, tooltip='VCO = FIN / R x N1'),
        factors('dbl', 'PLL x D (PLLMODE)', 5, 0, 'vco', 'SCU_PLLCON.PLLMODE', 20, [(1, 0), (2, 1)], op='mul'),
        span('n2', 'PLL / N2 (POSTDIV2)', 6, 0, 'dbl', 'SCU_PLLCON.POSTDIV2', 4, 1, 16, 'div', offset=-1),
        span('pll', 'PLL / P (OUTDIV)', 7, 0, 'n2', 'SCU_PLLCON.OUTDIV', 0, 1, 16, 'div', offset=-1),
    ]
    nodes += (pll_nodes if pll else []) + [
        mux('mclk', 'MCLK source', 8, 1, 'SCU_SCCR.MCLKSEL', choices),
        factors('hclk', 'HCLK / core clock (HCLKDIV)', 9, 1, 'mclk', 'SCU_SCCR.HCLKDIV', 24,
                [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)], max=hclk_max, consumer=True),
        factors('pclk', 'PCLK (PCLKDIV)', 10, 1, 'hclk', 'SCU_SCCR.PCLKDIV', 16, div4, consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV A33xxxx/A34xxxx_DFP 1.0.13 (hal_scu_v2x.h, %s SVD), PLL settings from the ABOV '
                 'series pack examples' % title.split(' ')[0], devices, 'hclk', inputs, nodes)
    item['vendor'] = 'ABOV'
    return item


def v3type(graph_id, title, devices):
    """V-type SCU 3.x / PMU (A33G52x/53x): PMU_CCR (oscillator enables), PMU_BCCR (MCLKSEL, PLLCLKSEL, HCLKDIV,
    PCLKDIV), PMU_PLLCON: PLL = FIN / R x N1 x D / (N2 x P), VCO <= 200 MHz (ABOV series pack PMU_SetPLLFreq)."""
    nodes = [
        fixed('hsi', 'HSI 16 MHz', 0, 0, 16 * MHZ, en('PMU_CCR.HSIEN', 2 << 4, auto='on')),
        external('hse', 'HSE crystal', 0, 1, en('PMU_CCR.HSEEN', 2 << 0), tooltip='External main crystal on XIN/XOUT'),
        fixed('lsi', 'LSI 1 MHz (ring oscillator)', 0, 2, 1 * MHZ, en('PMU_CCR.LSIEN', 2 << 6)),
        external('lse', 'LSE 32.768 kHz', 0, 3, en('PMU_CCR.LSEEN', 2 << 2), tooltip='External 32.768 kHz crystal on SXIN/SXOUT'),
        mux('fin', 'PLL input (PLLCLKSEL)', 1, 0, 'PMU_BCCR.PLLCLKSEL', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 0x10)]),
        span('r', 'PLL / R (PREDIV)', 2, 0, 'fin', 'PMU_PLLCON.PREDIV', 8, 1, 8, 'div', offset=-1),
        span('vco', 'PLL VCO x N1 (MULT)', 3, 0, 'r', 'PMU_PLLCON.MULT', 20, 1, 256, 'mul', offset=-1,
             max=200 * MHZ, tooltip='VCO = FIN / R x N1 must be 200 MHz or less'),
        factors('dbl', 'PLL x D (VCOMODE)', 4, 0, 'vco', 'PMU_PLLCON.VCOMODE', 28, [(1, 0), (2, 1)], op='mul'),
        span('n2', 'PLL / N2 (DIV)', 5, 0, 'dbl', 'PMU_PLLCON.DIV', 16, 1, 16, 'div', offset=-1),
        span('pll', 'PLL / P (POSTDIV)', 6, 0, 'n2', 'PMU_PLLCON.POSTDIV', 0, 1, 16, 'div', offset=-1),
        mux('mclk', 'MCLK source', 7, 1, 'PMU_BCCR.MCLKSEL',
            [('lsi', 'LSI', 'lsi', 0), ('lse', 'LSE', 'lse', 1), ('pll', 'PLL', 'pll', 2), ('fin', 'FIN (PLL bypass)', 'fin', 3)]),
        factors('hclk', 'HCLK / core clock (HCLKDIV)', 8, 1, 'mclk', 'PMU_BCCR.HCLKDIV', 8, [(1, 0), (2, 2), (4, 3)],
                max=75 * MHZ, consumer=True),
        factors('pclk', 'PCLK (PCLKDIV)', 9, 1, 'hclk', 'PMU_BCCR.PCLKDIV', 10, [(1, 0), (2, 1)], consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV A33xxxx_DFP 1.0.13 (%s SVD) and A33G52x series pack (a33g52x_pmu.c PMU_SetPLLFreq)'
                 % title.split(' ')[0], devices, 'hclk', {'hse': dict(HSE_RANGE), 'lse': dict(LSE_INPUT)}, nodes)
    item['vendor'] = 'ABOV'
    return item


def ac30type(graph_id, title, devices):
    """AC30M1x64: SCU_CSCR (2-bit oscillator fields: 0 stop, 2 on, 3 on / 2), SCU_SCCR.MCLKSEL; no PLL, MCLK = core clock."""
    nodes = [
        fixed('hsi', 'HSI 40 MHz', 0, 0, 40 * MHZ, en('SCU_CSCR.HSIEN', 2 << 2, auto='on')),
        external('hse', 'HSE crystal', 0, 1, en('SCU_CSCR.HSEEN', 2 << 0), tooltip='External main crystal on XIN/XOUT'),
        fixed('lsi', 'LSI 40 kHz (ring oscillator)', 0, 2, 40000, en('SCU_CSCR.LSIEN', 2 << 4)),
        external('lse', 'LSE 32.768 kHz', 0, 3, en('SCU_CSCR.LSEEN', 2 << 6), tooltip='External 32.768 kHz crystal on SXIN/SXOUT'),
        mux('mclk', 'MCLK / core clock (MCLKSEL)', 1, 1, 'SCU_SCCR.MCLKSEL',
            [('lsi', 'LSI', 'lsi', 0), ('lse', 'LSE', 'lse', 1), ('hsi', 'HSI', 'hsi', 4), ('hse', 'HSE', 'hse', 6)],
            max=40 * MHZ, consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV AC30M1x64 series pack 1.1.0 (AC30M1x64_hal_scu.c, SVD)', devices, 'mclk',
                 {'hse': dict(HSE_RANGE), 'lse': dict(LSE_INPUT)}, nodes)
    item['vendor'] = 'ABOV'
    return item


def ac33type(graph_id, title, devices, m_table, n_table, mclk_max, iosc):
    """AC33Mx064/128: SCU_CSCR (2-bit oscillator fields), SCU_SCCR (FINSEL, MCLKSEL), SCU_PLLCON:
    PLL = FIN / (PREDIV ? 2 : 1) x M / N with the ABOV PLLCON_M_x / PLLCON_N_x code tables. The ABOV examples run the
    PLL from an 8 MHz HSE / 2 = 4 MHz; other PLL input frequencies are not documented."""
    nodes = [external('hse', 'HSE crystal', 0, 1, en('SCU_CSCR.HSEEN', 2 << 0), tooltip='External main crystal on XIN/XOUT'),
             fixed('lsi', 'LSI 1 MHz (ring oscillator)', 0, 2, 1 * MHZ, en('SCU_CSCR.LSIEN', 2 << 4))]
    fin = [('hse', 'HSE', 'hse', 4)]
    if iosc:
        nodes.insert(0, fixed('hsi', 'HSI 20 MHz', 0, 0, 20 * MHZ, en('SCU_CSCR.HSIEN', 2 << 2, auto='on')))
        fin.insert(0, ('hsi', 'HSI', 'hsi', 0))
    nodes += [
        mux('fin', 'FIN (FINSEL)', 1, 0, 'SCU_SCCR.FINSEL', fin),
        factors('pre', 'PLL input / n (PREDIV)', 2, 0, 'fin', 'SCU_PLLCON.PREDIV', 8, [(1, 0), (2, 1)]),
        {'id': 'm', 'label': 'PLL x M (FBCTRL)', 'kind': 'multiplier', 'x': 3, 'y': 0,
         'options': [{'id': str(m), 'label': f'x{m}', 'from': 'pre', 'mul': m, 'set': {'SCU_PLLCON.FBCTRL': hexv(i << 4)}}
                     for i, m in enumerate(m_table)]},
        {'id': 'pll', 'label': 'PLL / N (POSTDIV)', 'kind': 'divider', 'x': 4, 'y': 0,
         'options': [{'id': str(n), 'label': f'/{n}', 'from': 'm', 'div': n, 'set': {'SCU_PLLCON.POSTDIV': hexv(i)}}
                     for i, n in enumerate(n_table)]},
        mux('mclk', 'MCLK / core clock (MCLKSEL)', 5, 1, 'SCU_SCCR.MCLKSEL',
            [('lsi', 'LSI', 'lsi', 0), ('fin', 'FIN', 'fin', 2), ('pll', 'PLL', 'pll', 3)], max=mclk_max, consumer=True),
    ]
    item = graph(graph_id, title, 'ABOV %s series pack (hal_scu.c PLL_ClockConfig, SVD)' % title.split(' ')[0], devices,
                 'mclk', {'hse': dict(HSE_RANGE)}, nodes)
    item['vendor'] = 'ABOV'
    return item


GRAPHS = [
    ftype('a31r71x', 'A31R71x clock tree', ['^A31R71'], 40 * MHZ, 40 * MHZ),
    ac30type('ac30m1x64', 'AC30M1x64 clock tree', ['^AC30M1']),
    ac33type('ac33mx064', 'AC33Mx064 clock tree', ['^AC33M[34]064'], [4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 26, 34], [1, 2, 3],
             48 * MHZ, iosc=False),
    ac33type('ac33mx128', 'AC33Mx128 clock tree', ['^AC33M[68]128'], [6, 8, 10, 12, 16, 18, 20, 26, 32, 36, 40, 64], [1, 2, 3, 4],
             72 * MHZ, iosc=True),
    v2type('a34g43x', 'A34G43x clock tree', ['^A34G43'], 500000, 200 * MHZ, hsi_hz=16 * MHZ, pll=False),
    v2type('a34m456', 'A34M456 clock tree', ['^A34M456'], 500000, 140 * MHZ, hsi_hz=8 * MHZ),
    v3type('a33g52x', 'A33G52x clock tree', ['^A33G52']),
    v3type('a33g53x', 'A33G53x clock tree', ['^A33G53']),
    v2type('a33m11x', 'A33M11x clock tree', ['^A33M11'], 500000, 96 * MHZ, lse=False),
    v2type('a34l71x', 'A34L71x clock tree', ['^A34L71'], 40000, 32 * MHZ),
    v2type('a34m41x', 'A34M41x clock tree', ['^A34M41'], 500000, 120 * MHZ),
    v2type('a34m42x', 'A34M42x clock tree', ['^A34M42'], 500000, 140 * MHZ),
    v4type('a31c11x', 'A31C11x clock tree', ['^A31C11'], ext=False),
    v4type('a31c12x', 'A31C12x clock tree', ['^A31C12']),
    v4type('a31c14x', 'A31C14x clock tree', ['^A31C14']),
    v1type('a31g21x', 'A31G21x clock tree', ['^A31G21'], 32 * MHZ, 500000, 48 * MHZ),
    v1type('a31g22x', 'A31G22x clock tree', ['^A31G22'], 32 * MHZ, 500000, 48 * MHZ),
    v1type('a31g31x', 'A31G31x clock tree', ['^A31G31'], 48 * MHZ, 500000, 48 * MHZ),
    v1type('a31g32x', 'A31G32x clock tree', ['^A31G32'], 48 * MHZ, 750000, 48 * MHZ),
    v1type('a31t21x', 'A31T21x clock tree', ['^A31T21'], 32 * MHZ, 500000, 32 * MHZ),
    ftype('a31g11x', 'A31G11x clock tree', ['^A31G11'], 40 * MHZ, 40 * MHZ),
    ftype('a31g12x', 'A31G12x clock tree', ['^A31G12'], 40 * MHZ, 40 * MHZ),
    ftype('a31l12x', 'A31L12x clock tree', ['^A31L12'], 32 * MHZ, 32 * MHZ),
    ftype('a31l21x', 'A31L21x clock tree', ['^A31L21'], 32 * MHZ, 32 * MHZ),
    ftype('a31l22x', 'A31L22x clock tree', ['^A31L22'], 32 * MHZ, 32 * MHZ),
    ftype('a31s13x', 'A31S13x clock tree', ['^A31S13'], 32 * MHZ, 32 * MHZ),
    ftype('a31g33x', 'A31G33x clock tree', ['^A31G33'], 32 * MHZ, 32 * MHZ, f2=True),
    ftype('a31g34x', 'A31G34x clock tree', ['^A31G34'], 32 * MHZ, 32 * MHZ, f2=True),
]


def check_definitions(def_dir):
    import json
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('A*.json')):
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
        print(f'wrote {write_graph(item, f"abov/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
