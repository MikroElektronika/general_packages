"""Write the clock graph of the NXP K32W061 / K32W041(A/AM), JN5188 / JN5189(T), QN9030 / QN9090(T) (clock_graphs/nxp_k32w0/k32w0.json).

Main clock = FRO 1 / 12 / 32 / 48 MHz, system clock = main clock / AHBCLKDIV, 48 MHz maximum.
Sources: NXP mcux-sdk MCUX_2.6.16_K32W0 (system_K32W061.c, fsl_clock.c, clock_config.c); data sheets K32W061/K32W041, K32W041A/K32W041AM, JN5189(T)/JN5188(T), QN9090(T)/QN9030(T).

Run:  python scripts/clock_graphs/nxp_k32w0_graphs.py
"""

from graphlib import check_graph, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span

FRO = [(12, 0), (32, 3), (48, 4), (1, 6)]
NODES = [
    *[fixed(f'fro{m}', f'FRO {m} MHz', 0, i, m * MHZ) for i, (m, _) in enumerate(FRO)],
    mux('main', 'Main clock', 1, 1, 'SYSCON_MAINCLKSEL.SEL', [(f'fro{m}', f'FRO {m} MHz', f'fro{m}', v) for m, v in FRO]),
    span('core', 'System clock (AHBCLKDIV)', 2, 1, 'main', 'SYSCON_AHBCLKDIV.DIV', 0, 1, 256, 'div', offset=-1, max=48 * MHZ, consumer=True),
]
GRAPH = graph('k32w0', 'NXP K32W0x1 / JN518x / QN90x0 (48 MHz)', 'NXP mcux-sdk MCUX_2.6.16_K32W0 fsl_clock.c; data sheets K32W061/K32W041, JN5189(T)/JN5188(T), QN9090(T)/QN9030(T)',
              [r'^K32W0[46]1(A|AM)?$', r'^JN518[89]T?HN$', r'^QN90[39]0T?HN$'], 'core', {}, NODES)
GRAPH['vendor'] = 'NXP'
GRAPH['notes'] = ['The 32 MHz crystal is needed by the radio only.']

if __name__ == '__main__':
    for problem in check_graph(GRAPH) or []:
        print(GRAPH['id'], problem)
    print(write_graph(GRAPH, 'nxp_k32w0/k32w0.json'))
