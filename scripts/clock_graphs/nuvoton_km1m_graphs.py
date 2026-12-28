"""Write the clock graphs of the Nuvoton KM1M families (clock_graphs/nuvoton/km1m*.json).

KM1M7AF / KM1M7BF, KM1M7CF0x / 1x, KM1M7CF4x / 5x (Cortex-M7) and KM1M4BF0x / 5x (Cortex-M4F): BASECLK from the internal
oscillator, the crystal (HXO) or the PLL, CPUCLK and IOCLK dividers. Sources: Nuvoton NuMicroM7_DFP 1.1.8 and NuMicroKM1M4_DFP
1.1.3 (register headers, clk.c PLL limits), the data sheets, for the registers the core_packages system library applies
(system/src/nuvoton/km1m*/init_clock.c).

Run:  python scripts/clock_graphs/nuvoton_km1m_graphs.py
"""

from graphlib import check_graph, hexv, write_graph

MHZ = 1000000
CTR, SEL, CPU = 'CLK_CHIPCKCTR.HXOEN', 'CLK_CHIPCKSEL.BASESEL', 'CLK_CHIPCPUCKCTR'
PLLEN, PLLSRC, PLLMUL = 'CLK_CHIPPLLCTR1.PLLEN', 'CLK_CHIPPLLCTR1.PLLSRC', 'CLK_CHIPPLLCTR2.PLLMUL'


def option(ident, label, source=None, mul=1, divide=1, **fields):
    entry = {'id': ident, 'label': label}
    if source:
        entry['from'] = source
    entry.update({'mul': mul, 'div': divide})
    if fields:
        entry['set'] = {name.replace('__', '.'): hexv(value) for name, value in fields.items()}
    return entry


