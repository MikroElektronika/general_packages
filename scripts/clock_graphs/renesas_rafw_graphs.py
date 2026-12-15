"""Write the Renesas RA for Wireless clock graphs (clock_graphs/renesas_ra/ra6b1.json).

RA6B1 (R7KA6B1, Cortex-M33 + CMAC radio) has its own clock generator (CRG_TOP), unlike the RA parts converted from
the FSP packs by convert_fsp_ra.py. The graph follows init_clock.c of core_packages
(system/src/renesas/ra6b1/init_clock.c):
  sys_clk = RCHS 32 MHz | XTAL32M | XTAL64M (XTAL32M doubler) | PLL 128 MHz (XTAL32M x4)   CLK_CTRL_REG.SYS_CLK_SEL
  HCLK (CPU, AHB) = sys_clk / 1, 2, 4, 8, 16                                                CLK_AMBA_REG.HCLK_DIV
  PCLK (APB)      = HCLK / 1, 2, 4, 8                                                       CLK_AMBA_REG.PCLK_DIV
  lp_clk = RCLP | RCX | XTAL32K                                                             CLK_CTRL_REG.LP_CLK_SEL
The 32 MHz crystal is mandatory on RA6B1 (radio reference), so XTAL32M is a fixed 32 MHz source. RCHS 64 MHz mode
needs the high VDD level and is not offered.
Source: RA6B1 datasheet R18DS0041EE0050 (CRG_TOP CLK_CTRL_REG / CLK_AMBA_REG), FSP RAFW 2.2.1 bsp_w system.c.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/renesas_rafw_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
"""

import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, factors, fixed, graph, mux

CTRL = 'CRG_TOP_CLK_CTRL_REG'
AMBA = 'CRG_TOP_CLK_AMBA_REG'
SOURCE = ('RA6B1 datasheet R18DS0041EE0050 (CRG_TOP CLK_CTRL_REG, CLK_AMBA_REG), '
          'FSP RAFW 2.2.1 bsp_w/mcu/ra6b1 system.c (SystemInit clock start-up)')


def ra6b1():
    nodes = [
        fixed('rchs', 'RCHS (HOCO) 32 MHz', 0, 0, 32 * MHZ, tooltip='Reset clock'),
        fixed('xtal32m', 'XTAL32M (MOSC) 32 MHz', 0, 1, 32 * MHZ, tooltip='32 MHz crystal, required by the radio'),
        {'id': 'xtal64m', 'label': 'XTAL64M (doubler)', 'kind': 'multiplier', 'x': 1, 'y': 1,
         'options': [{'id': 'x2', 'label': 'x2', 'from': 'xtal32m', 'mul': 2}]},
        {'id': 'pll', 'label': 'PLL (PLLSYS)', 'kind': 'multiplier', 'x': 1, 'y': 2,
         'options': [{'id': 'x4', 'label': 'x4', 'from': 'xtal32m', 'mul': 4}]},
        mux('sys_clk', 'sys_clk (SYS_CLK_SEL)', 2, 0, f'{CTRL}.SYS_CLK_SEL',
            [('rchs', 'RCHS', 'rchs', 0), ('xtal32m', 'XTAL32M', 'xtal32m', 1),
             ('xtal64m', 'XTAL64M', 'xtal64m', 2), ('pll', 'PLL 128 MHz', 'pll', 3)], max=128 * MHZ),
        factors('hclk', 'HCLK (CPU, AHB)', 3, 0, 'sys_clk', f'{AMBA}.HCLK_DIV', 0,
                [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)], max=128 * MHZ, consumer=True),
        factors('pclk', 'PCLK (APB)', 4, 0, 'hclk', f'{AMBA}.PCLK_DIV', 4,
                [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
        fixed('rclp', 'RCLP (MOCO) 512 kHz', 0, 3, 512000),
        fixed('rcx', 'RCX (LOCO) ~32 kHz', 0, 4, 32000, tooltip='RC oscillator, frequency varies per part'),
        fixed('xtal32k', 'XTAL32K (SUBCLK) 32.768 kHz', 0, 5, 32768, tooltip='Crystal on P0_10 / P0_11'),
        mux('lp_clk', 'lp_clk (LP_CLK_SEL)', 2, 4, f'{CTRL}.LP_CLK_SEL',
            [('rclp', 'RCLP', 'rclp', 0x00), ('rcx', 'RCX', 'rcx', 0x08), ('xtal32k', 'XTAL32K', 'xtal32k', 0x10)],
            consumer=True),
    ]
    result = graph('ra6b1', 'Renesas RA6B1 (RA for Wireless) clock tree', SOURCE, ['^R7KA6B1'], 'hclk', {}, nodes)
    result['vendor'] = 'Renesas'
    result['notes'] = ['When USB is used with the 128 MHz PLL, PCLK must not exceed 64 MHz (PCLK divider /2 or more).']
    return result


GRAPHS = [ra6b1()]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            continue
        data = json.loads(path.read_text())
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
        print(f'wrote {write_graph(item, f"renesas_ra/{item["id"]}.json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
