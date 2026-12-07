"""Write the CMSemicon (BAT32 / CMS32) clock graphs (clock_graphs/cmsemicon/*.json).

Written from the vendor system_<part>.c files (user option byte tables, SystemInit, CLK_GetCoreFreq) for the
fields the core_packages system library applies (system/src/cmsemicon/<folder>/init_clock.c):
  Cortex-M0+ BAT32/CMS32 (RL78-style CGC): fCLK = fIH, the HOCO output selected by the user option byte at
       flash + 0xC2 (OPT_HOCO.FRQSEL, programmed with the image). Three FRQSEL encodings:
         BAT32 line        0xF8 = 64, 0xF0 = 48, 0xE8 = 32, 0xE0 = 24 MHz, low 3 bits divide by 2^n
         CMS32 L/M/C/F line 0xE8 = 64, 0xE0 = 48 MHz, low 3 bits divide by 2^n
         CMS32M67xx         0xF0 = 72, 0xE0 = 64 MHz, low 3 bits divide by 2^n
       Parts below 64 MHz offer only the HOCO groups up to their maximum clock.
  BAT32G439 (Star-MC1): fIH from the option byte at flash + 0x402 (CMS32 encoding), fCLK = fIH or the PLL
       (CGC_MCKC.CKSELR): fIH / PLLD (1, 2, 4) x PLLM (12, 16) / PDIV (1, 2, 4, 8), at most 128 MHz.
The Cortex-M0 CMS32F030/F033/F035/M5xxx/MEBIKE (SYSCON) parts have no graph: no clock configuration is applied.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/cms_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's fCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, factors, graph, hexv, mux

BAT = [(0xF8, 64, 64), (0xF0, 48, 48), (0xE8, 32, 32), (0xE0, 24, 24), (0xE9, 16, 32), (0xE1, 12, 24), (0xEA, 8, 32),
       (0xE2, 6, 24), (0xEB, 4, 32), (0xE3, 3, 24), (0xEC, 2, 32), (0xED, 1, 32)]
CMS = [(0xE8, 64, 64), (0xE0, 48, 48), (0xE9, 32, 64), (0xE1, 24, 48), (0xEA, 16, 64), (0xE2, 12, 48), (0xEB, 8, 64),
       (0xE3, 6, 48), (0xEC, 4, 64), (0xE4, 3, 48), (0xED, 2, 64)]
M67 = [(0xF0, 72, 72), (0xF1, 36, 72), (0xF2, 18, 72), (0xF3, 9, 72), (0xE0, 64, 64), (0xE1, 32, 64), (0xE2, 16, 64),
       (0xE3, 8, 64), (0xE4, 4, 64), (0xE5, 2, 64)]

# graph id, FRQSEL table, max fCLK (MHz), vendor source ('line' = encoding inferred from the product line), devices
SERIES = [
    ('bat32a233', BAT, 64, 'line', ['BAT32A233KC20NB', 'BAT32A233KC20SA', 'BAT32A233KC24NA', 'BAT32A233KC32FP',
                                    'BAT32A233KC32NA']),
    ('bat32a237', BAT, 48, 'system_BAT32A237.c', ['BAT32A237KE24NA', 'BAT32A237KH32FP', 'BAT32A237KH40NB',
                                                  'BAT32A237KH48FA', 'BAT32A237KH64FB']),
    ('bat32a239', BAT, 64, 'system_BAT32A239.c', ['BAT32A239KK48FA', 'BAT32A239KK64FB', 'BAT32A239KK80FA']),
    ('bat32a279', BAT, 64, 'system_BAT32A279.c', ['BAT32A279KM100FA', 'BAT32A279KM64FB', 'BAT32A279KM80FA']),
    ('bat32a6300', BAT, 64, 'line', ['BAT32A6300KC32NA']),
    ('bat32a6700', BAT, 48, 'line', ['BAT32A6700KH48NB']),
    ('bat32g127', BAT, 32, 'line', ['BAT32G127GH32FP', 'BAT32G127GH40NB', 'BAT32G127GH48FA', 'BAT32G127GH64FB']),
    ('bat32g133', BAT, 48, 'line', ['BAT32G133GC20NB', 'BAT32G133GC20SA', 'BAT32G133GC24NA', 'BAT32G133GC24SS']),
    ('bat32g135', BAT, 64, 'system_BAT32G135.c', ['BAT32G135_S', 'BAT32G135GE32FP', 'BAT32G135GE40NB',
                                                  'BAT32G135GE48FA']),
    ('bat32g137', BAT, 48, 'system_BAT32G137.c', ['BAT32G137_A', 'BAT32G137_AE', 'BAT32G137GH32FP', 'BAT32G137GH40NB',
                                                  'BAT32G137GH48FA', 'BAT32G137GH64FB']),
    ('bat32g139', BAT, 64, 'line', ['BAT32G139GK48FA', 'BAT32G139GK64FB', 'BAT32G139GK80FA']),
    ('bat32g157', BAT, 64, 'system_BAT32G157.c', ['BAT32G157_S', 'BAT32G157GK48FA', 'BAT32G157GK48NB',
                                                  'BAT32G157GK64FB']),
    ('bat32g179', BAT, 64, 'system_BAT32G179.c', ['BAT32G179GM100FA', 'BAT32G179GM64FB', 'BAT32G179GM80FA']),
    ('bat32wb35', BAT, 64, 'line', ['BAT32WB35']),
    ('cms32c0x0', CMS, 48, 'line', ['CMS32C020DC20NB', 'CMS32C020DC24NA', 'CMS32C020DC24SS', 'CMS32C030DE32FP',
                                    'CMS32C030DE32NA', 'CMS32C030DE32NB']),
    ('cms32f03x', CMS, 64, 'line', ['CMS32F0301LQ32', 'CMS32F0301QN32', 'CMS32F0301SS24', 'CMS32F0301TS20',
                                    'CMS32F0332QN32']),
    ('cms32f7x', CMS, 64, 'line', ['CMS32F737GH44FP', 'CMS32F737GH48FA', 'CMS32F759GK48FA', 'CMS32F759GK64FA']),
    ('cms32l031', CMS, 48, 'line', ['CMS32L031GC20NB', 'CMS32L031GC20SA']),
    ('cms32l051', CMS, 64, 'system_CMS32L051.c', ['CMS32L051_S', 'CMS32L051LQ32', 'CMS32L051LQ48', 'CMS32L051QN20',
                                                  'CMS32L051QN32', 'CMS32L051QN40', 'CMS32L051SS24',
                                                  'CMS32L051TS20']),
    ('cms32m65', CMS, 64, 'system_CMS32M6510.c', ['CMS32M6510GE16SP', 'CMS32M6510GE24NA', 'CMS32M6510GE24SS',
                                                  'CMS32M6512GE24SS', 'CMS32M6513AGE40NB', 'CMS32M6513GE40NB',
                                                  'CMS32M6524GE16SB', 'CMS32M6526CGE24NA', 'CMS32M6526CGE24SS',
                                                  'CMS32M6526GE16SP', 'CMS32M6526GE24SS', 'CMS32M6534EGE40NB',
                                                  'CMS32M6536EGE32FP', 'CMS32M6536EGE32NA']),
    ('cms32m67', M67, 72, 'system_CMS32M67xx.c', ['CMS32M6710GH32NB', 'CMS32M6710GH48FA', 'CMS32M6734EGH48FA',
                                                  'CMS32M6736EGH48FA', 'CMS32M6736EGH48NB']),
]
G439 = ['BAT32G439GK100FA', 'BAT32G439GK64FB', 'BAT32G439GK80FA']


def hoco(table, dclk, x=0, y=0):
    if dclk < 64 and table is not M67:
        table = [t for t in table if t[2] <= dclk]
    return {'id': 'fih', 'label': 'HOCO fIH (FRQSEL option byte)', 'kind': 'source', 'x': x, 'y': y, 'options': [
        {'id': '%02x' % value, 'label': 'fHOCO %d MHz, fIH %d MHz' % (fhoco, fih), 'mul': fih * MHZ,
         'set': {'OPT_HOCO.FRQSEL': hexv(value)}} for value, fih, fhoco in table],
        'tooltip': 'High-speed on-chip oscillator; the user option byte is programmed with the image'}


def cgc(graph_id, table, dclk, source, devices):
    fclk = {'id': 'fclk', 'label': 'fCLK / core clock', 'kind': 'divider', 'x': 1, 'y': 0,
            'options': [{'id': '1', 'label': '/1', 'from': 'fih', 'div': 1}], 'max': dclk * MHZ, 'consumer': True}
    nodes = [hoco(table, dclk), fclk]
    src = 'vendor %s' % source if source != 'line' else 'FRQSEL encoding inferred from the product line'
    item = graph(graph_id, '%s clock tree' % graph_id.upper(), 'CMSemicon pack (pdsc), %s, device header' % src,
                 ['^%s$' % d for d in devices], 'fclk', {}, nodes)
    item['vendor'] = 'CMSemicon'
    return item


def bat32g439():
    nodes = [hoco(CMS, 64)]
    nodes.append(factors('plld', 'PLL input / PLLD', 1, 1, 'fih', 'CGC_PLLCR.PLLD', 2, [(1, 0), (2, 1), (4, 2)]))
    nodes.append(factors('pll', 'PLL x PLLM', 2, 1, 'plld', 'CGC_PLLCR.PLLM', 1, [(12, 0), (16, 1)], op='mul',
                         extra_set=lambda f, r: {'CGC_PLLCR.PLLON': hexv(1)}))
    nodes.append(factors('pdiv', 'PLL output / PDIV', 3, 1, 'pll', 'CGC_MCKC.PDIV', 1, [(1, 0), (2, 1), (4, 2), (8, 3)],
                         max=128 * MHZ))
    nodes.append(mux('fclk', 'fCLK / core clock (CKSELR)', 4, 0, 'CGC_MCKC.CKSELR',
                     [('fih', 'fIH', 'fih', 0), ('pll', 'PLL', 'pdiv', 1)], max=128 * MHZ, consumer=True))
    item = graph('bat32g439', 'BAT32G439 clock tree', 'CMSemicon BAT32G439 pack 0.23.0 (pdsc), vendor '
                 'system_BAT32G439.c (option bytes, CLK_GetCoreFreq), BAT32G439.h', ['^%s$' % d for d in G439],
                 'fclk', {}, nodes)
    item['vendor'] = 'CMSemicon'
    return item


GRAPHS = [cgc(*s) for s in SERIES] + [bat32g439()]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('*.json')):
        mcu = path.stem
        if not re.match(r'(BAT32|CMS32)', mcu):
            continue
        data = json.loads(path.read_text())
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            if data.get('config_registers'):
                problems.append(f'{mcu}: no graph')
            continue  # SYSCON parts: no clock configuration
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
        print(f'wrote {write_graph(item, f"cmsemicon/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
