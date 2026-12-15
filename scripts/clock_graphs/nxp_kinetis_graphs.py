"""Write the NXP Kinetis MCG clock graphs (clock_graphs/nxp_kinetis/*.json).

Hand-written from the Kinetis K20/K60, K22F/K64F, K65/K66, K80/K82, KV4x and KV5x reference manuals
(MCG, OSC and SIM chapters) for the families whose core systemInit applies the MCG registers
(system_nxp_mk*.c). MCG_MODE is a NECTO pseudo-register that tells systemInit which mode sequence to
run (FEI/FEE/FBI/FBE/PEE); the graph derives it from the chosen MCGOUTCLK source.
The KE0x (ICS), SCG and Job G graphs (JOBG_GRAPHS: MCG_Lite, MCG FEI and IRC48M FEE / PEE, internal sources only)
follow the init_clock.c files generated for those MCUs; their device lists are exact MCU names and they come first.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_kinetis_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
"""

import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, rule, span

PRDIV = 'MCG_C5.PRDIV0|MCG_C5.PRDIV'
VDIV = 'MCG_C6.VDIV0|MCG_C6.VDIV'
PLLCLKEN = 'MCG_C5.PLLCLKEN0|MCG_C5.PLLCLKEN'
FRDIV_LOW = [1, 2, 4, 8, 16, 32, 64, 128]            # 32 kHz oscillator (RANGE 0 or OSCSEL = RTC)
FRDIV_HIGH = [32, 64, 128, 256, 512, 1024, 1280, 1536]  # MHz oscillators
MCG_MODES = {'FEI': 0, 'FBI': 1, 'FEE': 3, 'FBE': 4, 'PEE': 7}


def kinetis(graph_id, title, source, devices, pll, limits, oscsel=True, irc48m=True, variants=()):
    """pll: ('a', ...) PRDIV0 1-25 x VDIV0 24-55; ('b', ...) PRDIV 1-8 x VDIV 16-47, VCO / 2.
    limits: core, bus, flexbus, flash maxima in Hz."""
    kind, ref_min, ref_max, out_min, out_max = pll
    core_max, bus_max, flexbus_max, flash_max = limits
    eref = 'oscsel' if oscsel else 'osc0'
    nodes = [
        external('osc0', 'OSC0', 0, 0, None, tooltip='System oscillator (crystal or external clock, 3-32 MHz).'),
        fixed('irc_slow', 'Slow IRC 32.768 kHz', 0, 4, 32768),
        fixed('irc_fast', 'Fast IRC 4 MHz', 0, 5, 4 * MHZ),
        factors('fcrdiv', 'FCRDIV', 1, 5, 'irc_fast', 'MCG_SC.FCRDIV', 1, [(1 << n, n) for n in range(8)]),
        mux('mcgirclk', 'MCGIRCLK', 2, 4, 'MCG_C2.IRCS', [('slow', 'Slow IRC', 'irc_slow', 0), ('fast', 'Fast IRC', 'fcrdiv', 1)]),
    ]
    del nodes[0]['enable']
    if oscsel:
        nodes.append(fixed('rtc32k', 'RTC oscillator 32.768 kHz', 0, 1, 32768))
        choices = [('osc0', 'OSC0', 'osc0', 0), ('rtc', 'RTC 32 kHz', 'rtc32k', 1)]
        if irc48m:
            nodes.append(fixed('irc48m', 'IRC48M 48 MHz', 0, 2, 48 * MHZ))
            choices.append(('irc48m', 'IRC48M', 'irc48m', 2))
        nodes.append(mux('oscsel', 'External reference (OSCSEL)', 1, 1, 'MCG_C7.OSCSEL', choices))
    # FLL reference: slow IRC, or the external reference divided by FRDIV (factor depends on the source).
    frdiv_options = []
    for code in range(8):
        for scale, table, condition in (('low', FRDIV_LOW, "sel.oscsel == 'rtc'"), ('high', FRDIV_HIGH, "sel.oscsel != 'rtc'")):
            if not oscsel and scale == 'low':
                continue
            option = {'id': f'{scale}{code}', 'label': f'/{table[code]}', 'from': eref, 'div': table[code],
                      'set': {'MCG_C1.FRDIV': hexv(code << 3)}}
            if oscsel:
                option['when'] = condition
            frdiv_options.append(option)
    nodes += [
        {'id': 'frdiv', 'label': 'FRDIV', 'kind': 'divider', 'x': 2, 'y': 2, 'options': frdiv_options},
        mux('fllref', 'FLL reference', 3, 3, 'MCG_C1.IREFS', [('irc', 'Slow IRC', 'irc_slow', 1 << 2), ('ext', 'External / FRDIV', 'frdiv', 0)],
            min=31250, max=39063, tooltip='FLL reference: 31.25-39.0625 kHz.'),
        {'id': 'fll', 'label': 'FLL (DRS, DMX32)', 'kind': 'multiplier', 'x': 4, 'y': 3,
         'options': [{'id': str(factor), 'label': f'x{factor}', 'from': 'fllref', 'mul': factor,
                      'set': {'MCG_C4.DRST_DRS': hexv(drs << 5), 'MCG_C4.DMX32': hexv(dmx << 7)}}
                     for factor, drs, dmx in [(640, 0, 0), (732, 0, 1), (1280, 1, 0), (1464, 1, 1)]]},
    ]
    if kind == 'a':
        nodes += [
            span('prdiv', 'PLL /PRDIV', 3, 1, eref, PRDIV, 0, 1, 25, 'div', offset=-1, min=ref_min, max=ref_max,
                 tooltip=f'PLL reference: {ref_min / MHZ:g}-{ref_max / MHZ:g} MHz.'),
            span('pll', 'PLL xVDIV', 4, 1, 'prdiv', VDIV, 0, 24, 55, 'mul', offset=-24, min=out_min, max=out_max,
                 enable=en(PLLCLKEN, 1 << 6)),
        ]
        pll_out = 'pll'
    else:
        nodes += [
            span('prdiv', 'PLL /PRDIV', 3, 1, eref, PRDIV, 0, 1, 8, 'div', offset=-1, min=ref_min, max=ref_max,
                 tooltip=f'PLL reference: {ref_min / MHZ:g}-{ref_max / MHZ:g} MHz.'),
            span('vco', 'PLL xVDIV (VCO)', 4, 1, 'prdiv', VDIV, 0, 16, 47, 'mul', offset=-16, min=out_min * 2, max=out_max * 2,
                 enable=en(PLLCLKEN, 1 << 6)),
            {'id': 'pll', 'label': 'MCGPLLCLK (VCO/2)', 'kind': 'divider', 'x': 5, 'y': 1,
             'options': [{'id': '2', 'label': '/2', 'from': 'vco', 'div': 2}]},
        ]
        pll_out = 'pll'
    nodes += [
        {'id': 'mcgout', 'label': 'MCGOUTCLK', 'kind': 'mux', 'x': 6, 'y': 2,
         'options': [
             {'id': 'pll', 'label': 'PLL (PEE)', 'from': pll_out, 'set': {'MCG_C1.CLKS': hexv(0), 'MCG_C6.PLLS': hexv(1 << 6)}},
             {'id': 'fll', 'label': 'FLL (FEI/FEE)', 'from': 'fll', 'set': {'MCG_C1.CLKS': hexv(0), 'MCG_C6.PLLS': hexv(0)}},
             {'id': 'irc', 'label': 'Internal reference (FBI)', 'from': 'mcgirclk', 'set': {'MCG_C1.CLKS': hexv(1 << 6), 'MCG_C6.PLLS': hexv(0)}},
             {'id': 'ext', 'label': 'External reference (FBE)', 'from': eref, 'set': {'MCG_C1.CLKS': hexv(2 << 6), 'MCG_C6.PLLS': hexv(0)}},
         ]},
        span('core', 'Core/system (OUTDIV1)', 7, 0, 'mcgout', 'SIM_CLKDIV1.OUTDIV1', 28, 1, 16, 'div', offset=-1, max=core_max, consumer=True),
        span('bus', 'Bus (OUTDIV2)', 7, 1, 'mcgout', 'SIM_CLKDIV1.OUTDIV2', 24, 1, 16, 'div', offset=-1, max=bus_max, consumer=True),
        # FlexBus only matters when it is used, so its limit does not block a build.
        span('flexbus', 'FlexBus (OUTDIV3)', 7, 2, 'mcgout', 'SIM_CLKDIV1.OUTDIV3', 20, 1, 16, 'div', offset=-1,
             tooltip=f'FlexBus clock: at most {flexbus_max / MHZ:g} MHz when the FlexBus is used.'),
        span('flash', 'Flash (OUTDIV4)', 7, 3, 'mcgout', 'SIM_CLKDIV1.OUTDIV4', 16, 1, 16, 'div', offset=-1, max=flash_max, consumer=True),
    ]
    peripheral = [('fll', 'MCGFLLCLK', 'fll', 0), ('pll', 'MCGPLLCLK', pll_out, 1 << 16)]
    if irc48m:
        peripheral.append(('irc48m', 'IRC48M', 'irc48m', 3 << 16))
    nodes.append(mux('pllfllsel', 'Peripheral clock (PLLFLLSEL)', 7, 5, 'SIM_SOPT2.PLLFLLSEL', peripheral))
    constraints = [
        rule('f.core >= f.bus && f.bus >= f.flash', 'The core clock must be at least the bus clock, and the bus clock at least the flash clock.'),
        rule("sel.mcgout != 'pll' || in.osc0 >= 3000000" + (" || sel.oscsel != 'osc0'" if oscsel else ''),
             'The PLL reference needs OSC0 at 3 MHz or more.'),
    ]
    derive = [
        {'field': 'MCG_MODE.MCGMODE', 'cases': [
            {'when': "sel.mcgout == 'pll'", 'value': hexv(MCG_MODES['PEE'])},
            {'when': "sel.mcgout == 'fll' && sel.fllref == 'irc'", 'value': hexv(MCG_MODES['FEI'])},
            {'when': "sel.mcgout == 'fll'", 'value': hexv(MCG_MODES['FEE'])},
            {'when': "sel.mcgout == 'irc'", 'value': hexv(MCG_MODES['FBI'])}],
         'default': hexv(MCG_MODES['FBE'])},
        # Crystal range: very high above 8 MHz, high from 3 MHz.
        {'field': 'MCG_C2.RANGE', 'cases': [{'when': 'in.osc0 > 8000000', 'value': hexv(2 << 4)}], 'default': hexv(1 << 4)},
    ]
    result = graph(graph_id, title, source, devices, 'core',
                   {'osc0': {'label': 'OSC0 frequency', 'default': 8 * MHZ, 'min': 3 * MHZ, 'max': 32 * MHZ}}, nodes,
                   settings=['MCG_C2.EREFS', 'OSC_CR.ERCLKEN'], derive=derive, constraints=constraints, variants=variants)
    result['vendor'] = 'NXP'
    return result


