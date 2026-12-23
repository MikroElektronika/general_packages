"""Write the Silicon Labs clock graphs (clock_graphs/silabs/*.json).

Hand-written from the Silicon Labs device headers and clock drivers (Gecko SDK / Simplicity SDK: em_cmu.c, em_device
headers, system_*.c, sl_hal_* / clock manager) and the data sheets (clock limits), for the registers the core_packages
system library applies (system/src/silabs/<folder>/init_clock.c):
  Series 0 (EFM32G/TG/GG/LG/WG/ZG/HG, EZR32): CMU, HFCLK = HFRCO band or HFXO (HG: USHFRCO / 2) / HFCLKDIV,
       HFCORECLKDIV and HFPERCLKDIV;
  Series 1 (EFM32xG1x, EFR32xG1x, BGM/MGM/ZGM 1xx, WGM160): CMU, HFCLK = HFRCO band or HFXO / HFPRESC,
       HFCOREPRESC and HFPERPRESC (B, C);
  Series 2 (EFM32PG2x, EFR32xG2x, modules): SYSCLK = FSRCO, HFRCODPLL (band or DPLL locked to HFXO) or HFXO,
       HCLKPRESC, PCLKPRESC;
  Series 3 (SIxG301): the same switch plus SOCPLL (reference HFRCODPLL 38 MHz or HFXO 38.4 MHz).
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/silabs_graphs.py [--defs <folder with def/<MCU>.json files>]
"""

import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, factors, fixed, graph, mux

PREFIXES = ('EFM32', 'EFR32', 'EZR32', 'BGM', 'FGM', 'MGM', 'ZGM', 'WGM', 'RM21', 'SIBG', 'SIMG')
POW2 = [(1 << n, n) for n in range(10)]
PRESC = [1, 2, 3, 4, 5, 6, 8, 16, 32]
CORE = PRESC + [64, 128, 256, 512]


def finish(item):
    item['vendor'] = 'Silicon Labs'
    return item


def hfxo_input(low, high, default):
    return {'hfxo': {'label': 'HFXO frequency', 'default': int(default * MHZ), 'min': int(low * MHZ), 'max': int(high * MHZ)}}


def hfxo():
    return {'id': 'hfxo', 'label': 'HFXO', 'kind': 'source', 'x': 0, 'y': 2, 'input': 'hfxo',
            'tooltip': 'External crystal, or an external clock (HFXO mode setting)'}


def bands(node_id, label, field, table, tooltip):
    """RC oscillator with factory calibrated bands: (MHz, register value)."""
    return {'id': node_id, 'label': label, 'kind': 'source', 'x': 0, 'y': 0, 'tooltip': tooltip,
            'options': [{'id': f'{mhz}m', 'label': f'{mhz} MHz', 'mul': mhz * MHZ, 'set': {field: hexv(value)}} for mhz, value in table]}


def top(value):
    return int(round(value * MHZ))


# ---------------------------------------------------------------------------------------------
def series0(graph_id, title, devices, maximum, xtal, hfclkdiv=True, band28=True, ushfrco=False):
    table = [(1, 0), (7, 1), (11, 2), (14, 3), (21, 4)] + ([(28, 5)] if band28 else [])
    choices = [('hfrco', 'HFRCO', 'hfrco', 1), ('hfxo', 'HFXO', 'hfxo', 2)]
    nodes = [bands('hfrco', 'HFRCO band', 'CMU_HFRCOCTRL.HFRCO_BAND', [(m, v << 8) for m, v in table],
                   'Internal RC oscillator, factory calibrated. The 1 and 7 MHz bands run at 1.2 and 6.6 MHz on chips with '
                   'production revision 19 or later.'), hfxo()]
    if ushfrco:
        nodes.append(fixed('ushfrco_div2', 'USHFRCO / 2 (24 MHz)', 0, 3, 24 * MHZ, tooltip='48 MHz USB RC oscillator / 2'))
        choices.append(('ushfrco', 'USHFRCO / 2', 'ushfrco_div2', 5))
    last, x = 'hfclksel', 2
    if hfclkdiv:
        nodes.append(mux('hfclksel', 'HFCLK source (HFCLKSEL)', 1, 0, 'CMU_CMD.HFCLKSEL', choices))
        nodes.append(factors('hfclk', 'HFCLK (HFCLKDIV)', 2, 0, 'hfclksel', 'CMU_CTRL.HFCLKDIV', 14, [(n, n - 1) for n in range(1, 9)],
                             max=top(maximum)))
        last, x = 'hfclk', 3
    else:
        nodes.append(mux('hfclksel', 'HFCLK (HFCLKSEL)', 1, 0, 'CMU_CMD.HFCLKSEL', choices, max=top(maximum)))
    nodes += [factors('hfcoreclk', 'HFCORECLK, core clock (HFCORECLKDIV)', x, 0, last, 'CMU_HFCORECLKDIV.HFCORECLKDIV', 0, POW2,
                      max=top(maximum), consumer=True),
              factors('hfperclk', 'HFPERCLK (HFPERCLKDIV)', x, 1, last, 'CMU_HFPERCLKDIV.HFPERCLKDIV', 0, POW2, max=top(maximum),
                      consumer=True)]
    return finish(graph(graph_id, f'{title} clock tree', 'Silicon Labs Gecko SDK (em_cmu, device headers) and data sheets', devices,
                        'hfcoreclk', hfxo_input(4, maximum, xtal), nodes, settings=['CMU_CTRL.HFXOMODE']))


