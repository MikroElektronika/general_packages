"""Write the clock graphs of the Geehy families added in December 2026 (clock_graphs/geehy/*.json): APM32A003 (same RCM as the APM32F003),
APM32A072 (same RCM as the APM32F072), G32F002 (HSI 48 MHz / LSI), G32F037 (PLL = input / PLLPREDIV x PLLMUL / PLLOUTDIV) and G32F401 / G32M4115
(PLL = HSI, HSE or HSE / 2 x PLLMUL). Sources: the APM32A003 / APM32A072 data sheets, the system files and DDL drivers of the Geehy DFP packs.

Run:  python scripts/clock_graphs/geehy_new_graphs.py
"""

from geehy_graphs import APB, f00x, f0
from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, span

POW4 = [(1 << n, n) for n in range(4)]


def a003():
    item = f00x()
    item.update({'id': 'apm32a003', 'title': 'APM32A003 clock tree', 'devices': ['^APM32A003'], 'source': 'Geehy APM32A003 data sheet, APM32F00x_DFP'})
    return item


def ddl(name):
    return 'Geehy %s (system file, DDL driver)' % name


def f002():
    nodes = [
        fixed('hsi', 'HSI 48 MHz', 0, 0, 48 * MHZ, tooltip='48 MHz internal RC'),
        factors('hsidiv', 'HSI divider (HSIDIV)', 1, 0, 'hsi', 'SCU_RCCFG.HSIDIV', 12, POW4),
        fixed('lsi', 'LSI 32.768 kHz', 0, 1, 32768, tooltip='32.768 kHz internal RC'),
        mux('sysclk', 'SYSCLK (SWSEL)', 2, 0, 'SCU_RCCFG.SWSEL', [('hsi', 'HSI', 'hsidiv', 0), ('lsi', 'LSI', 'lsi', 1)]),
        factors('hclk', 'HCLK / core clock (AHBCLKDIV)', 3, 0, 'sysclk', 'SCU_RCCFG.AHBCLKDIV', 4, POW4, max=48 * MHZ, consumer=True),
        factors('pclk', 'PCLK / APB (APBCLKDIV)', 4, 0, 'hclk', 'SCU_RCCFG.APBCLKDIV', 8, POW4, max=48 * MHZ, consumer=True),
    ]
    return graph('g32f002', 'G32F002 clock tree', ddl('G32F002_DFP'), ['^G32F002'], 'hclk', {}, nodes)


def f037():
    nodes = [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEEN', 1 << 16), tooltip='External crystal 4-32 MHz (or an external clock with HSE bypass)'),
        mux('pllsrc', 'PLL source (PLLSRCSEL)', 1, 1, 'RCC_PLLCFG.PLLSRCSEL', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1)]),
        factors('prediv', 'PLL input divider (PLLPREDIV)', 2, 1, 'pllsrc', 'RCC_PLLCFG.PLLPREDIV', 24, [(n, n) for n in range(1, 9)],
                min=4 * MHZ, max=32 * MHZ, tooltip='PLL input 4-32 MHz.'),
        span('vco', 'VCO x n (PLLMUL)', 3, 1, 'prediv', 'RCC_PLLCFG.PLLMUL', 16, 4, 63, 'mul', min=96 * MHZ, max=192 * MHZ,
             tooltip='VCO output 96-192 MHz.'),
        factors('pll', 'PLL output divider (PLLOUTDIV)', 4, 1, 'vco', 'RCC_PLLCFG.PLLOUTDIV', 8, [(2 * n, n) for n in range(1, 16)], max=72 * MHZ),
        mux('sysclk', 'SYSCLK (SWSEL)', 5, 0, 'RCC_CFG.SWSEL', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll', 2)],
            max=72 * MHZ),
        factors('hclk', 'HCLK / core clock (AHBCLKDIV)', 6, 0, 'sysclk', 'RCC_CFG.AHBCLKDIV', 4, [(1 << n, n) for n in range(8)], max=72 * MHZ,
                consumer=True),
        factors('pclk', 'PCLK / APB (APBCLKDIV)', 7, 0, 'hclk', 'RCC_CFG.APBCLKDIV', 8, POW4, max=72 * MHZ, consumer=True),
    ]
    return graph('g32f037', 'G32F037 clock tree', ddl('G32F037_DFP'), ['^G32F037'], 'hclk',
                 {'hse': {'label': 'HSE crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 32 * MHZ}}, nodes, settings=['RCC_CR.HSEBYPASSEN'])


def f401():
    ahb = [(1, 0), (2, 8), (4, 9), (8, 10), (16, 11), (32, 12), (64, 13), (128, 14), (256, 15)]
    nodes = [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        external('hse', 'HSE', 0, 2, en('RCC_CTRL.HSEEN', 1 << 16), tooltip='External crystal (or an external clock with HSE bypass)'),
        factors('hsediv', 'HSE divider (PLLHSEPSC)', 1, 2, 'hse', 'RCC_CFG.PLLHSEPSC', 17, [(1, 0), (2, 1)]),
        mux('pllsrc', 'PLL source (PLLSRCSEL)', 2, 1, 'RCC_CFG.PLLSRCSEL', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hsediv', 1 << 16)]),
        factors('pll', 'PLL x n (PLLMUL)', 3, 1, 'pllsrc', 'RCC_CFG.PLLMUL', 18, [(n, n - 2) for n in range(2, 17)] + [(n, n - 1) for n in range(17, 33)],
                op='mul', max=120 * MHZ),
        mux('sysclk', 'SYSCLK (SCLKSEL)', 4, 0, 'RCC_CFG.SCLKSEL', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll', 2)],
            max=120 * MHZ),
        factors('hclk', 'HCLK / core clock (AHBPSC)', 5, 0, 'sysclk', 'RCC_CFG.AHBPSC', 4, ahb, max=120 * MHZ, consumer=True),
        factors('pclk1', 'PCLK1 / APB1 (APB1PSC)', 6, 0, 'hclk', 'RCC_CFG.APB1PSC', 8, APB, max=120 * MHZ, consumer=True),
        factors('pclk2', 'PCLK2 / APB2 (APB2PSC)', 6, 1, 'hclk', 'RCC_CFG.APB2PSC', 11, APB, max=120 * MHZ, consumer=True),
    ]
    return graph('g32f401', 'G32F401/G32M4115 clock tree', ddl('G32F401_DFP'), ['^G32F401', '^G32M4115'], 'hclk',
                 {'hse': {'label': 'HSE crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 26 * MHZ}}, nodes, settings=['RCC_CTRL.HSEBCFG'])


GRAPHS = [a003(), f0('apm32a072', 'APM32A072 clock tree', 'Geehy APM32A072 data sheet, APM32F0xx_DFP', ['^APM32A072'], 48 * MHZ, True, True), f002(), f037(), f401()]


if __name__ == '__main__':
    bad = False
    for item in GRAPHS:
        item['vendor'] = 'Geehy'
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        bad = bad or bool(problems)
        print('wrote', write_graph(item, f'geehy/{item["id"]}.json').relative_to(REPO_ROOT))
    raise SystemExit(1 if bad else 0)
