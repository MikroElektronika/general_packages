"""Write the clock graphs of the TI MSPM0H / MSP32x031 and MSPS003 families (clock_graphs/ti/*.json).

The SYSCTL is the one of ti_graphs.py without SYSPLL, user trim and ULPCLK divider. Limits: MSPM0H321x data sheet
SLASFB9 (32 MHz), MSPM0C110x / MSPS003 data sheet SLASF90 (24 MHz). MSP32C031 / MSP32G031 are the MSPM0C1105 / C1106
under another name (device name mapping of the TI mspm0-sdk).

Run:  python scripts/clock_graphs/ti_mspm0h_graphs.py
"""

import copy

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ, en, external
from ti_graphs import MSPM0, MSPM0C

UNUSED = {'pllref', 'pdiv', 'vco', 'clk2x', 'clk0', 'clk1', 'pllout'}

MSPM0H = copy.deepcopy(MSPM0)
MSPM0H.update(id='mspm0h', title='MSPM0H / MSP32x031 clock tree', devices=['^MSPM0H', '^MSP32[CG]031'],
              source='MSPM0H321x data sheet SLASFB9, MSPM0C1105 / C1106 data sheet, TI mspm0-sdk SYSCTL headers')
MSPM0H.pop('variants')
MSPM0H['nodes'] = [node for node in MSPM0H['nodes'] if node['id'] not in UNUSED]
for node in MSPM0H['nodes']:
    if node['id'] == 'sysosc':
        node['options'] = node['options'][:2]
    if node['id'] == 'hsclk':
        node['options'] = [option for option in node['options'] if option['id'] == 'hfclk'] + [
            {'id': 'none', 'label': 'None (reset value)', 'mul': 0, 'set': {'HSCLKCFG.HSCLKSEL': hexv(0)}}]
    if node['id'] == 'ulpclk':
        node.update(label='ULPCLK', max=32 * MHZ, options=[{'id': '1', 'label': '/1', 'from': 'mclk'}])
    if node['id'] == 'mclk':
        node['max'] = 32 * MHZ
MSPM0H['derive'][0]['cases'] = MSPM0H['derive'][0]['cases'][:1]
MSPM0H['derive'][0]['default'] = hexv(1 << 8)

MSPS003 = copy.deepcopy(MSPM0C)
MSPS003.update(id='msps003', title='MSPS003 clock tree', devices=['^MSPS003'], source='MSPM0C110x / MSPS003 data sheet SLASF90, TI mspm0-sdk SYSCTL headers')
MSPS003['nodes'] = [node for node in MSPS003['nodes'] if node['id'] not in UNUSED | {'hsclk', 'hfxt'}]
MSPS003['nodes'].append(external('hsclk', 'HFCLK_IN', 0, 2, en('HSCLKEN.USEEXTHFCLK', 1 << 16), tooltip='External digital clock, the only HSCLK source.'))
MSPS003['inputs'] = {'hsclk': {'label': 'HFCLK_IN frequency', 'default': 24 * MHZ, 'min': 4 * MHZ, 'max': 24 * MHZ}}
MSPS003['settings'], MSPS003['derive'] = [], []
for node in MSPS003['nodes']:
    if node['id'] == 'ulpclk':
        node.update(label='ULPCLK', options=[{'id': '1', 'label': '/1', 'from': 'mclk'}])

GRAPHS = [MSPM0H, MSPS003]


def main():
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"ti/{item["id"]}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