def ics(graph_id, title, source, devices, irc, fll, core_max, bus_max, clkdiv):
    """KE02 / KE04 / KE06 ICS (FEI / FBI) and SIM dividers; internal reference only."""
    nodes = [
        fixed('irc', f'Internal reference {irc / 1000:g} kHz', 0, 1, irc, tooltip='Factory trimmed internal reference clock (ICSIRCLK).'),
        {'id': 'fll', 'label': f'FLL x{fll}', 'kind': 'multiplier', 'x': 1, 'y': 0,
         'options': [{'id': str(fll), 'label': f'x{fll}', 'from': 'irc', 'mul': fll}]},
        mux('icsout_src', 'ICS output (CLKS)', 2, 1, 'ICS_C1.CLKS', [('fll', 'FLL (FEI)', 'fll', 0), ('irc', 'Internal reference (FBI)', 'irc', 0x40)]),
        factors('icsout', 'ICSOUTCLK (BDIV)', 3, 1, 'icsout_src', 'ICS_C2.BDIV', 5, [(1 << n, n) for n in range(8)]),
    ]
    if clkdiv:
        nodes += [
            span('core', 'Core / system (OUTDIV1)', 4, 0, 'icsout', 'SIM_CLKDIV.OUTDIV1', 28, 1, 4, 'div', offset=-1, max=core_max, consumer=True),
            factors('bus', 'Bus / flash (OUTDIV2)', 5, 1, 'core', 'SIM_CLKDIV.OUTDIV2', 24, [(1, 0), (2, 1)], max=bus_max, consumer=True),
            factors('timer', 'Timer (OUTDIV3)', 4, 2, 'icsout', 'SIM_CLKDIV.OUTDIV3', 20, [(1, 0), (2, 1)], max=core_max, consumer=True),
        ]
    else:
        nodes += [
            {'id': 'core', 'label': 'Core / system clock', 'kind': 'divider', 'x': 4, 'y': 0, 'max': core_max, 'consumer': True,
             'options': [{'id': '1', 'label': '/1', 'from': 'icsout', 'div': 1}]},
            factors('bus', 'Bus / flash (BUSDIV)', 5, 1, 'core', 'SIM_BUSDIV.BUSDIV', 0, [(1, 0), (2, 1)], max=bus_max, consumer=True),
        ]
    result = graph(graph_id, title, source, devices, 'core', {}, nodes, settings=['ICS_C1.IREFS'])
    result['vendor'] = 'NXP'
    return result


