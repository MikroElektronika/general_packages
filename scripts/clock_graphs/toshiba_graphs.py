"""Write the Toshiba TXZ+ / TXZ4 / TX04 / TX03 / TX00 clock graphs (clock_graphs/toshiba/*.json).

Hand-written from the TMPM3H, TMPM4K and TMPM4L reference manuals (Clock Control and Operation
Mode chapter) and the Toshiba DFPs (system_TMPM4*.c, SVD: TMPM4G, TMPM4GN/GQ/GR, TMPM4N, TMPM4K0-K4 xA / xB,
TMPM4KH, TMPM4KL-KQ, TMPM4M, TMPM4H) for the CGOSCCR/CGPLL0SEL/CGSYSCR fields the NECTO definitions expose and
the core SystemInit applies. The TX04 / TX03 / TX00 graphs (tx03(), tx00_nopll(), tx00_pll0()) use only the
PLLSET / PLL0SET constants of the Toshiba system files (Keil TMPM0 / TMPM3 / TMPM4 DFPs, Toshiba GitHub CMSIS). fPLL = fpllref x PLL0SETIM / PLL0SELD (PLL0SELFM is kept 0); PLL0SELFOSC and
PLL0SELCORR follow the PLL reference frequency: PLL0SELCORR as the DFP constants (TXZ+4E TMPM4L xA / TMPM4V: Fosc / 333 kHz,
the others Fosc / 450 kHz); PLL0SELFOSC in reference ranges, except the first generation TXZ4 DFPs (TMPM4G6-9,
TMPM4K0-4 xA, TMPM4KL-KQ) that use 1 up to 10 MHz and 3 above. FOSC_KHZ_VALUE is fc (before the clock gear).
Speed grades come from the NECTO database max_speed of each part.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/toshiba_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's fc equals the definition's clock for each MCU)
"""

import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, rule

# PLL0SELFOSC: upper bound of each reference range (MHz) -> code.
FOSC_RANGES = [(7, 0), (8, 1), (10, 2), (12, 3), (15, 4), (19, 5), (24, 6)]
# First generation TXZ4 DFPs (TMPM4G6-9, TMPM4K0-4 xA, TMPM4KL-KQ): 1 up to 10 MHz, 3 above.
FOSC_TXZ4 = [(10, 1), (24, 3)]
# PLL0SELCORR of the Toshiba DFP system_*.c constants (TXZ4 / TXZ4A+ / TXZ+4A / M4H): Fosc / 450 kHz rounded up.
CORR_TXZ4 = {6: 14, 8: 18, 10: 23, 12: 27, 16: 36, 20: 45, 24: 54}
# PLL0SELCORR of the TXZ+4E DFPs (system_TMPM4Vx.c / system_TMPM4LxA.c): Fosc / 333 kHz.
TXZ4E_CORR = {6: 18, 8: 24, 10: 30, 12: 36}


def corr(*mhz):
    return {m: CORR_TXZ4[m] for m in mhz}


