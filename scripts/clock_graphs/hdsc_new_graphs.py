"""Write the clock graphs of the HDSC / XHSC families added in December 2026 (clock_graphs/hdsc/*.json): HC32A136 (as HC32L136), HC32A4A0, HC32F467,
HC32F4A2 and HC32F4A8 (as HC32F4A0: same CMU registers and the same PLL limits in the XHSC LL clk driver) and HC32M423 (HDSC DDL, clk driver).

Run:  python scripts/clock_graphs/hdsc_new_graphs.py
"""
import copy

from graphlib import REPO_ROOT, check_graph, write_graph
from hdsc_graphs import GRAPHS as OLD
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, span


def same(graph_id, title, like, source):
    item = copy.deepcopy(next(g for g in OLD if any('HC32' + like in d for d in g['devices'])))
    item.update({'id': graph_id, 'title': f'{title} clock tree', 'devices': [f'^{title}'], 'source': source})
    return item


def m423():
    p2 = [(1 << i, i) for i in range(7)]
    nodes = [
        fixed('hrc', 'HRC 16 MHz', 0, 0, 16 * MHZ, tooltip='Internal high-speed RC, 16 MHz (ICG words in the startup)'),
        fixed('mrc', 'MRC 8 MHz', 0, 1, 8 * MHZ, tooltip='Internal middle-speed RC (reset clock)'),
        fixed('lrc', 'LRC 32.768 kHz', 0, 2, 32768, tooltip='Internal low-speed RC'),
        external('xtal', 'XTAL', 0, 3, en('CMU_XTALCR.XTALSTP', 0, 1), tooltip='External high-speed crystal or clock input'),
        fixed('hrcpll', 'HRC 64 MHz (PLL input)', 0, 4, 64 * MHZ, tooltip='64 MHz HRC output for the PLL'),
        mux('pllsrc', 'PLL source (PLLSRC)', 1, 3, 'CMU_PLLCFGR.PLLSRC', [('xtal', 'XTAL', 'xtal', 0), ('hrc', 'HRC 64 MHz', 'hrcpll', 1 << 7)]),
        span('pllm', 'PLL input / M', 2, 3, 'pllsrc', 'CMU_PLLCFGR.PLLM', 0, 1, 8, 'div', offset=-1, min=4 * MHZ, max=12500000, tooltip='PLL input after M: 4-12.5 MHz'),
        span('vco', 'PLL VCO x N', 3, 3, 'pllm', 'CMU_PLLCFGR.PLLN', 8, 10, 60, 'mul', offset=-1, min=120 * MHZ, max=240 * MHZ, tooltip='PLL VCO: 120-240 MHz'),
        span('pllp', 'PLL output / P', 4, 3, 'vco', 'CMU_PLLCFGR.PLLP', 28, 2, 4, 'div', offset=-1, min=30 * MHZ, max=80 * MHZ, tooltip='PLL output: 30-80 MHz'),
        mux('sysclk', 'SYSCLK (CKSW)', 5, 1, 'CMU_CKSWR.CKSW',
            [('hrc', 'HRC', 'hrc', 0), ('mrc', 'MRC', 'mrc', 1), ('lrc', 'LRC', 'lrc', 2), ('xtal', 'XTAL', 'xtal', 3), ('pll', 'PLL P', 'pllp', 5)]),
        factors('hclk', 'HCLK / core clock (HCLKS)', 6, 0, 'sysclk', 'CMU_SCFGR.HCLKS', 24, p2, max=80 * MHZ, consumer=True),
        factors('pclk1', 'PCLK1 (PCLK1S)', 6, 1, 'sysclk', 'CMU_SCFGR.PCLK1S', 0, p2, max=80 * MHZ, consumer=True),
        factors('pclk4', 'PCLK4 (PCLK4S)', 6, 2, 'sysclk', 'CMU_SCFGR.PCLK4S', 12, p2, max=80 * MHZ, consumer=True),
    ]
    item = graph('hc32m423', 'HC32M423 clock tree', 'HDSC HC32M423 DDL (clk driver, clk_switch_sysclk example)', ['^HC32M423'], 'hclk',
                 {'xtal': {'label': 'XTAL frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 25 * MHZ}}, nodes,
                 settings=['CMU_XTALCFGR.XTALDRV', 'CMU_XTALCFGR.XTALMS', 'CMU_XTALCFGR.SUPDRV'])
    item['vendor'] = 'HDSC'
    return item


CSP = 'XHSC sdk-csp-hc32f4 (device header, LL clk driver)'
GRAPHS = [same('hc32a136', 'HC32A136', 'L136', 'HDSC HC32A136 data sheet V1.1, HC32L136 pack'),
          same('hc32a4a0', 'HC32A4A0', 'F4A0', 'XHSC HC32A4A0 data sheet Rev1.0, HDSC.HC32F4A0 pack')] + \
    [same('hc32' + n.lower(), 'HC32' + n, 'F4A0', CSP) for n in ('F467', 'F4A2', 'F4A8')] + [m423()]


if __name__ == '__main__':
    bad = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        bad = bad or bool(problems)
        print('wrote', write_graph(item, f'hdsc/{item["id"]}.json').relative_to(REPO_ROOT))
    raise SystemExit(1 if bad else 0)