# ---------------------------------------------------------------------------------------------
BAND = {4: 0, 7: 3, 13: 6, 16: 7, 19: 8, 26: 10, 32: 11, 38: 12, 48: 13, 56: 14, 64: 15, 72: 16, 80: 16}


def band_table(limit, div_lsb, last=None):
    """1 and 2 MHz: the 4 MHz band with the output divider."""
    table = [(1, 2 << div_lsb), (2, 1 << div_lsb)]
    return table + [(m, v << 16) for m, v in BAND.items() if m <= limit and (m < 72 or m == last)]


def series1(graph_id, title, devices, maximum, xtal, low, high, abc=None):
    nodes = [bands('hfrco', 'HFRCO band', 'CMU_HFRCOCTRL.HFRCO_BAND', band_table(maximum, 25, 72),
                   'Internal RC oscillator, factory calibrated bands'), hfxo(),
             mux('hfclksel', 'HFCLK source (HFCLKSEL)', 1, 0, 'CMU_HFCLKSEL.HFCLKSEL',
                 [('hfrco', 'HFRCO', 'hfrco', 1), ('hfxo', 'HFXO', 'hfxo', 2)]),
             factors('hfclk', 'HFCLK (HFPRESC)', 2, 0, 'hfclksel', 'CMU_HFPRESC.HFPRESC', 8, [(n, n - 1) for n in PRESC], max=top(maximum)),
             factors('hfcoreclk', 'HFCORECLK, core clock (HFCOREPRESC)', 3, 0, 'hfclk', 'CMU_HFCOREPRESC.HFCOREPRESC', 8,
                     [(n, n - 1) for n in CORE], max=top(maximum), consumer=True)]
    for index, (suffix, limit) in enumerate(zip(('', 'B', 'C'), abc or (maximum,))):
        nodes.append(factors(f'hfperclk{suffix.lower()}', f'HFPER{suffix}CLK (HFPERPRESC{suffix})', 3, 1 + index, 'hfclk',
                             f'CMU_HFPERPRESC{suffix}.HFPERPRESC{suffix}', 8, [(n, n - 1) for n in CORE], max=top(limit), consumer=True))
    return finish(graph(graph_id, f'{title} clock tree', 'Silicon Labs Gecko SDK (em_cmu, device headers) and data sheets', devices,
                        'hfcoreclk', hfxo_input(low, high, xtal), nodes, settings=['CMU_HFXOCTRL.HFXO_MODE']))


# ---------------------------------------------------------------------------------------------
# DPLL: f = HFXO * (N + 1) / (M + 1); (mul, div, N, M)
DPLL = [(1, 2, 959, 1919), (5, 8, 1199, 1919), (3, 4, 1439, 1919), (1, 1, 1919, 1919), (5, 4, 2399, 1919), (3, 2, 2879, 1919),
        (5, 3, 3199, 1919), (2, 1, 3839, 1919), (25, 12, 3999, 1919), (5, 2, 3839, 1535)]


def sysclk_tail(maximum, hclk):
    return [factors('hclk', 'HCLK, core clock (HCLKPRESC)', 4, 0, 'sysclk', 'CMU_SYSCLKCTRL.HCLKPRESC', 12, [(n, n - 1) for n in hclk],
                    max=top(maximum), consumer=True),
            factors('pclk', 'PCLK (PCLKPRESC)', 5, 0, 'hclk', 'CMU_SYSCLKCTRL.PCLKPRESC', 10, [(1, 0), (2, 1)], max=50 * MHZ, consumer=True)]


