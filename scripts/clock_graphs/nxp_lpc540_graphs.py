"""Write the clock graph of the NXP LPC540xx / LPC54S0xx (clock_graphs/nxp_lpc540/lpc540xx.json).

Same SYSCON clock registers and system PLL as the LPC546xx (epll() of nxp_lpc_graphs.py): main clock = FRO 12 MHz, FRO_HF
48 / 96 MHz, system oscillator or system PLL (FCCO 275 - 550 MHz), system clock = main clock / AHBCLKDIV, 180 MHz maximum.
Sources: MCUXpresso SDK 26.12 LPC54S018 fsl_clock.c, fsl_power.c, LPCXpresso54S018 clock_config.c; data sheet LPC540xx rev. 2.1.

Run:  python scripts/clock_graphs/nxp_lpc540_graphs.py
"""

from graphlib import check_graph, write_graph
from nxp_lpc_graphs import epll

GRAPH = epll('lpc540xx', 'NXP LPC540xx / LPC54S0xx FRO / system PLL clock tree (180 MHz)',
             'MCUXpresso SDK 26.12 LPC54S018 fsl_clock.c, fsl_power.c; data sheet LPC540xx rev. 2.1', ['^LPC540', '^LPC54S0'], 180, 'FRO 12 MHz',
             (275, 550), False, True, True)

if __name__ == '__main__':
    for problem in check_graph(GRAPH) or []:
        print(GRAPH['id'], problem)
    print(write_graph(GRAPH, 'nxp_lpc540/lpc540xx.json'))