def scg(graph_id, title, source, devices, sirc, firc, lpfll=None, spll=False, run=None, hsrun=None,
        bus=None, slow=24 * MHZ, slow_min=1, variants=()):
    """SCG (KE1xZ / KE1xF / KL28 / K32L2A / KW45): SIRC, FIRC, LPFLL or SPLL (FIRC reference), DIVCORE, DIVBUS,
    DIVSLOW. run / hsrun: core maxima in RUN and HSRUN (SystemInit enters HSRUN above the RUN maximum).
    bus: (RUN, HSRUN) bus maxima, None when the part has no DIVBUS (DIVSLOW then clocks bus and flash)."""
    core_max = hsrun or run
    nodes = [
        fixed('sirc', f'Slow IRC {sirc / MHZ:g} MHz', 0, 0, sirc),
        {'id': 'firc', 'label': 'Fast IRC (FIRC)', 'kind': 'source', 'x': 0, 'y': 1,
         'options': [{'id': f'{f // MHZ}', 'label': f'{f // MHZ} MHz', 'mul': f, 'set': {'SCG_FIRCCFG.RANGE': hexv(i)}}
                     for i, f in enumerate(firc)]},
    ]
    choices = [('sirc', 'Slow IRC', 'sirc', 2 << 24), ('firc', 'Fast IRC', 'firc', 3 << 24)]
    if lpfll:
        nodes.append({'id': 'lpfll', 'label': 'Low power FLL (LPFLL)', 'kind': 'source', 'x': 0, 'y': 2,
                      'options': [{'id': f'{f // MHZ}', 'label': f'{f // MHZ} MHz', 'mul': f,
                                   'set': {'SCG_LPFLLCFG.FSEL': hexv(i)}} for i, f in enumerate(lpfll)]})
        choices.append(('lpfll', 'LPFLL', 'lpfll', 5 << 24))
    if spll:
        nodes += [
            mux('spll_src', 'SPLL reference (SOURCE)', 1, 2, 'SCG_SPLLCFG.SOURCE', [('firc', 'Fast IRC', 'firc', 1)]),
            span('prediv', 'SPLL /PREDIV', 2, 2, 'spll_src', 'SCG_SPLLCFG.PREDIV', 8, 1, 8, 'div', offset=-1, min=8 * MHZ, max=32 * MHZ,
                 tooltip='SPLL reference: 8-32 MHz.'),
            span('vco', 'SPLL VCO (xMULT)', 3, 2, 'prediv', 'SCG_SPLLCFG.MULT', 16, 16, 47, 'mul', offset=-16, min=180 * MHZ, max=360 * MHZ,
                 tooltip='VCO: 180-360 MHz.'),
            {'id': 'spll', 'label': 'SPLL_CLK (VCO/2)', 'kind': 'divider', 'x': 4, 'y': 2,
             'options': [{'id': '2', 'label': '/2', 'from': 'vco', 'div': 2}]},
        ]
        choices.append(('spll', 'System PLL', 'spll', 6 << 24))
    nodes += [
        mux('scs', 'System clock source (SCS)', 5, 1, 'SCG_RCCR.SCS', choices),
        span('core', 'Core / system (DIVCORE)', 6, 0, 'scs', 'SCG_RCCR.DIVCORE', 16, 1, 16, 'div', offset=-1, max=core_max, consumer=True),
    ]
    if bus:
        nodes.append(span('bus', 'Bus (DIVBUS)', 7, 1, 'core', 'SCG_RCCR.DIVBUS', 4, 1, 16, 'div', offset=-1, max=bus[1], consumer=True))
    nodes.append(span('slow', 'Flash (DIVSLOW)' if bus else 'Bus / flash (DIVSLOW)', 7, 2, 'core', 'SCG_RCCR.DIVSLOW', 0, slow_min, 16,
                      'div', offset=-1, max=slow, consumer=True))
    constraints = []
    if hsrun and bus and bus[0] != bus[1]:
        constraints.append(rule(f'f.core > {run} || f.bus <= {bus[0]}',
                                f'In RUN mode (core clock up to {run // MHZ} MHz) the bus clock is at most {bus[0] // MHZ} MHz.'))
    result = graph(graph_id, title, source, devices, 'core', {}, nodes, constraints=constraints, variants=variants)
    result['vendor'] = 'NXP'
    if hsrun:
        result['notes'] = [f'Above {run // MHZ} MHz core clock SystemInit switches to HSRUN mode (no flash programming in HSRUN).']
    return result