def series2(graph_id, title, devices, maximum, xtal, hclk=(1, 2, 4, 8, 16), dpll=8):
    nodes = [bands('hfrco', 'HFRCODPLL band', 'HFRCO0_CAL.HFRCO_BAND', band_table(maximum, 24, 80),
                   'Internal RC oscillator, factory calibrated bands (free running)'), hfxo(),
             {'id': 'dpll', 'label': 'DPLL ratio (N + 1) / (M + 1)', 'kind': 'multiplier', 'x': 1, 'y': 1, 'max': top(maximum),
              'tooltip': 'Locks HFRCODPLL to the crystal',
              'options': [{'id': f'{mul}_{div}', 'label': f'x{mul}/{div}' if div > 1 else f'x{mul}', 'from': 'hfxo', 'mul': mul, 'div': div,
                           'set': {'DPLL0_CFG1.DPLL_NM': hexv((n << 16) | m)}} for mul, div, n, m in DPLL[:dpll]]},
             mux('hfrcodpll', 'HFRCODPLL (DPLL enable)', 2, 0, 'DPLL0_EN.DPLL_EN',
                 [('free', 'Free running band', 'hfrco', 0), ('dpll', 'Locked to HFXO (DPLL)', 'dpll', 1)]),
             fixed('fsrco', 'FSRCO 20 MHz', 0, 3, 20 * MHZ, tooltip='Fast start-up RC oscillator, reset clock'),
             mux('sysclk', 'SYSCLK (CLKSEL)', 3, 0, 'CMU_SYSCLKCTRL.SYSCLKSEL',
                 [('hfrcodpll', 'HFRCODPLL', 'hfrcodpll', 2), ('hfxo', 'HFXO', 'hfxo', 3), ('fsrco', 'FSRCO', 'fsrco', 1)], max=top(maximum))]
    return finish(graph(graph_id, f'{title} clock tree', 'Silicon Labs Simplicity SDK (em_cmu, device headers) and data sheets', devices,
                        'hclk', hfxo_input(38, 40, xtal), nodes + sysclk_tail(maximum, hclk), settings=['HFXO0_CFG.HFXO_MODE']))


def series3():
    pll = [(145, 'hfrco38', 'HFRCODPLL', 0x03941414, 145, 38), (150, 'hfrco38', 'HFRCODPLL', 0x02BD1514, 75, 19),
           (145, 'hfxo', 'HFXO', 0x02A01404, 725, 192), (150, 'hfxo', 'HFXO', 0x01C01504, 125, 32)]
    nodes = [bands('hfrco', 'HFRCODPLL', 'HFRCO0_CAL.HFRCO_BAND', [(38, 0), (100, 1)], 'Internal RC oscillator with factory calibration'),
             fixed('hfrco38', 'HFRCODPLL 38 MHz (PLL reference)', 0, 1, 38 * MHZ, tooltip='As PLL reference HFRCODPLL always runs at 38 MHz'),
             hfxo(), fixed('fsrco', 'FSRCO 20 MHz', 0, 3, 20 * MHZ, tooltip='Fast start-up RC oscillator, reset clock'),
             {'id': 'socpll', 'label': 'SOCPLL', 'kind': 'multiplier', 'x': 1, 'y': 1, 'max': 150 * MHZ,
              'tooltip': 'f = reference x (DIVN + 2 + DIVF / 1024) / 6; nominal frequency (within 0.01 %)',
              'options': [{'id': f'{mhz}_{"hfxo" if src == "hfxo" else "hfrco"}', 'label': f'{mhz} MHz from {name}', 'from': src, 'mul': mul,
                           'div': div, 'set': {'SOCPLL0_CTRL.SOCPLL_OUT': hexv(value)}} for mhz, src, name, value, mul, div in pll]},
             mux('sysclk', 'SYSCLK (CLKSEL)', 3, 0, 'CMU_SYSCLKCTRL.SYSCLKSEL',
                 [('socpll', 'SOCPLL', 'socpll', 5), ('hfrcodpll', 'HFRCODPLL', 'hfrco', 2), ('hfxo', 'HFXO', 'hfxo', 3),
                  ('fsrco', 'FSRCO', 'fsrco', 1)], max=150 * MHZ)]
    return finish(graph('sixg301', 'SiBG301 / SiMG301 clock tree', 'Silicon Labs Simplicity SDK (clock manager, device headers) and data sheets',
                        ['^SI[BM]G301'], 'hclk', hfxo_input(38.4, 38.4, 38.4), nodes + sysclk_tail(150, (1, 2, 4, 8, 16)),
                        settings=['HFXO0_CFG.HFXO_MODE']))