def toshiba(graph_id, title, source, devices, fc_max, corrections, xtal_max, pllref=False, mcksel=False, variants=(),
            fosc=FOSC_RANGES):
    """corrections: PLL reference MHz -> PLL0SELCORR code (only these references are supported)."""
    ref = 'pllref' if pllref else 'fosc'
    nodes = [
        fixed('ihosc1', 'IHOSC1 10 MHz', 0, 0, 10 * MHZ, en('SYSTEM_CGOSCCR.IHOSC1EN', 1, auto='on')),
        external('ehosc', 'EHOSC', 0, 1, None, tooltip=f'External crystal (EHOSC) or clock (EHCLKIN), 6-{xtal_max // MHZ} MHz.'),
        {'id': 'fosc', 'label': 'fosc (OSCSEL)', 'kind': 'mux', 'x': 1, 'y': 0,
         'options': [{'id': 'ihosc1', 'label': 'IHOSC1', 'from': 'ihosc1', 'set': {'SYSTEM_CGOSCCR.OSCSEL': hexv(0)}},
                     {'id': 'ehosc', 'label': 'EHOSC crystal', 'from': 'ehosc',
                      'set': {'SYSTEM_CGOSCCR.OSCSEL': hexv(1 << 8), 'SYSTEM_CGOSCCR.EOSCEN': hexv(1 << 1)}},
                     {'id': 'ehclkin', 'label': 'EHCLKIN clock input', 'from': 'ehosc',
                      'set': {'SYSTEM_CGOSCCR.OSCSEL': hexv(1 << 8), 'SYSTEM_CGOSCCR.EOSCEN': hexv(2 << 1)}}]},
    ]
    del nodes[1]['enable']
    if pllref:
        nodes.append(factors('pllref', 'PLL reference (PLLREFSEL)', 2, 1, 'fosc', 'SYSTEM_CGSYSCR.PLLREFSEL', 3,
                             [(1, 0), (2, 1), (3, 2), (4, 3)]))
    nodes += [
        {'id': 'pllmul', 'label': 'PLL xN (PLL0SETIM)', 'kind': 'multiplier', 'x': 3, 'y': 1,
         'enable': en('SYSTEM_CGPLL0SEL.PLL0ON', 1),
         'options': [{'id': str(n), 'label': f'x{n}', 'from': ref, 'mul': n,
                      'set': {'SYSTEM_CGPLL0SEL.PLL0SETIM': hexv(n << 8), 'SYSTEM_CGPLL0SEL.PLL0SELFM': hexv(0)}}
                     for n in range(1, 256)]},
        factors('pll', 'PLL /D (PLL0SELD)', 4, 1, 'pllmul', 'SYSTEM_CGPLL0SEL.PLL0SELD', 20, [(2, 1), (4, 2), (8, 3)]),
        mux('fc', 'fc (PLL0SEL)', 5, 0, 'SYSTEM_CGPLL0SEL.PLL0SEL', [('fosc', 'fosc (no PLL)', 'fosc', 0), ('pll', 'PLL', 'pll', 1 << 1)],
            max=fc_max, consumer=True),
        factors('fsys', 'fsys (GEAR)', 6, 0, 'fc', 'SYSTEM_CGSYSCR.GEAR', 0, [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)], consumer=True),
        factors('ft0', 'Peripheral prescaler (PRCK)', 6, 2, 'fc', 'SYSTEM_CGSYSCR.PRCK', 8, [(1 << n, n) for n in range(10)]),
    ]
    if mcksel:
        nodes.append(factors('fsysm', 'fsysm (MCKSEL)', 7, 0, 'fsys', 'SYSTEM_CGSYSCR.MCKSEL', 6, [(1, 0), (2, 1), (4, 2)], consumer=True))
    references = ' || '.join(f'f.{ref} == {mhz * MHZ}' for mhz in corrections)
    derive = [
        {'field': 'SYSTEM_CGPLL0SEL.PLL0SELFOSC',
         'cases': [{'when': f'f.{ref} <= {limit * MHZ}', 'value': hexv(code << 22)} for limit, code in fosc],
         'default': hexv(fosc[-1][1] << 22)},
        {'field': 'SYSTEM_CGPLL0SEL.PLL0SELCORR',
         'cases': [{'when': f'f.{ref} == {mhz * MHZ}', 'value': hexv(code << 25)} for mhz, code in corrections.items()],
         'default': hexv(next(iter(corrections.values())) << 25)},
    ]
    constraints = [rule(f"sel.fc != 'pll' || {references}",
                        f'The PLL reference must be {", ".join(str(m) for m in corrections)} MHz (PLL0SELCORR values).')]
    result = graph(graph_id, title, source, devices, 'fc',
                   {'ehosc': {'label': 'EHOSC frequency', 'default': 10 * MHZ, 'min': 6 * MHZ, 'max': xtal_max}}, nodes,
                   settings=['SYSTEM_CGOSCCR.IHOSC2EN'], derive=derive, constraints=constraints, variants=list(variants))
    result['vendor'] = 'Toshiba'
    return result