# Job G device lists (generated from the core_packages plan: MCU -> init variant, SIM layout, limit class)
JOBG = {
    'kinetis_mcg_lite': {
        '{"core": 48, "bus": 24}': [
            'K32L2B11VFM0A', 'K32L2B11VFT0A', 'K32L2B11VLH0A', 'K32L2B11VMP0A', 'K32L2B21VFM0A', 'K32L2B21VFT0A',
            'K32L2B21VLH0A', 'K32L2B21VMP0A', 'K32L2B31VFM0A', 'K32L2B31VFT0A', 'K32L2B31VLH0A', 'K32L2B31VMP0A',
            'MCXC141VFM', 'MCXC141VLH', 'MCXC142VFM', 'MCXC242VFM', 'MCXC242VLH', 'MCXC041VFG', 'MCXC041VFK',
            'MCXC143VFM', 'MCXC143VFT', 'MCXC144VFM', 'MCXC144VFT', 'MCXC243VFT', 'MCXC244VFM', 'MCXC244VFT',
            'MCXC443VLH', 'MCXC443VMP', 'MCXC444VLH', 'MCXC444VMP', 'MKL03Z16VFG4', 'MKL03Z16VFK4', 'MKL03Z32CAF4',
            'MKL03Z32CBF4', 'MKL03Z32VFG4', 'MKL03Z32VFK4', 'MKL03Z8VFG4', 'MKL03Z8VFK4', 'MKL13Z32VFM4',
            'MKL13Z32VFT4', 'MKL13Z32VLH4', 'MKL13Z32VLK4', 'MKL13Z32VMP4', 'MKL13Z64VFM4', 'MKL13Z64VFT4',
            'MKL13Z64VLH4', 'MKL13Z64VLK4', 'MKL13Z64VMP4', 'MKL17Z128VFM4', 'MKL17Z128VFT4', 'MKL17Z128VLH4',
            'MKL17Z128VMP4', 'MKL17Z256CAL4R', 'MKL17Z256VFM4', 'MKL17Z256VFT4', 'MKL17Z256VLH4', 'MKL17Z256VMP4',
            'MKL17Z32VDA4', 'MKL17Z32VFM4', 'MKL17Z32VFT4', 'MKL17Z32VLH4', 'MKL17Z32VMP4', 'MKL17Z64VDA4',
            'MKL17Z64VFM4', 'MKL17Z64VFT4', 'MKL17Z64VLH4', 'MKL17Z64VMP4', 'MKL27Z128VFM4', 'MKL27Z128VFT4',
            'MKL27Z128VLH4', 'MKL27Z128VMP4', 'MKL27Z256VFM4', 'MKL27Z256VFT4', 'MKL27Z256VLH4', 'MKL27Z256VMP4',
            'MKL27Z32VDA4', 'MKL27Z32VFM4', 'MKL27Z32VFT4', 'MKL27Z32VLH4', 'MKL27Z32VMP4', 'MKL27Z64VDA4',
            'MKL27Z64VFM4', 'MKL27Z64VFT4', 'MKL27Z64VLH4', 'MKL27Z64VMP4', 'MKL33Z128VLH4', 'MKL33Z128VMP4',
            'MKL33Z256VLH4', 'MKL33Z256VMP4', 'MKL33Z32VFT4', 'MKL33Z32VLH4', 'MKL33Z32VLK4', 'MKL33Z32VMP4',
            'MKL33Z64VFT4', 'MKL33Z64VLH4', 'MKL33Z64VLK4', 'MKL33Z64VMP4', 'MKL43Z128VLH4', 'MKL43Z128VMP4',
            'MKL43Z256VLH4', 'MKL43Z256VMP4'
        ],
    },
    'kinetis_k02f_kv3x': {
        '{"core": 100, "bus": 50, "flash": 25}': [
            'MK02FN128VFM10', 'MK02FN128VLF10', 'MK02FN128VLH10', 'MK02FN64VFM10', 'MK02FN64VLF10', 'MK02FN64VLH10',
            'MKV30F128VFM10', 'MKV30F128VLF10', 'MKV30F128VLH10', 'MKV30F64VFM10', 'MKV30F64VLF10', 'MKV30F64VLH10',
            'MKV31F128VLH10', 'MKV31F128VLL10',
        ],
    },
    'kinetis_k_fll': {
        '{"core": 50, "bus": 50, "fb": 50, "flash": 25}': [
            'MK10DN128VFM5', 'MK10DN128VFT5', 'MK10DN128VLF5', 'MK10DN128VLH5', 'MK10DN128VMP5', 'MK10DN32VFM5',
            'MK10DN32VFT5', 'MK10DN32VLF5', 'MK10DN32VLH5', 'MK10DN32VMP5', 'MK10DN64VFM5', 'MK10DN64VFT5',
            'MK10DN64VLF5', 'MK10DN64VLH5', 'MK10DN64VMP5', 'MK10DX128VFM5', 'MK10DX128VFT5', 'MK10DX128VLF5',
            'MK10DX128VLH5', 'MK10DX128VMP5', 'MK10DX32VFM5', 'MK10DX32VFT5', 'MK10DX32VLF5', 'MK10DX32VLH5',
            'MK10DX32VMP5', 'MK10DX64VFM5', 'MK10DX64VFT5', 'MK10DX64VLF5', 'MK10DX64VLH5', 'MK10DX64VMP5',
            'MK11DN512AVLK5', 'MK11DN512AVMC5', 'MK11DN512VLK5', 'MK11DN512VMC5', 'MK11DX128AVLK5', 'MK11DX128AVMC5',
            'MK11DX128VLK5', 'MK11DX128VMC5', 'MK11DX256AVLK5', 'MK11DX256AVMC5', 'MK11DX256VLK5', 'MK11DX256VMC5',
            'MK12DN512VLH5', 'MK12DN512VLK5', 'MK12DN512VMC5', 'MK12DX128VLF5', 'MK12DX128VLH5', 'MK12DX128VLK5',
            'MK12DX128VMC5', 'MK12DX256VLF5', 'MK12DX256VLH5', 'MK12DX256VLK5', 'MK12DX256VMC5', 'MK20DN32VFT5',
            'MK20DN32VLF5', 'MK20DN64VFT5', 'MK20DN64VLF5', 'MK20DX128VFT5', 'MK20DX128VLF5', 'MK20DX32VFT5',
            'MK20DX32VLF5', 'MK20DX64VFT5', 'MK20DX64VLF5', 'MK21DN512AVLK5', 'MK21DN512AVMC5', 'MK21DN512VLK5',
            'MK21DN512VMC5', 'MK21DX128AVLK5', 'MK21DX128AVMC5', 'MK21DX128VLK5', 'MK21DX128VMC5', 'MK21DX256AVLK5',
            'MK21DX256AVMC5', 'MK21DX256VLK5', 'MK21DX256VMC5', 'MK22DN512VLH5', 'MK22DN512VLK5', 'MK22DN512VMC5',
            'MK22DX128VLF5', 'MK22DX128VLH5', 'MK22DX128VLK5', 'MK22DX128VMC5', 'MK22DX256VLF5', 'MK22DX256VLH5',
            'MK22DX256VLK5', 'MK22DX256VMC5', 'MKW21D256VHA5', 'MKW21D512VHA5', 'MKW24D512VHA5',
        ],
        '{"core": 72, "bus": 50, "fb": 50, "flash": 25}': [
            'MK30DX128VLK7', 'MK30DX256VLK7', 'MK30DX64VLK7', 'MK40DX128VLL7', 'MK40DX128VMC7', 'MK40DX256VLL7',
            'MK40DX256VMC7', 'MK40DX64VMC7',
        ],
        '{"core": 168, "bus": 84, "flash": 24}': [
            'MKV46F256VLL16Q',
        ],
    },
    'kinetis_k_fll_fb': {
        '{"core": 100, "bus": 50, "fb": 50, "flash": 25}': [
            'MK10DN512VLK10', 'MK10DN512VLL10', 'MK10DN512VLQ10', 'MK10DN512VMC10', 'MK10DN512VMD10', 'MK10DN512ZVLK10',
            'MK10DN512ZVLL10', 'MK10DN512ZVMB10', 'MK10DN512ZVMC10', 'MK10DX128VLQ10', 'MK10DX128VMD10', 'MK10DX256VLQ10',
            'MK10DX256VMD10', 'MK20DN512VLK10', 'MK20DN512VLL10', 'MK20DN512VLQ10', 'MK20DN512VMC10', 'MK20DN512VMD10',
            'MK20DN512ZVLQ10', 'MK20DN512ZVMD10', 'MK20DX128VLQ10', 'MK20DX128VMD10', 'MK20DX128ZVLQ10', 'MK20DX128ZVMD10',
            'MK20DX256VLK10', 'MK20DX256VLL10', 'MK20DX256VLQ10', 'MK20DX256VMC10', 'MK20DX256VMD10', 'MK20DX256ZVLQ10',
            'MK20DX256ZVMD10', 'MK30DN512VLK10', 'MK30DN512VLL10', 'MK30DN512VLQ10', 'MK30DN512VMC10', 'MK30DN512VMD10',
            'MK30DX128VLQ10', 'MK30DX128VMD10', 'MK30DX256VLQ10', 'MK30DX256VMD10', 'MK40DN512VLK10', 'MK40DN512VLL10',
            'MK40DN512VLQ10', 'MK40DN512VMC10', 'MK40DN512VMD10', 'MK40DN512ZVLQ10', 'MK40DN512ZVMD10', 'MK40DX128VLQ10',
            'MK40DX128VMD10', 'MK40DX128ZVLQ10', 'MK40DX128ZVMD10', 'MK40DX256VLQ10', 'MK40DX256VMD10', 'MK40DX256ZVLQ10',
            'MK40DX256ZVMD10', 'MK50DN512CLL10', 'MK50DN512CLQ10', 'MK50DN512CMC10', 'MK50DN512CMD10', 'MK50DX256CLK10',
            'MK50DX256CLL10', 'MK50DX256CMC10', 'MK50DX256CMD10', 'MK52DN512CLQ10', 'MK52DN512CMD10', 'MK60DN256ZVLQ10',
            'MK60DN256ZVMD10', 'MK60DN512ZVLQ10', 'MK60DN512ZVMD10', 'MK60DX256ZVLQ10', 'MK60DX256ZVMD10',
        ],
        '{"core": 72, "bus": 50, "fb": 50, "flash": 25}': [
            'MK10DX128VLH7', 'MK10DX128VLK7', 'MK10DX128VLL7', 'MK10DX128VMC7', 'MK10DX256VLH7', 'MK10DX256VLK7',
            'MK10DX256VLL7', 'MK10DX256VMC7', 'MK10DX64VLH7', 'MK10DX64VLK7', 'MK10DX64VMC7',
        ],
        '{"core": 120, "bus": 60, "fb": 50, "flash": 25}': [
            'MK21FN1M0AVLQ12', 'MK21FN1M0AVMC12', 'MK21FN1M0AVMD12', 'MK21FN1M0VLQ12', 'MK21FN1M0VMC12', 'MK21FN1M0VMD12',
            'MK21FX512AVLQ12', 'MK21FX512AVMC12', 'MK21FX512AVMD12', 'MK21FX512VLQ12', 'MK21FX512VMC12', 'MK21FX512VMD12',
            'MK60FN1M0VLQ12', 'MK60FN1M0VMD12', 'MK60FX512VLQ12', 'MK60FX512VMD12', 'MK61FN1M0CAA12', 'MK61FN1M0VMD12',
            'MK61FX512VMD12',
        ],
        '{"core": 150, "bus": 75, "fb": 50, "flash": 25}': [
            'MK60FN1M0VLQ15', 'MK60FN1M0VMD15', 'MK60FX512VLQ15', 'MK60FX512VMD15', 'MK61FN1M0VMD15', 'MK61FX512VMD15',
        ],
    },
    'kinetis_k24_k63_fb': {
        '{"core": 120, "bus": 60, "fb": 50, "flash": 25}': [
            'MK24FN1M0CAJ12', 'MK24FN1M0VDC12', 'MK24FN1M0VLL12', 'MK24FN1M0VLQ12', 'MK63FN1M0VLQ12', 'MK63FN1M0VMD12',
        ],
    },
    'kinetis_k24_k63': {
        '{"core": 120, "bus": 60, "fb": 50, "flash": 25}': [
            'MK24FN256VDC12',
        ],
    },
    'kinetis_k26_k28_k8x': {
        '{"core": 180, "bus": 60, "fb": 60, "flash": 28}': [
            'MK26FN2M0CAC18R', 'MK26FN2M0VLQ18', 'MK26FN2M0VMD18', 'MK26FN2M0VMI18',
        ],
        '{"core": 150, "bus": 75, "fb": 75, "flash": 25}': [
            'MK27FN2M0AVMI15', 'MK27FN2M0VMI15', 'MK28FN2M0ACAU15R', 'MK28FN2M0AVMI15', 'MK28FN2M0CAU15', 'MK28FN2M0CAU15R',
            'MK28FN2M0VMI15', 'MK80FN256CAX15', 'MK82FN256CAX15',
        ],
    },
    'kinetis_kl_fll': {
        '{"core": 48, "bus": 24}': [
            'MKL02Z16VFG4', 'MKL02Z16VFK4', 'MKL02Z16VFM4', 'MKL02Z32CAF4', 'MKL02Z32VFG4', 'MKL02Z32VFK4',
            'MKL02Z32VFM4', 'MKL02Z8VFG4', 'MKL14Z32VFM4', 'MKL14Z32VFT4', 'MKL14Z32VLH4', 'MKL14Z32VLK4',
            'MKL14Z64VFM4', 'MKL14Z64VFT4', 'MKL14Z64VLH4', 'MKL14Z64VLK4', 'MKL15Z128CAD4', 'MKL15Z128VFM4',
            'MKL15Z128VFT4', 'MKL15Z128VLH4', 'MKL15Z128VLK4', 'MKL15Z32VFM4', 'MKL15Z32VFT4', 'MKL15Z32VLH4',
            'MKL15Z32VLK4', 'MKL15Z64VFM4', 'MKL15Z64VFT4', 'MKL15Z64VLH4', 'MKL15Z64VLK4', 'MKL16Z128VFM4',
            'MKL16Z128VFT4', 'MKL16Z128VLH4', 'MKL16Z256VLH4', 'MKL16Z256VMP4', 'MKL16Z32VFM4', 'MKL16Z32VFT4',
            'MKL16Z32VLH4', 'MKL16Z64VFM4', 'MKL16Z64VFT4', 'MKL16Z64VLH4', 'MKL24Z32VFM4', 'MKL24Z32VFT4',
            'MKL24Z32VLH4', 'MKL24Z32VLK4', 'MKL24Z64VFM4', 'MKL24Z64VFT4', 'MKL24Z64VLH4', 'MKL24Z64VLK4',
            'MKL25Z128VFM4', 'MKL25Z128VFT4', 'MKL25Z128VLH4', 'MKL25Z128VLK4', 'MKL25Z32VFM4', 'MKL25Z32VFT4',
            'MKL25Z32VLH4', 'MKL25Z32VLK4', 'MKL25Z64VFM4', 'MKL25Z64VFT4', 'MKL25Z64VLH4', 'MKL25Z64VLK4',
            'MKL26Z128CAL4', 'MKL26Z128VFM4', 'MKL26Z128VFT4', 'MKL26Z128VLH4', 'MKL26Z128VLL4', 'MKL26Z128VMC4',
            'MKL26Z256VLH4', 'MKL26Z256VLL4', 'MKL26Z256VMC4', 'MKL26Z256VMP4', 'MKL26Z32VFM4', 'MKL26Z32VFT4',
            'MKL26Z32VLH4', 'MKL26Z64VFM4', 'MKL26Z64VFT4', 'MKL26Z64VLH4', 'MKL34Z64VLH4', 'MKL34Z64VLL4',
            'MKL36Z128VLH4', 'MKL36Z128VLL4', 'MKL36Z128VMC4', 'MKL36Z256VLH4', 'MKL36Z256VLL4', 'MKL36Z256VMC4',
            'MKL36Z256VMP4', 'MKL36Z64VLH4', 'MKL36Z64VLL4', 'MKL46Z128VLH4', 'MKL46Z128VLL4', 'MKL46Z128VMC4',
            'MKL46Z256VLH4', 'MKL46Z256VLL4', 'MKL46Z256VMC4', 'MKL46Z256VMP4', 'MKW21Z256VHT4', 'MKW21Z512VHT4',
            'MKW31Z256VHT4', 'MKW31Z512CAT4', 'MKW31Z512VHT4', 'MKW34A512VFT4', 'MKW35A512VFP4', 'MKW35A512VFT4',
            'MKW35Z512VHT4', 'MKW36A512VFP4', 'MKW36A512VFT4', 'MKW36A512VHT4', 'MKW36Z512VFP4', 'MKW36Z512VHT4',
            'MKW37A512VFT4', 'MKW37Z512VFT4', 'MKW38A512VFT4', 'MKW38Z512VFT4', 'MKW39A512VFT4', 'MKW41Z256VHT4',
            'MKW41Z512CAT4', 'MKW41Z512VHT4',
        ],
    },
    'kinetis_kl82': {
        '{"core": 96, "bus": 48, "flash": 24}': [
            'MKL82Z128VLH7', 'MKL82Z128VLK7', 'MKL82Z128VLL7', 'MKL82Z128VMC7', 'MKL82Z128VMP7',
        ],
    },
    'kinetis_km_fll_sysdiv': {
        '{"core": 50, "bus": 25}': [
            'MKM14Z128ACHH5', 'MKM14Z64ACHH5', 'MKM33Z128ACLH5', 'MKM33Z128ACLL5', 'MKM33Z64ACLH5', 'MKM33Z64ACLL5',
            'MKM34Z128ACLL5',
        ],
    },
    'kinetis_km_fll_clkdivsys': {
        '{"core": 75, "bus": 25}': [
            'MKM34Z256VLL7', 'MKM34Z256VLQ7', 'MKM35Z256VLL7', 'MKM35Z256VLL7R', 'MKM35Z256VLQ7', 'MKM35Z256VLQ7R',
            'MKM35Z512VLL7', 'MKM35Z512VLL7R', 'MKM35Z512VLQ7', 'MKM35Z512VLQ7R',
        ],
    },
    'kinetis_kv31_ks2x': {
        '{"core": 120, "bus": 60, "fb": 30, "flash": 25}': [
            'MKS20FN128VFT12', 'MKS20FN128VLH12', 'MKS20FN128VLL12', 'MKS20FN256VFT12', 'MKS20FN256VLH12', 'MKS20FN256VLL12',
            'MKS22FN128VFT12', 'MKS22FN128VLH12', 'MKS22FN128VLL12', 'MKS22FN256VFT12', 'MKS22FN256VLH12', 'MKS22FN256VLL12',
            'MKV31F256VLH12', 'MKV31F256VLL12',
        ],
    },
    'kinetis_kv1x_fll': {
        '{"core": 75, "bus": 25}': [
            'MKV10Z128VFM7', 'MKV10Z128VLC7', 'MKV10Z128VLF7', 'MKV10Z128VLH7', 'MKV10Z16VFM7', 'MKV10Z16VLC7',
            'MKV10Z16VLF7', 'MKV10Z32VFM7', 'MKV10Z32VLC7', 'MKV10Z32VLF7', 'MKV10Z64VFM7', 'MKV10Z64VLC7',
            'MKV10Z64VLF7', 'MKV10Z64VLH7', 'MKV11Z128VFM7', 'MKV11Z128VLC7', 'MKV11Z128VLF7', 'MKV11Z128VLH7',
            'MKV11Z64VFM7', 'MKV11Z64VLC7', 'MKV11Z64VLF7', 'MKV11Z64VLH7',
        ],
    },
    'kinetis_kv31_ks2x_fb': {
        '{"core": 120, "bus": 60, "fb": 30, "flash": 25}': [
            'MKV31F512VLH12', 'MKV31F512VLL12',
        ],
    },
}


