"""Write the clock graphs of the TI SimpleLink CC13xx / CC26xx / CC23xx / CC27xx families (clock_graphs/ti/cc*.json).

SCLK_HF feeds the CPU and is always 48 MHz (CC27xx: HFOSC 96 MHz, optionally tracked to the 48 MHz crystal). Sources: driverlib and register headers of the TI SimpleLink SDKs
(DDI_0_OSC_CTL0, CCFG_MODE_CONF), data sheets.

Run:  python scripts/clock_graphs/ti_simplelink_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph, mux

FAMILIES = {
    'cc13x0': ['CC1310F128', 'CC1310F32', 'CC1310F64', 'CC1350'],
    'cc26x0': ['CC2620', 'CC2630', 'CC2640', 'CC2640R2F', 'CC2640R2F-Q1', 'CC2640R2L', 'CC2650'],
    'cc13x1_cc26x1': ['CC1311P3', 'CC1311R3', 'CC2651P3', 'CC2651R3', 'CC2651R3SIPA'],
    'cc13x2_cc26x2': ['CC1312PSIP', 'CC1312R', 'CC1352P', 'CC1352R', 'CC2642R', 'CC2642R-Q1', 'CC2652P', 'CC2652PSIP', 'CC2652R', 'CC2652RSIP', 'CC2662R-Q1'],
    'cc2652rb': ['CC2652RB'],
    'cc13x2x7_cc26x2x7': ['CC1312R7', 'CC1352P7', 'CC2652P7', 'CC2652R7'],
    'cc13x4_cc26x4': ['CC1314R10', 'CC1354P10', 'CC1354R10', 'CC2674P10', 'CC2674R10'],
}

# HFOSC clocks the CPU: name, MCUs, MHz, crystal enable field.
HFOSC = [
    ('cc23x0r5', ['CC2340R22', 'CC2340R52', 'CC2340R52-Q1', 'CC2340R53', 'CC2340R53-Q1'], 48, 'CKMD_HFXTCTL.EN'),
    ('cc23x1r10', ['CC2341R10'], 48, 'CKMD_XBHFCTL.XBHFEN'),
    ('cc27xxx10', ['CC2744R7-Q1', 'CC2745P10-Q1', 'CC2745R10-Q1', 'CC2745R7-Q1', 'CC2755P10', 'CC2755R10', 'CC2755R7'], 96, 'CKMD_HFXTCTL.EN'),
]


def build_hfosc(name, mcus, mhz, field):
    item = graph(name, f'{name.upper()} clock tree', 'TI SimpleLink Low Power F3 SDK, data sheets', [f'^{mcu}$' for mcu in mcus], 'clksvt', {}, [
        fixed('hfosc', f'HFOSC {mhz} MHz', 0, 0, mhz * MHZ, tooltip='Internal high-frequency oscillator, factory trim.'),
        fixed('hfosctrk', f'HFOSC {mhz} MHz, tracked', 0, 1, mhz * MHZ, tooltip='HFOSC locked to the external 48 MHz crystal (HFXT) by the tracking loop.'),
        mux('clksvt', 'CPU clock', 1, 0, field, [('hfosc', 'HFOSC', 'hfosc', 0), ('hfosctrk', 'HFOSC tracked to HFXT', 'hfosctrk', 1)], max=mhz * MHZ, consumer=True),
    ])
    item['vendor'] = 'Texas Instruments'
    return item


def build(name, mcus):
    crystal = 'Internal BAW resonator (HPOSC).' if name == 'cc2652rb' else 'External 48 MHz crystal (or TCXO).'
    if name in ('cc13x0', 'cc26x0'):
        crystal = 'External 24 MHz crystal, doubled to 48 MHz.'
    item = graph(name, f'{name.upper().replace("_", " / ")} clock tree', 'TI SimpleLink SDK driverlib, data sheets', [f'^{mcu}$' for mcu in mcus], 'sclkhf', {}, [
        fixed('rcoschf', 'RCOSC_HF 48 MHz', 0, 0, 48 * MHZ, tooltip='Internal high-frequency oscillator.'),
        fixed('xoschf', 'XOSC_HF 48 MHz', 0, 1, 48 * MHZ, tooltip=crystal),
        mux('sclkhf', 'SCLK_HF (CPU clock)', 1, 0, 'DDI_0_OSC_CTL0.SCLK_HF_SRC_SEL', [('rcoschf', 'RCOSC_HF', 'rcoschf', 0), ('xoschf', 'XOSC_HF', 'xoschf', 1)], max=48 * MHZ, consumer=True),
    ])
    item['vendor'] = 'Texas Instruments'
    return item


def main():
    failed = False
    items = [(name, build(name, mcus)) for name, mcus in FAMILIES.items()] + [(row[0], build_hfosc(*row)) for row in HFOSC]
    for name, item in items:
        problems = check_graph(item)
        for problem in problems:
            print(f'{name}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"ti/{name}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
