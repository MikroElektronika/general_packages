"""Write the GigaDevice clock graphs (clock_graphs/gigadevice/*.json).

GD32VF103 is hand-written from the GD32VF103 user manual (RCU chapter) for the RCU fields the NECTO definitions
expose and the RISC-V core (system_gd32vf103x.c) applies: PREDV1 -> PLL1 -> PREDV0SEL -> PREDV0 -> PLLSEL -> PLLMF -> SCS.

The other graphs are written from the GigaDevice firmware libraries (system_gd32<series>.c, gd32<series>_rcu.h,
rcu_clock_freq_get) and the data sheets (clock limits) for the registers the core_packages system library applies
(ARM: system/src/gigadevice/<folder>/init_clock.c, RISC-V: system/src/gigadevice/gd32vw/init_clock.c):
  classic RCU (CTL / CFG0 / CFG1): PLL = IRC8M / 2 or an external source (HXTAL, IRC48M where present) / divider x PLLMF;
       the connectivity-line parts (GD32F105/F107/F2/F305/F307/F403/E1/C1/E505-E518) add PLL1 before PREDV0;
  GD32L23x (IRC16M, HXTAL or IRC48M / PREDV x PLLMF), GD32M53x (IRC32M or HXTAL / PREDV x n/2),
  GD32F50x (PLL0 = IRC8M, IRC48M, HXTAL or PLL1 / PREDIV0 x PLL0MF);
  GD32F4xx/F527/A490/W515/F5HC (RCU_PLL: PSC, N, P, Q), GD32G5x3 (PSC, N, P, Q, R), GD32H7xx (PLL0: PSC, N, P, Q, R),
  GD32C2x1 (IRC48M / 1..128 or HXTAL, no PLL), GD32VW55x (PLLDIG 480 MHz / PLLDIGFSYSDIV).
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/gigadevice_graphs.py [--defs <folder with def/<MCU>.json files>]
"""

import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import AHB, APB, MHZ, en, external, factors, fixed, fixed_div, graph, mux, rule, span


def pllmf_value(factor):
    """PLLMF is split: bits 21:18 plus bit 29 for x17..x32."""
    if factor == 6.5:
        return 13 << 18
    if factor == 16:
        return 14 << 18
    if factor >= 17:
        return (1 << 29) | ((factor - 17) << 18)
    return (factor - 2) << 18


PLLMF = [2, 3, 4, 5, 6, 6.5, 7, 8, 9, 10, 11, 12, 13, 14, 16] + list(range(17, 33))

