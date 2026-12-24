"""Write the clock graph of the TI MSPM33C321x (clock_graphs/ti/mspm33c321x.json).

The clock module is the one of MSPM0G (ti_graphs.py) with a 32 / 4 MHz SYSOSC, MCLK up to 160 MHz and the MCLK / 2 and
ULPCLK (MCLK / 4) dividers. Limits: MSPM33C321A data sheet SLASFB6 (SYSPLL VCO 160-400 MHz, flash wait states 0 / 1 / 2 up
to 40 / 110 / 160 MHz), register fields: TI mspm33-sdk hw_sysctl_mspm33c321x.h.

Run:  python scripts/clock_graphs/ti_mspm33_graphs.py
"""

import copy

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ
from ti_graphs import MSPM0

GRAPH = copy.deepcopy(MSPM0)
GRAPH.update(id='mspm33c321x', title='MSPM33C321x clock tree', devices=['^MSPM33C321'], source='MSPM33C321A data sheet SLASFB6, TI mspm33-sdk SYSCTL headers')
GRAPH.pop('variants')
GRAPH['nodes'] = [node for node in GRAPH['nodes'] if node['id'] != 'mdiv']
LSB = {'clk0': ('RDIVCLK0', 16), 'clk1': ('RDIVCLK1', 12), 'clk2x': ('RDIVCLK2X', 8)}
for node in GRAPH['nodes']:
    if node['id'] == 'sysosc':
        node['options'] = node['options'][:2]
    if node['id'] == 'hfxt':
        node['tooltip'] = 'High-frequency crystal, 4-48 MHz.'
    if node['id'] == 'vco':
        node.update(min=160 * MHZ, max=400 * MHZ, tooltip='VCO: 160-400 MHz.')
        node['range']['max'] = 127
    if node['id'] in LSB:
        name, lsb = LSB[node['id']]
        for n, option in enumerate(node['options']):
            option['set'] = {f'SYSPLLCFG0.{name}': hexv(n << lsb)}
    if node['id'] in ('clk0', 'clk1'):
        node['max'] = 160 * MHZ
    if node['id'] == 'mclk':
        node['max'] = 160 * MHZ
        node['options'] = [{'id': 'sysosc', 'label': 'SYSOSC', 'from': 'sysosc', 'set': {'MCLKCFG.USEHSCLK': hexv(0)}},
                           {'id': 'hsclk', 'label': 'HSCLK', 'from': 'hsclk', 'set': {'MCLKCFG.USEHSCLK': hexv(1 << 16)}}]
GRAPH['nodes'][-1] = {
    'id': 'ulpclk', 'label': 'ULPCLK', 'kind': 'divider', 'x': 8, 'y': 0, 'max': 40 * MHZ, 'consumer': True,
    'options': [{'id': oid, 'label': text, 'from': 'mclk', 'div': div, 'set': {'MCLKCFG.MCLKDIVCFG': hexv(value << 24)}} for oid, text, div, value in [
        ('4', '/4 (MCLK/2 domain: /2)', 4, 7), ('4a', '/4 (MCLK/2 domain: /1)', 4, 3), ('2', '/2 (MCLK/2 domain: /2)', 2, 5), ('2a', '/2 (MCLK/2 domain: /1)', 2, 1), ('1', '/1', 1, 0)]]}
GRAPH['derive'] = [
    {'field': 'FRDCNTL_M33.WS0_MODE', 'cases': [{'when': 'f.mclk <= 40000000', 'value': hexv(1)}], 'default': hexv(0)},
    {'field': 'FRDCNTL_M33.RWAIT', 'cases': [{'when': 'f.mclk <= 110000000', 'value': hexv(1 << 8)}], 'default': hexv(2 << 8)},
    GRAPH['derive'][1],
]
GRAPH.setdefault('constraints', []).append({'expr': "f.mclk < 80000000 || sel.ulpclk == '4'", 'message': 'From 80 MHz on the TI SDK runs the MCLK/2 domain at MCLK / 2 and ULPCLK at MCLK / 4.'})


def main():
    problems = check_graph(GRAPH)
    for problem in problems:
        print(f'{GRAPH["id"]}: {problem}')
    print(f'wrote {write_graph(GRAPH, "ti/mspm33c321x.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    main()
