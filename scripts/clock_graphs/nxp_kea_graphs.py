"""Write the clock graphs of the NXP KEA families (clock_graphs/nxp_kea/*.json).

ICS with the factory trimmed internal reference (FEI / FBI) as the KE02 / KE04 / KE06 graphs (ics() of nxp_kinetis_graphs.py).
Sources: data sheets S9KEA8P44M48SF0, S9KEA64P64M20SF0, S9KEA128P80M48SF0; KEA8, KEA64 and KEA128 reference manuals.

Run:  python scripts/clock_graphs/nxp_kea_graphs.py
"""

from graphlib import check_graph, write_graph
from nxp_kinetis_graphs import ics
from stm32_graphs import MHZ

GRAPHS = [
    ics('kea8_kea128', 'NXP KEA8 / KEA128 ICS clock tree (48 MHz)', 'Data sheets S9KEA8P44M48SF0, S9KEA128P80M48SF0 (37.5 kHz reference, FLL factor 1280)',
        [r'^S9KEAZN8', r'^S9KEAZ(64|128)'], 37500, 1280, 48 * MHZ, 24 * MHZ, clkdiv=True),
    ics('kea64', 'NXP KEA64 ICS clock tree (40 MHz)', 'Data sheet S9KEA64P64M20SF0 (31.25 kHz reference, FLL factor 1024)',
        [r'^S9KEAZN(16|32|64)'], 31250, 1024, 40 * MHZ, 20 * MHZ, clkdiv=False),
]

if __name__ == '__main__':
    for item in GRAPHS:
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nxp_kea/{item["id"]}.json'))