GD32VF103 = graph(
    'gd32vf103', 'GD32VF103 clock tree', 'GD32VF103 user manual, Reset and clock unit (RCU)', ['^GD32VF103'], 'sysclk',
    {'hxtal': {'label': 'HXTAL frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 32 * MHZ}},
    [
        fixed('irc8m', 'IRC8M 8 MHz', 0, 0, 8 * MHZ, en('RCU_CTL.IRC8MEN', 1, auto='on')),
        fixed_div('irc8m_div2', 'IRC8M/2', 3, 0, 'irc8m', 2),
        external('hxtal', 'HXTAL', 0, 2, en('RCU_CTL.HXTALEN', 1 << 16)),
        span('predv1', 'PREDV1', 1, 4, 'hxtal', 'RCU_CFG1.PREDV1', 4, 1, 16, 'div', offset=-1),
        factors('pll1', 'PLL1MF', 2, 4, 'predv1', 'RCU_CFG1.PLL1MF', 8,
                [(8, 6), (9, 7), (10, 8), (11, 9), (12, 10), (13, 11), (14, 12), (15, 13), (16, 14), (20, 15)], op='mul',
                enable=en('RCU_CTL.PLL1EN', 1 << 26)),
        mux('predv0sel', 'PREDV0 source', 2, 2, 'RCU_CFG1.PREDV0SEL', [('hxtal', 'HXTAL', 'hxtal', 0), ('pll1', 'PLL1', 'pll1', 1 << 16)]),
        span('predv0', 'PREDV0', 3, 2, 'predv0sel', 'RCU_CFG1.PREDV0', 0, 1, 16, 'div', offset=-1),
        mux('pllsel', 'PLL source', 4, 1, 'RCU_CFG0.PLLSEL', [('irc8m', 'IRC8M/2', 'irc8m_div2', 0), ('predv0', 'PREDV0', 'predv0', 1 << 16)]),
        {'id': 'pll', 'label': 'PLLMF', 'kind': 'multiplier', 'x': 5, 'y': 1, 'max': 108 * MHZ, 'enable': en('RCU_CTL.PLLEN', 1 << 24),
         'options': [{'id': str(factor).replace('.', '_'), 'label': f'x{factor}', 'from': 'pllsel',
                      **({'mul': 13, 'div': 2} if factor == 6.5 else {'mul': factor}),
                      'set': {'RCU_CFG0.PLLMF': hexv(pllmf_value(factor))}} for factor in PLLMF]},
        factors('usbfs', 'USBFS prescaler', 6, 3, 'pll', 'RCU_CFG0.USBFSPSC', 22, [(1.5, 0), (1, 1), (2, 3)], max=48 * MHZ,
                tooltip='USBFS needs 48 MHz.'),
        mux('sysclk', 'System clock (SCS)', 6, 0, 'RCU_CFG0.SCS', [('irc8m', 'IRC8M', 'irc8m', 0), ('hxtal', 'HXTAL', 'hxtal', 1),
                                                                 ('pll', 'PLL', 'pll', 2)], max=108 * MHZ),
        factors('ahb', 'AHB (AHBPSC)', 7, 0, 'sysclk', 'RCU_CFG0.AHBPSC', 4, AHB, max=108 * MHZ, consumer=True),
        factors('apb1', 'APB1 (APB1PSC)', 8, 0, 'ahb', 'RCU_CFG0.APB1PSC', 8, APB, max=54 * MHZ, consumer=True),
        factors('apb2', 'APB2 (APB2PSC)', 8, 1, 'ahb', 'RCU_CFG0.APB2PSC', 11, APB, max=108 * MHZ, consumer=True),
    ],
    settings=['RCU_CTL.HXTALBPS', 'RCU_CTL.CKMEN'])
GD32VF103['vendor'] = 'GigaDevice'


# ---------------------------------------------------------------------------------------------
# Classic RCU (CTL / CFG0 / CFG1)

def hxtal_input(low, high, default=8):
    return {'hxtal': {'label': 'HXTAL frequency', 'default': default * MHZ, 'min': int(low * MHZ), 'max': high * MHZ}}


def multipliers(kind, count):
    """PLL multiplier -> PLLMF bits; kind 'hd' (bit 4 = CFG0 bit 27, x15) or 'cl' (bit 4 = CFG0 bit 29, x6.5)."""
    bit4 = 1 << (27 if kind == 'hd' else 29)
    table = [(n, (n - 2) << 18) for n in range(2, 15)] + [(15 if kind == 'hd' else 6.5, 13 << 18), (16, 14 << 18)]
    table += [(n, bit4 | ((n - 17) << 18)) for n in range(17, min(count, 32) + 1)]
    table += [(n, (1 << 30) | ((n - 33) << 18)) for n in range(33, min(count, 48) + 1)]
    table += [(n, (1 << 30) | bit4 | ((n - 49) << 18)) for n in range(49, count + 1)]
    return sorted(table)


def pll_node(node_id, label, x, y, source, options, **extra):
    """options: (factor, {field: value}); a factor n + 0.5 is written mul 2n + 1 div 2."""
    rows = []
    for factor, values in options:
        half = {'mul': int(factor * 2), 'div': 2} if factor != int(factor) else {'mul': int(factor)}
        rows.append({'id': str(factor).replace('.', '_'), 'label': f'x{factor}', 'from': source, **half,
                     'set': {field: hexv(value) for field, value in values.items()}})
    return {'id': node_id, 'label': label, 'kind': 'multiplier', 'x': x, 'y': y, 'options': rows, **extra}


USB = [(1, 1 << 22), (1.5, 0), (2, 3 << 22), (2.5, 2 << 22)]
USB_EXT = USB + [(3, 1 << 31), (3.5, (1 << 31) | (1 << 22)), (4, (1 << 31) | (2 << 22))]


def usb_node(x, y, field, table):
    options = []
    for factor, value in table:
        half = {'mul': 2, 'div': int(factor * 2)} if factor != int(factor) else {'div': int(factor)}
        options.append({'id': str(factor).replace('.', '_'), 'label': f'/{factor}', 'from': 'pll', **half, 'set': {field: hexv(value)}})
    return {'id': 'usb', 'label': f'USB clock ({field.partition(".")[2]})', 'kind': 'divider', 'x': x, 'y': y, 'options': options,
            'tooltip': 'The USB module needs 48 MHz.'}


def buses(x, ahb_max, apb1_max, apb2_max, ahb_field='RCU_CFG0', lsb1=8, lsb2=11, source='sysclk'):
    return [
        factors('ahb', 'CK_AHB / core clock (AHBPSC)', x, 0, source, f'{ahb_field}.AHBPSC', 4, AHB, max=ahb_max * MHZ, consumer=True),
        factors('apb1', 'CK_APB1 (APB1PSC)', x + 1, 0, 'ahb', f'{ahb_field}.APB1PSC', lsb1, APB, max=apb1_max * MHZ, consumer=True),
        factors('apb2', 'CK_APB2 (APB2PSC)', x + 1, 1, 'ahb', f'{ahb_field}.APB2PSC', lsb2, APB, max=apb2_max * MHZ, consumer=True),
    ]


def finish(item):
    item['vendor'] = 'GigaDevice'
    return item


def source_text(library, sheets):
    return f'GigaDevice GD32{library} firmware library (system file, RCU driver) and the {sheets} data sheets'


def classic(graph_id, series, library, sheets, devices, maximum, kind, count, pll_in=(1, 25), hxtal=(4, 32), irc48=False,
            usb=None, apb=(2, 1), ctl='RCU_CTL', predv=None, scal=None):
    """kind: 'hd' (PREDV0 = /1 or /2), 'cl' (PREDV1 -> PLL1 -> PREDV0), 'pd' (CFG1 divider 1..16), 'f3' (same + PLLMF5)."""
    nodes = [fixed('irc8m', 'IRC8M 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
             fixed_div('irc8m_div2', 'IRC8M / 2', 1, 0, 'irc8m', 2),
             external('hxtal', 'HXTAL', 0, 2, en(f'{ctl}.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass')]
    ext, x = 'hxtal', 1
    if irc48:
        nodes += [fixed('irc48m', 'IRC48M 48 MHz', 0, 3, 48 * MHZ, tooltip='48 MHz internal RC'),
                  mux('presel', 'External PLL source (PLLPRESEL)', 1, 2, 'RCU_CFG1.PLLPRESEL',
                      [('hxtal', 'HXTAL', 'hxtal', 0), ('irc48m', 'IRC48M', 'irc48m', 1 << 30)])]
        ext, x = 'presel', 2
    if kind == 'hd':
        nodes.append(factors('predv', 'PLL input divider (PREDV0)', x, 2, ext, 'RCU_CFG0.PREDV0', 17, [(1, 0), (2, 1)]))
    elif kind == 'cl':
        nodes += [span('predv1', 'PLL1 input divider (PREDV1)', x, 3, ext, 'RCU_CFG1.PREDV1', 4, 1, 16, 'div', offset=-1),
                  factors('pll1', 'PLL1 x n (PLL1MF)', x + 1, 3, 'predv1', 'RCU_CFG1.PLL1MF', 8,
                          [(n, n - 2) for n in range(8, 15)] + [(16, 14), (20, 15)], op='mul'),
                  mux('predv0sel', 'PREDV0 source (PREDV0SEL)', x + 2, 2, 'RCU_CFG1.PREDV0SEL',
                      [('ext', 'HXTAL / IRC48M' if irc48 else 'HXTAL', ext, 0), ('pll1', 'PLL1', 'pll1', 1 << 16)]),
                  span('predv', 'PLL input divider (PREDV0)', x + 3, 2, 'predv0sel', 'RCU_CFG1.PREDV0', 0, 1, 16, 'div', offset=-1)]
        x += 3
    else:
        nodes.append(span('predv', f'PLL input divider ({predv})', x, 2, ext, f'RCU_CFG1.{predv}', 0, 1, 16, 'div', offset=-1))
    x += 1
    nodes.append(mux('pllsel', 'PLL source (PLLSEL)', x, 1, 'RCU_CFG0.PLLSEL',
                     [('irc8m', 'IRC8M / 2', 'irc8m_div2', 0), ('ext', 'External source', 'predv', 1 << 16)],
                     min=pll_in[0] * MHZ, max=pll_in[1] * MHZ, tooltip=f'PLL input {pll_in[0]}-{pll_in[1]} MHz.'))
    if kind == 'f3':
        low = multipliers('hd', 32)
        table = [(n, {'RCU_CFG0.PLLMF': v, 'RCU_CFG1.PLLMF5': 0}) for n, v in low]
        codes = [i << 18 for i in range(16)] + [(1 << 27) | (i << 18) for i in range(16)]
        offered = {v for _, v in low}
        table += [(33 + i, {'RCU_CFG0.PLLMF': v, 'RCU_CFG1.PLLMF5': 1 << 31}) for i, v in enumerate(codes) if v in offered]
    else:
        table = [(n, {'RCU_CFG0.PLLMF': v}) for n, v in multipliers('cl' if kind == 'cl' else 'hd', count)]
    nodes.append(pll_node('pll', 'PLL x n (PLLMF)', x + 1, 1, 'pllsel', table, min=16 * MHZ, max=maximum * MHZ))
    if usb:
        nodes.append(usb_node(x + 2, 2, f'RCU_CFG0.{usb}', USB_EXT if irc48 else USB))
    nodes.append(mux('sysclk', 'CK_SYS (SCS)', x + 2, 0, 'RCU_CFG0.SCS',
                     [('irc8m', 'IRC8M', 'irc8m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL', 'pll', 2)], max=maximum * MHZ))
    nodes += buses(x + 3, maximum, maximum // apb[0], maximum // apb[1])
    derive = []
    if scal:
        derive.append({'field': f'{ctl}.HXTALSCAL', 'cases': [{'when': f'in.hxtal > {scal * MHZ}', 'value': hexv(1 << 22)}], 'default': hexv(0)})
    return finish(graph(graph_id, f'{series} clock tree', source_text(library, sheets), devices, 'ahb', hxtal_input(*hxtal), nodes,
                        settings=[f'{ctl}.HXTALBPS'], derive=derive))


def l23x():
    table = [(n, (n - 2) << 18) for n in range(4, 17)] + [(n, (n - 1) << 18) for n in range(17, 65)]
    table += [(n, (1 << 27) | ((n - 65) << 18)) for n in range(65, 128)]
    nodes = [
        fixed('irc16m', 'IRC16M 16 MHz', 0, 0, 16 * MHZ, tooltip='16 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 1, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass'),
        fixed('irc48m', 'IRC48M 48 MHz', 0, 2, 48 * MHZ, tooltip='48 MHz internal RC'),
        mux('pllsel', 'PLL source (PLLSEL)', 1, 1, 'RCU_CFG0.PLLSEL',
            [('irc16m', 'IRC16M', 'irc16m', 0), ('hxtal', 'HXTAL', 'hxtal', 1 << 16), ('irc48m', 'IRC48M', 'irc48m', 2 << 16)]),
        span('predv', 'PLL input divider (PREDV)', 2, 1, 'pllsel', 'RCU_CFG1.PREDV', 0, 1, 16, 'div', offset=-1, min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL input 2-16 MHz.'),
        pll_node('pll', 'PLL x n (PLLMF)', 3, 1, 'predv', [(n, {'RCU_CFG0.PLLMF': v}) for n, v in table], min=16 * MHZ, max=64 * MHZ),
        mux('sysclk', 'CK_SYS (SCS)', 4, 0, 'RCU_CFG0.SCS',
            [('irc16m', 'IRC16M', 'irc16m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL', 'pll', 2), ('irc48m', 'IRC48M', 'irc48m', 3)],
            max=64 * MHZ),
    ] + buses(5, 64, 32, 64)
    nodes[4]['min'] = 2 * MHZ
    return finish(graph('gd32l23x', 'GD32L233/L235 clock tree', source_text('L23x', 'GD32L233xx / GD32L235xx'), ['^GD32L23[35]'], 'ahb',
                        hxtal_input(4, 48), nodes, settings=['RCU_CTL.HXTALBPS']))


def m53x():
    table = [(k / 2 if k % 2 else k // 2, {'RCU_CFG0.PLLMF': (k - 1) << 17}) for k in range(8, 129)]
    nodes = [
        fixed('irc32m', 'IRC32M 32 MHz', 0, 0, 32 * MHZ, tooltip='32 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 1, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal 1-24 MHz (or an external clock with HXTAL bypass)'),
        mux('pllsel', 'PLL source (PLLSEL)', 1, 1, 'RCU_CFG0.PLLSEL', [('irc32m', 'IRC32M', 'irc32m', 1 << 16), ('hxtal', 'HXTAL', 'hxtal', 0)]),
        span('predv', 'PLL input divider (PREDV)', 2, 1, 'pllsel', 'RCU_CFG1.PREDV', 0, 1, 8, 'div', offset=-1, min=4 * MHZ, max=16 * MHZ,
             tooltip='PLL input 4-16 MHz.'),
        pll_node('pll', 'PLL x n (PLLMF)', 3, 1, 'predv', table, min=40 * MHZ, max=180 * MHZ),
        mux('sysclk', 'CK_SYS (SCS)', 4, 0, 'RCU_CFG0.SCS',
            [('irc32m', 'IRC32M', 'irc32m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL', 'pll', 2)], max=180 * MHZ),
    ] + buses(5, 180, 90, 180)
    derive = [{'field': 'RCU_CTL.HXTALSCAL', 'cases': [{'when': f'in.hxtal > {10 * MHZ}', 'value': hexv(1 << 22)}], 'default': hexv(0)}]
    return finish(graph('gd32m53x', 'GD32M53x clock tree', source_text('M53x', 'GD32M531xx'), ['^GD32M53'], 'ahb', hxtal_input(1, 24), nodes,
                        settings=['RCU_CTL.HXTALBPS'], derive=derive))


def f50x(graph_id, series, devices, maximum):
    table = [(n, {'RCU_CFG0.PLL0MF': ((n & 15) << 18) | ((n >> 4) << 29)}) for n in range(4, 64)]
    nodes = [
        fixed('irc8m', 'IRC8M 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        fixed('irc48m', 'IRC48M 48 MHz', 0, 1, 48 * MHZ, tooltip='48 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 2, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass'),
        mux('pll1sel', 'PLL1 source (PLL1SEL)', 1, 3, 'RCU_CFG1.PLL1SEL', [('hxtal', 'HXTAL', 'hxtal', 0), ('irc48m', 'IRC48M', 'irc48m', 1 << 16)]),
        span('prediv1', 'PLL1 input divider (PREDIV1)', 2, 3, 'pll1sel', 'RCU_CFG1.PREDIV1', 4, 1, 16, 'div', offset=-1),
        pll_node('pll1', 'PLL1 x n (PLL1MF)', 3, 3, 'prediv1', [(n, {'RCU_CFG1.PLL1MF': n << 8}) for n in range(4, 64)]),
        mux('pll0sel', 'PLL0 source (PLL0SEL)', 4, 1, 'RCU_CFG1.PLL0SEL',
            [('irc8m', 'IRC8M', 'irc8m', 0), ('irc48m', 'IRC48M', 'irc48m', 1 << 20), ('hxtal', 'HXTAL', 'hxtal', 2 << 20), ('pll1', 'PLL1', 'pll1', 3 << 20)]),
        span('prediv0', 'PLL0 input divider (PREDIV0)', 5, 1, 'pll0sel', 'RCU_CFG1.PREDIV0', 0, 1, 16, 'div', offset=-1, min=2 * MHZ, max=25 * MHZ,
             tooltip='PLL input 2-25 MHz.'),
        pll_node('pll', 'PLL0 x n (PLL0MF)', 6, 1, 'prediv0', table, min=32 * MHZ, max=maximum * MHZ),
        mux('sysclk', 'CK_SYS (SCS)', 7, 0, 'RCU_CFG0.SCS',
            [('irc8m', 'IRC8M', 'irc8m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL0', 'pll', 2)], max=maximum * MHZ),
    ] + buses(8, maximum, maximum // 2, maximum)
    return finish(graph(graph_id, f'{series} clock tree', source_text('F50x', series), devices, 'ahb', hxtal_input(4, 40), nodes,
                        settings=['RCU_CTL.HXTALBPS']))


# ---------------------------------------------------------------------------------------------
# RCU_PLL register types

def f4(graph_id, series, library, sheets, devices, maximum, vco=(64, 500), vco_in=2, hxtal=(4, 32, 8), wifi=False, bypass=True):
    src = 1 << (15 if wifi else 22)
    nodes = [
        fixed('irc16m', 'IRC16M 16 MHz', 0, 0, 16 * MHZ, tooltip='16 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 1, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal' + (', or an external clock with HXTAL bypass' if bypass else '')),
        mux('pllsel', 'PLL source (PLLSEL)', 1, 1, 'RCU_PLL.PLLSEL', [('irc16m', 'IRC16M', 'irc16m', 0), ('hxtal', 'HXTAL', 'hxtal', src)]),
        span('pllpsc', 'PLL input divider (PLLPSC)', 2, 1, 'pllsel', 'RCU_PLL.PLLPSC', 0, 2, 63, 'div', min=950000, max=vco_in * MHZ,
             tooltip=f'VCO input 1-{vco_in} MHz.'),
        span('plln', 'VCO x n (PLLN)', 3, 1, 'pllpsc', 'RCU_PLL.PLLN', 6, 64, 511 if wifi else 500, 'mul', min=vco[0] * MHZ, max=vco[1] * MHZ),
        factors('pllp', 'PLL output divider (PLLP)', 4, 1, 'plln', 'RCU_PLL.PLLP', 16, [(2, 0), (4, 1), (6, 2), (8, 3)], max=maximum * MHZ),
    ]
    if not wifi:
        nodes.append(span('pllq', 'USB / SDIO / TRNG clock (PLLQ)', 4, 2, 'plln', 'RCU_PLL.PLLQ', 24, 2, 15, 'div', tooltip='USB needs 48 MHz.'))
    nodes.append(mux('sysclk', 'CK_SYS (SCS)', 5, 0, 'RCU_CFG0.SCS',
                     [('irc16m', 'IRC16M', 'irc16m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL', 'pllp', 2)], max=maximum * MHZ))
    nodes += buses(6, maximum, maximum // 4, maximum // 2, lsb1=10, lsb2=13)
    return finish(graph(graph_id, f'{series} clock tree', source_text(library, sheets), devices, 'ahb', hxtal_input(*hxtal), nodes,
                        settings=['RCU_CTL.HXTALBPS'] if bypass else []))


def g5x3(graph_id, series, devices, maximum):
    nodes = [
        fixed('irc8m', 'IRC8M 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 1, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass'),
        mux('pllsel', 'PLL source (PLLSEL)', 1, 1, 'RCU_PLL.PLLSEL', [('irc8m', 'IRC8M', 'irc8m', 0), ('hxtal', 'HXTAL', 'hxtal', 1 << 22)]),
        span('pllpsc', 'PLL input divider (PLLPSC)', 2, 1, 'pllsel', 'RCU_PLL.PLLPSC', 0, 1, 16, 'div', offset=-1, min=2660000, max=16 * MHZ,
             tooltip='VCO input 2.66-16 MHz.'),
        span('plln', 'VCO x n (PLLN)', 3, 1, 'pllpsc', 'RCU_PLL.PLLN', 6, 8, 180, 'mul', min=96 * MHZ, max=480 * MHZ),
        factors('pllp', 'PLL output divider (PLLP)', 4, 1, 'plln', 'RCU_PLL.PLLP', 16, [(2, 0), (4, 1), (6, 2), (8, 3)], max=maximum * MHZ),
        span('pllq', 'CK_PLLQ (PLLQ)', 4, 2, 'plln', 'RCU_PLL.PLLQ', 23, 2, 15, 'div', tooltip='Peripheral clock.'),
        span('pllr', 'CK_PLLR (PLLR)', 4, 3, 'plln', 'RCU_PLL.PLLR', 27, 2, 31, 'div', tooltip='Peripheral clock.'),
        mux('sysclk', 'CK_SYS (SCS)', 5, 0, 'RCU_CFG0.SCS',
            [('irc8m', 'IRC8M', 'irc8m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL', 'pllp', 3)], max=maximum * MHZ),
    ] + buses(6, maximum, maximum, maximum, lsb1=10, lsb2=13)
    nodes.append(factors('apb3', 'CK_APB3 (APB3PSC)', 7, 2, 'ahb', 'RCU_CFG0.APB3PSC', 27, APB, max=maximum * MHZ, consumer=True))
    return finish(graph(graph_id, f'{series} clock tree', source_text('G5x3', 'GD32G5x3xx'), devices, 'ahb', hxtal_input(4, 48), nodes,
                        settings=['RCU_CTL.HXTALBPS']))


def h7xx():
    nodes = [
        fixed('irc64m', 'IRC64M 64 MHz', 0, 0, 64 * MHZ, tooltip='64 MHz internal RC'),
        factors('irc64mdiv', 'IRC64M divider (IRC64MDIV)', 1, 0, 'irc64m', 'RCU_ADDCTL1.IRC64MDIV', 16, [(1, 0), (2, 1), (4, 2), (8, 3)]),
        fixed('lpirc4m', 'LPIRC4M 4 MHz', 0, 1, 4 * MHZ, tooltip='4 MHz internal low-power RC'),
        external('hxtal', 'HXTAL', 0, 2, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass'),
        mux('pllsel', 'PLL source (PLLSEL)', 2, 1, 'RCU_PLLALL.PLLSEL',
            [('irc64m', 'IRC64MDIV', 'irc64mdiv', 0), ('lpirc4m', 'LPIRC4M', 'lpirc4m', 1 << 16), ('hxtal', 'HXTAL', 'hxtal', 2 << 16)]),
        span('pll0psc', 'PLL0 input divider (PLL0PSC)', 3, 1, 'pllsel', 'RCU_PLL0.PLL0PSC', 0, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL0 input 1-2 MHz (narrow VCO range) or 2-16 MHz (wide).'),
        span('pll0n', 'PLL0 VCO x n (PLL0N)', 4, 1, 'pll0psc', 'RCU_PLL0.PLL0N', 6, 9, 512, 'mul', offset=-1, min=100 * MHZ, max=850 * MHZ),
        span('pll0p', 'CK_PLL0P (PLL0P)', 5, 1, 'pll0n', 'RCU_PLL0.PLL0P', 16, 1, 128, 'div', offset=-1),
        span('pll0q', 'CK_PLL0Q (PLL0Q)', 5, 2, 'pll0n', 'RCU_PLLADDCTL.PLL0Q', 0, 1, 128, 'div', offset=-1, tooltip='Peripheral clock.'),
        span('pll0r', 'CK_PLL0R (PLL0R)', 5, 3, 'pll0n', 'RCU_PLL0.PLL0R', 24, 1, 128, 'div', offset=-1, tooltip='Peripheral clock.'),
        mux('sysclk', 'CK_SYS / core clock (SCS)', 6, 0, 'RCU_CFG0.SCS',
            [('irc64m', 'IRC64MDIV', 'irc64mdiv', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('lpirc4m', 'LPIRC4M', 'lpirc4m', 2), ('pll0p', 'PLL0P', 'pll0p', 3)],
            max=600 * MHZ, consumer=True),
    ] + buses(7, 300, 150, 300, lsb1=10, lsb2=13) + [
        factors('apb3', 'CK_APB3 (APB3PSC)', 8, 2, 'ahb', 'RCU_CFG0.APB3PSC', 27, APB, max=150 * MHZ, consumer=True),
        factors('apb4', 'CK_APB4 (APB4PSC)', 8, 3, 'ahb', 'RCU_CFG0.APB4PSC', 24, APB, max=150 * MHZ, consumer=True),
    ]
    next(n for n in nodes if n['id'] == 'ahb')['label'] = 'CK_AHB (AHBPSC)'
    derive = [{'field': 'RCU_PLLALL.PLL0RNG', 'cases': [{'when': 'f.pll0psc < 2000000', 'value': hexv(0)}, {'when': 'f.pll0psc < 4000000', 'value': hexv(1)},
                                                       {'when': 'f.pll0psc < 8000000', 'value': hexv(2)}], 'default': hexv(3)},
              {'field': 'RCU_PLLALL.PLL0VCOSEL', 'cases': [{'when': 'f.pll0psc < 2000000', 'value': hexv(4)}], 'default': hexv(0)}]
    return finish(graph('gd32h7xx', 'GD32H737/H757/H759/H75E clock tree', source_text('H73x_75x / GD32H75E', 'GD32H7xx'), ['^GD32H7[35]'], 'sysclk',
                        hxtal_input(4, 50, 25), nodes, settings=['RCU_CTL.HXTALBPS'], derive=derive,
                        constraints=[rule('f.pll0psc >= 2000000 || f.pll0n <= 500000000', 'With a PLL0 input below 2 MHz (narrow range) the VCO is limited to 500 MHz')]))


def c2x1():
    nodes = [
        fixed('irc48m', 'IRC48M 48 MHz', 0, 0, 48 * MHZ, tooltip='48 MHz internal RC'),
        factors('irc48mdiv', 'IRC48M divider (IRC48MDIV_SYS)', 1, 0, 'irc48m', 'RCU_CTL0.IRC48MDIV_SYS', 29, [(1 << n, n) for n in range(8)]),
        external('hxtal', 'HXTAL', 0, 1, en('RCU_CTL0.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass'),
        mux('sysclk', 'CK_SYS (SCS)', 2, 0, 'RCU_CFG0.SCS', [('irc48m', 'IRC48M', 'irc48mdiv', 0), ('hxtal', 'HXTAL', 'hxtal', 1)], max=48 * MHZ),
        factors('ahb', 'CK_AHB / core clock (AHBPSC)', 3, 0, 'sysclk', 'RCU_CFG0.AHBPSC', 4, AHB, max=48 * MHZ, consumer=True),
        factors('apb', 'CK_APB (APBPSC)', 4, 0, 'ahb', 'RCU_CFG0.APBPSC', 11, APB, max=48 * MHZ, consumer=True),
    ]
    return finish(graph('gd32c2x1', 'GD32C221/C231 clock tree', source_text('C2x1', 'GD32C2x1xx'), ['^GD32C2[23]1'], 'ahb', hxtal_input(4, 48), nodes,
                        settings=['RCU_CTL0.HXTALBPS']))


def vw55x():
    """PLLDIGN is a 10.21 fixed-point factor and the VCO always runs at 960 MHz: one option per reference frequency."""
    refs = [16, 19.2, 20, 24, 25, 26, 30, 32, 38.4, 40, 48, 52]
    options = [{'id': str(ref).replace('.', '_'), 'label': f'x{960 / ref:.4g} ({ref} MHz reference)', 'from': 'pllsel',
                'mul': 9600, 'div': int(ref * 10), 'set': {'RCU_PLLDIGCFG1.PLLDIGN': hexv(round(960 * (1 << 21) / ref))}} for ref in refs]
    nodes = [
        fixed('irc16m', 'IRC16M 16 MHz', 0, 0, 16 * MHZ, tooltip='16 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 1, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass. The Wi-Fi / BLE radio needs 40 MHz.'),
        mux('pllsel', 'PLLDIG source (PLLDIGSEL)', 1, 1, 'RCU_PLL.PLLDIGSEL', [('irc16m', 'IRC16M', 'irc16m', 0), ('hxtal', 'HXTAL', 'hxtal', 1 << 15)]),
        {'id': 'vco', 'label': 'PLLDIG VCO x n (PLLDIGN)', 'kind': 'multiplier', 'x': 2, 'y': 1, 'options': options, 'min': 959 * MHZ, 'max': 961 * MHZ,
         'tooltip': 'The VCO always runs at 960 MHz: select the factor for the reference frequency.'},
        factors('plldig', 'PLLDIG output (PLLDIGOSEL)', 3, 1, 'vco', 'RCU_PLLDIGCFG0.PLLDIGOSEL', 24, [(2, 3), (3, 2), (4, 1), (5, 0)],
                tooltip='480, 320, 240 or 192 MHz.'),
        span('pllsys', 'System clock divider (PLLDIGDIV_SYS)', 4, 1, 'plldig', 'RCU_PLLDIGCFG0.PLLDIGDIV_SYS', 26, 1, 64, 'div', offset=-1),
        mux('sysclk', 'CK_SYS (SCS)', 5, 0, 'RCU_CFG0.SCS',
            [('irc16m', 'IRC16M', 'irc16m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLLDIG', 'pllsys', 2)], max=160 * MHZ),
    ] + buses(6, 160, 80, 160, lsb1=10, lsb2=13)
    return finish(graph('gd32vw553', 'GD32VW553 clock tree', source_text('VW55x', 'GD32VW553xx'), ['^GD32VW55'], 'ahb', hxtal_input(19.2, 52, 40), nodes,
                        settings=['RCU_CTL.HXTALBPS']))


GRAPHS = [
    GD32VF103,
    vw55x(),
    classic('gd32f101', 'GD32F101', 'F10x', 'GD32F101xx', ['^GD32F101'], 56, 'hd', 32, hxtal=(4, 16)),
    classic('gd32f103', 'GD32F103', 'F10x', 'GD32F103xx', ['^GD32F103'], 108, 'hd', 32, hxtal=(4, 16), usb='USBDPSC'),
    classic('gd32f105', 'GD32F105/F107', 'F10x', 'GD32F105xx / GD32F107xx', ['^GD32F10[57]'], 108, 'cl', 32, hxtal=(3, 25), usb='USBFSPSC'),
    classic('gd32f20x', 'GD32F205/F207', 'F20x', 'GD32F205xx / GD32F207xx', ['^GD32F20[57]'], 120, 'cl', 32, usb='USBFSPSC'),
    classic('gd32f303', 'GD32F303', 'F30x', 'GD32F303xx', ['^GD32F303'], 120, 'hd', 63, irc48=True, usb='USBDPSC'),
    classic('gd32f305', 'GD32F305/F307', 'F30x', 'GD32F305xx / GD32F307xx', ['^GD32F30[57]'], 120, 'cl', 63, irc48=True, usb='USBFSPSC'),
    classic('gd32f403', 'GD32F403', 'F403', 'GD32F403xx', ['^GD32F403'], 168, 'cl', 63, irc48=True, usb='USBFSPSC'),
    classic('gd32a103', 'GD32A103', 'A10x', 'GD32A103xx', ['^GD32A103'], 120, 'cl', 31, irc48=True),
    classic('gd32e10x', 'GD32E103/E113/C103/C113', 'E10x / E11x / C10x / C11x', 'GD32E1x3xx / GD32C1x3xx', ['^GD32[EC]1[01]3'], 120, 'cl', 31,
            irc48=True, usb='USBFSPSC'),
    classic('gd32e503', 'GD32E503/E513/E515', 'E50x / E51x', 'GD32E503xx / GD32E513xx', ['^GD32E503', '^GD32E51[35]'], 180, 'hd', 64, pll_in=(2, 16),
            irc48=True, usb='USBDPSC'),
    classic('gd32e505', 'GD32E505/E507/E508/E517/E518, GD32A508', 'E50x / E51x / A508', 'GD32E505xx / GD32E507xx / GD32E508xx / GD32E51xxx / GD32A508xx',
            ['^GD32E50[578]', '^GD32E51[78]', '^GD32A508'], 180, 'cl', 64, pll_in=(2, 16), irc48=True, usb='USBHSPSC'),
    classic('gd32eprt', 'GD32EPRT', 'E50x', 'GD32EPRTxx', ['^GD32EPRT'], 180, 'cl', 64, pll_in=(2, 16), irc48=True, usb='USBDPSC'),
    classic('gd32f130', 'GD32F130', 'F1x0', 'GD32F130xx', ['^GD32F130'], 48, 'pd', 32, apb=(1, 1), ctl='RCU_CTL0', predv='HXTALPREDV'),
    classic('gd32f150', 'GD32F150', 'F1x0', 'GD32F150xx', ['^GD32F150'], 72, 'pd', 32, apb=(1, 1), ctl='RCU_CTL0', predv='HXTALPREDV', usb='USBDPSC'),
    classic('gd32f310', 'GD32F310', 'F3x0', 'GD32F310xx', ['^GD32F310'], 72, 'f3', 64, irc48=True, apb=(2, 2), ctl='RCU_CTL0', predv='PREDV'),
    classic('gd32f330', 'GD32F330', 'F3x0', 'GD32F330xx', ['^GD32F330'], 84, 'f3', 64, irc48=True, apb=(2, 2), ctl='RCU_CTL0', predv='PREDV'),
    classic('gd32f350', 'GD32F350/F355', 'F3x0', 'GD32F350xx', ['^GD32F35[05]'], 108, 'f3', 64, irc48=True, apb=(2, 2), ctl='RCU_CTL0', predv='PREDV'),
    classic('gd32f370', 'GD32F370', 'F3x0', 'GD32F370xx', ['^GD32F370'], 168, 'f3', 64, irc48=True, apb=(2, 2), ctl='RCU_CTL0', predv='PREDV'),
    classic('gd32e23x', 'GD32E225/E230/E231/E232/E235', 'E23x', 'GD32E23xxx', ['^GD32E23[0125]', '^GD32E225'], 72, 'pd', 32, apb=(1, 1),
            ctl='RCU_CTL0', predv='PREDV'),
    classic('gd32a50x', 'GD32A503/A513/E502', 'A50x / A513 / E502', 'GD32A503xx / GD32A513xx / GD32E502xx', ['^GD32A5[01]3', '^GD32E502'], 100, 'pd', 31,
            pll_in=(2, 16), hxtal=(2, 40), predv='PREDV', scal=8),
    l23x(),
    m53x(),
    f50x('gd32f502', 'GD32F502', ['^GD32F502'], 200),
    f50x('gd32f503', 'GD32F503', ['^GD32F503'], 252),
    f50x('gd32f505', 'GD32F505', ['^GD32F505'], 280),
    f4('gd32f405', 'GD32F405/F407', 'F4xx', 'GD32F405xx / GD32F407xx', ['^GD32F40[57]'], 168, vco_in=4),
    f4('gd32f425', 'GD32F425/F427/F450', 'F4xx', 'GD32F425xx / GD32F427xx / GD32F450xx', ['^GD32F42[57]', '^GD32F450'], 200, vco_in=4),
    f4('gd32f470', 'GD32F470, GD32A490', 'F4xx / A490', 'GD32F470xx / GD32A490xx', ['^GD32F470', '^GD32A490'], 240, vco_in=4),
    f4('gd32f527', 'GD32F527', 'F527', 'GD32F527xx', ['^GD32F527'], 200, vco=(100, 500)),
    f4('gd32w515', 'GD32W515', 'W51x', 'GD32W515xx', ['^GD32W515'], 180, vco=(64, 400), hxtal=(19.2, 52, 40), wifi=True, bypass=False),
    f4('gd32f5hc', 'GD32F5HC', 'W51x_F5HC', 'GD32F5HCxx', ['^GD32F5HC'], 200, vco=(64, 400), hxtal=(4, 40, 25), wifi=True),
    g5x3('gd32g553', 'GD32G553', ['^GD32G553[A-Z]{3}7'], 216),
    g5x3('gd32g533', 'GD32G533, GD32G553 grade 3', ['^GD32G533', '^GD32G553[A-Z]{3}3'], 170),
    h7xx(),
    c2x1(),
]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('GD32*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            problems.append(f'{mcu}: no graph')
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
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
        print(f'wrote {write_graph(item, "gigadevice/" + item["id"] + ".json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions checked, {len(problems)} problems')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
