"""Write the NXP LPC8xx / LPC11xx - LPC18xx / LPC40xx / LPC43xx / LPC51U68 / LPC54xxx / LPC55xx clock graphs (clock_graphs/nxp_lpc/*.json).

Written from the Keil LPC1100_DFP 1.4.1 / LPC1200_DFP 1.0.2 / LPC800_DFP 1.10.2 system files and SVDs and the
MCUXpresso SDK clock drivers (LPC845, LPC865, LPC804 fsl_clock.c, LPC8N04 fsl_clock.h) for the fields the
core_packages system library applies (system/src/nxp/<folder>/init_clock.c, written by gen_syscon):
  Classic SYSCON PLL (LPC11xx, LPC11xxLV, LPC11Cxx, LPC11D14, LPC11Axx, LPC112x, LPC11Uxx, LPC11Exx, LPC11E6x,
       LPC11U6x, LPC122x, LPC81x, LPC82x, LPC83x):
       PLL input = IRC 12 MHz or system oscillator (SYSPLLCLKSEL), 10-25 MHz;
       PLL output = input x M (SYSPLLCTRL.MSEL, 1..32), at most 100 MHz; FCCO = 2 x P x output (SYSPLLCTRL.PSEL,
       P = 1/2/4/8) must be 156-320 MHz;
       main clock = IRC, PLL input or PLL output (MAINCLKSEL; the watchdog oscillator is not offered);
       system clock = main clock / SYSAHBCLKDIV (1..16 offered). LPC810 (8 pins) has no crystal pins.
  LPC84x / LPC86x: FRO oscillator 18/24/30 MHz (LPC84x) or 36/48/60 MHz (LPC86x) set through the ROM API
       (FROOSCCTRL.FREQ in the definition), FRO = oscillator direct or / 2 (FROOSCCTRL.FRO_DIRECT), FRO_DIV = FRO / 2;
       PLL input = FRO, external clock (system oscillator) or FRO_DIV (SYSPLLCLKSEL), PLL as above;
       pre-PLL main clock = FRO, external clock or FRO_DIV (MAINCLKSEL); main clock = pre-PLL clock or PLL output
       (MAINCLKPLLSEL); system clock = main clock / SYSAHBCLKDIV.
  LPC802 / LPC804: FRO oscillator set to 30 MHz by the system library, FRO = 15 MHz, FRO_DIV = 7.5 MHz;
       main clock = FRO or FRO_DIV (MAINCLKSEL); system clock = main clock / SYSAHBCLKDIV.
  LPC8N04: SFRO 8 MHz / 2^SYSCLKDIV (SYSCLKCTRL).
  LPC13xx / LPC13Uxx (Keil LPC1300_DFP 1.1.1): classic SYSCON PLL as above, at most 72 MHz.
  LPC15xx (Keil LPC1500_DFP 1.2.2, LPCOpen chip_15xx; core_packages gen_job_c.py): main clock A = IRC, system
       oscillator or watchdog oscillator (503 kHz) (MAINCLKSELA); PLL input = IRC or system oscillator
       (SYSPLLCLKSEL); PLL output = input x M (MSEL, 1..64), FCCO = 2 x P x output (PSEL bits 7:6) 156-320 MHz;
       main clock = main clock A, PLL input or PLL output (MAINCLKSELB); system clock = main clock / SYSAHBCLKDIV.
  LPC175x / LPC176x (Keil LPC1700_DFP 2.7.2, UM10360): sysclk = IRC 4 MHz or main oscillator (CLKSRCSEL);
       PLL0 FCCO = 2 x M x sysclk / N (MSEL0 6..128 offered, NSEL0 1..32) 275-550 MHz; CPU clock = FCCO (PLL0
       connected, PLL0CON = 3) or sysclk (PLL0 off) / CCLKCFG divider (1..32, at least 2 with PLL0).
  LPC177x / LPC178x / LPC407x / LPC408x (Keil LPC4000_DFP 2.2.2, UM10470): sysclk = IRC 12 MHz or main oscillator
       (CLKSRCSEL); PLL0 output = sysclk x M (1..32), FCCO = 2 x P x output 156-320 MHz; CPU clock = sysclk or
       PLL0 output (CCLKSEL bit 8) / CCLKDIV (1..31); APB peripheral clock = the same source / PCLKDIV.
  LPC18xx / LPC43xx CGU (Keil LPC1800_DFP 2.11.1 / LPC4300_DFP 2.10.2, UM10430 / UM10503; core_packages
       gen_job_d.py): CPU clock = BASE_M3_CLK / BASE_M4_CLK source IRC 12 MHz, crystal oscillator or PLL1;
       PLL1 input IRC or crystal, N 1..4, M 1..256; direct mode output = M x input / N = FCCO, integer mode
       (FBSEL) output = M x input / N with FCCO = 2 x P x output, non-integer mode output = (M x input / N) / (2 x P);
       FCCO 156-320 MHz. Above 110 MHz the system library ramps only in direct mode (rule).
  LPC51U68 / LPC5410x / LPC5411x / LPC546xx (MCUXpresso SDK fsl_clock.c / fsl_power.c, LPC54102_DFP power library;
       core_packages gen_job_e.py): main clock A = FRO 12 MHz (IRC on LPC5410x), external clock (LPC546xx system
       oscillator) or FRO_HF 48 / 96 MHz (MAINCLKSELA); PLL input = FRO 12 MHz / IRC or system oscillator
       (SYSPLLCLKSEL); N (NDEC, or DIRECTI = bypass), M (MDEC) and P (PDEC, or DIRECTO = bypass) LFSR-encoded as the
       SDK pllEncodeN / pllEncodeM / pllEncodeP; FCCO = (input / N) x M x (BYPASSCCODIV2 ? 1 : 2), 75-150 MHz
       (LPC51U68 / 5410x / 5411x) or 2 x M x input / N, 275-550 MHz (LPC546xx); PLL output = FCCO or FCCO / 2P;
       SELP / SELI derived from M (pllFindSel); main clock = main clock A, PLL input or PLL output (MAINCLKSELB);
       system clock = main clock / AHBCLKDIV.
  LPC55xx (MCUXpresso SDK LPC55S06 / LPC55S16 / LPC55S69 / LPC55S36 fsl_clock.c, fsl_power.c; core_packages
       gen_job_e.py): main clock A = FRO 12 MHz or FRO_HF 96 MHz (MAINCLKSELA); PLL0 input = FRO 12 MHz (PLL0CLKSEL);
       FCCO = M x input / N (MDIV_EXT 1..255, NDEC 1..32 or BYPASSPREDIV), 275-550 MHz; PLL0 output = FCCO
       (BYPASSPOSTDIV) or FCCO / 2P (PDEC); SELP / SELI derived from M (LPC55 pllFindSel); main clock = main clock A
       or PLL0 (MAINCLKSELB); system clock = main clock / AHBCLKDIV.
Maximum system clock: database max_speed (LPC11xx 50, LPC12xx 45, LPC81x-84x 30, LPC864 48, LPC865 60, LPC80x 15,
LPC8N04 8, LPC13xx / LPC15xx 72, LPC175x / LPC176x 100 (LPC1759 / LPC1769 120), LPC177x-LPC408x 120, LPC18xx 180,
LPC43xx 204, LPC51U68 / LPC5411x 150, LPC5410x 100, LPC546xx 180 (LPC54628 220), LPC550x / LPC55S0x 96, other LPC55xx 150 MHz). Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_lpc_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's system clock equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, external, factors, fixed, fixed_div, graph, mux, rule, span

SRC_11 = 'Keil LPC1100_DFP 1.4.1 (system_LPC11xx.c, system_LPC11Uxx.c, system_LPC11E6x.c ...), LPC1100 SVDs'
SRC_12 = 'Keil LPC1200_DFP 1.0.2 (system_LPC122x.c, LPC122x.svd)'
SRC_8 = 'Keil LPC800_DFP 1.10.2 (system_LPC83x.c, LPC81x/82x/83x SVDs)'
XTAL = {'label': 'System oscillator (crystal) frequency', 'default': 12 * MHZ, 'min': 1 * MHZ, 'max': 25 * MHZ}


def sysclk(x, y, source, maximum):
    return span('sysclk', 'System clock (SYSAHBCLKDIV)', x, y, source, 'SYSCON_SYSAHBCLKDIV.DIV', 0, 1, 16, 'div',
                max=maximum * MHZ, consumer=True)


def pll_nodes(x, y, src):
    return [
        span('pll', 'System PLL x M (MSEL)', x, y, src, 'SYSCON_SYSPLLCTRL.MSEL', 0, 1, 32, 'mul', offset=-1,
             max=100 * MHZ, tooltip='PLL output = input x M, at most 100 MHz'),
        factors('fcco', 'FCCO = 2 x P (PSEL)', x + 1, y + 1, 'pll', 'SYSCON_SYSPLLCTRL.PSEL', 5,
                [(2, 0), (4, 1), (8, 2), (16, 3)], op='mul', tooltip='Current-controlled oscillator: 156-320 MHz'),
    ]


def pll_rules(used):
    return [rule(f'!({used}) || (f.pllsrc >= 10000000 && f.pllsrc <= 25000000)', 'PLL input must be 10-25 MHz.'),
            rule(f'!({used}) || (f.fcco >= 156000000 && f.fcco <= 320000000)',
                 'PLL FCCO (2 x P x PLL output) must be 156-320 MHz: change PSEL.')]


def osc_bits(xtal):
    """crystal source node, settings and derive for the system oscillator."""
    if not xtal:
        return [], {}, [], []
    node = external('sysosc', 'System oscillator', 0, 2, None, tooltip='Crystal (or external clock, BYPASS) on XTALIN / XTALOUT')
    del node['enable']
    derive = [{'field': 'SYSCON_SYSOSCCTRL.FREQRANGE', 'cases': [{'when': 'in.sysosc > 20000000', 'value': hexv(2)}],
               'default': hexv(0)}]
    return [node], {'sysosc': dict(XTAL)}, ['SYSCON_SYSOSCCTRL.BYPASS'], derive


def syspll(graph_id, title, source, devices, maximum, xtal=True):
    """Classic SYSCON PLL (see the module docstring)."""
    onodes, inputs, settings, derive = osc_bits(xtal)
    nodes = [fixed('irc', 'IRC 12 MHz', 0, 0, 12 * MHZ, tooltip='12 MHz internal RC oscillator')] + onodes
    nodes += [mux('pllsrc', 'PLL input (SYSPLLCLKSEL)', 1, 1, 'SYSCON_SYSPLLCLKSEL.SEL',
                  [('irc', 'IRC', 'irc', 0)] + ([('sysosc', 'System oscillator', 'sysosc', 1)] if xtal else []))]
    nodes += pll_nodes(2, 1, 'pllsrc')
    nodes += [mux('mainclk', 'Main clock (MAINCLKSEL)', 4, 0, 'SYSCON_MAINCLKSEL.SEL',
                  [('irc', 'IRC', 'irc', 0), ('pllin', 'PLL input', 'pllsrc', 1), ('pllout', 'PLL output', 'pll', 3)]),
              sysclk(5, 0, 'mainclk', maximum)]
    constraints = pll_rules("sel.mainclk == 'pllout'")
    item = graph(graph_id, title, source, devices, 'sysclk', inputs, nodes, settings=settings, derive=derive,
                 constraints=constraints)
    item['vendor'] = 'NXP'
    return item


def fro(graph_id, title, source, devices, maximum, freqs, xtal=True):
    """LPC84x / LPC86x FRO + system PLL (see the module docstring)."""
    onodes, inputs, settings, derive = osc_bits(xtal)
    ext = [('ext', 'External clock (system oscillator)', 'sysosc', 1)] if xtal else []
    nodes = [{'id': 'froosc', 'label': 'FRO oscillator (ROM API)', 'kind': 'source', 'x': 0, 'y': 0,
              'tooltip': 'FRO oscillator frequency, set through the ROM set_fro_frequency API',
              'options': [{'id': str(f), 'label': f'{f} MHz', 'mul': f * MHZ,
                           'set': {'SYSCON_FROOSCCTRL.FREQ': hexv(i)}} for i, f in enumerate(freqs)]},
             {'id': 'fro', 'label': 'FRO (FRO_DIRECT)', 'kind': 'divider', 'x': 1, 'y': 0,
              'options': [{'id': '1', 'label': '/1 (direct)', 'from': 'froosc', 'div': 1,
                           'set': {'SYSCON_FROOSCCTRL.FRO_DIRECT': hexv(1 << 17)}},
                          {'id': '2', 'label': '/2', 'from': 'froosc', 'div': 2,
                           'set': {'SYSCON_FROOSCCTRL.FRO_DIRECT': hexv(0)}}]},
             fixed_div('frodiv', 'FRO_DIV (/2)', 2, 1, 'fro', 2)] + onodes
    nodes += [mux('pllsrc', 'PLL input (SYSPLLCLKSEL)', 3, 2, 'SYSCON_SYSPLLCLKSEL.SEL',
                  [('fro', 'FRO', 'fro', 0)] + ext + [('frodiv', 'FRO_DIV', 'frodiv', 3)])]
    nodes += pll_nodes(4, 2, 'pllsrc')
    nodes += [mux('mainpre', 'Main clock source (MAINCLKSEL)', 4, 0, 'SYSCON_MAINCLKSEL.SEL',
                  [('fro', 'FRO', 'fro', 0)] + ext + [('frodiv', 'FRO_DIV', 'frodiv', 3)]),
              mux('mainclk', 'Main clock (MAINCLKPLLSEL)', 6, 0, 'SYSCON_MAINCLKPLLSEL.SEL',
                  [('pre', 'Main clock source', 'mainpre', 0), ('pll', 'System PLL', 'pll', 1)]),
              sysclk(7, 0, 'mainclk', maximum)]
    constraints = pll_rules("sel.mainclk == 'pll'")
    item = graph(graph_id, title, source, devices, 'sysclk', inputs, nodes, settings=settings, derive=derive,
                 constraints=constraints)
    item['vendor'] = 'NXP'
    return item


def fro80(graph_id, title, source, devices, maximum):
    nodes = [fixed('fro', 'FRO 15 MHz', 0, 0, 15 * MHZ,
                   tooltip='FRO oscillator set to 30 MHz by the system library (ROM API), FRO = oscillator / 2'),
             fixed_div('frodiv', 'FRO_DIV (/2)', 1, 1, 'fro', 2),
             mux('mainclk', 'Main clock (MAINCLKSEL)', 2, 0, 'SYSCON_MAINCLKSEL.SEL',
                 [('fro', 'FRO', 'fro', 0), ('frodiv', 'FRO_DIV', 'frodiv', 3)]),
             sysclk(3, 0, 'mainclk', maximum)]
    item = graph(graph_id, title, source, devices, 'sysclk', {}, nodes)
    item['vendor'] = 'NXP'
    return item


def sfro(graph_id, title, source, devices, maximum):
    nodes = [fixed('sfro', 'SFRO 8 MHz', 0, 0, 8 * MHZ, tooltip='System free-running oscillator'),
             factors('sysclk', 'System clock (SYSCLKDIV)', 1, 0, 'sfro', 'SYSCON_SYSCLKCTRL.SYSCLKDIV', 1,
                     [(1 << n, n) for n in range(8)], max=maximum * MHZ, consumer=True)]
    item = graph(graph_id, title, source, devices, 'sysclk', {}, nodes)
    item['vendor'] = 'NXP'
    return item


MAINOSC = {'label': 'Main oscillator (crystal) frequency', 'default': 12 * MHZ, 'min': 1 * MHZ, 'max': 25 * MHZ}


def lpc15(graph_id, title, source, devices, maximum):
    """LPC15xx SYSCON (see the module docstring)."""
    onodes, inputs, settings, derive = osc_bits(True)
    nodes = [fixed('irc', 'IRC 12 MHz', 0, 0, 12 * MHZ, tooltip='12 MHz internal RC oscillator')] + onodes
    nodes += [fixed('wdtosc', 'Watchdog oscillator', 0, 3, 503000, tooltip='Watchdog oscillator, about 503 kHz'),
              mux('maina', 'Main clock A (MAINCLKSELA)', 1, 0, 'SYSCON_MAINCLKSELA.SEL',
                  [('irc', 'IRC', 'irc', 0), ('sysosc', 'System oscillator', 'sysosc', 1),
                   ('wdtosc', 'Watchdog oscillator', 'wdtosc', 2)]),
              mux('pllsrc', 'PLL input (SYSPLLCLKSEL)', 1, 1, 'SYSCON_SYSPLLCLKSEL.SEL',
                  [('irc', 'IRC', 'irc', 0), ('sysosc', 'System oscillator', 'sysosc', 1)]),
              span('pll', 'System PLL x M (MSEL)', 2, 1, 'pllsrc', 'SYSCON_SYSPLLCTRL.MSEL', 0, 1, 64, 'mul', offset=-1,
                   max=100 * MHZ, tooltip='PLL output = input x M'),
              factors('fcco', 'FCCO = 2 x P (PSEL)', 3, 2, 'pll', 'SYSCON_SYSPLLCTRL.PSEL', 6,
                      [(2, 0), (4, 1), (8, 2), (16, 3)], op='mul', tooltip='Current-controlled oscillator: 156-320 MHz'),
              mux('mainclk', 'Main clock (MAINCLKSELB)', 4, 0, 'SYSCON_MAINCLKSELB.SEL',
                  [('maina', 'Main clock A', 'maina', 0), ('pllin', 'PLL input', 'pllsrc', 1),
                   ('pllout', 'PLL output', 'pll', 2)]),
              sysclk(5, 0, 'mainclk', maximum)]
    item = graph(graph_id, title, source, devices, 'sysclk', inputs, nodes, settings=settings, derive=derive,
                 constraints=pll_rules("sel.mainclk == 'pllout'"))
    item['vendor'] = 'NXP'
    return item


def mainosc_bits():
    node = external('mainosc', 'Main oscillator', 0, 1, None, tooltip='Crystal on XTAL1 / XTAL2')
    del node['enable']
    derive = [{'field': 'SC_SCS.OSCRANGE', 'cases': [{'when': 'in.mainosc > 20000000', 'value': hexv(0x10)}],
               'default': hexv(0)}]
    return node, {'mainosc': dict(MAINOSC)}, derive


def lpc17(graph_id, title, source, devices, maximum):
    """LPC175x / LPC176x PLL0 (see the module docstring)."""
    onode, inputs, derive = mainosc_bits()
    nodes = [fixed('irc', 'IRC 4 MHz', 0, 0, 4 * MHZ, tooltip='4 MHz internal RC oscillator'), onode,
             mux('clksrc', 'sysclk (CLKSRCSEL)', 1, 0, 'SC_CLKSRCSEL.CLKSRC',
                 [('irc', 'IRC', 'irc', 0), ('mainosc', 'Main oscillator', 'mainosc', 1)]),
             span('pll0n', 'PLL0 / N (NSEL0)', 2, 1, 'clksrc', 'SC_PLL0CFG.NSEL0', 16, 1, 32, 'div', offset=-1),
             span('pll0m', 'PLL0 x M (MSEL0)', 3, 1, 'pll0n', 'SC_PLL0CFG.MSEL0', 0, 6, 128, 'mul', offset=-1),
             {'id': 'fcco', 'label': 'PLL0 FCCO (x2)', 'kind': 'multiplier', 'x': 4, 'y': 1,
              'tooltip': 'FCCO = 2 x M x input / N, 275-550 MHz',
              'options': [{'id': '2', 'label': 'x2', 'from': 'pll0m', 'mul': 2}]},
             mux('cpusrc', 'CPU clock source (PLL0CON)', 5, 0, 'SC_PLL0CON.PLLC0',
                 [('sysclk', 'sysclk (PLL0 off)', 'clksrc', 0), ('pll0', 'PLL0 connected', 'fcco', 3)]),
             span('cclk', 'CPU clock (CCLKCFG)', 6, 0, 'cpusrc', 'SC_CCLKCFG.CCLKSEL', 0, 1, 32, 'div', offset=-1,
                  max=maximum * MHZ, consumer=True)]
    constraints = [rule("sel.cpusrc != 'pll0' || (f.fcco >= 275000000 && f.fcco <= 550000000)",
                        'PLL0 FCCO (2 x M x input / N) must be 275-550 MHz: change M or N.'),
                   rule("sel.cpusrc != 'pll0' || f.cclk < f.fcco",
                        'With PLL0 connected the CPU clock divider must be at least / 2.')]
    item = graph(graph_id, title, source, devices, 'cclk', inputs, nodes, derive=derive, constraints=constraints)
    item['vendor'] = 'NXP'
    return item


def lpc40(graph_id, title, source, devices, maximum):
    """LPC177x / LPC178x / LPC407x / LPC408x PLL0 (see the module docstring)."""
    onode, inputs, derive = mainosc_bits()
    nodes = [fixed('irc', 'IRC 12 MHz', 0, 0, 12 * MHZ, tooltip='12 MHz internal RC oscillator'), onode,
             mux('clksrc', 'sysclk (CLKSRCSEL)', 1, 0, 'SC_CLKSRCSEL.CLKSRC',
                 [('irc', 'IRC', 'irc', 0), ('mainosc', 'Main oscillator', 'mainosc', 1)]),
             span('pll', 'PLL0 x M (MSEL)', 2, 1, 'clksrc', 'SC_PLL0CFG.MSEL', 0, 1, 32, 'mul', offset=-1,
                  tooltip='PLL0 output = sysclk x M'),
             factors('fcco', 'FCCO = 2 x P (PSEL)', 3, 2, 'pll', 'SC_PLL0CFG.PSEL', 5,
                     [(2, 0), (4, 1), (8, 2), (16, 3)], op='mul', tooltip='Current-controlled oscillator: 156-320 MHz'),
             mux('cpusrc', 'CPU clock source (CCLKSEL)', 4, 0, 'SC_CCLKSEL.CCLKSEL',
                 [('sysclk', 'sysclk', 'clksrc', 0), ('pll0', 'PLL0 output', 'pll', 0x100)]),
             span('cclk', 'CPU clock (CCLKDIV)', 5, 0, 'cpusrc', 'SC_CCLKSEL.CCLKDIV', 0, 1, 31, 'div',
                  max=maximum * MHZ, consumer=True),
             span('pclk', 'Peripheral clock (PCLKDIV)', 5, 1, 'cpusrc', 'SC_PCLKSEL.PCLKDIV', 0, 1, 31, 'div',
                  max=maximum * MHZ, consumer=True)]
    constraints = [rule("sel.cpusrc != 'pll0' || (f.clksrc >= 1000000 && f.clksrc <= 25000000)",
                        'PLL0 input must be 1-25 MHz.'),
                   rule("sel.cpusrc != 'pll0' || (f.fcco >= 156000000 && f.fcco <= 320000000)",
                        'PLL0 FCCO (2 x P x PLL0 output) must be 156-320 MHz: change PSEL.')]
    item = graph(graph_id, title, source, devices, 'cclk', inputs, nodes, derive=derive, constraints=constraints)
    item['vendor'] = 'NXP'
    return item


def cgu(graph_id, title, source, devices, maximum, base):
    """LPC18xx / LPC43xx CGU PLL1 + BASE_Mx_CLK (see the module docstring)."""
    xtal = {'label': 'Crystal oscillator frequency', 'default': 12 * MHZ, 'min': 1 * MHZ, 'max': 25 * MHZ}
    node = external('xtal', 'Crystal oscillator', 0, 1, None, tooltip='Crystal (or external clock, BYPASS) on XTAL1 / XTAL2')
    del node['enable']
    derive = [{'field': 'CGU_XTAL_OSC_CTRL.HF', 'cases': [{'when': 'in.xtal > 20000000', 'value': hexv(4)}],
               'default': hexv(0)}]
    pf = 'CGU_PLL1_CTRL.'
    modes = [{'id': 'direct', 'label': 'Direct (output = FCCO)', 'from': 'pll1m', 'div': 1,
              'set': {pf + 'DIRECT': hexv(0x80), pf + 'FBSEL': hexv(0), pf + 'PSEL': hexv(0)}}]
    for i, p in enumerate((1, 2, 4, 8)):
        modes.append({'id': f'int_p{p}', 'label': f'Integer mode, P = {p} (FCCO = {2 * p} x output)', 'from': 'pll1m',
                      'div': 1, 'set': {pf + 'DIRECT': hexv(0), pf + 'FBSEL': hexv(0x40), pf + 'PSEL': hexv(i << 8)}})
    for i, p in enumerate((1, 2, 4, 8)):
        modes.append({'id': f'frac_p{p}', 'label': f'Non-integer mode, / {2 * p} (2 x P)', 'from': 'pll1m',
                      'div': 2 * p, 'set': {pf + 'DIRECT': hexv(0), pf + 'FBSEL': hexv(0), pf + 'PSEL': hexv(i << 8)}})
    nodes = [fixed('irc', 'IRC 12 MHz', 0, 0, 12 * MHZ, tooltip='12 MHz internal RC oscillator'), node,
             mux('pll1src', 'PLL1 input (CLK_SEL)', 1, 1, pf + 'CLK_SEL',
                 [('irc', 'IRC', 'irc', 0x01000000), ('xtal', 'Crystal oscillator', 'xtal', 0x06000000)]),
             span('pll1n', 'PLL1 / N (NSEL)', 2, 1, 'pll1src', pf + 'NSEL', 12, 1, 4, 'div', offset=-1),
             span('pll1m', 'PLL1 x M (MSEL)', 3, 1, 'pll1n', pf + 'MSEL', 16, 1, 256, 'mul', offset=-1,
                  tooltip='M x input / N: FCCO in direct and non-integer mode, PLL1 output in integer mode'),
             {'id': 'pll1', 'label': 'PLL1 output (DIRECT / FBSEL / PSEL)', 'kind': 'divider', 'x': 4, 'y': 1,
              'options': modes},
             mux('base', f'BASE_{base}_CLK (CLK_SEL)', 5, 0, f'CGU_BASE_{base}_CLK.CLK_SEL',
                 [('irc', 'IRC', 'irc', 0x01000000), ('xtal', 'Crystal oscillator', 'xtal', 0x06000000),
                  ('pll1', 'PLL1', 'pll1', 0x09000000)]),
             {'id': 'cpu', 'label': f'CPU clock (Cortex-{base})', 'kind': 'divider', 'x': 6, 'y': 0,
              'options': [{'id': '1', 'label': '/1', 'from': 'base', 'div': 1}], 'max': maximum * MHZ,
              'consumer': True}]
    used = "sel.base == 'pll1'"
    fcco = "(f.pll1m >= 156000000 && f.pll1m <= 320000000)"
    rules = [rule(f"!({used}) || (f.pll1src >= 1000000 && f.pll1src <= 50000000)", 'PLL1 input must be 1-50 MHz.'),
             rule(f"!({used}) || (sel.pll1 != 'direct' && sel.pll1 != 'frac_p1' && sel.pll1 != 'frac_p2' && "
                  f"sel.pll1 != 'frac_p4' && sel.pll1 != 'frac_p8') || {fcco}",
                  'PLL1 FCCO (M x input / N) must be 156-320 MHz: change M or N.')]
    for p in (1, 2, 4, 8):
        rules.append(rule(f"!({used}) || sel.pll1 != 'int_p{p}' || "
                          f"(f.pll1m * {2 * p} >= 156000000 && f.pll1m * {2 * p} <= 320000000)",
                          f'PLL1 FCCO ({2 * p} x output in integer mode) must be 156-320 MHz: change PSEL.'))
    rules.append(rule(f"!({used}) || sel.pll1 == 'direct' || f.cpu <= 110000000",
                      'Above 110 MHz use PLL1 direct mode (the system library ramps the CPU clock only in direct mode).'))
    item = graph(graph_id, title, source, devices, 'cpu', {'xtal': xtal}, nodes, settings=['CGU_XTAL_OSC_CTRL.BYPASS'],
                 derive=derive, constraints=rules)
    item['vendor'] = 'NXP'
    return item


def enc_n(n):
    """SDK pllEncodeN (NDEC)."""
    if n in (0, 1, 2):
        return (0x3FF, 0x302, 0x202)[n]
    x = 0x080
    for _ in range(n, 0x100 + 1):
        x = (((x ^ (x >> 2) ^ (x >> 3) ^ (x >> 4)) & 1) << 7) | ((x >> 1) & 0x7F)
    return x & 0x3FF


def enc_p(p):
    """SDK pllEncodeP (PDEC)."""
    if p in (0, 1, 2):
        return (0x7F, 0x62, 0x42)[p]
    x = 0x10
    for _ in range(p, 0x20 + 1):
        x = (((x ^ (x >> 2)) & 1) << 4) | ((x >> 1) & 0xF)
    return x & 0x7F


def enc_m(m):
    """SDK pllEncodeM (MDEC)."""
    if m in (0, 1, 2):
        return (0x1FFFF, 0x18003, 0x10003)[m]
    x = 0x4000
    for _ in range(m, 0x8000 + 1):
        x = (((x ^ (x >> 1)) & 1) << 14) | ((x >> 1) & 0x3FFF)
    return x & 0x1FFFF


def runs(func, mmax):
    """derive cases for a value that follows M = f.pll_m / f.pll_n (1..mmax): consecutive M with the same value
    become one case 'M < last + 0.5'; the last run is the default."""
    out, start = [], 1
    for m in range(2, mmax + 2):
        if m == mmax + 1 or func(m) != func(start):
            out.append((m - 1, func(start)))
            start = m
    cases = [{'when': f'f.pll_m < {last + 0.5:g} * f.pll_n', 'value': hexv(v)} for last, v in out[:-1]]
    return cases, hexv(out[-1][1])


def sel_derive(mmax, ctrl='SYSCON_SYSPLLCTRL', lpc55=False):
    """SDK pllFindSel as derive rules (M = f.pll_m / f.pll_n).
    LPC51U68 / LPC54xxx: SELP = M / 2 + 1 below 60, else 31; SELI = (M & 0x3C) + 4 below 60, else 4 x (1024 / (M + 9)).
    LPC55xx: SELP = min(M / 4 + 1, 31); SELI = min(2 x (M / 4) + 3 below 122, else 8000 / M, 63)."""
    if lpc55:
        selp = lambda m: min((m >> 2) + 1, 31)
        seli = lambda m: min(2 * (m // 4) + 3 if m < 122 else 8000 // m, 63)
    else:
        selp = lambda m: (m >> 1) + 1 if m < 60 else 31
        seli = lambda m: min((m & 0x3C) + 4 if m < 60 else 4 * (1024 // (m + 9)), 63)
    rules = []
    for name, func, lsb in (('SELP', selp, 10), ('SELI', seli, 4)):
        cases, default = runs(lambda m: func(m) << lsb, mmax)
        rules.append({'field': f'{ctrl}.{name}', 'cases': cases, 'default': default})
    return rules


def lpc55(graph_id, title, source, devices, maximum):
    """LPC55xx FRO / PLL0 (see the module docstring)."""
    c = 'SYSCON_PLL0CTRL.'
    pre = [{'id': 'direct', 'label': '/1 (pre-divider bypassed)', 'from': 'pllsrc', 'div': 1,
            'set': {c + 'BYPASSPREDIV': hexv(0x80000)}}]
    pre += [{'id': f'n{n}', 'label': f'/{n}', 'from': 'pllsrc', 'div': n,
             'set': {'SYSCON_PLL0NDEC.NDEC': hexv(n), c + 'BYPASSPREDIV': hexv(0)}} for n in range(1, 33)]
    mul = [{'id': f'm{m}', 'label': f'x{m}', 'from': 'pll_n', 'mul': m,
            'set': {'SYSCON_PLL0SSCG1.MDIV_EXT': hexv(m << 10)}} for m in range(1, 256)]
    post = [{'id': 'direct', 'label': '/1 (post divider bypassed)', 'from': 'pll_m', 'div': 1,
             'set': {c + 'BYPASSPOSTDIV': hexv(0x100000)}}]
    post += [{'id': f'p{p}', 'label': f'/{2 * p} (P = {p})', 'from': 'pll_m', 'div': 2 * p,
              'set': {'SYSCON_PLL0PDEC.PDEC': hexv(p), c + 'BYPASSPOSTDIV': hexv(0)}} for p in range(1, 32)]
    nodes = [fixed('fro12', 'FRO 12 MHz', 0, 0, 12 * MHZ, tooltip='FRO 12 MHz output of the FRO192M'),
             fixed('frohf', 'FRO_HF 96 MHz', 0, 1, 96 * MHZ, tooltip='FRO 96 MHz output of the FRO192M'),
             mux('maina', 'Main clock A (MAINCLKSELA)', 1, 0, 'SYSCON_MAINCLKSELA.SEL',
                 [('fro12', 'FRO 12 MHz', 'fro12', 0), ('frohf', 'FRO_HF 96 MHz', 'frohf', 3)]),
             mux('pllsrc', 'PLL0 input (PLL0CLKSEL)', 1, 2, 'SYSCON_PLL0CLKSEL.SEL', [('fro12', 'FRO 12 MHz', 'fro12', 0)]),
             {'id': 'pll_n', 'label': 'PLL0 / N (NDEC, BYPASSPREDIV)', 'kind': 'divider', 'x': 2, 'y': 2, 'options': pre},
             {'id': 'pll_m', 'label': 'PLL0 FCCO = x M (MDIV_EXT)', 'kind': 'multiplier', 'x': 3, 'y': 2, 'options': mul,
              'tooltip': 'FCCO = M x input / N, 275-550 MHz; SELP / SELI follow M'},
             {'id': 'pll_out', 'label': 'PLL0 output (BYPASSPOSTDIV, PDEC)', 'kind': 'divider', 'x': 4, 'y': 2,
              'options': post},
             mux('mainclk', 'Main clock (MAINCLKSELB)', 5, 0, 'SYSCON_MAINCLKSELB.SEL',
                 [('maina', 'Main clock A', 'maina', 0), ('pll0', 'PLL0', 'pll_out', 1)]),
             span('sysclk', 'System clock (AHBCLKDIV)', 6, 0, 'mainclk', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 256, 'div',
                  offset=-1, max=maximum * MHZ, consumer=True)]
    rules = [rule("sel.mainclk != 'pll0' || (f.pll_m >= 275000000 && f.pll_m <= 550000000)",
                  'PLL0 FCCO (M x input / N) must be 275-550 MHz: change N or M.')]
    item = graph(graph_id, title, source, devices, 'sysclk', {}, nodes,
                 derive=sel_derive(255, 'SYSCON_PLL0CTRL', lpc55=True), constraints=rules)
    item['vendor'] = 'NXP'
    return item


def epll(graph_id, title, source, devices, maximum, rc, cco, div2, frohf, sysosc):
    """LPC51U68 / LPC5410x / LPC5411x / LPC546xx encoded system PLL (see the module docstring)."""
    rcid = rc.split()[0].lower()
    nodes = [fixed(rcid, rc, 0, 0, 12 * MHZ, tooltip=f'{rc} internal oscillator')]
    inputs, settings, derive = {}, [], []
    srca = [(rcid, rc.split()[0], rcid, 0)]
    pllsrc = [(rcid, rc.split()[0], rcid, 0)]
    if sysosc:
        node = external('sysosc', 'System oscillator', 0, 2, None, tooltip='Crystal (or external clock, BYPASS) on XTALIN / XTALOUT')
        del node['enable']
        nodes.append(node)
        inputs['sysosc'] = dict(XTAL)
        settings.append('SYSCON_SYSOSCCTRL.BYPASS')
        derive.append({'field': 'SYSCON_SYSOSCCTRL.FREQRANGE', 'cases': [{'when': 'in.sysosc > 20000000', 'value': hexv(2)}],
                       'default': hexv(0)})
        srca.append(('ext', 'External clock (system oscillator)', 'sysosc', 1))
        pllsrc.append(('ext', 'External clock (system oscillator)', 'sysosc', 1))
    if frohf:
        nodes.append({'id': 'frohf', 'label': 'FRO_HF (FROCTRL.SEL)', 'kind': 'source', 'x': 0, 'y': 1,
                      'tooltip': 'FRO high-frequency output, factory trimmed',
                      'options': [{'id': '48', 'label': '48 MHz', 'mul': 48 * MHZ, 'set': {'SYSCON_FROCTRL.SEL': hexv(0)}},
                                  {'id': '96', 'label': '96 MHz', 'mul': 96 * MHZ,
                                   'set': {'SYSCON_FROCTRL.SEL': hexv(0x4000)}}]})
        srca.append(('frohf', 'FRO_HF', 'frohf', 3))
    c = 'SYSCON_SYSPLLCTRL.'
    mreg = 'SYSCON_SYSPLLSSCTRL0.MDEC' if div2 else 'SYSCON_SYSPLLMDEC.MDEC'
    pre = [{'id': 'direct', 'label': '/1 (pre-divider bypassed)', 'from': 'pllsrc', 'div': 1,
            'set': {c + 'DIRECTI': hexv(0x80000)}}]
    pre += [{'id': f'n{n}', 'label': f'/{n}', 'from': 'pllsrc', 'div': n,
             'set': {'SYSCON_SYSPLLNDEC.NDEC': hexv(enc_n(n)), c + 'DIRECTI': hexv(0)}} for n in range(1, 33)]
    mul = [{'id': f'm{m}', 'label': f'x{m}', 'from': 'pll_n', 'mul': m, 'set': {mreg: hexv(enc_m(m))}} for m in range(1, 256)]
    if div2:
        ccoopt = [{'id': 'x2', 'label': 'x2 (feedback / 2)', 'from': 'pll_m', 'mul': 2, 'set': {c + 'BYPASSCCODIV2': hexv(0)}},
                  {'id': 'x1', 'label': 'x1 (BYPASSCCODIV2)', 'from': 'pll_m', 'mul': 1,
                   'set': {c + 'BYPASSCCODIV2': hexv(0x10000)}}]
        ccotip = 'FCCO = (input / N) x M x (BYPASSCCODIV2 ? 1 : 2), %d-%d MHz' % cco
    else:
        ccoopt = [{'id': 'x2', 'label': 'x2', 'from': 'pll_m', 'mul': 2}]
        ccotip = 'FCCO = 2 x M x input / N, %d-%d MHz' % cco
    post = [{'id': 'direct', 'label': '/1 (post divider bypassed)', 'from': 'pll_cco', 'div': 1,
             'set': {c + 'DIRECTO': hexv(0x100000)}}]
    post += [{'id': f'p{p}', 'label': f'/{2 * p} (P = {p})', 'from': 'pll_cco', 'div': 2 * p,
              'set': {'SYSCON_SYSPLLPDEC.PDEC': hexv(enc_p(p)), c + 'DIRECTO': hexv(0)}} for p in range(1, 33)]
    nodes += [mux('maina', 'Main clock A (MAINCLKSELA)', 1, 0, 'SYSCON_MAINCLKSELA.SEL', srca),
              mux('pllsrc', 'PLL input (SYSPLLCLKSEL)', 1, 2, 'SYSCON_SYSPLLCLKSEL.SEL', pllsrc),
              {'id': 'pll_n', 'label': 'PLL / N (NDEC, DIRECTI)', 'kind': 'divider', 'x': 2, 'y': 2, 'options': pre},
              {'id': 'pll_m', 'label': 'PLL x M (MDEC)', 'kind': 'multiplier', 'x': 3, 'y': 2, 'options': mul,
               'tooltip': 'M, N and P are written LFSR-encoded; SELP / SELI follow M'},
              {'id': 'pll_cco', 'label': 'FCCO', 'kind': 'multiplier', 'x': 4, 'y': 2, 'options': ccoopt,
               'tooltip': ccotip},
              {'id': 'pll_out', 'label': 'PLL output (DIRECTO, PDEC)', 'kind': 'divider', 'x': 5, 'y': 2, 'options': post},
              mux('mainclk', 'Main clock (MAINCLKSELB)', 6, 0, 'SYSCON_MAINCLKSELB.SEL',
                  [('maina', 'Main clock A', 'maina', 0), ('pllin', 'PLL input', 'pllsrc', 1),
                   ('pllout', 'PLL output', 'pll_out', 2)]),
              span('sysclk', 'System clock (AHBCLKDIV)', 7, 0, 'mainclk', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 256, 'div',
                   offset=-1, max=maximum * MHZ, consumer=True)]
    derive += sel_derive(255)
    rules = [rule("sel.mainclk != 'pllout' || (f.pll_cco >= %d && f.pll_cco <= %d)" % (cco[0] * MHZ, cco[1] * MHZ),
                  'PLL FCCO must be %d-%d MHz: change N, M%s or P.' % (cco[0], cco[1], ', BYPASSCCODIV2' if div2 else ''))]
    item = graph(graph_id, title, source, devices, 'sysclk', inputs, nodes, settings=settings, derive=derive,
                 constraints=rules)
    item['vendor'] = 'NXP'
    return item


GRAPHS = [
    syspll('lpc11xx', 'NXP LPC11xx / LPC11Uxx / LPC11Exx SYSCON clock tree', SRC_11,
           ['^LPC110[124]', '^LPC111[0-5]', '^LPC112[45]', '^LPC11A', '^LPC11C', '^LPC11D', '^LPC11U[123]',
            '^LPC11E[13]'], 50),
    syspll('lpc11x6x', 'NXP LPC11E6x / LPC11U6x SYSCON clock tree', SRC_11, ['^LPC11[EU]6'], 50),
    syspll('lpc12xx', 'NXP LPC122x SYSCON clock tree', SRC_12, ['^LPC122'], 45),
    syspll('lpc810', 'NXP LPC810 SYSCON clock tree (no crystal pins)', SRC_8, ['^LPC810'], 30, xtal=False),
    syspll('lpc81x', 'NXP LPC811 / LPC812 SYSCON clock tree', SRC_8, ['^LPC81[12]'], 30),
    syspll('lpc82x', 'NXP LPC82x / LPC83x SYSCON clock tree', SRC_8, ['^LPC8[23]'], 30),
    fro('lpc84x', 'NXP LPC84x FRO / SYSCON clock tree', 'MCUXpresso SDK LPC845 fsl_clock.c, LPC84x SVD', ['^LPC84'], 30,
        (18, 24, 30)),
    fro('lpc864', 'NXP LPC864 FRO / SYSCON clock tree', 'MCUXpresso SDK LPC864/LPC865 fsl_clock.c', ['^LPC864'], 48,
        (36, 48, 60)),
    fro('lpc865', 'NXP LPC865 FRO / SYSCON clock tree', 'MCUXpresso SDK LPC865 fsl_clock.c', ['^LPC865'], 60,
        (36, 48, 60)),
    fro80('lpc80x', 'NXP LPC802 / LPC804 FRO clock tree', 'MCUXpresso SDK LPC804 fsl_clock.c, fsl_romapi.h',
          ['^LPC80[24]'], 15),
    sfro('lpc8n04', 'NXP LPC8N04 SFRO clock tree', 'MCUXpresso SDK LPC8N04 fsl_clock.h, LPC8N04 SVD', ['^LPC8N04'], 8),
    syspll('lpc13xx', 'NXP LPC1311 / LPC1313 / LPC1342 / LPC1343 SYSCON clock tree',
           'Keil LPC1300_DFP 1.1.1 (system_LPC13xx.c, LPC13xx.h)', ['^LPC13(11|13|42|43)'], 72),
    syspll('lpc13uxx', 'NXP LPC1315-LPC1317 / LPC1345-LPC1347 (LPC13Uxx) SYSCON clock tree',
           'Keil LPC1300_DFP 1.1.1 (system_LPC13Uxx.c, LPC13Uxx.h)', ['^LPC13(15|16|17|45|46|47)'], 72),
    lpc15('lpc15xx', 'NXP LPC15xx SYSCON clock tree',
          'Keil LPC1500_DFP 1.2.2 (system_LPC15xx.c, LPC15xx.h), LPCOpen chip_15xx (sysinit_15xx.c, clock_15xx.h)',
          ['^LPC15'], 72),
    lpc17('lpc17xx', 'NXP LPC175x / LPC176x PLL0 clock tree (100 MHz)',
          'Keil LPC1700_DFP 2.7.2 (system_LPC17xx.c, LPC17xx.h), UM10360', ['^LPC175[1-8]', '^LPC176[4-8]'], 100),
    lpc17('lpc1759_1769', 'NXP LPC1759 / LPC1769 PLL0 clock tree (120 MHz)',
          'Keil LPC1700_DFP 2.7.2 (system_LPC17xx.c, LPC17xx.h), UM10360', ['^LPC1759', '^LPC1769'], 120),
    lpc40('lpc177x_8x_40xx', 'NXP LPC177x / LPC178x / LPC407x / LPC408x PLL0 clock tree',
          'Keil LPC4000_DFP 2.2.2 (system_LPC407x_8x_177x_8x.c, LPC407x_8x_177x_8x.h), UM10470',
          ['^LPC17[78]', '^LPC40[78]'], 120),
    cgu('lpc18xx', 'NXP LPC18xx CGU clock tree (PLL1, BASE_M3_CLK)',
        'Keil LPC1800_DFP 2.11.1 (system_LPC18xx.c, LPC18xx.h), UM10430', ['^LPC18'], 180, 'M3'),
    cgu('lpc43xx', 'NXP LPC43xx CGU clock tree (PLL1, BASE_M4_CLK)',
        'Keil LPC4300_DFP 2.10.2 (system_LPC43xx.c, LPC43xx.h), UM10503', ['^LPC43'], 204, 'M4'),
    epll('lpc51u68_5411x', 'NXP LPC51U68 / LPC5411x FRO / system PLL clock tree',
         'MCUXpresso SDK LPC51U68 / LPC54114 fsl_clock.c, fsl_power.c', ['^LPC51U68', '^LPC5411'], 150,
         'FRO 12 MHz', (75, 150), True, True, False),
    epll('lpc5410x', 'NXP LPC5410x IRC / system PLL clock tree',
         'NXP LPC54102_DFP 12.0.1 fsl_clock.c, power library', ['^LPC5410'], 100, 'IRC 12 MHz', (75, 150), True, False,
         False),
    epll('lpc546xx', 'NXP LPC54605 - LPC54618 FRO / system PLL clock tree (180 MHz)',
         'MCUXpresso SDK LPC54608 fsl_clock.c, fsl_power.c', ['^LPC5460', '^LPC5461'], 180, 'FRO 12 MHz', (275, 550),
         False, True, True),
    epll('lpc54628', 'NXP LPC54628 FRO / system PLL clock tree (220 MHz)',
         'MCUXpresso SDK LPC54628 fsl_clock.c, fsl_power.c', ['^LPC5462'], 220, 'FRO 12 MHz', (275, 550), False, True, True),
    lpc55('lpc550x_55s0x', 'NXP LPC550x / LPC55S0x FRO / PLL0 clock tree (96 MHz)',
          'MCUXpresso SDK LPC55S06 fsl_clock.c, fsl_power.c', ['^LPC550', '^LPC55S0'], 96),
    lpc55('lpc551x_55s1x', 'NXP LPC551x / LPC55S1x FRO / PLL0 clock tree',
          'MCUXpresso SDK LPC55S16 fsl_clock.c, fsl_power.c', ['^LPC551', '^LPC55S1'], 150),
    lpc55('lpc552x_55s2x_55s6x', 'NXP LPC552x / LPC55S2x / LPC55S6x FRO / PLL0 clock tree',
          'MCUXpresso SDK LPC55S69 fsl_clock.c, fsl_power.c', ['^LPC552', '^LPC55S2', '^LPC55S6'], 150),
    lpc55('lpc553x_55s3x', 'NXP LPC553x / LPC55S3x FRO / PLL0 clock tree',
          'MCUXpresso SDK LPC55S36 fsl_clock.c, fsl_power.c', ['^LPC553', '^LPC55S3'], 150),
]


def check_definitions(def_dir):
    problems, checked = [], 0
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
        print(f'wrote {write_graph(item, f"nxp_lpc/{item["id"]}.json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
