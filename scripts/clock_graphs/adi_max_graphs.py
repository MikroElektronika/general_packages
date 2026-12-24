"""Write the clock graphs of the Analog Devices (Maxim) MAX32xxx / MAX78xxx families (clock_graphs/adi/max*.json).

Oscillators, register codes and dividers: Analog Devices MSDK (CMSIS device headers, SystemCoreClockUpdate).
Maximum clocks: data sheets. MAX32690 is in adi_graphs.py.

Run:  python scripts/clock_graphs/adi_max_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux

# family: (MCUs, register, source field, (divider field, lsb), IPO_DIV lsb, MHz, [(name, label, Hz, field value, (enable field, mask))])
FAMILIES = {
    'max32650': (['MAX32650', 'MAX32652'], 'GCR_CLK_CTRL', 'SYSOSC_SEL', ('SYSCLK_PRESCALE', 6), None, 120,
        [('HIRC96', 'HIRC96 120 MHz (internal high-speed oscillator)', 120000000, 2048, ('GCR_CLK_CTRL.HIRC96_EN', 524288)),
         ('CRYPTO', 'CRYPTO 50 MHz (internal cryptographic oscillator)', 50000000, 0, ('GCR_CLK_CTRL.CRYPTO_EN', 262144)),
         ('HIRC8', 'HIRC8 7.3728 MHz (internal low-power oscillator)', 7372800, 2560, ('GCR_CLK_CTRL.HIRC8_EN', 1048576)),
         ('NANORING', 'NANORING 8 kHz (internal)', 8000, 1536, None),
         ('X32K', 'X32K 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLK_CTRL.X32K_EN', 131072))]),
    'max32655': (['MAX32655'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), None, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ISO', 'ISO 60 MHz (internal secondary oscillator)', 60000000, 0, ('GCR_CLKCTRL.ISO_EN', 262144)),
         ('ERFO', 'ERFO 32 MHz (external crystal)', 32000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 8 kHz (internal nanoring oscillator)', 8000, 1536, None)]),
    'max32657': (['MAX32657'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), None, 50,
        [('IPO', 'IPO 50 MHz (internal primary oscillator)', 50000000, 0, ('GCR_CLKCTRL.IPO_EN', 262144)),
         ('ERFO', 'ERFO 32 MHz (external crystal)', 32000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 131 kHz (internal nanoring oscillator)', 131000, 1536, None)]),
    'max32660': (['MAX32660'], 'GCR_CLK_CTRL', 'CLKSEL', ('PSC', 6), None, 96,
        [('HIRC', 'HIRC 96 MHz (internal high-frequency oscillator)', 96000000, 0, ('GCR_CLK_CTRL.HIRC_EN', 262144)),
         ('NANORING', 'NANORING 8 kHz (internal)', 8000, 1536, None),
         ('HFXIN', 'X32K 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLK_CTRL.X32K_EN', 131072))]),
    'max32662': (['MAX32662'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), 14, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ERFO', 'ERFO 24.576 MHz (external crystal)', 24576000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('MCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 80 kHz (internal nanoring oscillator)', 80000, 1536, None)]),
    'max32665': (['MAX32665', 'MAX32666'], 'GCR_CLKCN', 'CLKSEL', ('PSC', 6), None, 96,
        [('HIRC96', 'HIRC96 96 MHz (internal high-speed oscillator)', 96000000, 2048, ('GCR_CLKCN.HIRC96M_EN', 524288)),
         ('HIRC', 'HIRC 60 MHz (internal low-power oscillator)', 60000000, 0, ('GCR_CLKCN.HIRC_EN', 262144)),
         ('XTAL32M', 'XTAL32M 32 MHz (external crystal)', 32000000, 1024, ('GCR_CLKCN.X32M_EN', 65536)),
         ('HIRC8', 'HIRC8 7.3728 MHz (internal oscillator)', 7372800, 2560, ('GCR_CLKCN.HIRC8M_EN', 1048576)),
         ('LIRC8', 'LIRC8 8 kHz (internal nanoring oscillator)', 8000, 1536, None),
         ('XTAL32K', 'XTAL32K 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCN.X32K_EN', 131072))]),
    'max32670': (['MAX32670'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), 14, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ERFO', 'ERFO 14-32 MHz (external crystal)', 32000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 80 kHz (internal nanoring oscillator)', 80000, 1536, None)]),
    'max32672': (['MAX32672'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), 14, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ERFO', 'ERFO 16-32 MHz (external crystal)', 25000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('MCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 80 kHz (internal nanoring oscillator)', 80000, 1536, None)]),
    'max32675': (['MAX32675'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), 14, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ERFO', 'ERFO 16 MHz (external crystal)', 16000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 80 kHz (internal nanoring oscillator)', 80000, 1536, None)]),
    'max32675c': (['MAX32675C'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), 14, 12,
        [('IPO', 'IPO 12 MHz (internal primary oscillator)', 12000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ERFO', 'ERFO 16 MHz (external crystal)', 16000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('INRO', 'INRO 115 kHz (internal nanoring oscillator)', 115000, 1536, None)]),
    'max32680': (['MAX32680'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), None, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ISO', 'ISO 60 MHz (internal secondary oscillator)', 60000000, 0, ('GCR_CLKCTRL.ISO_EN', 262144)),
         ('ERFO', 'ERFO 32 MHz (external crystal)', 32000000, 1024, ('GCR_CLKCTRL.ERFO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 8 kHz (internal nanoring oscillator)', 8000, 1536, None)]),
    'max78000': (['MAX78000'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), None, 100,
        [('IPO', 'IPO 100 MHz (internal primary oscillator)', 100000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('ISO', 'ISO 60 MHz (internal secondary oscillator)', 60000000, 0, ('GCR_CLKCTRL.ISO_EN', 262144)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 30 kHz (internal nanoring oscillator)', 30000, 1536, None)]),
    'max78002': (['MAX78002'], 'GCR_CLKCTRL', 'SYSCLK_SEL', ('SYSCLK_DIV', 6), None, 120,
        [('IPO', 'IPO 120 MHz (internal primary oscillator)', 120000000, 2048, ('GCR_CLKCTRL.IPO_EN', 524288)),
         ('IPLL', 'IPLL 100 MHz (internal PLL)', 100000000, 512, ('GCR_IPLL_CTRL.EN', 1)),
         ('ISO', 'ISO 60 MHz (internal secondary oscillator)', 60000000, 0, ('GCR_CLKCTRL.ISO_EN', 262144)),
         ('EBO', 'EBO 25 MHz (external crystal)', 25000000, 1024, ('GCR_CLKCTRL.EBO_EN', 65536)),
         ('IBRO', 'IBRO 7.3728 MHz (internal baud rate oscillator)', 7372800, 2560, None),
         ('ERTCO', 'ERTCO 32.768 kHz (external crystal)', 32768, 3072, ('GCR_CLKCTRL.ERTCO_EN', 131072)),
         ('INRO', 'INRO 30 kHz (internal nanoring oscillator)', 30000, 1536, None)]),
}
# External crystals with a range instead of one frequency: (minimum, maximum) in Hz.
CRYSTALS = {'max32670': (14 * MHZ, 32 * MHZ), 'max32672': (16 * MHZ, 32 * MHZ)}


def build(name, mcus, reg, sel, div, ipodiv, mhz, sources):
    nodes, choices, inputs = [], [], {}
    for y, (osc, label, hz, code, enable) in enumerate(sources):
        node, title = osc.lower(), label.split(' (')[0]
        enable = en(enable[0], enable[1]) if enable else None
        if osc == 'ERFO' and name in CRYSTALS:
            nodes.append(external(node, title, 0, y, enable, tooltip=label))
            inputs[node] = {'label': 'ERFO crystal frequency', 'default': hz, 'min': CRYSTALS[name][0], 'max': CRYSTALS[name][1]}
        else:
            nodes.append(fixed(node, title, 0, y, hz, enable, tooltip=label))
        source = node
        if osc == 'IPO' and ipodiv is not None:
            nodes.append(factors('ipodiv', 'IPO divider', 1, y, 'ipo', f'{reg}.IPO_DIV', ipodiv, [(1 << n, n) for n in range(4)]))
            source = 'ipodiv'
        choices.append((node, osc, source, code))
    nodes.append(mux('sysosc', f'SYS_OSC ({sel})', 2, 2, f'{reg}.{sel}', choices))
    nodes.append(factors('sysclk', f'SYSCLK ({div[0]})', 3, 2, 'sysosc', f'{reg}.{div[0]}', div[1], [(1 << n, n) for n in range(8)],
                         max=mhz * MHZ, consumer=True))
    item = graph(name, f'{" / ".join(mcus)} clock tree', 'Analog Devices MSDK device headers, data sheets', [f'^{mcu}$' for mcu in mcus], 'sysclk', inputs, nodes)
    item['vendor'] = 'Analog Devices'
    return item


def relaxation(name, mcus):
    """MAX3262x / MAX3263x: CLKMAN_CLK_CTRL picks the 96 MHz relaxation oscillator or half of it."""
    item = graph(name, f'{" / ".join(mcus)} clock tree', 'Maxim Integrated device headers (clkman_regs.h), data sheets', [f'^{mcu}$' for mcu in mcus], 'sysclk', {}, [
        fixed('ro', 'RO 96 MHz', 0, 0, 96 * MHZ, tooltip='Internal relaxation oscillator.'),
        factors('sysclk', 'SYSCLK (SYSTEM_SOURCE_SELECT)', 1, 0, 'ro', 'CLKMAN_CLK_CTRL.SYSTEM_SOURCE_SELECT', 0, [(1, 1), (2, 0)], max=96 * MHZ, consumer=True),
    ])
    item['vendor'] = 'Analog Devices'
    return item


def main():
    failed = False
    graphs = {name: build(name, *data) for name, data in FAMILIES.items()}
    for name, mcus in {'max32620': ['MAX32620', 'MAX32621'], 'max32625': ['MAX32625', 'MAX32626'], 'max3263x': ['MAX32630', 'MAX32631']}.items():
        graphs[name] = relaxation(name, mcus)
    for name, item in graphs.items():
        problems = check_graph(item)
        for problem in problems:
            print(f'{name}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"adi/{name}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
