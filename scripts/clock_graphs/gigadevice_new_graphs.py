"""Write the clock graphs of the GigaDevice families added in December 2026 (clock_graphs/gigadevice/*.json): GD32H77x / GD32H78x (PLL0 of the GD32H7
RCU: PSC, N, P, Q, R) and GD32E53x (PLL0 = IRC8M, IRC48M or HXTAL / PREDIV0 x PLL0MF / PLL0DIV), from the GigaDevice firmware libraries of the
DFP packs (system file, RCU driver). There are no public data sheets yet: the PLL input limits (and the GD32H7 VCO range) are those of the GD32F50x /
GD32H73x_75x, the bus limits are the highest values the GigaDevice system files set.

Run:  python scripts/clock_graphs/gigadevice_new_graphs.py
"""

from gigadevice_graphs import buses, finish, h7xx, hxtal_input, pll_node
from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import MHZ, en, external, fixed, graph, mux, span


def h7(graph_id, title, devices, maximum):
    item = h7xx()
    item.update({'id': graph_id, 'title': f'{title} clock tree', 'devices': devices,
                 'source': 'GigaDevice GD32H77x_78x firmware library (system file, RCU driver); PLL input / VCO limits of the GD32H73x_75x'})
    limits = {'sysclk': maximum, 'ahb': maximum // 2, 'apb1': maximum // 4, 'apb2': maximum // 2, 'apb3': maximum // 4, 'apb4': maximum // 4}
    for node in item['nodes']:
        if node['id'] in limits:
            node['max'] = limits[node['id']] * MHZ
    if maximum == 750:
        item['nodes'][[n['id'] for n in item['nodes']].index('sysclk')]['tooltip'] = \
            'Above 700 MHz the core must be supplied externally with 0.97 V (SMPS bypass mode).'
        for name in ('apb1', 'apb3', 'apb4'):
            next(n for n in item['nodes'] if n['id'] == name)['max'] = 187500000
    return item


def e53(graph_id, title, devices, maximum):
    table = [(n, {'RCU_CFG0.PLL0MF': ((n - 1) & 15) << 18 | (((n - 1) >> 4) & 1) << 27 | ((n - 1) >> 5) << 29}) for n in range(5, 129)]
    nodes = [
        fixed('irc8m', 'IRC8M 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC'),
        fixed('irc48m', 'IRC48M 48 MHz', 0, 1, 48 * MHZ, tooltip='48 MHz internal RC'),
        external('hxtal', 'HXTAL', 0, 2, en('RCU_CTL.HXTALEN', 1 << 16), tooltip='External crystal, or an external clock with HXTAL bypass'),
        mux('pll0sel', 'PLL0 source (PLL0SEL)', 1, 1, 'RCU_CFG1.PLL0SEL',
            [('irc8m', 'IRC8M', 'irc8m', 0), ('irc48m', 'IRC48M', 'irc48m', 1 << 30), ('hxtal', 'HXTAL', 'hxtal', 2 << 30)]),
        span('prediv0', 'PLL0 input divider (PREDIV0)', 2, 1, 'pll0sel', 'RCU_CFG1.PREDIV0', 0, 1, 16, 'div', offset=-1, min=2 * MHZ, max=25 * MHZ,
             tooltip='PLL input 2-25 MHz.'),
        pll_node('pll', 'PLL0 x n (PLL0MF)', 3, 1, 'prediv0', table, min=32 * MHZ, max=maximum * MHZ),
        span('pll0div', 'PLL0 output divider (PLL0DIV)', 4, 1, 'pll', 'RCU_CFG1.PLL0DIV', 19, 1, 16, 'div', offset=-1),
        mux('sysclk', 'CK_SYS (SCS)', 5, 0, 'RCU_CFG0.SCS',
            [('irc8m', 'IRC8M', 'irc8m', 0), ('hxtal', 'HXTAL', 'hxtal', 1), ('pll', 'PLL0', 'pll0div', 2)], max=maximum * MHZ),
    ] + buses(6, maximum, maximum // 2, maximum)
    return finish(graph(graph_id, f'{title} clock tree', 'GigaDevice GD32E53x firmware library (system file, RCU driver); PLL input limits of the GD32F50x',
                        devices, 'ahb', hxtal_input(4, 32), nodes, settings=['RCU_CTL.HXTALBPS']))


GRAPHS = [
    h7('gd32h77x', 'GD32H77R/H77E/H77D/H779', ['^GD32H77'], 600),
    h7('gd32h78x', 'GD32H78E/H78D/H789', ['^GD32H78'], 750),
    e53('gd32e533', 'GD32E533', ['^GD32E533'], 200),
    e53('gd32e535', 'GD32E535/E53P', ['^GD32E53[5P]'], 252),
    e53('gd32e537', 'GD32E537', ['^GD32E537'], 280),
]


def main():
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, "gigadevice/" + item["id"] + ".json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
