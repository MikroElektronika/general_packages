"""Write the clock graph of the NXP Kinetis K70 (clock_graphs/nxp_k70/k70f.json).

MCG FEI (32.768 kHz internal reference x FLL) and SIM dividers as the K60F / K61F (mcg_fll() of nxp_kinetis_graphs.py).
Sources: data sheets K70P256M120SF3 and K70P256M150SF3 (device clock specifications), MK70F12.h / MK70F15.h.

Run:  python scripts/clock_graphs/nxp_k70_graphs.py
"""

from graphlib import check_graph, write_graph
from nxp_kinetis_graphs import mcg_fll

GRAPH = mcg_fll('k70f', 'Kinetis K70 MCG FLL clock tree (FlexBus divider)', 'Data sheets K70P256M120SF3 / K70P256M150SF3; MCUXpresso SDK MK60F15 fsl_clock.c (FEI)',
                {'{"core": 120, "bus": 60, "fb": 50, "flash": 25}': ['MK70FN1M0VMJ12', 'MK70FX512VMJ12'],
                 '{"core": 150, "bus": 75, "fb": 50, "flash": 25}': ['MK70FN1M0VMJ15', 'MK70FX512VMJ15']}, 'k', fb=True)

if __name__ == '__main__':
    for problem in check_graph(GRAPH) or []:
        print(GRAPH['id'], problem)
    print(write_graph(GRAPH, 'nxp_k70/k70f.json'))
