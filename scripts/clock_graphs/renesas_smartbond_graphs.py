"""Write the clock graphs of the Renesas SmartBond MCUs (clock_graphs/renesas_smartbond/).

Source: Renesas data sheets, registers of the clock generator (CRG): DA1469x R18DS0049EE0340 Rev. 3.4,
DA1470x Revision 3.2.

Run:  python scripts/clock_graphs/renesas_smartbond_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, factors, fixed, graph, mux, rule

GRAPHS = []


def add(graph_id, title, source, devices, fosc, nodes, constraints=(), notes=()):
    result = graph(graph_id, title, f'Renesas data sheet {source}', devices, fosc, {}, nodes, constraints=constraints)
    result['vendor'] = 'Renesas'
    if notes:
        result['notes'] = list(notes)
    GRAPHS.append(result)


A, C = 'CRG_TOP_CLK_AMBA_REG.', 'CRG_TOP_CLK_CTRL_REG.'
add('da1469x', 'Renesas SmartBond DA1469x (96 MHz)', 'DA1469x R18DS0049EE0340 Rev. 3.4', ['^DA1469'], 'hclk', [
    fixed('rc32m', 'RC32M internal oscillator 32 MHz', 0, 0, 32 * MHZ), fixed('xtal32m', 'XTAL32M crystal oscillator 32 MHz', 0, 1, 32 * MHZ),
    fixed('rc32k', 'RC32K internal oscillator 32 kHz', 0, 3, 32000), fixed('rcx', 'RCX internal oscillator 15 kHz', 0, 4, 15000), fixed('xtal32k', 'XTAL32K crystal oscillator 32.768 kHz', 0, 5, 32768),
    {'id': 'pll', 'label': 'PLL 96 MHz', 'kind': 'multiplier', 'x': 1, 'y': 1, 'options': [{'id': '3', 'label': 'x3', 'from': 'xtal32m', 'mul': 3}]},
    mux('sys', 'System clock', 2, 0, C + 'SYS_CLK_SEL', [('rc32m', 'RC32M', 'rc32m', 1), ('xtal32m', 'XTAL32M', 'xtal32m', 0), ('pll', 'PLL 96 MHz', 'pll', 3)]),
    factors('hclk', 'AHB and core clock (HCLK)', 3, 0, 'sys', A + 'HCLK_DIV', 0, [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)], consumer=True, max=96 * MHZ),
    factors('pclk', 'APB clock (PCLK)', 4, 0, 'hclk', A + 'PCLK_DIV', 4, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    factors('qspi', 'QSPI flash controller clock', 3, 1, 'sys', A + 'QSPI_DIV', 10, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    {'id': 'usb', 'label': 'USB clock, 48 MHz when the USB is used', 'kind': 'mux', 'x': 4, 'y': 1, 'consumer': True, 'options': [
        {'id': 'pll', 'label': 'PLL / 2', 'from': 'pll', 'div': 2, 'set': {C + 'USB_CLK_SRC': '00000000'}}, {'id': 'hclk', 'label': 'HCLK', 'from': 'hclk', 'set': {C + 'USB_CLK_SRC': '00000010'}}]},
    mux('lp', 'Low power clock', 2, 3, C + 'LP_CLK_SEL', [('rc32k', 'RC32K', 'rc32k', 0), ('rcx', 'RCX', 'rcx', 4), ('xtal32k', 'XTAL32K', 'xtal32k', 8)], consumer=True),
], [rule("sel.sys != 'pll' || (sel.hclk == '1' && sel.pclk == '1')", 'The HCLK and PCLK dividers must be 1 when the PLL is the system clock.')])

add('da1470x', 'Renesas SmartBond DA1470x (96 MHz)', 'DA1470x Revision 3.2', ['^DA1470'], 'hclk', [
    {'id': 'rchs', 'label': 'RCHS internal oscillator', 'kind': 'source', 'x': 0, 'y': 0,
     'options': [{'id': f'{f}m', 'label': f'{f} MHz', 'mul': f * MHZ, 'set': {'CRG_TOP_CLK_RCHS_REG.RCHS_SPEED': f'{v:08X}'}} for f, v in ((32, 0), (64, 0x800000), (96, 0x400000))]},
    fixed('xtal32m', 'XTAL32M crystal oscillator 32 MHz', 0, 1, 32 * MHZ),
    fixed('rclp', 'RCLP internal oscillator 32 kHz', 0, 3, 32000), fixed('rcx', 'RCX internal oscillator 15 kHz', 0, 4, 15000), fixed('xtal32k', 'XTAL32K crystal oscillator 32.768 kHz', 0, 5, 32768),
    mux('sys', 'System clock', 1, 0, C + 'SYS_CLK_SEL', [('rchs', 'RCHS', 'rchs', 1), ('xtal32m', 'XTAL32M', 'xtal32m', 0)]),
    factors('hclk', 'AHB and Cortex-M33 clock (HCLK)', 2, 0, 'sys', A + 'HCLK_DIV', 0, [(1, 0), (2, 1), (4, 2), (8, 3), (16, 4)], consumer=True, max=160 * MHZ),
    factors('pclk', 'Fast APB clock (PCLK)', 3, 0, 'hclk', A + 'PCLK_DIV', 3, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    factors('oqspi', 'Octa/Quad SPI flash controller clock', 2, 1, 'sys', A + 'OQSPIF_DIV', 10, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True, max=96 * MHZ),
    mux('lp', 'Low power clock', 1, 3, C + 'LP_CLK_SEL', [('rclp', 'RCLP', 'rclp', 0), ('rcx', 'RCX', 'rcx', 4), ('xtal32k', 'XTAL32K', 'xtal32k', 8)], consumer=True),
], notes=['The slow APB and the Cortex-M0+ (SNC) always run with 32 MHz.', 'The 160 MHz PLL is not supported.'])

add('da1453x', 'Renesas SmartBond DA14530, DA14531, DA14533, DA14535 (16 MHz)', 'DA14531 R18DS0050EE0380 Rev. 3.8, DA14535 R18DS0051EE0320 Rev. 3.2', ['^DA1453'], 'hclk', [
    fixed('rc32m', 'RC32M internal oscillator 32 MHz', 0, 0, 32 * MHZ), fixed('xtal32m', 'XTAL32M crystal oscillator 32 MHz', 0, 1, 32 * MHZ),
    fixed('rc32k', 'RC32K internal oscillator 32 kHz', 0, 3, 32000), fixed('rcx', 'RCX internal oscillator 15 kHz', 0, 4, 15000), fixed('xtal32k', 'XTAL32K crystal oscillator 32.768 kHz', 0, 5, 32768),
    mux('osc', 'System clock source', 1, 0, 'CRG_CLK_CTRL_REG.SYS_CLK_SEL', [('rc32m', 'RC32M', 'rc32m', 1), ('xtal32m', 'XTAL32M', 'xtal32m', 0)]),
    {'id': 'sys', 'label': 'System clock', 'kind': 'divider', 'x': 2, 'y': 0, 'options': [{'id': '2', 'label': '/2', 'from': 'osc', 'div': 2}]},
    factors('hclk', 'AHB and core clock (HCLK)', 3, 0, 'sys', 'CRG_CLK_AMBA_REG.HCLK_DIV', 0, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True, max=16 * MHZ),
    factors('pclk', 'APB clock (PCLK)', 4, 0, 'hclk', 'CRG_CLK_AMBA_REG.PCLK_DIV', 4, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    mux('lp', 'Low power clock', 2, 3, 'CRG_CLK_CTRL_REG.LP_CLK_SEL', [('rc32k', 'RC32K', 'rc32k', 0), ('rcx', 'RCX', 'rcx', 8), ('xtal32k', 'XTAL32K', 'xtal32k', 0x10)], consumer=True),
])

add('da1458x', 'Renesas SmartBond DA14585, DA14586 (16 MHz)', 'DA14585 Revision 3.4, DA14586 Revision 3.4', ['^DA1458'], 'hclk', [
    fixed('rc16m', 'RC16M internal oscillator 16 MHz', 0, 0, 16 * MHZ), fixed('xtal16m', 'XTAL16M crystal oscillator 16 MHz', 0, 1, 16 * MHZ),
    fixed('rc32k', 'RC32K internal oscillator 32 kHz', 0, 3, 32000), fixed('rcx', 'RCX internal oscillator 10 kHz', 0, 4, 10000), fixed('xtal32k', 'XTAL32K crystal oscillator 32.768 kHz', 0, 5, 32768),
    mux('sys', 'System clock', 1, 0, 'CRG_CLK_CTRL_REG.SYS_CLK_SEL', [('rc16m', 'RC16M', 'rc16m', 1), ('xtal16m', 'XTAL16M', 'xtal16m', 0)]),
    factors('hclk', 'AHB and core clock (HCLK)', 2, 0, 'sys', 'CRG_CLK_AMBA_REG.HCLK_DIV', 0, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True, max=16 * MHZ),
    factors('pclk', 'APB clock (PCLK)', 3, 0, 'hclk', 'CRG_CLK_AMBA_REG.PCLK_DIV', 4, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    mux('rclp', 'Internal low power oscillator', 1, 3, 'CRG_CLK_RCX20K_REG.RCX20K_SELECT', [('rc32k', 'RC32K', 'rc32k', 0), ('rcx', 'RCX', 'rcx', 0x1000)]),
    mux('lp', 'Low power clock', 2, 3, 'CRG_SYS_CTRL_REG.CLK32_SOURCE', [('rclp', 'Internal oscillator', 'rclp', 0), ('xtal32k', 'XTAL32K', 'xtal32k', 8)], consumer=True),
])

add('da1459x', 'Renesas SmartBond DA14592, DA14594 (64 MHz)', 'DA1459x R18DS0045EE0320 Revision 3.2', ['^DA1459'], 'hclk', [
    fixed('rc32m', 'RC32M internal oscillator 32 MHz', 0, 0, 32 * MHZ), fixed('xtal32m', 'XTAL32M crystal oscillator 32 MHz', 0, 1, 32 * MHZ),
    fixed('rclp', 'RCLP internal oscillator 32 kHz', 0, 3, 32000), fixed('rcx', 'RCX internal oscillator 15 kHz', 0, 4, 15000), fixed('xtal32k', 'XTAL32K crystal oscillator 32.768 kHz', 0, 5, 32768),
    {'id': 'dblr', 'label': 'Clock doubler 64 MHz', 'kind': 'multiplier', 'x': 1, 'y': 1, 'options': [{'id': '2', 'label': 'x2', 'from': 'xtal32m', 'mul': 2}]},
    mux('sys', 'System clock', 2, 0, C + 'SYS_CLK_SEL', [('rc32m', 'RC32M', 'rc32m', 1), ('xtal32m', 'XTAL32M', 'xtal32m', 0), ('dblr', 'Clock doubler', 'dblr', 3)]),
    factors('hclk', 'AHB and core clock (HCLK)', 3, 0, 'sys', A + 'HCLK_DIV', 0, [(1, 0), (2, 1), (4, 2), (16, 4)], consumer=True, max=64 * MHZ),
    factors('pclk', 'APB clock (PCLK)', 4, 0, 'hclk', A + 'PCLK_DIV', 4, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    factors('qspi', 'QSPI controller clock', 3, 1, 'sys', A + 'QSPI_DIV', 10, [(1, 0), (2, 1), (4, 2), (8, 3)], consumer=True),
    mux('lp', 'Low power clock', 2, 3, C + 'LP_CLK_SEL', [('rclp', 'RCLP', 'rclp', 0), ('rcx', 'RCX', 'rcx', 4), ('xtal32k', 'XTAL32K', 'xtal32k', 8)], consumer=True),
])

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        write_graph(item, f"renesas_smartbond/{item['id']}.json")
        print(item['id'], len(item['nodes']), 'nodes')
