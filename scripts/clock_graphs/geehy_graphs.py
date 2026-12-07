"""Write the Geehy (APM32 / G32) clock graphs (clock_graphs/geehy/*.json).

Written from the Geehy device packs (system_<part>.c, RCM drivers, SVD files) for the fields the core_packages
system library applies (system/src/geehy/<folder>/init_clock.c):
  STM32F0-style RCM (APM32F030/F051/F070/F071/F072/F091, APM32A091, APM32E030, APM32F035, APM32M3514):
       PLL input = HSI / 2, or HSE / PLLDIV (RCM_CFG2.PLLDIVCFG); parts with a 2-bit RCM_CFG1.PLLSRCSEL and HSI48
       (F07x/F091/A091) also HSI / PLLDIV and HSI48 / PLLDIV; PLL = input x 2..16 (RCM_CFG1.PLLMULCFG);
       SYSCLK = HSI 8 MHz, HSE, PLL or HSI48 (RCM_CFG1.SCLKSEL); HCLK = SYSCLK / AHBPSC, PCLK = HCLK / APB1PSC.
       Maximum HCLK 48 MHz (F030/F051/F07x/F091/A091) or 72 MHz (E030/F035/M3514).
  STM32F1-style RCM (APM32F103, APM32E103, APM32A103, APM32S103): PLL input = HSI / 2 or HSE / 1 or 2
       (RCM_CFG.PLLSRCSEL, PLLHSEPSC), PLL = input x 2..16 (RCM_CFG.PLLMULCFG); connectivity line (APM32F105/F107):
       PLL input = HSI / 2 or (HSE or PLL2, RCM_CFG2.PLLPSC1SRC) / PLLPSC1, PLL = input x 4..9 or 6.5, PLL2 = HSE /
       PLLPSC2 x PLL2MUL (8..14, 16, 20); SYSCLK = HSI, HSE or PLL; HCLK = SYSCLK / AHBPSC, PCLK1 / PCLK2 = HCLK /
       APB1PSC / APB2PSC. Maximum HCLK 96 MHz (F103/F105/F107/S103, A103CB) or 120 MHz (E103, A103RE/VE), PCLK1 at
       most half of it.
  STM32F4-style RCM (APM32F405/F407/F411/F415/F417/F423/F425/F427/F465, APM32A407, G32F462/F463/F464): PLL input
       = HSI 16 MHz or HSE (RCM_PLL1CFG.PLLCLKS) / PLLB (VCO input 0.95-2.1 MHz) x PLL1A (VCO) / PLL1C; USB / SDIO
       / RNG clock = VCO / PLLD (48 MHz); SYSCLK = HSI, HSE or PLL; HCLK = SYSCLK / AHBPSC, PCLK1 / PCLK2 (/ PCLK3 on
       G32F46x, RCM_CFG3) = HCLK / APB1PSC / APB2PSC (/ APB3PSC). APM32F402/F403 use the STM32F1-style RCM (120 MHz).
  APM32F445/F446 SCG (S32K-style): core clock = HSI 48 MHz or LSI 8 MHz (SCG_RUNCLKCTRL.SYSCLKSSEL) / CCLKDIVRCFG,
       bus clock = core / BCLKDIVRCFG, slow (flash) clock = core / SCLKDIVRCFG; the system PLL needs SYSOSC (not
       modelled: the system library uses the internal oscillators in RUN mode).
  G32F031/G32M3114/G32M3115/G32M3122 RCC: HCLK = HSI 64 MHz / HSIDIV / AHBCLKDIV, PCLK = HCLK / APBCLKDIV;
  G32M3101 SCU: SYSCLK = HSI 64 MHz or LSI 32.768 kHz (SCU_SCCR.SW), HCLK = SYSCLK / HDIV, PCLK = HCLK / PDIV.
  APM32F003 RCM: master clock = HIRC 48 MHz / HIRCDIV, HXT or LIRC 128 kHz (RCM_MCC); HCLK = master / CPUDIV.
  BMP561 SYSCTRL: HCLK = HSICLK 4 MHz / HSICLKDIV / SYSCLKDIV, PCLK = HCLK / APBCLKDIV.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/geehy_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, fixed_div, graph, mux, rule, span

AHB = [(1, 0), (2, 8), (4, 9), (8, 10), (16, 11), (64, 12), (128, 13), (256, 14), (512, 15)]
APB = [(1, 0), (2, 4), (4, 5), (8, 6), (16, 7)]
HSE_RANGE = {'label': 'HSE crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 32 * MHZ}


def pack(name):
    return 'Geehy %s (system_%s.c, RCM driver, SVD)' % (name, name.lower().replace('_dfp', ''))


def f0(graph_id, title, source, devices, hclk_max, pllsrc2, hsi48):
    """STM32F0-style RCM (see the module docstring)."""
    nodes = [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        fixed_div('hsi2', 'HSI / 2', 1, 0, 'hsi', 2),
        external('hse', 'HSE', 0, 2, en('RCM_CTRL1.HSEEN', 1 << 16),
                 tooltip='External crystal 4-32 MHz on OSC_IN / OSC_OUT (or an external clock with HSE bypass)'),
    ]
    if hsi48:
        nodes.append(fixed('hsi48', 'HSI48 48 MHz', 0, 4, 48 * MHZ, en('RCM_CTRL2.HSI48EN', 1 << 16)))
    if pllsrc2:
        choices = [('hsi2', 'HSI / 2', 'hsi2', 0)]
        if hsi48:
            choices.append(('hsi', 'HSI', 'hsi', 1 << 15))
        choices.append(('hse', 'HSE', 'hse', 2 << 15))
        if hsi48:
            choices.append(('hsi48', 'HSI48', 'hsi48', 3 << 15))
    else:
        choices = [('hsi2', 'HSI / 2', 'hsi2', 0), ('hse', 'HSE', 'hse', 1 << 16)]
    nodes += [
        mux('pllsrc', 'PLL source (PLLSRCSEL)', 2, 1, 'RCM_CFG1.PLLSRCSEL', choices),
        factors('plldiv', 'PLL input divider (PLLDIVCFG)', 3, 1, 'pllsrc', 'RCM_CFG2.PLLDIVCFG', 0,
                [(n, n - 1) for n in range(1, 17)], bypass="sel.pllsrc == 'hsi2'", tooltip='Not used with HSI / 2.'),
        factors('pll', 'PLL x n (PLLMULCFG)', 4, 1, 'plldiv', 'RCM_CFG1.PLLMULCFG', 18,
                [(n, n - 2) for n in range(2, 17)], op='mul', max=hclk_max),
    ]
    sys_choices = [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll', 2)]
    if hsi48:
        sys_choices.append(('hsi48', 'HSI48', 'hsi48', 3))
    nodes += [
        mux('sysclk', 'SYSCLK (SCLKSEL)', 5, 0, 'RCM_CFG1.SCLKSEL', sys_choices, max=hclk_max),
        factors('hclk', 'HCLK / core clock (AHBPSC)', 6, 0, 'sysclk', 'RCM_CFG1.AHBPSC', 4, AHB, max=hclk_max,
                consumer=True),
        factors('pclk', 'PCLK / APB (APB1PSC)', 7, 0, 'hclk', 'RCM_CFG1.APB1PSC', 8, APB, max=hclk_max, consumer=True),
    ]
    item = graph(graph_id, title, source, devices, 'hclk', {'hse': dict(HSE_RANGE)}, nodes,
                 settings=['RCM_CTRL1.HSEBCFG'],
                 constraints=[rule("sel.sysclk != 'pll' || sel.pllsrc == 'hsi2' || "
                                   "(f.plldiv >= 1000000 && f.plldiv <= 24000000)", 'PLL input must be 1-24 MHz.')])
    item['vendor'] = 'Geehy'
    return item


def f1(graph_id, title, source, devices, hclk_max, cl=False, apb2_max=None):
    """STM32F1-style RCM (see the module docstring)."""
    nodes = [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        fixed_div('hsi2', 'HSI / 2', 1, 0, 'hsi', 2),
        external('hse', 'HSE', 0, 2, en('RCM_CTRL.HSEEN', 1 << 16),
                 tooltip='External crystal (or an external clock with HSE bypass)'),
    ]
    if cl:
        nodes += [
            factors('pllpsc2', 'PLL2 input divider (PLLPSC2)', 1, 3, 'hse', 'RCM_CFG2.PLLPSC2', 4,
                    [(n, n - 1) for n in range(1, 17)]),
            factors('pll2', 'PLL2 x n (PLL2MUL)', 2, 3, 'pllpsc2', 'RCM_CFG2.PLL2MUL', 8,
                    [(n, n - 2) for n in range(8, 15)] + [(16, 14), (20, 15)], op='mul',
                    enable=en('RCM_CTRL.PLL2EN', 1 << 26)),
            mux('psc1src', 'PLLPSC1 input (PLLPSC1SRC)', 3, 2, 'RCM_CFG2.PLLPSC1SRC',
                [('hse', 'HSE', 'hse', 0), ('pll2', 'PLL2', 'pll2', 1 << 16)]),
            factors('pllpsc1', 'PLL input divider (PLLPSC1)', 4, 2, 'psc1src', 'RCM_CFG2.PLLPSC1', 0,
                    [(n, n - 1) for n in range(1, 17)]),
            mux('pllsrc', 'PLL source (PLLSRCSEL)', 5, 1, 'RCM_CFG.PLLSRCSEL',
                [('hsi2', 'HSI / 2', 'hsi2', 0), ('psc1', 'PLLPSC1', 'pllpsc1', 1 << 16)]),
            factors('pll', 'PLL x n (PLLMULCFG)', 6, 1, 'pllsrc', 'RCM_CFG.PLLMULCFG', 18,
                    [(n, n - 2) for n in range(4, 10)] + [(6.5, 13)], op='mul', max=hclk_max),
        ]
        x = 7
    else:
        nodes += [
            factors('hsediv', 'HSE divider (PLLHSEPSC)', 1, 2, 'hse', 'RCM_CFG.PLLHSEPSC', 17, [(1, 0), (2, 1)]),
            mux('pllsrc', 'PLL source (PLLSRCSEL)', 2, 1, 'RCM_CFG.PLLSRCSEL',
                [('hsi2', 'HSI / 2', 'hsi2', 0), ('hse', 'HSE', 'hsediv', 1 << 16)]),
            factors('pll', 'PLL x n (PLLMULCFG)', 3, 1, 'pllsrc', 'RCM_CFG.PLLMULCFG', 18,
                    [(n, n - 2) for n in range(2, 17)], op='mul', max=hclk_max),
        ]
        x = 4
    nodes += [
        mux('sysclk', 'SYSCLK (SCLKSEL)', x, 0, 'RCM_CFG.SCLKSEL',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll', 2)], max=hclk_max),
        factors('hclk', 'HCLK / core clock (AHBPSC)', x + 1, 0, 'sysclk', 'RCM_CFG.AHBPSC', 4, AHB, max=hclk_max,
                consumer=True),
        factors('pclk1', 'PCLK1 / APB1 (APB1PSC)', x + 2, 0, 'hclk', 'RCM_CFG.APB1PSC', 8, APB, max=hclk_max // 2,
                consumer=True),
        factors('pclk2', 'PCLK2 / APB2 (APB2PSC)', x + 2, 1, 'hclk', 'RCM_CFG.APB2PSC', 11, APB, max=apb2_max or hclk_max,
                consumer=True),
    ]
    hse = dict(HSE_RANGE, max=(25 if cl else 16) * MHZ)
    item = graph(graph_id, title, source, devices, 'hclk', {'hse': hse}, nodes, settings=['RCM_CTRL.HSEBCFG'])
    item['vendor'] = 'Geehy'
    return item


def f00x():
    nodes = [
        fixed('hirc', 'HIRC 48 MHz', 0, 0, 48 * MHZ, tooltip='48 MHz internal RC'),
        factors('hircdiv', 'HIRC divider (HIRCDIV)', 1, 0, 'hirc', 'RCM_CLKDIV.HIRCDIV', 3, [(1, 0), (2, 1), (4, 2), (8, 3)]),
        {k: v for k, v in external('hxt', 'HXT', 0, 1, None, tooltip='External crystal 1-24 MHz').items()
         if k != 'enable'},
        fixed('lirc', 'LIRC 128 kHz', 0, 2, 128000, tooltip='128 kHz internal RC'),
        mux('master', 'Master clock (MCC)', 2, 1, 'RCM_MCC.MCC',
            [('hirc', 'HIRC', 'hircdiv', 0xE1), ('hxt', 'HXT', 'hxt', 0xB4), ('lirc', 'LIRC', 'lirc', 0xD2)]),
        factors('hclk', 'HCLK / core clock (CPUDIV)', 3, 1, 'master', 'RCM_CLKDIV.CPUDIV', 0,
                [(1 << n, n) for n in range(8)], max=48 * MHZ, consumer=True),
    ]
    item = graph('apm32f003', 'APM32F003 clock tree', pack('APM32F00x_DFP'), ['^APM32F003'], 'hclk',
                 {'hxt': {'label': 'HXT crystal frequency', 'default': 8 * MHZ, 'min': 1 * MHZ, 'max': 24 * MHZ}},
                 nodes)
    item['vendor'] = 'Geehy'
    return item


def bmp561():
    nodes = [
        fixed('hsi', 'HSICLK 4 MHz', 0, 0, 4 * MHZ, tooltip='4 MHz internal clock'),
        factors('hsidiv', 'HSICLK divider (HSICLKDIV)', 1, 0, 'hsi', 'SYSCTRL_HSICLKCR.HSICLKDIV', 3,
                [(1 << n, n) for n in range(4)]),
        factors('hclk', 'HCLK / core clock (SYSCLKDIV)', 2, 0, 'hsidiv', 'SYSCTRL_SCCR.SYSCLKDIV', 0,
                [(1 << n, n) for n in range(8)], max=4 * MHZ, consumer=True),
        factors('pclk', 'PCLK / APB (APBCLKDIV)', 3, 0, 'hclk', 'SYSCTRL_SCCR.APBCLKDIV', 4,
                [(1 << n, n) for n in range(4)], consumer=True),
    ]
    item = graph('bmp561', 'BMP561 clock tree', pack('BMP561_DFP'), ['^BMP561'], 'hclk', {}, nodes)
    item['vendor'] = 'Geehy'
    return item


def f4(graph_id, title, source, devices, hclk_max, apb1_max, apb2_max, vco_max, apb3_max=None):
    """STM32F4-style RCM (see the module docstring)."""
    nodes = [
        fixed('hsi', 'HSI 16 MHz', 0, 0, 16 * MHZ, tooltip='16 MHz internal RC'),
        external('hse', 'HSE', 0, 2, en('RCM_CTRL.HSEEN', 1 << 16),
                 tooltip='External crystal 4-26 MHz (or an external clock with HSE bypass)'),
        mux('pllsrc', 'PLL source (PLLCLKS)', 1, 1, 'RCM_PLL1CFG.PLLCLKS',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1 << 22)]),
        span('pllb', 'PLL input divider (PLLB)', 2, 1, 'pllsrc', 'RCM_PLL1CFG.PLLB', 0, 2, 63, 'div',
             min=950000, max=2100000, tooltip='VCO input: 0.95-2.1 MHz.'),
        span('pll1a', 'VCO x n (PLL1A)', 3, 1, 'pllb', 'RCM_PLL1CFG.PLL1A', 6, 50, 432, 'mul', min=100 * MHZ,
             max=vco_max, enable=en('RCM_CTRL.PLL1EN', 1 << 24), tooltip='VCO output frequency.'),
        factors('pll1c', 'PLL output divider (PLL1C)', 4, 1, 'pll1a', 'RCM_PLL1CFG.PLL1C', 16,
                [(2, 0), (4, 1), (6, 2), (8, 3)], max=hclk_max),
        span('plld', 'USB / SDIO / RNG divider (PLLD)', 4, 3, 'pll1a', 'RCM_PLL1CFG.PLLD', 24, 2, 15, 'div',
             max=48 * MHZ, consumer=True, tooltip='USB OTG FS, SDIO and RNG need 48 MHz.'),
        mux('sysclk', 'SYSCLK (SCLKSEL)', 5, 0, 'RCM_CFG.SCLKSEL',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll1c', 2)], max=hclk_max),
        factors('hclk', 'HCLK / core clock (AHBPSC)', 6, 0, 'sysclk', 'RCM_CFG.AHBPSC', 4, AHB, max=hclk_max,
                consumer=True),
        factors('pclk1', 'PCLK1 / APB1 (APB1PSC)', 7, 0, 'hclk', 'RCM_CFG.APB1PSC', 10, APB, max=apb1_max,
                consumer=True),
        factors('pclk2', 'PCLK2 / APB2 (APB2PSC)', 7, 1, 'hclk', 'RCM_CFG.APB2PSC', 13, APB, max=apb2_max,
                consumer=True),
    ]
    if apb3_max:
        nodes.append(factors('pclk3', 'PCLK3 / APB3 (APB3PSC)', 7, 2, 'hclk', 'RCM_CFG3.APB3PSC', 0, APB,
                             max=apb3_max, consumer=True))
    item = graph(graph_id, title, source, devices, 'hclk',
                 {'hse': dict(HSE_RANGE, max=26 * MHZ)}, nodes, settings=['RCM_CTRL.HSEBCFG'])
    item['vendor'] = 'Geehy'
    return item


def scg():
    nodes = [
        fixed('hsi', 'HSI 48 MHz', 0, 0, 48 * MHZ, tooltip='48 MHz internal RC'),
        fixed('lsi', 'LSI 8 MHz', 0, 1, 8 * MHZ, tooltip='8 MHz internal RC (high range)'),
        mux('sysclk', 'System clock source (SYSCLKSSEL)', 1, 0, 'SCG_RUNCLKCTRL.SYSCLKSSEL',
            [('hsi', 'HSI', 'hsi', 3 << 24), ('lsi', 'LSI', 'lsi', 2 << 24)]),
        factors('core', 'Core clock (CCLKDIVRCFG)', 2, 0, 'sysclk', 'SCG_RUNCLKCTRL.CCLKDIVRCFG', 16,
                [(n, n - 1) for n in range(1, 17)], max=80 * MHZ, consumer=True),
        factors('bus', 'Bus clock (BCLKDIVRCFG)', 3, 0, 'core', 'SCG_RUNCLKCTRL.BCLKDIVRCFG', 4,
                [(n, n - 1) for n in range(1, 17)], max=48 * MHZ, consumer=True),
        factors('slow', 'Slow / flash clock (SCLKDIVRCFG)', 3, 1, 'core', 'SCG_RUNCLKCTRL.SCLKDIVRCFG', 0,
                [(n, n - 1) for n in range(1, 9)], max=26670000, consumer=True),
    ]
    item = graph('apm32f445', 'APM32F445/F446 clock tree (RUN mode)', pack('APM32F445_446_DFP'),
                 ['^APM32F44[56]'], 'core', {}, nodes)
    item['vendor'] = 'Geehy'
    return item


def g32m31(scu):
    if scu:
        nodes = [
            fixed('hsi', 'HSI 64 MHz', 0, 0, 64 * MHZ, tooltip='64 MHz internal RC'),
            fixed('lsi', 'LSI 32.768 kHz', 0, 1, 32768, tooltip='32.768 kHz internal RC'),
            mux('sysclk', 'SYSCLK (SW)', 1, 0, 'SCU_SCCR.SW', [('hsi', 'HSI', 'hsi', 0), ('lsi', 'LSI', 'lsi', 1)]),
            factors('hclk', 'HCLK / core clock (HDIV)', 2, 0, 'sysclk', 'SCU_SCCR.HDIV', 4,
                    [(1 << n, n) for n in range(8)], max=64 * MHZ, consumer=True),
            factors('pclk', 'PCLK / APB (PDIV)', 3, 0, 'hclk', 'SCU_SCCR.PDIV', 8,
                    [(1 << n, n) for n in range(8)], max=64 * MHZ, consumer=True),
        ]
        item = graph('g32m3101', 'G32M3101 clock tree', pack('G32M3101_DFP'), ['^G32M3101'], 'hclk', {}, nodes)
    else:
        nodes = [
            fixed('hsi', 'HSI 64 MHz', 0, 0, 64 * MHZ, tooltip='64 MHz internal RC'),
            factors('sysclk', 'SYSCLK (HSIDIV)', 1, 0, 'hsi', 'RCC_CFG.HSIDIV', 12, [(1 << n, n) for n in range(4)]),
            factors('hclk', 'HCLK / core clock (AHBCLKDIV)', 2, 0, 'sysclk', 'RCC_CFG.AHBCLKDIV', 4,
                    [(1 << n, n) for n in range(8)], max=64 * MHZ, consumer=True),
            factors('pclk', 'PCLK / APB (APBCLKDIV)', 3, 0, 'hclk', 'RCC_CFG.APBCLKDIV', 8,
                    [(1 << n, n) for n in range(4)], max=64 * MHZ, consumer=True),
        ]
        item = graph('g32f031', 'G32F031/G32M3114/G32M3115/G32M3122 clock tree', pack('G32F031_DFP'),
                     ['^G32F031', '^G32M311[45]', '^G32M3122'], 'hclk', {}, nodes)
    item['vendor'] = 'Geehy'
    return item


GRAPHS = [
    f0('apm32f030', 'APM32F030 clock tree', pack('APM32F0xx_DFP'), ['^APM32F030'], 48 * MHZ, True, False),
    f0('apm32f051', 'APM32F051 clock tree', pack('APM32F0xx_DFP'), ['^APM32F051'], 48 * MHZ, False, False),
    f0('apm32f07x', 'APM32F070/F071/F072 clock tree', pack('APM32F0xx_DFP'), ['^APM32F07[012]'], 48 * MHZ, True, True),
    f0('apm32f091', 'APM32F091 clock tree', pack('APM32F0xx_DFP'), ['^APM32F091'], 48 * MHZ, True, True),
    f0('apm32a091', 'APM32A091 clock tree', pack('APM32A0xx_DFP'), ['^APM32A091'], 48 * MHZ, True, True),
    f0('apm32e030', 'APM32E030 clock tree', pack('APM32E030_DFP'), ['^APM32E030'], 72 * MHZ, False, False),
    f0('apm32f035', 'APM32F035 clock tree', pack('APM32F035_DFP'), ['^APM32F035'], 72 * MHZ, False, False),
    f0('apm32m3514', 'APM32M3514 clock tree', pack('APM32M35XX_DFP'), ['^APM32M35'], 72 * MHZ, False, False),
    f00x(),
    bmp561(),
    f1('apm32f103', 'APM32F103 clock tree', pack('APM32F1xx_DFP'), ['^APM32F103'], 96 * MHZ),
    f1('apm32f105', 'APM32F105/F107 clock tree', pack('APM32F1xx_DFP'), ['^APM32F10[57]'], 96 * MHZ, cl=True),
    f1('apm32e103', 'APM32E103 clock tree', pack('APM32E1xx_DFP'), ['^APM32E103'], 120 * MHZ),
    f1('apm32a103', 'APM32A103xB clock tree', pack('APM32A10x_DFP'), ['^APM32A103.B'], 96 * MHZ),
    f1('apm32a103e', 'APM32A103xE clock tree', pack('APM32A10x_DFP'), ['^APM32A103.E'], 120 * MHZ),
    f1('apm32s103', 'APM32S103 clock tree', pack('APM32S1xx_DFP'), ['^APM32S103'], 96 * MHZ),
    f1('apm32f402', 'APM32F402/F403 clock tree', pack('APM32F4xx_DFP'), ['^APM32F40[23]'], 120 * MHZ,
       apb2_max=60 * MHZ),
    f4('apm32f40x', 'APM32F405/F407/F415/F417/F465, APM32A407 clock tree', pack('APM32F4xx_DFP'),
       ['^APM32F40[57]', '^APM32F41[57]', '^APM32F465', '^APM32A407'], 168 * MHZ, 42 * MHZ, 84 * MHZ, 432 * MHZ),
    f4('apm32f411', 'APM32F411 clock tree', pack('APM32F4xx_DFP'), ['^APM32F411'], 100 * MHZ, 50 * MHZ, 100 * MHZ,
       432 * MHZ),
    f4('apm32f423', 'APM32F423 clock tree', pack('APM32F4xx_DFP'), ['^APM32F423'], 192 * MHZ, 48 * MHZ, 96 * MHZ,
       480 * MHZ),
    f4('apm32f425', 'APM32F425/F427 clock tree', pack('APM32F4xx_DFP'), ['^APM32F42[57]'], 240 * MHZ, 60 * MHZ,
       120 * MHZ, 480 * MHZ),
    f4('g32f462', 'G32F462 clock tree', pack('G32F463_DFP'), ['^G32F462'], 168 * MHZ, 48 * MHZ, 96 * MHZ,
       480 * MHZ, apb3_max=96 * MHZ),
    f4('g32f463', 'G32F463/F464 clock tree', pack('G32F463_DFP'), ['^G32F46[34]'], 192 * MHZ, 48 * MHZ, 96 * MHZ,
       480 * MHZ, apb3_max=96 * MHZ),
    scg(),
    g32m31(False),
    g32m31(True),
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
        print(f'wrote {write_graph(item, f"geehy/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
