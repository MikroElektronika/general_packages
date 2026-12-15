"""Write the NXP MCX clock graphs (clock_graphs/nxp_mcx/*.json).

MCX parts with the SCG / SYSCON / FMU architecture, following the init_clock.c files generated for them in
core_packages (gen_mcx.py). Internal sources only; the device lists are exact MCU names.
  mcxc1xx: MCX C151 / C161 / C162 (Cortex-M23). Main clock = FRO12M (SIRC 12 MHz) or FRO_HF (FIRC 36 / 48 / 72 MHz,
           SCG FIRCCFG.FREQ_SEL), core = main clock / SYSCON AHBCLKDIV. SD mode only (72 MHz maximum); SystemInit
           sets the flash wait states (FMU FCTRL.RWSC) itself.
  mcxa15x: MCX A154 / A155 / A156 (Cortex-M33 + FPU). Main clock = FRO12M (SIRC 12 MHz) or FRO_HF (FIRC 48 / 64 /
           96 MHz, SCG FIRCCFG.FREQ_SEL), core = main clock / SYSCON AHBCLKDIV, 96 MHz maximum. SystemInit sets the
           LDO_CORE / SRAM voltage and the flash wait states for the core clock (SDK clock_config.c points).
  mcxa14x: MCX A144 / A145 / A146, same die and init as mcxa15x, FRO_HF 48 MHz only, 48 MHz maximum (datasheet).
  mcxa16x_36x: MCX A16x / A17x / A18x / A25x / A26x / A27x / A34x / A35x / A36x (FRO180M die). FRO_HF 45 / 60 / 90 /
           180 MHz, overdrive at every speed; SystemInit sets the flash wait states. Limited to 180 MHz (the 240 MHz
           parts need the FRO 240 MHz trim and a wait-state setting the SDK does not give yet).
Source: MCUXpresso SDK MCXC162 / MCXC151 fsl_clock.c (CLOCK_SetupFROHFClocking, CLOCK_SetFLASHAccessCyclesForFreq),
project_template clock_config.c (BOARD_BootClockFROHF72M / FROHF36M / FRO12M); MCXA156 fsl_clock.c, fsl_spc.c,
project_template clock_config.c (BOARD_BootClockFRO96M / FRO64M / FRO48M / FRO24M / FRO12M).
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


A_FREQ_SEL = {48: 1, 64: 3, 96: 5}
SOURCE_A1X = ('MCUXpresso SDK MCXA156 fsl_clock.c (CLOCK_SetupFROHFClocking), fsl_spc.c, '
              'project_template clock_config.c (BOARD_BootClockFRO96M)')


def mcx_a1x(graph_id, title, devices, firc, core_max, freq_sel=None, notes=None, source=SOURCE_A1X):
    freq_sel = freq_sel or A_FREQ_SEL
    nodes = [
        fixed('sirc', 'FRO12M (SIRC 12 MHz)', 0, 0, 12 * MHZ),
        {'id': 'firc', 'label': 'FRO_HF (FIRC)', 'kind': 'source', 'x': 0, 'y': 1,
         'options': [{'id': f'{f}', 'label': f'{f} MHz', 'mul': f * MHZ,
                      'set': {'SCG_FIRCCFG.FREQ_SEL': hexv(freq_sel[f] << 1)}} for f in firc]},
        mux('main', 'Main clock (SCG RCCR.SCS)', 1, 0, 'SCG_RCCR.SCS',
            [('sirc', 'FRO12M', 'sirc', 2 << 24), ('firc', 'FRO_HF', 'firc', 3 << 24)]),
        span('core', 'Core / system (AHBCLKDIV)', 2, 0, 'main', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 16, 'div', offset=-1,
             max=core_max * MHZ, consumer=True),
    ]
    result = graph(graph_id, title, source, devices, 'core', {}, nodes)
    result['vendor'] = 'NXP'
    result['notes'] = notes or ['SystemInit sets LDO_CORE 1.1 V and SRAM 1.1 V above 48 MHz core clock (else 1.0 V), and the '
                                'flash wait states: 0 up to 24 MHz, 1 up to 64 MHz, 2 up to 96 MHz.']
    return result


A15X = [f'MCXA15{n}{p}' for n in (4, 5, 6) for p in ('VFT', 'VLH', 'VLL', 'VMP', 'VPJ')]
A_FREQ_SEL_OD = {45: 1, 60: 3, 90: 5, 180: 7}
# FRO180M die parts added so far (jobs H5 ...): extend with each job
A16X_36X_PARTS = ('165', '166', '175', '176', '185', '186', '255', '256', '265', '266', '275', '276', '345', '346', '355',
                  '356', '365', '366')
A16X_36X = [f'MCXA{n}{p}' for n in A16X_36X_PARTS for p in ('VLH', 'VLL', 'VLQ', 'VPN')]
# A173 / A174 / A343 / A344: same FRO180M clock tree (no PLL1), packages VFM / VLF / VLH / VLL; extend with each job
A17X_34X_PARTS = ('173', '174', '343', '344')
A16X_36X += [f'MCXA{n}{p}' for n in A17X_34X_PARTS for p in ('VFM', 'VLF', 'VLH', 'VLL')]
NOTES_OD = ['SystemInit keeps LDO_CORE at overdrive (1.2 V) and SRAM at 1.2 V for every speed (SDK configurations), and sets '
            'the flash wait states: 0 at 12 MHz, 1 up to 60 MHz, 2 up to 90 MHz, 3 up to 135 MHz, 4 up to 180 MHz.',
            'The 240 MHz parts (A185/186/265/266/355/356/365/366) run at up to 180 MHz here: 240 MHz needs the FRO 240 MHz '
            'trim and a wait-state setting not given by the SDK.']
# MCX A577 die (A286 / A287 / A456 / A457 / A536 / A537 / A566 / A567 / A577, VLL / VLQ / VPN): FRO_HF 48-192 MHz;
# extend with each job
A577_PARTS = ('286', '287', '456', '457', '536', '537', '566', '567', '577')
A577 = [f'MCXA{n}{p}' for n in A577_PARTS for p in ('VLL', 'VLQ', 'VPN')]
A577 += [f'MCXA{n}{p}' for n in ('556', '557') for p in ('VPN', 'BVPN')]
A_FREQ_SEL_192 = {48: 1, 64: 3, 96: 5, 192: 7}
SOURCE_A577 = ('MCUXpresso SDK MCXA577 fsl_clock.c (CLOCK_SetupFROHFClocking, CLOCK_SetFLASHAccessCyclesForFreq), '
               'fsl_spc.c, FRDM-MCXA577 clock_config.c (BOARD_BootClockFROHF192M)')
NOTES_A577 = ['SystemInit keeps LDO_CORE at overdrive (1.2 V) and SRAM at 1.2 V for every speed (FRDM-MCXA577 '
              'configurations), and sets the flash wait states: 0 up to 40 MHz, 1 up to 80 MHz, 2 up to 160 MHz, 4 up to '
              '192 MHz.',
              'The parts are rated 240 MHz, which needs PLL1; FRO_HF 192 MHz is the highest core clock here.']
# no-FPU Cortex-M33 parts (core M33): same clock tree as A15x (system_MCXA153.c); A13x / A15x 96 MHz, A14x 48 MHz
A13X_15X_NOFPU = ([f'MCXA13{n}{p}' for n in (2, 3) for p in ('VFM', 'VFT', 'VLF')] +
                  [f'MCXA15{n}{p}' for n in (2, 3) for p in ('VFM', 'VFT', 'VLF', 'VLH')])
A14X_NOFPU = [f'MCXA14{n}{p}' for n in (2, 3) for p in ('VFM', 'VFT', 'VLF', 'VLH')]
SOURCE_A153 = ('MCUXpresso SDK MCXA153 fsl_clock.c (CLOCK_SetupFROHFClocking), fsl_spc.c, '
               'project_template clock_config.c (BOARD_BootClockFRO96M)')
A14X = [f'MCXA14{n}{p}' for n in (4, 5, 6) for p in ('VFT', 'VLH', 'VLL', 'VMP', 'VPJ')]
C151 = ['MCXC151VFG', 'MCXC151VFK', 'MCXC151VFM', 'MCXC151VFT', 'MCXC151VLF']
C16X = ['MCXC161VFG', 'MCXC161VFK', 'MCXC161VFM', 'MCXC161VFT', 'MCXC161VLF',
        'MCXC162VFG', 'MCXC162VFK', 'MCXC162VFM', 'MCXC162VFT', 'MCXC162VLF']

GRAPHS = [
    mcx_c1x('mcxc151', 'NXP MCX C151 (FRO12M / FRO_HF, 48 MHz)', [f'^{m}$' for m in C151], (36, 48), 48),
    mcx_c1x('mcxc16x', 'NXP MCX C161 / C162 (FRO12M / FRO_HF, 72 MHz)', [f'^{m}$' for m in C16X], (36, 48, 72), 72),
    mcx_a1x('mcxa15x', 'NXP MCX A154 / A155 / A156 (FRO12M / FRO_HF, 96 MHz)', [f'^{m}$' for m in A15X], (48, 64, 96), 96),
    mcx_a1x('mcxa14x', 'NXP MCX A144 / A145 / A146 (FRO12M / FRO_HF, 48 MHz)', [f'^{m}$' for m in A14X], (48,), 48),
    mcx_a1x('mcxa13x_15x_nofpu', 'NXP MCX A132 / A133 / A152 / A153 (FRO12M / FRO_HF, 96 MHz)',
            [f'^{m}$' for m in A13X_15X_NOFPU], (48, 64, 96), 96, source=SOURCE_A153),
    mcx_a1x('mcxa14x_nofpu', 'NXP MCX A142 / A143 (FRO12M / FRO_HF, 48 MHz)', [f'^{m}$' for m in A14X_NOFPU], (48,), 48,
            source=SOURCE_A153),
    mcx_a1x('mcxa16x_36x', 'NXP MCX A16x-A36x (FRO12M / FRO180M, 180 MHz)', [f'^{m}$' for m in A16X_36X],
            (45, 60, 90, 180), 180, A_FREQ_SEL_OD, NOTES_OD),
    mcx_a1x('mcxa2x_5x', 'NXP MCX A28x / A45x / A53x / A56x / A577 (FRO12M / FRO_HF, 192 MHz)', [f'^{m}$' for m in A577],
            (48, 64, 96, 192), 192, A_FREQ_SEL_192, NOTES_A577, SOURCE_A577),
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