FLL_FACTORS = [(640, 0, 0), (1280, 1, 0), (1920, 2, 0), (2560, 3, 0), (732, 0, 1), (1464, 1, 1), (2197, 2, 1), (2929, 3, 1)]


def _devices(names):
    return ['^(' + '|'.join(names) + ')$']


def _limits_variants(classes, base):
    """classes: {json limits: [MCU]}; base: the first class. Other classes become variants."""
    variants = []
    for key, names in classes.items():
        lim = json.loads(key)
        if key == base:
            continue
        variants.append({'devices': _devices(names),
                         'limits': {n: {'max': lim[k] * MHZ} for n, k in (('core', 'core'), ('bus', 'bus'), ('flash', 'flash'))
                                    if k in lim}})
    return variants


def _dividers(layout, src, lim, fb):
    """SIM dividers after MCGOUTCLK (node src). layout: kl (OUTDIV1, OUTDIV4 from the core clock), k (OUTDIV1-4 from
    MCGOUTCLK), km_sysdiv (SYSDIV, SYSCLKMODE), km_clkdivsys (CLKDIVSYS, CLKDIVBUS)."""
    core = lim['core'] * MHZ
    bus = lim['bus'] * MHZ
    if layout == 'kl':
        return [span('core', 'Core / system (OUTDIV1)', 5, 0, src, 'SIM_CLKDIV1.OUTDIV1', 28, 1, 16, 'div', offset=-1, max=core, consumer=True),
                span('bus', 'Bus / flash (OUTDIV4)', 6, 1, 'core', 'SIM_CLKDIV1.OUTDIV4', 16, 1, 8, 'div', offset=-1, max=bus, consumer=True)], []
    if layout == 'km_sysdiv':
        return [span('core', 'Core / system (SYSDIV)', 5, 0, src, 'SIM_CLKDIV1.SYSDIV', 28, 1, 16, 'div', offset=-1, max=core, consumer=True),
                factors('bus', 'Bus / flash (SYSCLKMODE)', 6, 1, 'core', 'SIM_CLKDIV1.SYSCLKMODE', 27, [(1, 0), (2, 1)], max=bus, consumer=True)], []
    if layout == 'km_clkdivsys':
        return [span('core', 'Core / system (CLKDIVSYS)', 5, 0, src, 'SIM_CLKDIV1.CLKDIVSYS', 28, 1, 16, 'div', offset=-1, max=core, consumer=True),
                span('bus', 'Bus / flash (CLKDIVBUS)', 6, 1, 'core', 'SIM_CLKDIV1.CLKDIVBUS', 24, 1, 4, 'div', offset=-1, max=bus, consumer=True)], []
    nodes = [span('core', 'Core / system (OUTDIV1)', 5, 0, src, 'SIM_CLKDIV1.OUTDIV1', 28, 1, 16, 'div', offset=-1, max=core, consumer=True),
             span('bus', 'Bus (OUTDIV2)', 5, 1, src, 'SIM_CLKDIV1.OUTDIV2', 24, 1, 16, 'div', offset=-1, max=bus, consumer=True)]
    if fb:
        # FlexBus only matters when it is used, so its limit does not block a build.
        nodes.append(span('flexbus', 'FlexBus (OUTDIV3)', 5, 2, src, 'SIM_CLKDIV1.OUTDIV3', 20, 1, 16, 'div', offset=-1,
                          tooltip=f'FlexBus clock: at most {lim["fb"]} MHz when the FlexBus is used.'))
    nodes.append(span('flash', 'Flash (OUTDIV4)', 5, 3, src, 'SIM_CLKDIV1.OUTDIV4', 16, 1, 16, 'div', offset=-1,
                      max=lim['flash'] * MHZ, consumer=True))
    return nodes, [rule('f.core >= f.bus && f.bus >= f.flash',
                        'The core clock must be at least the bus clock, and the bus clock at least the flash clock.')]