def tx03(graph_id, title, source, devices, fc_max, xtal, plls, internal=True, gear16=True, variants=(),
         oscsel=1 << 17, pllon=('SYSTEM_CGOSCCR.PLLON', 1 << 2), pllsel=1):
    """TX03 (Cortex-M3) CG: fosc = internal 10 MHz oscillator or the external oscillator (CGOSCCR<OSCSEL>),
    fc = fosc or fPLL (CGOSCCR<PLLON>, CGPLLSEL<PLLSEL>), fsys = fc / GEAR. plls: (option id, mul, div, PLLSET constant
    or None for the fixed x4 PLL, crystal MHz the constant is for or None)."""
    nodes = [external('ehosc', 'External oscillator', 0, 1, None,
                      tooltip='Crystal on X1/X2; the PLL constants of the Toshiba system files are for the MHz listed.')]
    del nodes[0]['enable']
    if internal:
        nodes.insert(0, fixed('ihosc', 'Internal oscillator 10 MHz', 0, 0, 10 * MHZ))
        nodes.append(mux('fosc', 'fosc (OSCSEL)', 1, 0, 'SYSTEM_CGOSCCR.OSCSEL',
                         [('ihosc', 'Internal 10 MHz', 'ihosc', 0), ('ehosc', 'External oscillator', 'ehosc', oscsel)]))
    else:
        nodes.append({'id': 'fosc', 'label': 'fosc', 'kind': 'mux', 'x': 1, 'y': 0,
                      'options': [{'id': 'ehosc', 'label': 'External oscillator', 'from': 'ehosc'}]})
    options = []
    for oid, mul, div, const, refs in plls:
        mult = f'x{mul}' if div == 1 else f'x{mul}/{div}'
        option = {'id': oid, 'label': mult + (f' ({" / ".join(str(r) for r in refs)} MHz)' if refs else ''),
                  'from': 'fosc', 'mul': mul}
        if div != 1:
            option['div'] = div
        if const is not None:
            option['set'] = {'SYSTEM_CGPLLSEL.PLLSET': hexv(const)}
        options.append(option)
    nodes += [
        {'id': 'pll', 'label': 'PLL (PLLSET)', 'kind': 'multiplier', 'x': 2, 'y': 1,
         'enable': en(*pllon), 'options': options},
        mux('fc', 'fc (PLLSEL)', 3, 0, 'SYSTEM_CGPLLSEL.PLLSEL', [('fosc', 'fosc (no PLL)', 'fosc', 0), ('pll', 'fPLL', 'pll', pllsel)],
            max=fc_max, consumer=True),
        factors('fsys', 'fsys (GEAR)', 4, 0, 'fc', 'SYSTEM_CGSYSCR.GEAR', 0,
                [(1, 0), (2, 4), (4, 5), (8, 6)] + ([(16, 7)] if gear16 else []), consumer=True),
    ]
    constraints = []
    if internal:
        constraints.append(rule("sel.fc != 'pll' || sel.fosc == 'ehosc'",
                                'The PLL runs from the external oscillator (Toshiba system files).'))
    for oid, mul, div, const, refs in plls:
        if refs:
            constraints.append(rule(f"sel.fc != 'pll' || sel.pll != '{oid}' || " +
                                    ' || '.join(f'f.fosc == {r * MHZ}' for r in refs),
                                    f'PLLSET {oid} is the Toshiba constant for a {" / ".join(str(r) for r in refs)} MHz oscillator.'))
    result = graph(graph_id, title, source, devices, 'fc',
                   {'ehosc': {'label': 'External oscillator frequency', 'default': xtal * MHZ, 'min': 8 * MHZ,
                              'max': 20 * MHZ}}, nodes, settings=['SYSTEM_CGOSCCR.OSCCRRSV'],
                   constraints=constraints, variants=list(variants))
    result['vendor'] = 'Toshiba'
    return result


