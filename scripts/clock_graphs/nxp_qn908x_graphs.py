"""Write the clock graph of the NXP QN9080 / QN9083 (clock_graphs/nxp_qn908x/qn908x.json).

System clock = internal 32 MHz oscillator (/ 1 or / 2) or the 16 / 32 MHz crystal, AHB (core) clock = system clock / AHB_DIV, APB clock = AHB / APB_DIV.
Sources: data sheet QN908x rev. 1.3; NXP QN908x pack system_QN908XC.c, fsl_clock.c.

Run:  python scripts/clock_graphs/nxp_qn908x_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span

R = 'SYSCON_CLK_CTRL.'
NODES = [
    fixed('osc', 'Internal oscillator 32 MHz', 0, 0, 32 * MHZ),
    fixed('x16', 'Crystal 16 MHz', 0, 1, 16 * MHZ), fixed('x32', 'Crystal 32 MHz', 0, 2, 32 * MHZ),
    {'id': 'oscdiv', 'label': 'Oscillator divider', 'kind': 'divider', 'x': 1, 'y': 0,
     'options': [{'id': str(d), 'label': f'/ {d}', 'from': 'osc', 'div': d, 'set': {R + 'CLK_OSC32M_DIV': f'{v:08X}'}} for d, v in ((1, 0), (2, 1 << 20))]},
    mux('xtal', 'Crystal frequency', 1, 1, R + 'CLK_XTAL_SEL', [('16', '16 MHz', 'x16', 0), ('32', '32 MHz', 'x32', 1 << 19)]),
    mux('sys', 'System clock', 2, 0, R + 'SYS_CLK_SEL', [('osc', 'Internal oscillator', 'oscdiv', 0), ('xtal', 'Crystal', 'xtal', 1 << 30)]),
    {'id': 'core', 'label': 'AHB / core clock (AHB_DIV)', 'kind': 'divider', 'x': 3, 'y': 0, 'max': 32 * MHZ, 'consumer': True,
     'options': [{'id': str(d), 'label': f'/ {d}', 'from': 'sys', 'div': d, 'set': {R + 'AHB_DIV': f'{(d - 1) << 4:08X}'}} for d in (1, 2, 4, 8, 16, 32, 64)]},
    span('apb', 'APB clock (APB_DIV)', 4, 0, 'core', R + 'APB_DIV', 0, 1, 16, 'div', offset=-1, max=32 * MHZ, consumer=True),
]
GRAPH = graph('qn908x', 'NXP QN9080 / QN9083 (32 MHz)', 'Data sheet QN908x rev. 1.3; NXP QN908x pack system_QN908XC.c, fsl_clock.c', [r'^QN908[03][CD](HN|UK)$'], 'core', {}, NODES)
GRAPH['vendor'] = 'NXP'
GRAPH['notes'] = ['The radio needs the crystal and an AHB clock of 8, 16 or 32 MHz.']

if __name__ == '__main__':
    for problem in check_graph(GRAPH) or []:
        print(GRAPH['id'], problem)
    print(write_graph(GRAPH, 'nxp_qn908x/qn908x.json'))