def mcg_lite(graph_id, title, source, classes):
    base = next(iter(classes))
    lim = json.loads(base)
    nodes = [
        fixed('hirc', 'HIRC 48 MHz', 0, 0, 48 * MHZ),
        {'id': 'lirc', 'label': 'LIRC', 'kind': 'source', 'x': 0, 'y': 1,
         'options': [{'id': '8', 'label': '8 MHz', 'mul': 8 * MHZ, 'set': {'MCG_C2.IRCS': hexv(1)}},
                     {'id': '2', 'label': '2 MHz', 'mul': 2 * MHZ, 'set': {'MCG_C2.IRCS': hexv(0)}}]},
        factors('lirc_div1', 'LIRC_DIV1 (FCRDIV)', 1, 1, 'lirc', 'MCG_SC.FCRDIV', 1, [(1 << n, n) for n in range(8)]),
        mux('mcgout', 'MCGOUTCLK (CLKS)', 2, 0, 'MCG_C1.CLKS', [('hirc', 'HIRC 48 MHz', 'hirc', 0x00), ('lirc', 'LIRC_DIV1', 'lirc_div1', 0x40)]),
    ]
    div, constraints = _dividers('kl', 'mcgout', lim, False)
    result = graph(graph_id, title, source, _devices([m for ms in classes.values() for m in ms]), 'core', {}, nodes + div,
                   constraints=constraints, variants=_limits_variants(classes, base))
    result['vendor'] = 'NXP'
    return result


def mcg_fll(graph_id, title, source, classes, layout, fb=False, settings=()):
    """MCG FEI: slow IRC 32.768 kHz x FLL (DRS / DMX32), SIM dividers."""
    base = next(iter(classes))
    lim = json.loads(base)
    nodes = [
        fixed('irc_slow', 'Slow IRC 32.768 kHz', 0, 0, 32768, tooltip='Factory trimmed slow internal reference (FEI).'),
        {'id': 'fll', 'label': 'FLL (DRS, DMX32)', 'kind': 'multiplier', 'x': 1, 'y': 0,
         'options': [{'id': str(factor), 'label': f'x{factor}', 'from': 'irc_slow', 'mul': factor,
                      'set': {'MCG_C4.DRST_DRS': hexv(drs << 5), 'MCG_C4.DMX32': hexv(dmx << 7)}}
                     for factor, drs, dmx in FLL_FACTORS]},
    ]
    div, constraints = _dividers(layout, 'fll', lim, fb)
    result = graph(graph_id, title, source, _devices([m for ms in classes.values() for m in ms]), 'core', {}, nodes + div,
                   settings=list(settings), constraints=constraints, variants=_limits_variants(classes, base))
    result['vendor'] = 'NXP'
    return result