def tx03_ihosc(graph_id, title, source, devices, ihosc_hz, fc_max):
    """TX03 without PLL (TMPM390 / 395): fc = fosc = internal high-speed oscillator, fsys = fc / GEAR."""
    nodes = [
        fixed('ihosc', f'Internal oscillator {ihosc_hz / MHZ:g} MHz', 0, 0, ihosc_hz),
        mux('fc', 'fc (OSCSEL)', 1, 0, 'SYSTEM_CGOSCCR.OSCSEL', [('ihosc', 'Internal oscillator', 'ihosc', 0)],
            max=fc_max, consumer=True),
        factors('fsys', 'fsys (GEAR)', 2, 0, 'fc', 'SYSTEM_CGSYSCR.GEAR', 0, [(1, 0), (2, 4), (4, 5), (8, 6)],
                consumer=True),
    ]
    result = graph(graph_id, title, source, devices, 'fc', {}, nodes)
    result['vendor'] = 'Toshiba'
    return result


def tx00_nopll(graph_id, title, source, devices, fc_max, xtal):
    """TX00 without PLL (TMPM061): fc = fosc = internal 10 MHz or the external oscillator, fsys = fc / GEAR."""
    ehosc = external('ehosc', 'External oscillator', 0, 1, None, tooltip=f'Crystal on X1/X2, 8-{fc_max // MHZ} MHz.')
    del ehosc['enable']
    nodes = [
        fixed('ihosc', 'Internal oscillator 10 MHz', 0, 0, 10 * MHZ), ehosc,
        mux('fc', 'fc (OSCSEL)', 1, 0, 'SYSTEM_CGOSCCR.OSCSEL',
            [('ihosc', 'Internal 10 MHz', 'ihosc', 0), ('ehosc', 'External oscillator', 'ehosc', 1 << 17)],
            max=fc_max, consumer=True),
        factors('fsys', 'fsys (GEAR)', 2, 0, 'fc', 'SYSTEM_CGSYSCR.GEAR', 0, [(1, 0), (2, 4), (4, 5), (8, 6), (16, 7)],
                consumer=True),
    ]
    result = graph(graph_id, title, source, devices, 'fc',
                   {'ehosc': {'label': 'External oscillator frequency', 'default': xtal * MHZ, 'min': 8 * MHZ,
                              'max': fc_max}}, nodes, settings=['SYSTEM_CGOSCCR.OSCCRRSV'])
    result['vendor'] = 'Toshiba'
    return result


def tx00_pll0(graph_id, title, source, devices, fc_max, xtal, plls):
    """TMPM066-068: fosc = IHOSC 10 MHz or EHOSC (CGOSCCR<OSCSEL, EOSCEN>), fc = fosc or fPLL / 4
    (CGPLL0SEL<PLL0ON, PLL0SEL, PLL0SET>), fsys = fc / GEAR (0-4). plls: (option id, mul, PLL0SET, crystal MHz)."""
    ehosc = external('ehosc', 'EHOSC', 0, 1, None, tooltip='Crystal on X1/X2; PLL0SET constants for the MHz listed.')
    del ehosc['enable']
    nodes = [
        fixed('ihosc', 'IHOSC 10 MHz', 0, 0, 10 * MHZ), ehosc,
        {'id': 'fosc', 'label': 'fosc (OSCSEL)', 'kind': 'mux', 'x': 1, 'y': 0,
         'options': [{'id': 'ihosc', 'label': 'IHOSC', 'from': 'ihosc', 'set': {'SYSTEM_CGOSCCR.OSCSEL': hexv(0)}},
                     {'id': 'ehosc', 'label': 'EHOSC crystal', 'from': 'ehosc',
                      'set': {'SYSTEM_CGOSCCR.OSCSEL': hexv(1 << 8), 'SYSTEM_CGOSCCR.EOSCEN': hexv(1 << 1)}}]},
        {'id': 'pll', 'label': 'PLL (PLL0SET) / 4', 'kind': 'multiplier', 'x': 2, 'y': 1,
         'enable': en('SYSTEM_CGPLL0SEL.PLL0ON', 1),
         'options': [{'id': oid, 'label': f'x{mul} / 4 ({" / ".join(str(r) for r in refs)} MHz)', 'from': 'fosc',
                      'mul': mul, 'div': 4, 'set': {'SYSTEM_CGPLL0SEL.PLL0SET': hexv(const)}}
                     for oid, mul, const, refs in plls]},
        mux('fc', 'fc (PLL0SEL)', 3, 0, 'SYSTEM_CGPLL0SEL.PLL0SEL', [('fosc', 'fosc (no PLL)', 'fosc', 0),
                                                                    ('pll', 'fPLL / 4', 'pll', 1 << 1)],
            max=fc_max, consumer=True),
        factors('fsys', 'fsys (GEAR)', 4, 0, 'fc', 'SYSTEM_CGSYSCR.GEAR', 0, [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)],
                consumer=True),
    ]
    constraints = [rule("sel.fc != 'pll' || sel.fosc == 'ehosc'", 'The PLL runs from the external oscillator (Toshiba system file).')]
    for oid, mul, const, refs in plls:
        constraints.append(rule(f"sel.fc != 'pll' || sel.pll != '{oid}' || " +
                                ' || '.join(f'f.fosc == {r * MHZ}' for r in refs),
                                f'PLL0SET {oid} is the Toshiba constant for a {" / ".join(str(r) for r in refs)} MHz oscillator.'))
    result = graph(graph_id, title, source, devices, 'fc',
                   {'ehosc': {'label': 'EHOSC frequency', 'default': xtal * MHZ, 'min': 8 * MHZ, 'max': 16 * MHZ}},
                   nodes, settings=['SYSTEM_CGOSCCR.EOSCEN'], constraints=constraints)
    result['vendor'] = 'Toshiba'
    return result


