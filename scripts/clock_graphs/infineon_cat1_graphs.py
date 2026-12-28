"""Write the clock graphs of the Infineon CAT1 MCUs (clock_graphs/infineon/*.json).

PSoC 6, EZ-USB FX2G3 / FX3G2, TRAVEO T2G Body Entry, XMC5000: SRSS clock paths, PLL, CLK_HF0 and the CPUSS
dividers, for the registers the core_packages system library applies (system/src/infineon/<die>/init_clock.c).

Sources: Infineon mtb-pdl-cat1 (Apache-2.0): cy_sysclk.h / cy_sysclk_v2.c (PLL, ECO limits), device headers
(CY_HF_CLK_MAX_FREQ) and the CMSIS packs (core clock maxima).

Run:  python scripts/clock_graphs/infineon_cat1_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from infineon_graphs import finish
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, rule, span

DIV4 = [(1, 0), (2, 1), (4, 2), (8, 3)]


def eco_input(high=33):
    return {'eco': {'label': 'ECO crystal frequency', 'default': 16 * MHZ, 'min': 16 * MHZ, 'max': high * MHZ}}


def crystal(y):
    node = external('eco', 'ECO', 0, y, None, tooltip='External crystal oscillator (ECO_IN / ECO_OUT), 16-33 MHz. Set the crystal trims.')
    del node['enable']
    return node


def path(node_id, label, y, field):
    return mux(node_id, label, 1, y, field, [('imo', 'IMO', 'imo', 0), ('eco', 'ECO', 'eco', 2)])


RTRIM = {'field': 'CLK_ECO_CONFIG2.RTRIM',
         'cases': [{'when': 'in.eco > 28600000', 'value': hexv(0)}, {'when': 'in.eco > 23330000', 'value': hexv(1 << 10)},
                   {'when': 'in.eco > 16500000', 'value': hexv(2 << 10)}], 'default': hexv(3 << 10)}


def cat1a(graph_id, title, devices, hf, settings, variants=(), derive=()):
    """CM4F + CM0+ parts: one 200/400 MHz VCO PLL on path 1."""
    nodes = [
        fixed('imo', 'IMO 8 MHz', 0, 0, 8 * MHZ, tooltip='Internal main oscillator.'),
        crystal(2),
        path('path0', 'Path 0', 0, 'CLK_PATH_SELECT0.PATH_MUX'),
        path('path1', 'Path 1', 2, 'CLK_PATH_SELECT1.PATH_MUX'),
        span('pfd', 'PLL / Q', 2, 2, 'path1', 'CLK_PLL_CONFIG0.REFERENCE_DIV', 8, 1, 18, 'div', min=4 * MHZ, max=8 * MHZ,
             tooltip='PLL phase detector: 4-8 MHz.'),
        span('vco', 'VCO x P', 3, 2, 'pfd', 'CLK_PLL_CONFIG0.FEEDBACK_DIV', 0, 22, 112, 'mul', min=200 * MHZ, max=400 * MHZ,
             tooltip='VCO: 200-400 MHz.'),
        span('pll', 'PLL output', 4, 2, 'vco', 'CLK_PLL_CONFIG0.OUTPUT_DIV', 16, 2, 16, 'div',
             enable=en('CLK_PLL_CONFIG0.ENABLE', 1 << 31)),
        mux('hfsrc', 'CLK_HF0 source', 5, 1, 'CLK_ROOT_SELECT0.ROOT_MUX', [('path0', 'Path 0', 'path0', 0), ('pll', 'PLL', 'pll', 1)]),
        factors('hf0', 'CLK_HF0', 6, 1, 'hfsrc', 'CLK_ROOT_SELECT0.ROOT_DIV', 4, DIV4, max=hf * MHZ, consumer=True),
        span('fast', 'CLK_FAST (Cortex-M4)', 7, 0, 'hf0', 'CM4_CLOCK_CTL.FAST_INT_DIV', 8, 1, 16, 'div', offset=-1, max=hf * MHZ, consumer=True),
        span('peri', 'CLK_PERI', 7, 2, 'hf0', 'CM0_CLOCK_CTL.PERI_INT_DIV', 24, 1, 16, 'div', offset=-1, max=100 * MHZ, consumer=True,
             tooltip='Peripheral clock.'),
        span('slow', 'CLK_SLOW (Cortex-M0+)', 8, 2, 'peri', 'CM0_CLOCK_CTL.SLOW_INT_DIV', 8, 1, 16, 'div', offset=-1, max=100 * MHZ, consumer=True),
    ]
    return finish(graph(graph_id, title, 'Infineon mtb-pdl-cat1 (cy_sysclk), CMSIS packs', devices, 'fast', eco_input(), nodes,
                        settings=settings, variants=list(variants), derive=list(derive)))


def limit(devices, hf, bus):
    m = lambda value: {'max': value * MHZ}
    return {'devices': devices, 'limits': {'hf0': m(hf), 'fast': m(hf), 'peri': m(bus), 'slow': m(bus)}}


def cat1c(graph_id, title, devices, cm7, pll_path, variants=()):
    """CM7 + CM0+ parts: PLL400M 0 for the Cortex-M7, PLL200M 0 for the system, one reference clock."""
    div = lambda node_id, label, x, y, source, field, high, **kw: span(node_id, label, x, y, source, field, 8, 1, 16, 'div', offset=-1, max=high * MHZ, consumer=True, **kw)
    root = lambda node_id, label, y, n, value: mux(node_id, label, 5, y, f'CLK_ROOT_SELECT{n}.ROOT_MUX', [('ref', 'Reference clock', 'ref', 0), ('pll', 'PLL', 'pll400' if n == 1 else 'pll200', value)])
    nodes = [
        fixed('imo', 'IMO 8 MHz', 0, 0, 8 * MHZ, tooltip='Internal main oscillator.'),
        crystal(2),
        mux('ref', 'Reference clock', 1, 1, 'CLK_PATH_SELECT1.PATH_MUX', [('imo', 'IMO', 'imo', 0), ('eco', 'ECO', 'eco', 2)]),
        span('pfd400', 'PLL400M / Q', 2, 0, 'ref', 'CLK_PLL400M0_CONFIG.REFERENCE_DIV', 8, 1, 16, 'div', min=4 * MHZ),
        span('vco400', 'VCO x P', 3, 0, 'pfd400', 'CLK_PLL400M0_CONFIG.FEEDBACK_DIV', 0, 16, 200, 'mul', min=400 * MHZ, max=800 * MHZ,
             tooltip='VCO: 400-800 MHz.'),
        span('pll400', 'PLL400M output', 4, 0, 'vco400', 'CLK_PLL400M0_CONFIG.OUTPUT_DIV', 16, 2, 16, 'div', max=400 * MHZ),
        span('pfd200', 'PLL200M / Q', 2, 3, 'ref', 'CLK_PLL_CONFIG0.REFERENCE_DIV', 8, 1, 18, 'div', min=4 * MHZ, max=8 * MHZ,
             tooltip='PLL phase detector: 4-8 MHz.'),
        span('vco200', 'VCO x P', 3, 3, 'pfd200', 'CLK_PLL_CONFIG0.FEEDBACK_DIV', 0, 22, 112, 'mul', min=200 * MHZ, max=400 * MHZ,
             tooltip='VCO: 200-400 MHz.'),
        span('pll200', 'PLL200M output', 4, 3, 'vco200', 'CLK_PLL_CONFIG0.OUTPUT_DIV', 16, 2, 16, 'div'),
        root('hf1src', 'CLK_HF1 source', 0, 1, 1),
        root('hf0src', 'CLK_HF0 source', 2, 0, pll_path),
        root('hf2src', 'CLK_HF2 source', 4, 2, pll_path),
        factors('hf1', 'CLK_HF1', 6, 0, 'hf1src', 'CLK_ROOT_SELECT1.ROOT_DIV', 4, DIV4, max=cm7 * MHZ, consumer=True),
        factors('hf0', 'CLK_HF0', 6, 2, 'hf0src', 'CLK_ROOT_SELECT0.ROOT_DIV', 4, DIV4, max=200 * MHZ, consumer=True),
        factors('hf2', 'CLK_HF2 (peripherals)', 6, 4, 'hf2src', 'CLK_ROOT_SELECT2.ROOT_DIV', 4, DIV4, max=100 * MHZ, consumer=True),
        div('fast', 'CLK_FAST (Cortex-M7)', 7, 0, 'hf1', 'FAST_0_CLOCK_CTL.INT_DIV', cm7),
        div('mem', 'CLK_MEM', 7, 2, 'hf0', 'MEM_CLOCK_CTL.INT_DIV', 200, tooltip='Flash, SRAM and bus.'),
        div('peri', 'CLK_PERI', 7, 3, 'hf0', 'PERI_CLOCK_CTL.INT_DIV', 100),
        div('slow', 'CLK_SLOW (Cortex-M0+)', 8, 2, 'mem', 'SLOW_CLOCK_CTL.INT_DIV', 100),
    ]
    return finish(graph(graph_id, title, 'Infineon mtb-pdl-cat1 (cy_sysclk), CMSIS packs, kit configurations', devices, 'fast', eco_input(), nodes,
                        settings=TRIMS, variants=list(variants), derive=[RTRIM]))


def cat1c_limit(devices, cm7, bus):
    m = lambda value: {'max': value * MHZ}
    return {'devices': devices, 'limits': {'hf1': m(cm7), 'fast': m(cm7), 'hf0': m(bus), 'mem': m(bus)}}


def psc3(graph_id, title, devices, hf, variants=()):
    """PSOC Control C3 (CM33): DPLL_LP0 on path 1, path 3 without PLL."""
    source = lambda node_id, label, y, field: mux(node_id, label, 1, y, field, [('iho', 'IHO', 'iho', 0), ('eco', 'ECO', 'eco', 2), ('imo', 'IMO', 'imo', 3)])
    nodes = [
        fixed('iho', 'IHO 48 MHz', 0, 0, 48 * MHZ, tooltip='Internal high speed oscillator.'),
        crystal(2),
        fixed('imo', 'IMO 8 MHz', 0, 4, 8 * MHZ, tooltip='Internal main oscillator.'),
        source('path1', 'Path 1', 1, 'CLK_PATH_SELECT1.PATH_MUX'),
        source('path3', 'Path 3', 3, 'CLK_PATH_SELECT3.PATH_MUX'),
        span('pfd', 'PLL / Q', 2, 1, 'path1', 'CLK_DPLL_LP0_CONFIG.REFERENCE_DIV', 8, 1, 16, 'div', min=4 * MHZ, max=8 * MHZ,
             tooltip='PLL phase detector: 4-8 MHz.'),
        span('dco', 'DCO x P', 3, 1, 'pfd', 'CLK_DPLL_LP0_CONFIG.FEEDBACK_DIV', 0, 20, 120, 'mul', min=160 * MHZ, max=480 * MHZ,
             tooltip='DCO: 160-480 MHz.'),
        span('pll', 'PLL output', 4, 1, 'dco', 'CLK_DPLL_LP0_CONFIG.OUTPUT_DIV', 16, 1, 16, 'div', max=400 * MHZ,
             tooltip='Even dividers give a 50 % duty cycle.'),
        mux('hfsrc', 'CLK_HF0 source', 5, 2, 'CLK_ROOT_SELECT0.ROOT_MUX', [('pll', 'PLL', 'pll', 1), ('path3', 'Path 3', 'path3', 3)]),
        span('hf0', 'CLK_HF0 (Cortex-M33)', 6, 2, 'hfsrc', 'CLK_ROOT_SELECT0.ROOT_DIV_INT', 8, 1, 16, 'div', offset=-1, max=hf * MHZ, consumer=True),
    ]
    dco = {'field': 'CLK_DPLL_LP0_CONFIG.PLL_DCO_CODE_MULT', 'cases': [{'when': 'f.dco >= 310000000', 'value': hexv(1 << 27)}], 'default': hexv(0)}
    return finish(graph(graph_id, title, 'Infineon mtb-pdl-cat1 (cy_sysclk), CMSIS packs', devices, 'hf0', eco_input(), nodes,
                        settings=TRIMS, variants=list(variants), derive=[RTRIM, dco]))


TRIMS = ['CLK_ECO_CONFIG2.WDTRIM', 'CLK_ECO_CONFIG2.ATRIM', 'CLK_ECO_CONFIG2.GTRIM']

GRAPHS = [
    cat1a('psoc6', 'PSoC 6 clock tree', ['^CY8C6[0-38]', '^CY8C4588', '^CYBLE-416045'], 150, ['CLK_TRIM_ECO_CTL.GTRIM'],
          [limit(['^CY8C6016', '^CY8C6116BZI-F54', '^CY8C6117(BZI-F34|FDI-F02|WI-F34)', '^CY8C6316'], 50, 25)]),
    cat1a('ezusb_fx', 'EZ-USB FX2G3 / FX3G2 clock tree', ['^CYUSB(2|3|4)[0-9]{3}A?-'], 150, ['CLK_TRIM_ECO_CTL.GTRIM'],
          [limit(['^CYUSB231[5-7]'], 100, 100)]),
    cat1a('t2g_be', 'TRAVEO T2G Body Entry / XMC5000 clock tree', ['^CYT2B', '^XMC5[1-3]00'], 160, TRIMS,
          [limit(['^CYT2B6', '^XMC51'], 80, 80)], [RTRIM]),
    cat1c('t2g_bh', 'XMC7000 / TRAVEO T2G Body High clock tree', ['^XMC7[12]00', '^CYT3BB', '^CYT4B[BF]', '^CYT6BJ'], 350, 3,
          [cat1c_limit(['^XMC71', '^CYT3BB', '^CYT4BB'], 250, 100), cat1c_limit(['^CYT6BJ'], 320, 100)]),
    cat1c('t2g_c2d', 'TRAVEO T2G Cluster clock tree', ['^CYT3DL', '^CYT4DN'], 320, 6, [cat1c_limit(['^CYT3DL'], 240, 100)]),
    psc3('psc3', 'PSOC Control C3 clock tree', ['^PSC3[MP][235678][EFG]'], 180,
         [{'devices': ['^PSC3(M3|P2)'], 'limits': {'hf0': {'max': 100 * MHZ}}}]),
]


def main():
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"infineon/{item["id"]}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