def mcg_irc48m(graph_id, title, source, classes, pll=None, run=None, fb=False, settings=()):
    """MCG with the IRC48M as external reference: FEE (IRC48M / 1280 x FLL) or PEE (IRC48M / PRDIV x VDIV).
    pll: 'a' PRDIV 1-24 (2-4 MHz) x VDIV 24-55 (48-120 MHz); 'b' PRDIV 1-8 (8-16 MHz) x VDIV 16-47, VCO / 2."""
    base = next(iter(classes))
    lim = json.loads(base)
    nodes = [
        fixed('irc48m', 'IRC48M 48 MHz', 0, 0, 48 * MHZ, tooltip='48 MHz internal oscillator, MCG external reference (OSCSEL).'),
        {'id': 'fllref', 'label': 'FRDIV /1280', 'kind': 'divider', 'x': 1, 'y': 1,
         'options': [{'id': '1280', 'label': '/1280', 'from': 'irc48m', 'div': 1280}]},
        {'id': 'fll', 'label': 'FLL (DRS)', 'kind': 'multiplier', 'x': 2, 'y': 1,
         'options': [{'id': str(factor), 'label': f'x{factor}', 'from': 'fllref', 'mul': factor,
                      'set': {'MCG_C4.DRST_DRS': hexv(drs << 5)}} for factor, drs, dmx in FLL_FACTORS if not dmx]},
    ]
    if pll:
        out_max = max(json.loads(k)['core'] for k in classes) * MHZ
        if pll == 'a':
            nodes += [span('prdiv', 'PLL /PRDIV', 1, 0, 'irc48m', 'MCG_C5.PRDIV', 0, 1, 24, 'div', offset=-1, min=2 * MHZ, max=4 * MHZ,
                           tooltip='PLL reference: 2-4 MHz.'),
                      span('pll', 'PLL xVDIV', 2, 0, 'prdiv', 'MCG_C6.VDIV', 0, 24, 55, 'mul', offset=-24, min=48 * MHZ, max=out_max)]
        else:
            nodes += [span('prdiv', 'PLL /PRDIV', 1, 0, 'irc48m', 'MCG_C5.PRDIV', 0, 1, 8, 'div', offset=-1, min=8 * MHZ, max=16 * MHZ,
                           tooltip='PLL reference: 8-16 MHz.'),
                      span('vco', 'PLL xVDIV (VCO)', 2, 0, 'prdiv', 'MCG_C6.VDIV', 0, 16, 47, 'mul', offset=-16, min=180 * MHZ,
                           max=max(360 * MHZ, 2 * out_max), tooltip='VCO: 180-360 MHz.'),
                      {'id': 'pll', 'label': 'MCGPLLCLK (VCO/2)', 'kind': 'divider', 'x': 3, 'y': 0,
                       'options': [{'id': '2', 'label': '/2', 'from': 'vco', 'div': 2}]}]
        nodes.append(mux('mcgout', 'MCGOUTCLK (PLLS)', 4, 0, 'MCG_C6.PLLS', [('pll', 'PLL (PEE)', 'pll', 0x40), ('fll', 'FLL (FEE)', 'fll', 0)]))
        src = 'mcgout'
    else:
        src = 'fll'
    div, constraints = _dividers('k', src, lim, fb)
    result = graph(graph_id, title, source, _devices([m for ms in classes.values() for m in ms]), 'core', {}, nodes + div,
                   settings=list(settings), constraints=constraints, variants=_limits_variants(classes, base))
    result['vendor'] = 'NXP'
    if run:
        result['notes'] = [f'Above {run} MHz core clock SystemInit switches to HSRUN mode (no flash programming in HSRUN).']
    return result


JOBG_GRAPHS = [
    mcg_lite('kinetis_mcg_lite', 'Kinetis KL03 / KL13 / KL17 / KL27 / KL33 / KL43, K32 L2B, MCX C MCG_Lite clock tree',
             'MCUXpresso SDK K32L2B31A / MKL27Z644 fsl_clock.c, FRDM-KL27Z / FRDM-K32L2B / FRDM-MCXC242 clock_config.c',
             JOBG['kinetis_mcg_lite']),
    mcg_fll('kinetis_kl_fll', 'Kinetis KL02 / KL1x / KL2x / KL3x / KL46, KW2xZ / KW3x / KW41Z MCG FLL clock tree',
            'MCUXpresso SDK MKL25Z4 / MKW41Z4 fsl_clock.c (FEI), KL25 / KL46 data sheets (core 48 MHz, bus 24 MHz)',
            JOBG['kinetis_kl_fll'], 'kl'),
    mcg_fll('kinetis_kv1x_fll', 'Kinetis KV10 / KV11 MCG FLL clock tree',
            'MCUXpresso SDK MKV11Z7 fsl_clock.c, FRDM-KV11Z / HVP-KV11Z75M clock_config.c (core 75 MHz, bus 25 MHz)',
            JOBG['kinetis_kv1x_fll'], 'kl', settings=['SIM_CLKDIV1.OUTDIV5', 'SIM_CLKDIV1.OUTDIV5EN']),
    mcg_fll('kinetis_km_fll_sysdiv', 'Kinetis KM14 / KM33 / KM34 (50 MHz) MCG FLL clock tree',
            'MCUXpresso SDK MKM34ZA5 fsl_clock.c, TWR-KM34Z50MV3 clock_config.c (SYSDIV, SYSCLKMODE)',
            JOBG['kinetis_km_fll_sysdiv'], 'km_sysdiv'),
    mcg_fll('kinetis_km_fll_clkdivsys', 'Kinetis KM34 / KM35 (75 MHz) MCG FLL clock tree',
            'MCUXpresso SDK MKM34Z7 / MKM35Z7 fsl_clock.c, TWR-KM35Z75M clock_config.c (CLKDIVSYS, CLKDIVBUS)',
            JOBG['kinetis_km_fll_clkdivsys'], 'km_clkdivsys', settings=['SIM_CLKDIV1.FLASHCLKMODE']),
    mcg_fll('kinetis_k_fll', 'Kinetis K1x / K2x (50 / 72 MHz), KW21D / KW24D, KV46 MCG FLL clock tree',
            'MCUXpresso SDK MK22D5 / MK10D7 / MKV46F16 fsl_clock.c (FEI); K20 / K22 / KV4x data sheets',
            JOBG['kinetis_k_fll'], 'k'),
    mcg_fll('kinetis_k_fll_fb', 'Kinetis K10 - K60 (D / F), K21F MCG FLL clock tree (FlexBus divider)',
            'MCUXpresso SDK MK60D10 / MK21F12 / MK60F15 fsl_clock.c (FEI); K60 / K21F data sheets',
            JOBG['kinetis_k_fll_fb'], 'k', fb=True),
    mcg_irc48m('kinetis_k02f_kv3x', 'Kinetis K02F / KV30F / KV31F128 MCG FLL (IRC48M) clock tree',
               'MCUXpresso SDK MK02F12810 / MKV31F12810 fsl_clock.c (FEE, OSCSEL IRC48M), HVP-KV31F120M clock_config.c',
               JOBG['kinetis_k02f_kv3x'], run=72),
    mcg_irc48m('kinetis_kv31_ks2x', 'Kinetis KV31F256 / KS20 / KS22 MCG PLL (IRC48M) clock tree',
               'MCUXpresso SDK MKV31F25612 / MKS22F12 fsl_clock.c (PEE, OSCSEL IRC48M), FRDM-KV31F clock_config.c',
               JOBG['kinetis_kv31_ks2x'], pll='a', run=80),
    mcg_irc48m('kinetis_kv31_ks2x_fb', 'Kinetis KV31F512 MCG PLL (IRC48M) clock tree',
               'MCUXpresso SDK MKV31F51212 fsl_clock.c (PEE, OSCSEL IRC48M), FRDM-KV31F clock_config.c',
               JOBG['kinetis_kv31_ks2x_fb'], pll='a', run=80, fb=True),
    mcg_irc48m('kinetis_k24_k63', 'Kinetis K24F256 MCG PLL (IRC48M) clock tree',
               'MCUXpresso SDK MK24F25612 fsl_clock.c (PEE, OSCSEL IRC48M)', JOBG['kinetis_k24_k63'], pll='a'),
    mcg_irc48m('kinetis_k24_k63_fb', 'Kinetis K24F / K63F MCG PLL (IRC48M) clock tree',
               'MCUXpresso SDK MK24F12 / MK63F12 fsl_clock.c (PEE, OSCSEL IRC48M)', JOBG['kinetis_k24_k63_fb'], pll='a', fb=True),
    mcg_irc48m('kinetis_k26_k28_k8x', 'Kinetis K26F / K27F / K28F / K80F / K82F MCG PLL (IRC48M) clock tree',
               'MCUXpresso SDK MK26F18 / MK28F15 / MK82F25615 fsl_clock.c, FRDM-K66F / FRDM-K28FA clock_config.c (HSRUN)',
               JOBG['kinetis_k26_k28_k8x'], pll='b', run=120, fb=True),
    mcg_irc48m('kinetis_kl82', 'Kinetis KL82Z MCG PLL (IRC48M) clock tree',
               'MCUXpresso SDK MKL82Z7 fsl_clock.c (PEE, OSCSEL IRC48M)', JOBG['kinetis_kl82'], pll='b', run=72,
               settings=['SIM_CLKDIV1.OUTDIV5']),
]
JOBG_CHECKED = {g['id'] for g in JOBG_GRAPHS}
JOBG_EXCLUDE = '^(?!(' + '|'.join(m for g in JOBG.values() for ms in g.values() for m in ms
                                     if m.startswith(('MK20D', 'MK60D'))) + ')$)'