GRAPHS = [
    series0('efm32g', 'EFM32G', ['^EFM32G[28]\\d\\dF'], 32, 32, hfclkdiv=False),
    series0('efm32tg', 'EFM32TG', ['^EFM32TG(108|110|2\\d\\d|8\\d\\d)F'], 32, 32, hfclkdiv=False),
    series0('efm32gg', 'EFM32GG', ['^EFM32GG[2389]\\d\\dF'], 48, 48),
    series0('efm32lg', 'EFM32LG / EZR32LG', ['^E(FM|ZR)32LG'], 48, 48),
    series0('efm32wg', 'EFM32WG / EZR32WG', ['^E(FM|ZR)32WG'], 48, 48),
    series0('efm32zg', 'EFM32ZG', ['^EFM32ZG'], 24, 24, hfclkdiv=False, band28=False),
    series0('efm32hg', 'EFM32HG / EZR32HG', ['^E(FM|ZR)32HG'], 25, 24, band28=False, ushfrco=True),
    series1('efm32xg1', 'EFM32PG1 / JG1 / PG12 / JG12', ['^EFM32[PJ]G1(B|2)'], 40, 40, 38, 40),
    series1('efm32tg11', 'EFM32TG11', ['^EFM32TG11B'], 48, 48, 4, 48, abc=(48, 48, 48)),
    series1('efm32gg11', 'EFM32GG11 / GG12', ['^EFM32GG1[12]B'], 72, 50, 4, 50, abc=(50, 72, 50)),
    series1('wgm160', 'WGM160', ['^WGM160'], 72, 50, 4, 50, abc=(50, 72, 50)),
    series1('efr32xg1', 'EFR32xG1 / BGM11 / BGM12 / MGM11', ['^EFR32[BFM]G1[BPV]', '^BGM1[12]', '^MGM11'], 40, 38.4, 38, 40),
    series1('efr32xg12', 'EFR32xG12 / xG13 / xG14', ['^EFR32[BFMZ]G1[234]', '^MGM1[23]', '^[BZ]GM13'], 40, 38.4, 38, 40),
    series2('efr32xg21', 'EFR32xG21', ['^EFR32([BM]G|MR)21', '^[BM]GM21', '^RM21Z'], 80, 38.4, hclk=(1, 2, 4), dpll=9),
    series2('efr32xg22_38m', 'EFR32FG22 / EFR32BG22C1 (38.4 MHz)', ['^EFR32(FG22|BG22C1)'], 38.4, 38.4, dpll=4),
    series2('efr32xg22', 'EFR32xG22 / EFM32PG22', ['^EFR32(BG22(C2|[EL])|MG22)', '^EFM32PG22', '^[BM]GM22'], 76.8, 38.4),
    series2('efr32xg27', 'EFR32xG27 / xG29', ['^EFR32[BM]G2[79]', '^[BM]GM27'], 76.8, 38.4),
    series2('efr32xg23', 'EFR32xG23 / xG24 / xG26 / xG28', ['^EFR32[BFMSZ]G2[3468]', '^EFM32PG2[36]', '^[BFMZ]GM2[346]'], 78, 39),
    series2('efm32pg28', 'EFM32PG28', ['^EFM32PG28'], 80, 39),
    series2('efr32xg25', 'EFR32FG25', ['^EFR32FG25'], 97.5, 39, dpll=10),
    series2('efr32xg2d', 'EFR32FG2D', ['^EFR32FG2D'], 80, 38.4, dpll=9),
    series3(),
]


def graph_values(item):
    """{field: set of values} the graph can write."""
    out = {}
    for node in item['nodes']:
        for option in node.get('options', []):
            for field, value in option.get('set', {}).items():
                out.setdefault(field, set()).add(int(value, 16))
    return out


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(p for prefix in PREFIXES for p in Path(def_dir).glob(prefix + '*.json')):
        mcu = path.stem
        items = [g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])]
        if len(items) != 1:
            problems.append(f'{mcu}: {len(items)} graphs {[g["id"] for g in items]}')
            continue
        item, data = items[0], json.loads(path.read_text(encoding='utf-8'))
        if not data.get('config_registers'):
            problems.append(f'{mcu}: matched by {item["id"]} but has no config_registers')
            continue
        hz = evaluate(item, definition_values(data))
        if int(hz // 1000) != int(round(float(data['clock']) * 1000)):
            problems.append(f'{mcu}: graph {item["id"]} gives {hz / 1e6:.4f} MHz, definition clock {data["clock"]}')
        fields = {f'{r["key"]}.{f["key"]}': {int(s['value'], 16) for s in f['settings']} for r in data['config_registers'] for f in r['fields']}
        for setting in item['settings']:
            if fields.pop(setting, None) is None:
                problems.append(f'{mcu}: {item["id"]} setting {setting} is not in the definition')
        if fields != graph_values(item):
            diff = [k for k in set(fields) | set(graph_values(item)) if fields.get(k) != graph_values(item).get(k)]
            problems.append(f'{mcu}: {item["id"]} and the definition offer different values: {sorted(diff)}')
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
        print(f'wrote {write_graph(item, "silabs/" + item["id"] + ".json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions checked, {len(problems)} problems')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
