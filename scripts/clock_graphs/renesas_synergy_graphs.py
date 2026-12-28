"""Write the clock graphs of the Renesas Synergy MCUs (clock_graphs/renesas_synergy/).

S7G2, S5D9/S5D5/S5D3: PLL from the main oscillator or the HOCO. S3A7/S3A6/S3A3/S3A1: PLL from the main oscillator only. S1JA, S124, S128: no PLL.
Sources: Renesas Synergy user's manuals, chapter "Clock Generation Circuit": S7G2 R01UM0001EU0150, S5D9 R01UM0004EU0140, S5D5 R01UM0009EU0140, S5D3 R01UM0011EU0120,
S3A7 R01UM0002EU0150, S3A6 R01UM0007EU0130, S3A3 R01UM0006EU0120, S3A1 R01UM0010EU0130, S1JA R01UM0008EU0160, S124 R01UM0003EU0140, S128 R01UM0005EU0120.

Run:  python scripts/clock_graphs/renesas_synergy_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, en, factors, fixed, graph, mux, rule

S = 'SYSTEM_'
DIVIDERS = [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4), (32, 5), (64, 6)]


def synergy(graph_id, title, devices, manual, kind, limits, xtal, usb=None):
    """kind: hp (S7, S5), lp (S3) or s1. limits: clock -> maximum in MHz. usb: None, 'pll' (PLL only) or 'select' (USBCKCR)."""
    hp, pll = kind == 'hp', kind != 's1'
    hoco = [(16, 0), (18, 0x200), (20, 0x400)] if hp else [(24, 0), (32, 0x2000), (48, 0x4000), (64, 0x5000)]
    stop = lambda name, auto: en(S + name, 0, 1, auto)
    nodes = [
        {'id': 'hoco', 'label': 'High-speed on-chip oscillator (HOCO)', 'kind': 'source', 'x': 0, 'y': 0, 'enable': stop('HOCOCR.HCSTP', 'on'),
         'options': [{'id': f'{f}m', 'label': f'{f} MHz', 'mul': f * MHZ, 'set': {S + 'OFS1.HOCOFRQ': f'{v:08X}'}} for f, v in hoco]},
        {'id': 'mosc', 'label': 'Main clock oscillator', 'kind': 'source', 'x': 0, 'y': 1, 'input': 'mosc', 'enable': stop('MOSCCR.MOSTP', 'both')},
        fixed('moco', 'Middle-speed on-chip oscillator (MOCO) 8 MHz', 0, 2, 8 * MHZ, stop('MOCOCR.MCSTP', 'on')),
        fixed('loco', 'Low-speed on-chip oscillator (LOCO) 32.768 kHz', 0, 3, 32768, stop('LOCOCR.LCSTP', 'on')),
        fixed('sosc', 'Sub-clock oscillator 32.768 kHz', 0, 4, 32768, stop('SOSCCR.SOSTP', 'on' if hp else 'both')),
    ]
    sources = [('hoco', 'HOCO', 'hoco', 0), ('moco', 'MOCO', 'moco', 1), ('loco', 'LOCO', 'loco', 2), ('mosc', 'Main clock oscillator', 'mosc', 3), ('sosc', 'Sub-clock oscillator', 'sosc', 4)]
    if hp:
        nodes += [
            mux('pllsrc', 'PLL source', 1, 0, S + 'PLLCCR.PLSRCSEL', [('mosc', 'Main clock oscillator', 'mosc', 0), ('hoco', 'HOCO', 'hoco', 0x10)]),
            factors('pllin', 'PLL input divider', 2, 0, 'pllsrc', S + 'PLLCCR.PLIDIV', 0, [(1, 0), (2, 1), (3, 2)], min=8 * MHZ, max=24 * MHZ),
            {'id': 'pll', 'label': 'PLL', 'kind': 'multiplier', 'x': 3, 'y': 0, 'min': 120 * MHZ, 'max': 240 * MHZ, 'enable': stop('PLLCR.PLLSTP', 'both'),
             'options': [{'id': str((v + 1) * 5), 'label': f'x{(v + 1) / 2:.1f}', 'from': 'pllin', 'mul': v + 1, 'div': 2, 'set': {S + 'PLLCCR.PLLMUL': f'{v << 8:08X}'}} for v in range(19, 60)]},
        ]
    elif pll:
        nodes += [
            {'id': 'pllmul', 'label': 'PLL multiplier', 'kind': 'multiplier', 'x': 1, 'y': 1, 'max': 128 * MHZ, 'enable': stop('PLLCR.PLLSTP', 'both'),
             'options': [{'id': str(v + 1), 'label': f'x{v + 1}', 'from': 'mosc', 'mul': v + 1, 'set': {S + 'PLLCCR2.PLLMUL': f'{v:08X}'}} for v in range(7, 31)]},
            factors('pll', 'PLL output divider', 2, 1, 'pllmul', S + 'PLLCCR2.PLODIV', 6, [(2, 1), (4, 2)], min=24 * MHZ, max=64 * MHZ),
        ]
    if pll:
        sources += [('pll', 'PLL', 'pll', 5)]
    nodes += [mux('sys', 'Clock source', 4, 0, S + 'SCKSCR.CKSEL', sources)]
    names = {'ICK': ('iclk', 'System clock (ICLK)', 24), 'PCKA': ('pclka', 'Peripheral clock A (PCLKA)', 12), 'PCKB': ('pclkb', 'Peripheral clock B (PCLKB)', 8), 'PCKC': ('pclkc', 'Peripheral clock C (PCLKC)', 4),
             'PCKD': ('pclkd', 'Peripheral clock D (PCLKD)', 0), 'BCK': ('bclk', 'External bus clock (BCLK)', 16), 'FCK': ('fclk', 'Flash interface clock (FCLK)', 28)}
    row = 0
    for key, maximum in limits.items():
        if key in names:
            node, label, lsb = names[key]
            nodes += [factors(node, label, 5, row, 'sys', f'{S}SCKDIVCR.{key}', lsb, DIVIDERS, max=maximum * MHZ, consumer=True)]
            row += 1
    if hp:
        nodes += [factors('uclk', 'USB clock (UCLK), 48 MHz when the USB is used', 5, row, 'pll', S + 'SCKDIVCR2.UCK', 4, [(3, 2), (4, 3), (5, 4)], consumer=True)]
        row += 1
    elif usb:
        if usb == 'select':
            nodes += [mux('uclk', 'USB clock (UCLK), 48 MHz when the USB is used', 5, row, S + 'USBCKCR.USBCLKSEL', [('pll', 'PLL', 'pll', 0), ('hoco', 'HOCO', 'hoco', 1)], consumer=True)]
        else:
            nodes += [{'id': 'uclk', 'label': 'USB clock (UCLK), 48 MHz when the USB is used', 'kind': 'divider', 'x': 5, 'y': row, 'consumer': True, 'options': [{'id': '1', 'label': 'PLL', 'from': 'pll', 'div': 1}]}]
        row += 1
    nodes += [
        {'id': 'clkoutsrc', 'label': 'Clock output source', 'kind': 'mux', 'x': 4, 'y': row, 'options': [{'id': 'off', 'label': 'Disabled', 'mul': 0, 'set': {S + 'CKOCR.CKOEN': '00000000'}}] + [
            {'id': o, 'label': n, 'from': source, 'set': {S + 'CKOCR.CKOSEL': f'{v:08X}', S + 'CKOCR.CKOEN': '00000080'}} for o, n, source, v in sources[:5]]},
        factors('clkout', 'Clock output (CLKOUT)', 5, row, 'clkoutsrc', S + 'CKOCR.CKODIV', 4, DIVIDERS + [(128, 7)], consumer=True, max=limits['CLKOUT'] * MHZ),
    ]
    result = graph(graph_id, title, f"Renesas Synergy user's manual {manual}", devices, 'iclk',
                   {'mosc': {'label': 'Main clock oscillator frequency', 'default': (24 if hp else 12) * MHZ, 'min': xtal[0] * MHZ, 'max': xtal[1] * MHZ}}, nodes,
                   constraints=[rule("sel.sys != 'pll' || (in.mosc >= 4000000 && in.mosc <= 12500000)", 'The PLL needs a main clock oscillator of 4 MHz to 12.5 MHz.')] if kind == 'lp' else ())
    result['vendor'] = 'Renesas'
    return result


HP = dict(PCKA=120, PCKB=60, PCKC=60, PCKD=120, BCK=120, FCK=60, CLKOUT=24)
S3 = dict(ICK=48, PCKA=48, PCKB=32, PCKC=64, PCKD=64, FCK=32, CLKOUT=16)
GRAPHS = [
    synergy('s7g2', 'Renesas Synergy S7G2 (240 MHz)', ['^R7FS7G2'], 'R01UM0001EU0150', 'hp', dict(ICK=240, **HP), (8, 24)),
    synergy('s5', 'Renesas Synergy S5D3, S5D5, S5D9 (120 MHz)', ['^R7FS5D[359]'], 'R01UM0004EU0140, R01UM0009EU0140, R01UM0011EU0120', 'hp', dict(ICK=120, **HP), (8, 24)),
    synergy('s3a7', 'Renesas Synergy S3A7 (48 MHz)', ['^R7FS3A7'], 'R01UM0002EU0150', 'lp', dict(S3, BCK=24), (1, 20), 'pll'),
    synergy('s3a1_s3a3', 'Renesas Synergy S3A1, S3A3 (48 MHz)', ['^R7FS3A[13]'], 'R01UM0010EU0130, R01UM0006EU0120', 'lp', dict(S3, BCK=24), (1, 20), 'select'),
    synergy('s3a6', 'Renesas Synergy S3A6 (48 MHz)', ['^R7FS3A6'], 'R01UM0007EU0130', 'lp', S3, (1, 20), 'select'),
    synergy('s1ja', 'Renesas Synergy S1JA (48 MHz)', ['^R7FS1JA'], 'R01UM0008EU0160', 's1', dict(ICK=48, PCKB=32, PCKD=64, FCK=32, CLKOUT=16), (1, 20)),
    synergy('s124_s128', 'Renesas Synergy S124, S128 (32 MHz)', ['^R7FS12[48]'], 'R01UM0003EU0140, R01UM0005EU0120', 's1', dict(ICK=32, PCKB=32, PCKD=64, CLKOUT=16), (1, 20)),
]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        write_graph(item, f"renesas_synergy/{item['id']}.json")
        print(item['id'], len(item['nodes']), 'nodes')