TX03 = 'Toshiba CMSIS system files (system_TMPM3xx.c, Toshiba GitHub / TX03 DFPs) and the TX03 reference manuals, CG'
TX04 = 'Keil TMPM4 DFP (Toshiba system_TMPM4xx.c, SVD) and the TMPM4xx datasheets, CG'
TX00 = 'Keil TMPM0 DFP (Toshiba system_TMPM0xx.c, SVD) and the TMPM0xx datasheets, CG'
M46 = 'Keil TMPM4 DFP (system_TMPM461.c / 462.c) and the TMPM461 / 462 datasheet PLLSET table, CG'
TX03_M36B = ('Toshiba system_TMPM36B.c (Keil TMPM3 DFP; TMPM36BFY PLLSET constants), IAR Embedded Workbench '
             'TMPM36BF10-SK example (TMPM36BF10 PLLSET constants) and the TMPM36B datasheets, CG')

GRAPHS = [
    toshiba('tmpm3h', 'TMPM3H clock tree', 'TMPM3H group reference manuals, Clock Control (CG)', ['^TMPM3H'], 120 * MHZ,
            {6: 14, 8: 18, 10: 23, 12: 27}, 24 * MHZ, variants=[
                {'devices': ['^TMPM3H[0-6]'], 'limits': {'fc': {'max': 40 * MHZ}}},
                {'devices': ['^TMPM3H[L-Q]F(?!10B|[DYZ][AB])'], 'limits': {'fc': {'max': 80 * MHZ}}},
            ]),
    toshiba('tmpm4k', 'TMPM4KL / KM / KN (xA) clock tree', 'TMPM4K group reference manuals, Clock Control (CG); '
            'Toshiba TXZplus4A-M4K2 DFP (system_TMPM4KyA.c)', [r'^TMPM4K[LMN]F(\w|10)A'], 160 * MHZ,
            corr(6, 8, 10, 12), 12 * MHZ, mcksel=True),
    toshiba('tmpm4kb', 'TMPM4K0-K4 (xB), TMPM4KH clock tree', 'Toshiba TXZ4Aplus-M4K1 DFP (system_TMPM4KxB.c, SVD)',
            [r'^TMPM4K[0-4]F\wB', '^TMPM4KH'], 120 * MHZ, corr(6, 8, 10, 12, 24), 24 * MHZ),
    toshiba('tmpm4ka', 'TMPM4K0-K4 (xA) clock tree', 'Toshiba TXZ4-M4K1 DFP (system_TMPM4KxA.c, SVD)',
            [r'^TMPM4K[0-4]F\wA'], 80 * MHZ, corr(6, 8, 10, 12), 12 * MHZ, fosc=FOSC_TXZ4),
    toshiba('tmpm4ky', 'TMPM4KL / KM / KN / KP / KQ clock tree', 'Toshiba TXZ4-M4K2 DFP (system_TMPM4Ky.c, SVD)',
            [r'^TMPM4K[L-Q]F(?!\wA|\w\wA)'], 160 * MHZ, corr(6, 8, 10, 12), 12 * MHZ, mcksel=True, fosc=FOSC_TXZ4),
    toshiba('tmpm4g', 'TMPM4G6 / G7 / G8 / G9 clock tree', 'Toshiba TXZ4-M4G DFP (system_TMPM4Gx.c, SVD)',
            ['^TMPM4G[6-9]'], 160 * MHZ, corr(8, 10, 12, 16, 20), 20 * MHZ, mcksel=True, fosc=FOSC_TXZ4),
    toshiba('tmpm4gn', 'TMPM4GN / GQ / GR, TMPM4N clock tree', 'Toshiba TXZ4Aplus-M4G1 / M4N1 DFPs (system_TMPM4Gx.c, '
            'system_TMPM4Nx.c, SVD)', ['^TMPM4G[NQR]', '^TMPM4N'], 200 * MHZ, corr(8, 10, 12, 16, 24), 24 * MHZ,
            mcksel=True),
    toshiba('tmpm4m', 'TMPM4ML / MM / MN clock tree', 'Toshiba TXZplus4A-M4M1 DFP (system_TMPM4MxA.c, SVD)',
            ['^TMPM4M'], 160 * MHZ, corr(6, 8, 10, 12, 24), 24 * MHZ, mcksel=True),
    toshiba('tmpm4h', 'TMPM4H clock tree', 'Toshiba TXZplus4E-M4H DFP (system_TMPM4Hx.c, SVD)', ['^TMPM4H'], 120 * MHZ,
            corr(6, 8, 10, 12, 24), 24 * MHZ),
    toshiba('tmpm4l', 'TMPM4L (xA) clock tree', 'TMPM4L group reference manual, Clock Control (CG); PLL0SELCORR as the '
            'Toshiba TXZ+4E DFP constants (Fosc / 333 kHz)', [r'^TMPM4L\dF\wA'], 80 * MHZ, TXZ4E_CORR, 12 * MHZ,
            pllref=True),
    toshiba('tmpm4l1', 'TMPM4L1 / L2 (non-A) clock tree', 'Toshiba TXZ4-M4L1 DFP (system_TMPM4Lx.c, SVD)',
            [r'^TMPM4L\dF\w[^A]'], 80 * MHZ, corr(6, 8, 10, 12), 12 * MHZ, fosc=FOSC_TXZ4),
    toshiba('tmpm4v', 'TMPM4V1 / V2 / V4 clock tree', 'Toshiba TXZplus4E-M4V DFP (system_TMPM4Vx.c, SVD)', ['^TMPM4V'],
            80 * MHZ, TXZ4E_CORR, 12 * MHZ, pllref=True),
    toshiba('tmpm471', 'TMPM471 clock tree', 'Toshiba TX04-M471 DFP (system_TMPM471F10.c, SVD); fc limited to 120 MHz '
            '(above it the code flash needs FCACCR = 6 clocks, set from RAM)', ['^TMPM471'], 120 * MHZ,
            corr(6, 8, 10, 12, 24), 24 * MHZ, mcksel=True),
    tx03('tmpm440', 'TMPM440 clock tree', TX04, ['^TMPM440'], 100 * MHZ, 10, [('x10', 10, 1, 0xE89A, (10,))]),
    tx03('tmpm47x', 'TMPM470 / 475 clock tree', TX04, ['^TMPM47[05]'], 120 * MHZ, 10,
         [('x12', 12, 1, 0xB35C, (10,)), ('x10', 10, 1, 0xB24C, (10,)), ('x8', 8, 1, 0xB23C, (10,))]),
    tx03('tmpm46x', 'TMPM461 / 462 clock tree', M46, ['^TMPM46[12]'], 120 * MHZ, 10,
         [('x12', 12, 1, 0xD25C, (8, 10)), ('x10', 10, 1, 0xD44C, (8, 10, 12)), ('x8', 8, 1, 0xD23E, (8,)),
          ('x6', 6, 1, 0xD22E, (8, 10)), ('x5', 5, 1, 0xD426, (10,)), ('x4', 4, 1, 0xD41E, (8, 10, 12, 16))],
         oscsel=1 << 8, pllon=('SYSTEM_CGPLLSEL.PLLON', 1 << 16), pllsel=1 << 17),
    tx03('tmpm46b', 'TMPM46B clock tree', TX04, ['^TMPM46B'], 120 * MHZ, 10,
         [('x12', 12, 1, 0xD25C, (8, 10)), ('x10', 10, 1, 0xD44C, (8, 10, 12)), ('x8', 8, 1, 0xD43C, (10, 12)),
          ('x6', 6, 1, 0xD22E, (8, 10)), ('x5', 5, 1, 0xD426, (8, 10, 12)), ('x4', 4, 1, 0xD41E, (8, 10, 12, 16))],
         oscsel=1 << 8, pllon=('SYSTEM_CGPLLSEL.PLLON', 1 << 16), pllsel=1 << 17),
    tx03('tmpm03', 'TMPM036 / 037 clock tree', TX00, ['^TMPM03[67]'], 20 * MHZ, 10, [('x2', 2, 1, 0xC13E, (8, 10))]),
    tx00_nopll('tmpm061', 'TMPM061 clock tree', TX00, ['^TMPM061'], 16 * MHZ, 16),
    tx00_pll0('tmpm06x', 'TMPM066 / 067 / 068 clock tree', TX00 + '; fc = fPLL / 4', ['^TMPM06[678]'], 24 * MHZ, 16,
              [('x6', 6, 0xC6050000, (16,)), ('x8', 8, 0xC6070000, (10, 12)), ('x12', 12, 0xC60B0000, (8,))]),
    tx03('tmpm07', 'TMPM072 / 073 / 074 clock tree', TX00 + '; the x4 PLLSET constant from the system file only',
         ['^TMPM07[234]'], 40 * MHZ, 10, [('x4', 4, 1, 0xC23C, (10,))]),
    tx03('tmpm33', 'TMPM330 / 332 / 333 clock tree', TX03, ['^TMPM33[023]'], 40 * MHZ, 10, [('x4', 4, 1, None, None)],
         internal=False, gear16=False),
    tx03('tmpm341', 'TMPM341 / 342 clock tree', TX03, ['^TMPM34[12]'], 54 * MHZ, 10,
         [('x4', 16, 4, 0x607A, (10,)), ('x2', 8, 4, 0x503A, (10,))],
         variants=[{'devices': ['^TMPM342'], 'limits': {'fc': {'max': 40 * MHZ}}}]),
    tx03('tmpm344', 'TMPM343 / 344 clock tree', TX03, ['^TMPM34[34]'], 55 * MHZ, 10,
         [('x22_4', 22, 4, 0xD4AA, (10,)), ('x20_4', 20, 4, 0xD49A, (8, 10)), ('x16_4', 16, 4, 0xB47A, (8, 10)),
          ('x10_4', 10, 4, 0xD44C, (8, 10)), ('x8_4', 8, 4, 0xB43C, (8, 10)), ('h10_4', 10, 4, 0x524A, (16, 20)),
          ('h8_4', 8, 4, 0x743A, (16, 20))],
         variants=[{'devices': ['^TMPM343'], 'limits': {'fc': {'max': 50 * MHZ}}}]),
    tx03('tmpm361', 'TMPM361 - 364 clock tree', TX03, ['^TMPM36[1-4]'], 64 * MHZ, 8,
         [('x8', 8, 1, 0xA13E, (8, 10)), ('x4', 4, 1, 0x721E, (8, 10))], internal=False, gear16=False),
    tx03('tmpm365', 'TMPM365 / 366 clock tree', TX03, ['^TMPM36[56]'], 48 * MHZ, 12,
         [('x4', 8, 2, 0x703C, (12,)), ('x3', 6, 2, 0x702C, (12,))]),
    tx03('tmpm369', 'TMPM367 / 368 / 369 clock tree', TX03, ['^TMPM36[789]'], 80 * MHZ, 10,
         [('x8_10', 8, 1, 0xE53C, (10,)), ('x10_8', 10, 1, 0xB3C4, (8,)), ('x6_8', 6, 1, 0xB22E, (8,)),
          ('x6_12', 6, 1, 0xC52C, (12,)), ('x4_12', 4, 1, 0xB41E, (12,)), ('x5_16', 5, 1, 0x7524, (16,)),
          ('x3_16', 3, 1, 0xE416, (16,))]),
    tx03('tmpm36bf10', 'TMPM36BF10 clock tree', TX03_M36B, ['^TMPM36BF10'], 64 * MHZ, 8,
         [('x8_8', 8, 1, 0xF13E, (8,)), ('x6', 6, 1, 0xF02E, (8, 10)), ('x4_10', 4, 1, 0xF01E, (10,)),
          ('x5_12', 5, 1, 0xF326, (12,)), ('x4', 4, 1, 0xF21E, (12, 16)), ('x3_16', 3, 1, 0xE216, (16,))]),
    tx03('tmpm36bfy', 'TMPM36BFY clock tree', TX03_M36B, ['^TMPM36BFY'], 80 * MHZ, 10,
         [('x8_10', 8, 1, 0xE23C, (10,)), ('x10_8', 10, 1, 0xE34C, (8,)), ('x6_8', 6, 1, 0xE22E, (8,)),
          ('x6_12', 6, 1, 0xC32A, (12,)), ('x4_12', 4, 1, 0xC21E, (12,)), ('x5_16', 5, 1, 0xE524, (16,)),
          ('x3_16', 3, 1, 0xD516, (16,))]),
    tx03_ihosc('tmpm39', 'TMPM390 / 395 clock tree', 'Toshiba system_TMPM390.c / system_TMPM395.c (Keil TMPM3 DFP): '
               'internal high-speed oscillator about 9.91 MHz, no PLL; the external oscillator is not used', ['^TMPM39[05]'],
               9910000, 20 * MHZ),
    tx03('tmpm370', 'TMPM370 / 372 / 373 / 374 / 376 clock tree', TX03, ['^TMPM37[0-46]'], 80 * MHZ, 10,
         [('x8', 8, 1, 0xA13E, (10,))]),
    tx03('tmpm375', 'TMPM375 clock tree', TX03, ['^TMPM375'], 40 * MHZ, 10, [('x4', 4, 1, 0xD01E, (10,))]),
    tx03('tmpm3u0', 'TMPM37A, TMPM3U0 clock tree', TX03, ['^TMPM37A', '^TMPM3U0'], 40 * MHZ, 10,
         [('x4', 4, 1, 0xD21E, (10,))]),
    tx03('tmpm38', 'TMPM380 / 381 / 383 / 384, TMPM3U6, TMPM3V clock tree', TX03, ['^TMPM38', '^TMPM3U6', '^TMPM3V'],
         40 * MHZ, 10, [('x4', 4, 1, 0x721E, (10,))]),
]


def check_definitions(def_dir):
    """Every TMPM def with config_registers: exactly one graph, all graph fields present, graph fc == clock."""
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('TMPM*.json')):
        mcu = path.stem
        data = json.loads(path.read_text())
        if not data.get('config_registers'):
            continue
        hits = [g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])]
        if len(hits) != 1:
            problems.append(f'{mcu}: matched by {[g["id"] for g in hits]}')
            continue
        item = hits[0]
        values = definition_values(data)
        fields = {k for n in item['nodes'] for o in n.get('options', []) for k in o.get('set', {})}
        missing = sorted(f for f in fields if f not in values)
        if missing:
            problems.append(f'{mcu}: graph {item["id"]} fields not in the definition: {missing}')
            continue
        hz = evaluate(item, values)
        if int(hz // 1000) != int(round(float(data['clock']) * 1000)):
            problems.append(f'{mcu}: graph {item["id"]} gives {hz / 1e6:.4f} MHz, definition clock {data["clock"]}')
        checked += 1
    return checked, problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--defs', help='core_packages ARM/gcc_clang/def: also check every Toshiba definition')
    args = parser.parse_args()
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"toshiba/{item["id"]}.json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