GRAPHS = JOBG_GRAPHS + [
    kinetis('kinetis_k20_k5x_k60', 'Kinetis K20/K51/K53/K60 MCG clock tree', 'K20 (K20P64M50SF0RM), K60 (K60P144M100SF2V2RM) reference manuals',
            # Job G parts (MCG FLL graphs above) are excluded: the first matching graph in the sorted index wins
            [JOBG_EXCLUDE + 'MK20D[NX](32|64|128)V', '^MK5[13]D', JOBG_EXCLUDE + 'MK60D'], ('a', 2 * MHZ, 4 * MHZ, 48 * MHZ, 100 * MHZ),
            (100 * MHZ, 50 * MHZ, 50 * MHZ, 25 * MHZ), irc48m=False,
            variants=[{'devices': ['^MK20D[NX](32|64|128)V'], 'limits': {'core': {'max': 50 * MHZ}, 'pll': {'max': 50 * MHZ}}}]),
    kinetis('kinetis_k22f_k64f', 'Kinetis K22F/K64F MCG clock tree', 'K22F (K22P121M120SF7RM), K64F (K64P144M120SF5RM) reference manuals',
            ['^MK22F', '^MK64F'], ('a', 2 * MHZ, 4 * MHZ, 48 * MHZ, 120 * MHZ), (120 * MHZ, 60 * MHZ, 50 * MHZ, 25 * MHZ),
            variants=[{'devices': ['^MK22FN128V'], 'limits': {'core': {'max': 100 * MHZ}, 'pll': {'max': 100 * MHZ}, 'bus': {'max': 50 * MHZ}}}]),
    kinetis('kinetis_k65_k66', 'Kinetis K65/K66 MCG clock tree', 'K66 reference manual K66P144M180SF5RMV2', ['^MK6[56]F'],
            ('b', 8 * MHZ, 16 * MHZ, 90 * MHZ, 180 * MHZ), (180 * MHZ, 60 * MHZ, 60 * MHZ, 28 * MHZ)),
    kinetis('kinetis_k80_k82', 'Kinetis K80/K82 MCG clock tree', 'K80/K82 reference manual K80P121M150SF5RM', ['^MK8[02]F'],
            ('b', 8 * MHZ, 16 * MHZ, 90 * MHZ, 150 * MHZ), (150 * MHZ, 75 * MHZ, 75 * MHZ, 25 * MHZ)),
    kinetis('kinetis_kv4x', 'Kinetis KV4x MCG clock tree', 'KV4x reference manual KV4XP100M168RM', ['^MKV4[246]F'],
            ('b', 8 * MHZ, 16 * MHZ, 90 * MHZ, 168 * MHZ), (168 * MHZ, 84 * MHZ, 84 * MHZ, 24 * MHZ), oscsel=False, irc48m=False),
    kinetis('kinetis_kv5x', 'Kinetis KV5x MCG clock tree', 'KV5x reference manual KV5XP144M240RM', ['^MKV5[68]F'],
            ('b', 8 * MHZ, 16 * MHZ, 90 * MHZ, 240 * MHZ), (240 * MHZ, 120 * MHZ, 60 * MHZ, 25 * MHZ), oscsel=False, irc48m=False),
    ics('kinetis_ke02', 'Kinetis KE02 ICS clock tree', 'MCUXpresso SDK MKE02Z4 fsl_clock.c (ICS FLL factor 1024, 32 kHz IRC)',
        ['^MKE02Z'], 32000, 1024, 40 * MHZ, 20 * MHZ, clkdiv=False),
    ics('kinetis_ke04_ke06', 'Kinetis KE04 / KE06 ICS clock tree', 'NXP MKE04Z4 / MKE06Z4 DFP 14.0.0 fsl_clock.c (ICS FLL factor 1280, 37.5 kHz IRC)',
        ['^MKE0[46]Z'], 37500, 1280, 48 * MHZ, 24 * MHZ, clkdiv=True),
    scg('kinetis_ke1xz_48m', 'Kinetis KE14Z / KE15Z / KE16Z (48 MHz) SCG clock tree', 'MCUXpresso SDK MKE14Z4 / MKE16Z4, FRDM-KE15Z clock_config.c',
        [r'^MKE1[456]Z\d+V\w\w4$'], 8 * MHZ, [48 * MHZ], lpfll=[48 * MHZ], run=48 * MHZ, slow_min=2),
    scg('kinetis_ke1xz_72m', 'Kinetis KE12Z / KE13Z / KE14Z / KE15Z / KE17Z (72 MHz) SCG clock tree',
        'KE1xZP100M72SF1 data sheet table 31, MCUXpresso SDK MKE17Z7, FRDM-KE17Z clock_config.c',
        [r'^MKE1[2-7]Z\d+V\w\w7$'], 8 * MHZ, [48 * MHZ, 52 * MHZ, 56 * MHZ, 60 * MHZ], lpfll=[48 * MHZ, 72 * MHZ], run=72 * MHZ, slow_min=2),
    scg('kinetis_ke1xz_96m', 'Kinetis KE12Z / KE13Z / KE17Z (96 MHz) SCG clock tree',
        'KE1xZP100M96SF0 data sheet table 41, MCUXpresso SDK MKE17Z9, FRDM-KE17Z512 clock_config.c',
        [r'^MKE1[237]Z\d+V\w\w9$'], 8 * MHZ, [48 * MHZ, 52 * MHZ, 56 * MHZ, 60 * MHZ], lpfll=[48 * MHZ, 72 * MHZ, 96 * MHZ],
        run=72 * MHZ, hsrun=96 * MHZ, slow_min=2),
    scg('kinetis_ke1xf', 'Kinetis KE14F / KE16F / KE18F SCG clock tree', 'KE1xFP100M168SF0 data sheet table 34 and SPLL specifications',
        ['^MKE1[468]F'], 8 * MHZ, [48 * MHZ], spll=True, run=120 * MHZ, hsrun=168 * MHZ, bus=(60 * MHZ, 84 * MHZ), slow=25 * MHZ),
    scg('kinetis_kl28_k32l2a', 'Kinetis KL28Z / K32 L2A SCG clock tree',
        'AN12680 (RUN 72 MHz, HSRUN 96 MHz, slow clock 24 MHz), FRDM-K32L2A4S clock_config.c; SPLL limits as KE1xF',
        ['^MKL28Z', '^K32L2A'], 8 * MHZ, [48 * MHZ, 52 * MHZ, 56 * MHZ, 60 * MHZ], spll=True, run=72 * MHZ, hsrun=96 * MHZ),
    scg('kinetis_kw45', 'KW45 SCG clock tree', 'KW45 data sheet table 27 (VDD_CORE 1.1 V), KW45B41Z-EVK clock_config.c',
        ['^KW45'], 6 * MHZ, [48 * MHZ, 64 * MHZ, 96 * MHZ], run=96 * MHZ, bus=(96 * MHZ, 96 * MHZ)),
]


DEF_CHECKED = {'kinetis_ke02', 'kinetis_ke04_ke06', 'kinetis_ke1xz_48m', 'kinetis_ke1xz_72m', 'kinetis_ke1xz_96m',
               'kinetis_ke1xf', 'kinetis_kl28_k32l2a', 'kinetis_kw45'} | JOBG_CHECKED


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        # the MCG graphs use alternative fields (A|B) for systemInit's own registers: only the ICS / SCG graphs
        if item is None or item['id'] not in DEF_CHECKED:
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
        print(f'wrote {write_graph(item, f"nxp_kinetis/{item["id"]}.json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