def km1m(ident, title, source, devices, oscillators, hxoen, idiv, mulmax, core_max, pll_from_hrc, fixed_div4):
    """oscillators: (node id, label, BASESEL value, Hz); idiv: {divider: PLLIDIV value}; fixed_div4: PLLCLK = VCO / 2, no PLLODIV."""
    main = oscillators[0]
    nodes = [{'id': name, 'label': label, 'kind': 'source', 'x': 0, 'y': 2 * row, 'options': [option(name, f'{hz / MHZ:g} MHz', None, hz)]}
             for row, (name, label, _, hz) in enumerate(oscillators)]
    nodes.append({'id': 'hxo', 'label': 'HXOCLK', 'kind': 'source', 'x': 0, 'y': 5, 'input': 'hxo', 'tooltip': '4-20 MHz crystal',
                  'enable': {'field': CTR, 'on': hexv(hxoen), 'off': hexv(0), 'auto': 'both'}})
    reference = 'hxo'
    if pll_from_hrc:
        reference = 'pllsrc'
        nodes.append({'id': 'pllsrc', 'label': 'PLLSRC', 'kind': 'mux', 'x': 1, 'y': 5,
                      'options': [option(main[0], main[1], main[0], **{'CLK_CHIPPLLCTR1__PLLSRC': 0}), option('hxo', 'HXOCLK', 'hxo', **{'CLK_CHIPPLLCTR1__PLLSRC': 4})]})
    nodes.append({'id': 'pllin', 'label': 'PLLIDIV', 'kind': 'divider', 'x': 2, 'y': 5, 'min': 4 * MHZ, 'max': 20 * MHZ, 'tooltip': 'PLL input 4-20 MHz',
                  'options': [option(str(n), f'/{n}', reference, 1, n, **{'CLK_CHIPPLLCTR2__PLLIDIV': code}) for n, code in idiv.items()]})
    multiplied = {'id': 'vco_x2' if fixed_div4 else 'pllout', 'label': 'PLLMUL', 'kind': 'multiplier', 'x': 3, 'y': 5, 'range': {'from': 'pllin', 'op': 'mul', 'min': 10, 'max': mulmax, 'field': PLLMUL, 'lsb': 0, 'scale': 1, 'offset': 0}}
    limits = {'min': 120 * MHZ, 'max': 240 * MHZ, 'tooltip': 'PLL output 120-240 MHz'}
    if fixed_div4:
        nodes += [multiplied, {'id': 'pllout', 'label': '/2', 'kind': 'divider', 'x': 4, 'y': 5, **limits, 'options': [option('2', '/2', 'vco_x2', 1, 2)], 'default': '2'}]
        out = [option('2', '/2', 'pllout', 1, 2)]
    else:
        nodes.append({**multiplied, **limits})
        out = [option(str(n), f'/{n}', 'pllout', 1, n, **{'CLK_CHIPPLLCTR2__PLLODIV': code}) for n, code in ((1, 0), (2, 0x40))]
    nodes.append({'id': 'pllclk', 'label': 'PLLCLK', 'kind': 'divider', 'x': 5, 'y': 5, 'min': 60 * MHZ, 'max': core_max, 'options': out, 'default': out[0]['id'],
                  'enable': {'field': PLLEN, 'on': hexv(1), 'off': hexv(0), 'auto': 'both'}})
    bases = [option(name, label, name, **{'CLK_CHIPCKSEL__BASESEL': value}) for name, label, value, _ in oscillators]
    bases[1:1] = [option('hxo', 'HXOCLK', 'hxo', **{'CLK_CHIPCKSEL__BASESEL': 1}), option('pll', 'PLLCLK', 'pllclk', **{'CLK_CHIPCKSEL__BASESEL': 2})]
    nodes += [{'id': 'baseclk', 'label': 'BASECLK', 'kind': 'mux', 'x': 6, 'y': 2, 'options': bases},
              {'id': 'cpuclk', 'label': 'CPUCLK', 'kind': 'divider', 'x': 7, 'y': 2, 'max': core_max, 'consumer': True, 'options': [option(str(n), f'/{n}', 'baseclk', 1, n, **{'CLK_CHIPCPUCKCTR__CPUCKDIV': code}) for code, n in enumerate((1, 2, 4, 8))]},
              {'id': 'ioclk', 'label': 'IOCLK', 'kind': 'divider', 'x': 8, 'y': 3, 'max': core_max // 2, 'consumer': True, 'options': [option(str(n), f'/{n}', 'cpuclk', 1, n, **{'CLK_CHIPCPUCKCTR__IOCKDIV': code << 4}) for code, n in enumerate((2, 4, 8, 16))]}]
    graph = {'schema': 1, 'id': ident, 'title': title, 'vendor': 'Nuvoton', 'source': source, 'devices': devices, 'fosc': 'cpuclk',
             'inputs': {'hxo': {'label': 'HXO', 'default': 10 * MHZ, 'min': 4 * MHZ, 'max': 20 * MHZ}}, 'settings': ['CLK_CHIPCKWAIT.HXOWAIT'], 'nodes': nodes}
    if pll_from_hrc:
        graph['constraints'] = [{'expr': f"sel.baseclk != 'pll' || sel.pllsrc != '{main[0]}' || sel.pllin == '2'", 'message': f'PLLIDIV must be /2 when {main[1]} feeds the PLL'}]
    return graph


IDIV3, IDIV2 = {1: 0x100, 2: 0x200, 3: 0x300}, {1: 0, 2: 0x100}
GRAPHS = [
    km1m('km1m7a', 'Nuvoton KM1M7AF / KM1M7BF clock tree (160 MHz)', 'NuMicroM7_DFP 1.1.8, data sheets KM1M7AF / KM1M7BF', [r'^KM1M7AF[05]', r'^KM1M7BF0'],
         [('hrc', 'HRCCLK', 0, 5 * MHZ)], 2, IDIV3, 63, 160 * MHZ, False, False),
    km1m('km1m7cf0', 'Nuvoton KM1M7CF0x / CF1x clock tree (160 MHz)', 'NuMicroM7_DFP 1.1.8, data sheet KM1M7CF', [r'^KM1M7CF[01]'],
         [('hrc1', 'HRCCLK1', 0, 10 * MHZ), ('hrc2', 'HRCCLK2', 3, 11 * MHZ)], 1, IDIV2, 60, 160 * MHZ, True, False),
    km1m('km1m7cf4', 'Nuvoton KM1M7CF4x / CF5x clock tree (160 MHz)', 'NuMicroM7_DFP 1.1.8, data sheet KM1M7CF4 / CF5', [r'^KM1M7CF[45]'],
         [('hrc', 'HRCCLK', 0, 12 * MHZ)], 1, IDIV2, 60, 160 * MHZ, True, False),
    km1m('km1m4b', 'Nuvoton KM1M4BF0x / BF5x clock tree (120 MHz)', 'NuMicroKM1M4_DFP 1.1.3, data sheet KM1M4BF02-54', [r'^KM1M4BF[05]'],
         [('hrc', 'HRCCLK', 0, 5 * MHZ)], 2, IDIV3, 80, 120 * MHZ, False, True),
]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nuvoton/{item["id"]}.json'))
