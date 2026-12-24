"""Write the clock graphs of the Analog Devices ADuCM360-363 (clock_graphs/adi/aducm36*.json).

Register codes and dividers: ADuCM36x device headers, user guides UG-367 (ADuCM360/361) and UG-1048 (ADuCM362/363).

Run:  python scripts/clock_graphs/adi_aducm_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, write_graph
from stm32_graphs import MHZ, en, factors, fixed, graph, mux


def build(name, mcus, guide, divider, codes):
    item = graph(name, f'{" / ".join(mcus)} clock tree', guide, [f'^{mcu}$' for mcu in mcus], 'fclk', {}, [
        fixed('hfosc', 'HFOSC 16 MHz', 0, 0, 16 * MHZ, tooltip='Internal high-frequency oscillator.'),
        fixed('lfxtal', 'LFXTAL 32.768 kHz', 0, 1, 32768, en('XOSCCON.ENABLE', 1), tooltip='External watch crystal.'),
        fixed('lfosc', 'LFOSC 32.768 kHz', 0, 2, 32768, tooltip='Internal low-frequency oscillator.'),
        factors('hfdiv', f'HFOSC divider ({divider})', 1, 0, 'hfosc', f'CLKSYSDIV.{divider}', 0, codes),
        mux('uclk', 'UCLK (CLKMUX)', 2, 1, 'CLKCON0.CLKMUX', [('hfosc', 'HFOSC', 'hfdiv', 0), ('lfxtal', 'LFXTAL', 'lfxtal', 8), ('lfosc', 'LFOSC', 'lfosc', 16)]),
        factors('fclk', 'FCLK (CD)', 3, 1, 'uclk', 'CLKCON0.CD', 0, [(1 << n, n) for n in range(8)], max=16 * MHZ, consumer=True),
    ])
    item['vendor'] = 'Analog Devices'
    return item


def main():
    failed = False
    for name, item in {
        'aducm360': build('aducm360', ['ADUCM360', 'ADUCM361'], 'UG-367', 'DIV2EN', [(1, 0), (2, 1)]),
        'aducm362': build('aducm362', ['ADUCM362', 'ADUCM363'], 'UG-1048', 'UCLKCD', [(1, 0), (2, 1), (4, 2), (8, 3)]),
    }.items():
        problems = check_graph(item)
        for problem in problems:
            print(f'{name}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"adi/{name}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
