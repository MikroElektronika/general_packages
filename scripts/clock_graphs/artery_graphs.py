"""Write the Artery (ArteryTek AT32) clock graphs (clock_graphs/artery/*.json).

Written from the ArteryTek firmware libraries (CRM driver crm_pll_config / crm_sysclk_switch, CMSIS
system_core_clock_update, device headers) for the fields the core_packages system library applies.

Multiplier PLL with output range (AT32A403A, AT32F403/403A/407, AT32F413, AT32F403E/407E):
  PLL input = HICK / 2 (4 MHz; F403E/407E: HICK 8 MHz or / 2, CRM_MISC4.PLLHICKDIV) or HEXT [/ n] (CRM_CFG.PLLRCS,
              PLLHEXTDIV; n = 2..5 from CRM_MISC3.HEXTDIV, fixed 2 on the AT32F403 / AT32F413)
  PLL = input x 2..64 (CRM_CFG.PLLMULT_L / PLLMULT_H), SCLK = HICK, HEXT or PLL (CRM_CFG.SCLKSEL)
  HCLK = SCLK / AHBDIV, PCLK1 = HCLK / APB1DIV, PCLK2 = HCLK / APB2DIV
Multiplier PLL with reference range (AT32F415, AT32F421, AT32F422/426, AT32F425, AT32F011, AT32L021, AT32WB415):
  PLL input = HICK / 2 (4 MHz) or HEXT [/ 2] (CRM_CFG.PLLRCS, PLLHEXTDIV), PLL = input x 2..64 (CRM_CFG.PLLMULT),
  CRM_PLL.PLLFREF must name the PLL input range; SCLK, HCLK, PCLK1/2 as above (AT32F422/426: PCLK3 = HCLK /
  CRM_MISC2.APB3DIV).
NS / MS / FR|FP PLL (AT32A423, AT32F423, AT32F402/405, AT32F406/408, AT32F435/437, AT32F45x, AT32F490, AT32M412/416;
CRM at 0x40023800): PLL = (HICK 8 MHz or HEXT, CRM_PLLCFG.PLLRCS) / PLLMS x PLLNS / PLLFR (or PLLFP)
  (AT32A423 / AT32F423: a further / 2); 2 MHz <= input / MS <= 16 MHz, VCO = input / MS x NS 500..1000 MHz
  (1200 MHz on AT32F435/437 and AT32F45x); HCLK = SCLK / AHBDIV, PCLK1 / PCLK2 = HCLK / APB1DIV / APB2DIV
  (CRM_CFG [12:10] / [15:13]), PCLK3 = HCLK / CRM_MISC2.APB3DIV where present.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/artery_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import re
from pathlib import Path

from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, span

HEXT_RANGE = {'label': 'HEXT crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 25 * MHZ}
AHB = [(1, 0), (2, 8), (4, 9), (8, 10), (16, 11), (64, 12), (128, 13), (256, 14), (512, 15)]
APB = [(1, 0), (2, 4), (4, 5), (8, 6), (16, 7)]


def fixed_div(node_id, label, x, y, source, div):
    """A divider without a register field (fixed in hardware)."""
    return {'id': node_id, 'label': label, 'kind': 'divider', 'x': x, 'y': y,
            'options': [{'id': 'div%d' % div, 'label': '/%d' % div, 'from': source, 'div': div}]}


def mult_bits(n):
    """PLL multiplication factor n (2..64) -> CRM_CFG PLLMULT_L [21:18] | PLLMULT_H [30:29] (Artery CRM_PLL_MULT_n)."""
    v = n - 2 if n <= 16 else n - 1
    return ((v & 0xF) << 18) | (((v >> 4) & 0x3) << 29)


def bus(nodes, x, hclk_max, apb_max):
    nodes += [
        factors('hclk', 'HCLK / core clock (AHBDIV)', x, 1, 'sclk', 'CRM_CFG.AHBDIV', 4, AHB, max=hclk_max, consumer=True),
        factors('pclk1', 'PCLK1 / APB1 (APB1DIV)', x + 1, 0, 'hclk', 'CRM_CFG.APB1DIV', 8, APB, max=apb_max, consumer=True),
        factors('pclk2', 'PCLK2 / APB2 (APB2DIV)', x + 1, 2, 'hclk', 'CRM_CFG.APB2DIV', 11, APB, max=apb_max,
                consumer=True),
    ]
    return nodes


def bus3(nodes, x, hclk_max, apb_max, apb3=False):
    bus(nodes, x, hclk_max, apb_max)
    if apb3:
        nodes.append(factors('pclk3', 'PCLK3 / APB3 (APB3DIV)', x + 1, 3, 'hclk', 'CRM_MISC2.APB3DIV', 12, APB,
                             consumer=True))
    return nodes


def mult_fref(graph_id, title, source, devices, hclk_max, apb_max, apb3=False):
    """Multiplier PLL with CRM_PLL.PLLFREF reference range (see the module docstring)."""
    nodes = [
        fixed('hick', 'HICK 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC (48 MHz / 6)'),
        external('hext', 'HEXT crystal', 0, 2, en('CRM_CTRL.HEXTEN', 1 << 16),
                 tooltip='External crystal 4-25 MHz on HEXT_IN / HEXT_OUT'),
        fixed_div('hickpll', 'HICK / 2 to PLL', 1, 0, 'hick', 2),
        fixed_div('hextdiv', 'HEXT / 2', 1, 2, 'hext', 2),
        mux('hextpll', 'HEXT to PLL (PLLHEXTDIV)', 2, 2, 'CRM_CFG.PLLHEXTDIV',
            [('hext', 'HEXT', 'hext', 0), ('div', 'HEXT / 2', 'hextdiv', 1 << 17)]),
        mux('pllin', 'PLL source (PLLRCS)', 3, 1, 'CRM_CFG.PLLRCS',
            [('hick', 'HICK', 'hickpll', 0), ('hext', 'HEXT', 'hextpll', 1 << 16)]),
        factors('pll', 'PLL x n (PLLMULT)', 4, 1, 'pllin', 'CRM_CFG.PLLMULT', 0,
                [(n, mult_bits(n)) for n in range(2, 65)], op='mul', max=hclk_max,
                tooltip='Set CRM_PLL.PLLFREF to the range of the PLL input clock'),
        mux('sclk', 'SCLK (SCLKSEL)', 5, 1, 'CRM_CFG.SCLKSEL',
            [('hick', 'HICK', 'hick', 0), ('hext', 'HEXT', 'hext', 1), ('pll', 'PLL', 'pll', 2)]),
    ]
    item = graph(graph_id, title, source, devices, 'hclk', {'hext': dict(HEXT_RANGE)},
                 bus3(nodes, 6, hclk_max, apb_max, apb3))
    item['vendor'] = 'ArteryTek'
    return item


def mult_range(graph_id, title, source, devices, hclk_max, hextdiv=True, hick8=False):
    """Multiplier PLL with output range bit (see the module docstring)."""
    nodes = [
        fixed('hick', 'HICK 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC (48 MHz / 6)'),
        external('hext', 'HEXT crystal', 0, 2, en('CRM_CTRL.HEXTEN', 1 << 16),
                 tooltip='External crystal 4-25 MHz on HEXT_IN / HEXT_OUT'),
    ]
    if hick8:
        nodes.append(factors('hickpll', 'HICK to PLL (PLLHICKDIV)', 1, 0, 'hick', 'CRM_MISC4.PLLHICKDIV', 24,
                             [(1, 0), (2, 1)]))
    else:
        nodes.append(fixed_div('hickpll', 'HICK / 2 to PLL', 1, 0, 'hick', 2))
    if hextdiv:
        nodes.append(factors('hextdiv', 'HEXT / n (HEXTDIV)', 1, 2, 'hext', 'CRM_MISC3.HEXTDIV', 12,
                             [(2, 0), (3, 1), (4, 2), (5, 3)]))
    else:
        nodes.append(fixed_div('hextdiv', 'HEXT / 2', 1, 2, 'hext', 2))
    nodes += [
        mux('hextpll', 'HEXT to PLL (PLLHEXTDIV)', 2, 2, 'CRM_CFG.PLLHEXTDIV',
            [('hext', 'HEXT', 'hext', 0), ('div', 'HEXT / n', 'hextdiv', 1 << 17)]),
        mux('pllin', 'PLL source (PLLRCS)', 3, 1, 'CRM_CFG.PLLRCS',
            [('hick', 'HICK', 'hickpll', 0), ('hext', 'HEXT', 'hextpll', 1 << 16)]),
        factors('pll', 'PLL x n (PLLMULT)', 4, 1, 'pllin', 'CRM_CFG.PLLMULT', 0,
                [(n, mult_bits(n)) for n in range(2, 65)], op='mul', max=hclk_max,
                tooltip='Set PLLRANGE (CRM_CFG) for a PLL output above 72 MHz'),
        mux('sclk', 'SCLK (SCLKSEL)', 5, 1, 'CRM_CFG.SCLKSEL',
            [('hick', 'HICK', 'hick', 0), ('hext', 'HEXT', 'hext', 1), ('pll', 'PLL', 'pll', 2)]),
    ]
    item = graph(graph_id, title, source, devices, 'hclk', {'hext': dict(HEXT_RANGE)},
                 bus(nodes, 6, hclk_max, hclk_max // 2))
    item['vendor'] = 'ArteryTek'
    return item


FR = [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4), (32, 5)]
FP = [(1, 0), (2, 1)] + [(2 * k, k) for k in range(2, 16)]


def ns_pll(graph_id, title, source, devices, hclk_max, vco_max, post='fr', half=False, apb3=False):
    """NS / MS / FR|FP PLL (see the module docstring)."""
    rcs = 22 if post == 'fr' else 30
    name = 'PLLFR' if post == 'fr' else 'PLLFP'
    nodes = [
        fixed('hick', 'HICK 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal RC (48 MHz / 6)'),
        external('hext', 'HEXT crystal', 0, 2, en('CRM_CTRL.HEXTEN', 1 << 16),
                 tooltip='External crystal 4-25 MHz on HEXT_IN / HEXT_OUT'),
        mux('pllin', 'PLL source (PLLRCS)', 1, 1, 'CRM_PLLCFG.PLLRCS',
            [('hick', 'HICK', 'hick', 0), ('hext', 'HEXT', 'hext', 1 << rcs)]),
        span('ms', 'PLL / MS (PLLMS)', 2, 1, 'pllin', 'CRM_PLLCFG.PLLMS', 0, 1, 15, 'div', min=2 * MHZ, max=16 * MHZ,
             tooltip='PLL input / MS must be 2 to 16 MHz'),
        span('vco', 'PLL VCO x NS (PLLNS)', 3, 1, 'ms', 'CRM_PLLCFG.PLLNS', 6, 31, 500, 'mul', min=500 * MHZ,
             max=vco_max * MHZ, tooltip='VCO = input / MS x NS must be 500 to %d MHz' % vco_max),
        factors('pll', 'PLL / %s (%s)' % (name[3:], name), 4, 1, 'vco', 'CRM_PLLCFG.' + name, 16,
                FR if post == 'fr' else FP, **({} if half else {'max': hclk_max})),
    ]
    src = 'pll'
    if half:
        nodes.append(dict(fixed_div('pllh', 'PLL / 2', 5, 1, 'pll', 2), max=hclk_max))
        src = 'pllh'
    x = 6 if half else 5
    nodes += [
        mux('sclk', 'SCLK (SCLKSEL)', x, 1, 'CRM_CFG.SCLKSEL',
            [('hick', 'HICK', 'hick', 0), ('hext', 'HEXT', 'hext', 1), ('pll', 'PLL', src, 2)]),
        factors('hclk', 'HCLK / core clock (AHBDIV)', x + 1, 1, 'sclk', 'CRM_CFG.AHBDIV', 4, AHB, max=hclk_max,
                consumer=True),
        factors('pclk1', 'PCLK1 / APB1 (APB1DIV)', x + 2, 0, 'hclk', 'CRM_CFG.APB1DIV', 10, APB, consumer=True),
        factors('pclk2', 'PCLK2 / APB2 (APB2DIV)', x + 2, 2, 'hclk', 'CRM_CFG.APB2DIV', 13, APB, consumer=True),
    ]
    if apb3:
        nodes.append(factors('pclk3', 'PCLK3 / APB3 (APB3DIV)', x + 2, 3, 'hclk', 'CRM_MISC2.APB3DIV', 12, APB,
                             consumer=True))
    item = graph(graph_id, title, source, devices, 'hclk', {'hext': dict(HEXT_RANGE)}, nodes)
    item['vendor'] = 'ArteryTek'
    return item


def lib(name):
    return '%s firmware library (%s_crm.c, system_%s.c)' % (name, name.lower(), name.lower())


GRAPHS = [
    ns_pll('at32a423', 'AT32A423 clock tree', lib('AT32A423'), ['^AT32A423'], 150 * MHZ, 1000, half=True),
    ns_pll('at32f423', 'AT32F423 clock tree', lib('AT32F423'), ['^AT32F423'], 150 * MHZ, 1000, half=True),
    ns_pll('at32f402', 'AT32F402 clock tree', lib('AT32F402_405'), ['^AT32F402'], 216 * MHZ, 1000, post='fp'),
    ns_pll('at32f405', 'AT32F405 clock tree', lib('AT32F402_405'), ['^AT32F405'], 216 * MHZ, 1000, post='fp'),
    ns_pll('at32f406', 'AT32F406 clock tree', lib('AT32F406_408'), ['^AT32F406'], 216 * MHZ, 1000, post='fp'),
    ns_pll('at32f408', 'AT32F408 clock tree', lib('AT32F406_408'), ['^AT32F408'], 216 * MHZ, 1000, post='fp'),
    ns_pll('at32f435', 'AT32F435 clock tree', lib('AT32F435_437'), ['^AT32F435'], 288 * MHZ, 1200),
    ns_pll('at32f437', 'AT32F437 clock tree', lib('AT32F435_437'), ['^AT32F437'], 288 * MHZ, 1200),
    ns_pll('at32f45x', 'AT32F45x clock tree', lib('AT32F45x'), ['^AT32F45[567]'], 192 * MHZ, 1200, post='fp', apb3=True),
    ns_pll('at32f490', 'AT32F490 clock tree', lib('AT32F490'), ['^AT32F49'], 216 * MHZ, 1000, post='fp'),
    ns_pll('at32m412', 'AT32M412 clock tree', lib('AT32M412_416'), ['^AT32M412'], 180 * MHZ, 1000, apb3=True),
    ns_pll('at32m416', 'AT32M416 clock tree', lib('AT32M412_416'), ['^AT32M416'], 180 * MHZ, 1000, apb3=True),
    mult_fref('at32f6221', 'AT32F6221 clock tree', 'AT32F6221_DFP 2.0.2 (at32f6221_crm.c, system_at32f6221.c)',
              ['^AT32F6221'], 180 * MHZ, 180 * MHZ, apb3=True),
    mult_range('at32a403a', 'AT32A403A clock tree', 'AT32A403A firmware library (at32a403a_crm.c, system_at32a403a.c)',
               ['^AT32A403A'], 200 * MHZ),
    mult_range('at32f403', 'AT32F403 clock tree', 'AT32F403 firmware library (at32f403_crm.c, system_at32f403.c)',
               ['^AT32F403(?![AE])'], 200 * MHZ, hextdiv=False),
    mult_range('at32f403a', 'AT32F403A clock tree', 'AT32F403A_407 firmware library (at32f403a_407_crm.c, system_at32f403a_407.c)',
               ['^AT32F403A'], 240 * MHZ),
    mult_range('at32f403e', 'AT32F403E clock tree', 'AT32F403E_407E firmware library (at32f403e_407e_crm.c, system_at32f403e_407e.c)',
               ['^AT32F403E'], 320 * MHZ, hick8=True),
    mult_range('at32f407', 'AT32F407 clock tree', 'AT32F403A_407 firmware library (at32f403a_407_crm.c, system_at32f403a_407.c)',
               ['^AT32F407(?!E)'], 240 * MHZ),
    mult_range('at32f407e', 'AT32F407E clock tree', 'AT32F403E_407E firmware library (at32f403e_407e_crm.c, system_at32f403e_407e.c)',
               ['^AT32F407E'], 320 * MHZ, hick8=True),
    mult_fref('at32f415', 'AT32F415 clock tree', 'AT32F415 firmware library (at32f415_crm.c, system_at32f415.c)',
              ['^AT32F415'], 150 * MHZ, 75 * MHZ),
    mult_fref('at32f421', 'AT32F421 clock tree', 'AT32F421 firmware library (at32f421_crm.c, system_at32f421.c)',
              ['^AT32F421'], 120 * MHZ, 120 * MHZ),
    mult_fref('at32f422', 'AT32F422 clock tree', 'AT32F422_426 firmware library (at32f422_426_crm.c, system_at32f422_426.c)',
              ['^AT32F422'], 180 * MHZ, 180 * MHZ, apb3=True),
    mult_fref('at32f425', 'AT32F425 clock tree', 'AT32F425 firmware library (at32f425_crm.c, system_at32f425.c)',
              ['^AT32F425'], 96 * MHZ, 96 * MHZ),
    mult_fref('at32f426', 'AT32F426 clock tree', 'AT32F422_426 firmware library (at32f422_426_crm.c, system_at32f422_426.c)',
              ['^AT32F426'], 180 * MHZ, 180 * MHZ, apb3=True),
    mult_fref('at32f011', 'AT32F011 clock tree', 'AT32F011 firmware library (at32f011_crm.c, system_at32f011.c)',
              ['^AT32F011'], 80 * MHZ, 80 * MHZ),
    mult_fref('at32l021', 'AT32L021 clock tree', 'AT32L021 firmware library (at32l021_crm.c, system_at32l021.c)',
              ['^AT32L021'], 80 * MHZ, 80 * MHZ),
    mult_fref('at32wb415', 'AT32WB415 clock tree', 'AT32WB415 firmware library (at32wb415_crm.c, system_at32wb415.c)',
              ['^AT32WB415'], 150 * MHZ, 75 * MHZ),
    mult_range('at32f413', 'AT32F413 clock tree', 'AT32F413 firmware library (at32f413_crm.c, system_at32f413.c)',
               ['^AT32F413', '^AT32FEBK'], 200 * MHZ, hextdiv=False),
]


def check_definitions(def_dir):
    import json
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('AT32*.json')):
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
        print(f'wrote {write_graph(item, f"artery/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
