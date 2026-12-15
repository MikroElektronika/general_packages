"""Write the NXP MCX clock graphs (clock_graphs/nxp_mcx/*.json).

MCX parts with the SCG / SYSCON / FMU architecture, following the init_clock.c files generated for them in
core_packages (gen_mcx.py). Internal sources only; the device lists are exact MCU names.
  mcxc1xx: MCX C151 / C161 / C162 (Cortex-M23). Main clock = FRO12M (SIRC 12 MHz) or FRO_HF (FIRC 36 / 48 / 72 MHz,
           SCG FIRCCFG.FREQ_SEL), core = main clock / SYSCON AHBCLKDIV. SD mode only (72 MHz maximum); SystemInit
           sets the flash wait states (FMU FCTRL.RWSC) itself.
Source: MCUXpresso SDK MCXC162 / MCXC151 fsl_clock.c (CLOCK_SetupFROHFClocking, CLOCK_SetFLASHAccessCyclesForFreq),
project_template clock_config.c (BOARD_BootClockFROHF72M / FROHF36M / FRO12M).
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/nxp_mcx_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
"""

import argparse
import json
import re
from pathlib import Path

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, fixed, graph, mux, span

FREQ_SEL = {36: 0, 48: 2, 72: 4}
SOURCE_C1X = ('MCUXpresso SDK MCXC162 / MCXC151 fsl_clock.c (CLOCK_SetupFROHFClocking, CLOCK_SetFLASHAccessCyclesForFreq), '
              'project_template clock_config.c (BOARD_BootClockFROHF72M)')


def mcx_c1x(graph_id, title, devices, firc, core_max):
    nodes = [
        fixed('sirc', 'FRO12M (SIRC 12 MHz)', 0, 0, 12 * MHZ),
        {'id': 'firc', 'label': 'FRO_HF (FIRC)', 'kind': 'source', 'x': 0, 'y': 1,
         'options': [{'id': f'{f}', 'label': f'{f} MHz', 'mul': f * MHZ,
                      'set': {'SCG_FIRCCFG.FREQ_SEL': hexv(FREQ_SEL[f] << 1)}} for f in firc]},
        mux('main', 'Main clock (SCG RCCR.SCS)', 1, 0, 'SCG_RCCR.SCS',
            [('sirc', 'FRO12M', 'sirc', 2 << 24), ('firc', 'FRO_HF', 'firc', 3 << 24)]),
        span('core', 'Core / system (AHBCLKDIV)', 2, 0, 'main', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 16, 'div', offset=-1,
             max=core_max * MHZ, consumer=True),
    ]
    result = graph(graph_id, title, SOURCE_C1X, devices, 'core', {}, nodes)
    result['vendor'] = 'NXP'
    result['notes'] = ['SystemInit sets the flash wait states for the core clock (0 up to 36 MHz, 1 up to 72 MHz, SD mode).']
    return result


C151 = ['MCXC151VFG', 'MCXC151VFK', 'MCXC151VFM', 'MCXC151VFT', 'MCXC151VLF']
C16X = ['MCXC161VFG', 'MCXC161VFK', 'MCXC161VFM', 'MCXC161VFT', 'MCXC161VLF',
        'MCXC162VFG', 'MCXC162VFK', 'MCXC162VFM', 'MCXC162VFT', 'MCXC162VLF']

GRAPHS = [
    mcx_c1x('mcxc151', 'NXP MCX C151 (FRO12M / FRO_HF, 48 MHz)', [f'^{m}$' for m in C151], (36, 48), 48),
    mcx_c1x('mcxc16x', 'NXP MCX C161 / C162 (FRO12M / FRO_HF, 72 MHz)', [f'^{m}$' for m in C16X], (36, 48, 72), 72),
]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('*.json')):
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
        print(f'wrote {write_graph(item, f"nxp_mcx/{item["id"]}.json").relative_to(REPO_ROOT)}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
