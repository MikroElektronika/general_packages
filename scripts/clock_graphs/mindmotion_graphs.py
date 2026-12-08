"""Write the MindMotion (MM32) clock graphs (clock_graphs/mindmotion/*.json).

Written from the MindMotion device packs (system_<part>.c, SVD files) and the MindMotion SDKs for the fields the
core_packages system library applies (system/src/mindmotion/<folder>/init_clock.c):
  HSI-only RCC (MM32F0010, MM32F003, MM32F031 q-parts (x4/x6), MM32L050/L051, MM32W051, MM32SPIN05):
       HSI = 48 MHz, or 72 MHz with RCC_CR.HSI_72M (F003/F031/SPIN05); SYSCLK = HSI / 6, HSE, HSI or LSI 40 kHz
       (RCC_CFGR.SW); HCLK = SYSCLK / HPRE, PCLK1 / PCLK2 = HCLK / PPRE1 / PPRE2 (F0010: PCLK only).
  Classic PLL in RCC_CR (MM32F0130, MM32F031 n-parts (x8/xB), MM32F032, MM32F103, MM32L06x/L07x, MM32L3,
       MM32W0133/W06/W07/W3, MM32SPIN06, MM32SPIN2x): PLL input = HSI / 4 (12 MHz) or HSE / 1 or 2
       (RCC_CFGR.PLLSRC, PLLXTPRE), PLL = input x (PLLMUL + 1) / (PLLDIV + 1) (RCC_CR); SYSCLK = HSI / 6 (8 MHz),
       HSE, PLL or LSI 40 kHz.
  RCC_PLLCFGR PLL (MM32F0140, MM32F0270, MM32SPIN0280, MM32F3270): PLL input = HSI 8 MHz (HSI / 6 on F0140/F0270)
       or HSE / 1 or 2 (RCC_PLLCFGR.PLLSRC, PLLXTPRE), PLL = input x (PLL_DN + 1) / (PLL_DP + 1); SYSCLK = HSI, HSE,
       PLL or LSI 40 kHz.
  MM32F0120: SYSCLK = HSI 8 MHz, HSE, HSI 144 MHz or LSI; HCLK at most 72 MHz (HSI 144 MHz / 2).
  RCC_PLLCFGR PLL of the MM32F0160 / MM32G0020 / MM32L0020: PLL = HSI 8 MHz (or HSE / 1 or 2 on F0160 / G0020)
       / (PLLDIV + 1) x (PLLMUL + 1); MM32G0001: as MM32F0010 (HSI 48 MHz, no PLL); MM32SPIN0230: HSI 60 MHz or LSI.
  RCC_PLL1CFGR PLL1 of the MM32F5270 / F5330 / F5370 (Star-MC1): PLL1 = HSI 8 MHz or HSE / 1 or 2
       [/ (PLL1PDIV + 1), F5330 / F5370] / (PLL1DIV + 1) x (PLL1MUL + 1); maximum HCLK 120 / 120 (F5330xxV) / 180 MHz
       (MindMotion product pages); MM32F5370 PCLK1 at most HCLK max / 2 (the SDK runs APB1 at HCLK / 2).
  Maximum HCLK: pack Dclock, except MM32F027x and MM32SPIN0280 (96 MHz, current MindMotion SDK).
  MM32P021 (OTP, SYSCFG_CCSR) has no graph: its clock register encodings are not documented.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/mindmotion_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, fixed_div, graph, mux

AHB = [(1, 0), (2, 8), (4, 9), (8, 10), (16, 11), (64, 12), (128, 13), (256, 14), (512, 15)]
APB = [(1, 0), (2, 4), (4, 5), (8, 6), (16, 7)]
HSE_RANGE = {'label': 'HSE crystal frequency', 'default': 8 * MHZ, 'min': 2 * MHZ, 'max': 24 * MHZ}
HSE_TIP = 'External crystal on OSC_IN / OSC_OUT (or an external clock with HSE bypass)'


def sdk(name):
    return 'MindMotion SDK github.com/mm32/%s (system_%s.c, %s.h)' % (name, name.lower(), name.lower())


def pack(name):
    return 'MindMotion %s (system_%s.c, SVD, MindMotion SDK)' % (name, name.lower().replace('_dfp', ''))


def buses(x, hclk_max, pclk1_max, ppre2):
    nodes = [
        factors('hclk', 'HCLK / core clock (HPRE)', x, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, AHB, max=hclk_max, consumer=True),
        factors('pclk1', 'PCLK1 / APB1 (PPRE1)' if ppre2 else 'PCLK / APB (PPRE1)', x + 1, 0, 'hclk', 'RCC_CFGR.PPRE1', 8,
                APB, max=pclk1_max, consumer=True),
    ]
    if ppre2:
        nodes.append(factors('pclk2', 'PCLK2 / APB2 (PPRE2)', x + 1, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, APB,
                             max=hclk_max, consumer=True))
    return nodes


def finish(graph_id, title, source, devices, nodes, hse=True, hsebyp=True):
    item = graph(graph_id, title, source, devices, 'hclk', {'hse': dict(HSE_RANGE)} if hse else {}, nodes,
                 settings=['RCC_CR.HSEBYP'] if hse and hsebyp else [])
    item['vendor'] = 'MindMotion'
    return item


def hse():
    return external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16), tooltip=HSE_TIP)


def lsi():
    return fixed('lsi', 'LSI 40 kHz', 0, 3, 40000, tooltip='40 kHz internal RC (started by the system library)')


def hsi_only(graph_id, title, source, devices, hclk_max, hsi72, ppre2, hsebyp=True):
    if hsi72:
        nodes = [
            fixed('hsi48', 'HSI 48 MHz', 0, 0, 48 * MHZ, tooltip='Internal RC, 48 MHz setting'),
            fixed('hsi72', 'HSI 72 MHz', 0, 1, 72 * MHZ, tooltip='Internal RC, 72 MHz setting'),
            mux('hsi', 'HSI frequency (HSI_72M)', 1, 0, 'RCC_CR.HSI_72M',
                [('hsi48', '48 MHz', 'hsi48', 0), ('hsi72', '72 MHz', 'hsi72', 1 << 20)]),
        ]
    else:
        nodes = [fixed('hsi', 'HSI 48 MHz', 1, 0, 48 * MHZ, tooltip='48 MHz internal RC')]
    nodes += [
        fixed_div('hsi6', 'HSI / 6', 2, 1, 'hsi', 6),
        hse(),
        lsi(),
        mux('sysclk', 'SYSCLK (SW)', 3, 0, 'RCC_CFGR.SW',
            [('hsi6', 'HSI / 6', 'hsi6', 0), ('hse', 'HSE', 'hse', 1), ('hsi', 'HSI', 'hsi', 2), ('lsi', 'LSI', 'lsi', 3)],
            max=hclk_max),
    ] + buses(4, hclk_max, hclk_max, ppre2)
    return finish(graph_id, title, source, devices, nodes, hsebyp=hsebyp)


def pll_cr(graph_id, title, source, devices, hclk_max):
    nodes = [
        fixed('hsi', 'HSI 48 MHz', 0, 0, 48 * MHZ, tooltip='48 MHz internal RC'),
        fixed_div('hsi4', 'HSI / 4', 1, 0, 'hsi', 4),
        fixed_div('hsi6', 'HSI / 6', 1, 3, 'hsi', 6),
        hse(),
        lsi(),
        factors('hsediv', 'HSE divider (PLLXTPRE)', 1, 2, 'hse', 'RCC_CFGR.PLLXTPRE', 17, [(1, 0), (2, 1)]),
        mux('pllsrc', 'PLL source (PLLSRC)', 2, 1, 'RCC_CFGR.PLLSRC',
            [('hsi4', 'HSI / 4', 'hsi4', 0), ('hse', 'HSE', 'hsediv', 1 << 16)]),
        factors('pllmul', 'PLL x n (PLLMUL)', 3, 1, 'pllsrc', 'RCC_CR.PLLMUL', 26, [(n, n - 1) for n in range(1, 65)],
                op='mul'),
        factors('pll', 'PLL / n (PLLDIV)', 4, 1, 'pllmul', 'RCC_CR.PLLDIV', 20, [(n, n - 1) for n in range(1, 5)],
                max=hclk_max),
        mux('sysclk', 'SYSCLK (SW)', 5, 0, 'RCC_CFGR.SW',
            [('hsi6', 'HSI / 6', 'hsi6', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll', 2), ('lsi', 'LSI', 'lsi', 3)],
            max=hclk_max),
    ] + buses(6, hclk_max, hclk_max // 2 if hclk_max > 72 * MHZ else hclk_max, True)
    return finish(graph_id, title, source, devices, nodes)


def pll_cfgr(graph_id, title, source, devices, hclk_max, pclk1_max, hsi_label):
    nodes = [
        fixed('hsi', hsi_label, 0, 0, 8 * MHZ, tooltip='8 MHz internal clock'),
        hse(),
        lsi(),
        factors('hsediv', 'HSE divider (PLLXTPRE)', 1, 2, 'hse', 'RCC_PLLCFGR.PLLXTPRE', 1, [(1, 0), (2, 1)]),
        mux('pllsrc', 'PLL source (PLLSRC)', 2, 1, 'RCC_PLLCFGR.PLLSRC',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hsediv', 1)]),
        factors('plldn', 'PLL x n (PLL_DN)', 3, 1, 'pllsrc', 'RCC_PLLCFGR.PLL_DN', 16,
                [(n, n - 1) for n in range(1, 65)], op='mul'),
        factors('pll', 'PLL / n (PLL_DP)', 4, 1, 'plldn', 'RCC_PLLCFGR.PLL_DP', 8, [(n, n - 1) for n in range(1, 5)],
                max=hclk_max),
        mux('sysclk', 'SYSCLK (SW)', 5, 0, 'RCC_CFGR.SW',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pll', 2), ('lsi', 'LSI', 'lsi', 3)],
            max=hclk_max),
    ] + buses(6, hclk_max, pclk1_max, True)
    return finish(graph_id, title, source, devices, nodes)



def f012():
    """MM32F0120: SYSCLK = HSI 8 MHz, HSE, HSI 144 MHz or LSI; HCLK at most 72 MHz."""
    nodes = [
        fixed('hsi8', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal clock'),
        fixed('hsi144', 'HSI 144 MHz', 0, 1, 144 * MHZ, tooltip='144 MHz internal RC'),
        hse(),
        lsi(),
        mux('sysclk', 'SYSCLK (SW)', 2, 0, 'RCC_CFGR.SW',
            [('hsi8', 'HSI 8 MHz', 'hsi8', 0), ('hse', 'HSE', 'hse', 1), ('hsi144', 'HSI 144 MHz', 'hsi144', 2),
             ('lsi', 'LSI', 'lsi', 3)], max=144 * MHZ),
    ] + buses(3, 72 * MHZ, 72 * MHZ, True)
    return finish('mm32f012', 'MM32F0120 clock tree', sdk('MM32F0120'), ['^MM32F012'], nodes, hsebyp=False)


def pll2(graph_id, title, source, devices, hclk_max, has_hse, ppre2):
    """RCC_PLLCFGR PLL of the MM32F0160 / G0020 / L0020: input / (PLLDIV + 1) x (PLLMUL + 1) (PLLPDIV = 0)."""
    nodes = [fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal clock'), lsi()]
    if has_hse:
        nodes += [
            hse(),
            factors('hsediv', 'HSE divider (PLLXTPRE)', 1, 2, 'hse', 'RCC_PLLCFGR.PLLXTPRE', 1, [(1, 0), (2, 1)]),
            mux('pllsrc', 'PLL source (PLLSRC)', 2, 1, 'RCC_PLLCFGR.PLLSRC',
                [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hsediv', 1)]),
        ]
    nodes += [
        factors('plldiv', 'PLL input divider (PLLDIV)', 3, 1, 'pllsrc' if has_hse else 'hsi', 'RCC_PLLCFGR.PLLDIV', 8,
                [(n, n - 1) for n in range(1, 9)]),
        factors('pll', 'PLL x n (PLLMUL)', 4, 1, 'plldiv', 'RCC_PLLCFGR.PLLMUL', 16, [(n, n - 1) for n in range(1, 65)],
                op='mul', max=hclk_max),
        mux('sysclk', 'SYSCLK (SW)', 5, 0, 'RCC_CFGR.SW',
            [('hsi', 'HSI', 'hsi', 0)] + ([('hse', 'HSE', 'hse', 1)] if has_hse else []) +
            [('pll', 'PLL', 'pll', 2), ('lsi', 'LSI', 'lsi', 3)], max=hclk_max),
    ] + buses(6, hclk_max, hclk_max, ppre2)
    return finish(graph_id, title, source, devices, nodes, hse=has_hse)


def spin0230():
    nodes = [
        fixed('hsi', 'HSI 60 MHz', 0, 0, 60 * MHZ, tooltip='60 MHz internal RC'),
        lsi(),
        mux('sysclk', 'SYSCLK (SW)', 1, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsi', 0), ('lsi', 'LSI', 'lsi', 3)],
            max=60 * MHZ),
    ] + buses(2, 60 * MHZ, 60 * MHZ, False)
    return finish('mm32spin0230', 'MM32SPIN0230 clock tree', sdk('MM32SPIN0230'), ['^MM32SPIN0230'], nodes,
                  hse=False)


def f5(graph_id, title, source, devices, hclk_max, pclk1_max, has_pdiv, mul_n):
    """RCC_PLL1CFGR PLL1 of the MM32F5270 / F5330 / F5370 (Star-MC1): input [/ (PLL1PDIV + 1)] / (PLL1DIV + 1) x
    (PLL1MUL + 1)."""
    nodes = [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, tooltip='8 MHz internal clock'), lsi(), hse(),
        factors('hsediv', 'HSE divider (PLL1XTPRE)', 1, 2, 'hse', 'RCC_PLL1CFGR.PLL1XTPRE', 1, [(1, 0), (2, 1)]),
        mux('pllsrc', 'PLL1 source (PLL1SRC)', 2, 1, 'RCC_PLL1CFGR.PLL1SRC',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hsediv', 1)]),
    ]
    src = 'pllsrc'
    if has_pdiv:
        nodes.append(factors('pllpdiv', 'PLL1 pre-divider (PLL1PDIV)', 3, 2, 'pllsrc', 'RCC_PLL1CFGR.PLL1PDIV', 24,
                             [(n, n - 1) for n in range(1, 9)]))
        src = 'pllpdiv'
    nodes += [
        factors('plldiv', 'PLL1 input divider (PLL1DIV)', 3, 1, src, 'RCC_PLL1CFGR.PLL1DIV', 8,
                [(n, n - 1) for n in range(1, 9)]),
        factors('pll', 'PLL1 x n (PLL1MUL)', 4, 1, 'plldiv', 'RCC_PLL1CFGR.PLL1MUL', 16,
                [(n, n - 1) for n in range(1, mul_n + 1)], op='mul', max=hclk_max),
        mux('sysclk', 'SYSCLK (SW)', 5, 0, 'RCC_CFGR.SW',
            [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL1', 'pll', 2), ('lsi', 'LSI', 'lsi', 3)],
            max=hclk_max),
    ] + buses(6, hclk_max, pclk1_max, True)
    return finish(graph_id, title, source, devices, nodes)


GRAPHS = [
    hsi_only('mm32f0010', 'MM32F0010 clock tree', pack('MM32F0010_DFP'), ['^MM32F0010'], 48 * MHZ, False, False),
    hsi_only('mm32f003', 'MM32F003 clock tree', pack('MM32F003_DFP'), ['^MM32F003'], 48 * MHZ, True, True),
    hsi_only('mm32f031q', 'MM32F031 (x4 / x6) clock tree', pack('MM32F031_DFP'), ['^MM32F031[A-Z][46]'], 72 * MHZ,
             True, True),
    hsi_only('mm32spin05', 'MM32SPIN05 clock tree', pack('MM32SPIN0x_DFP'), ['^MM32SPIN05'], 72 * MHZ, True, True),
    hsi_only('mm32l05', 'MM32L050 / L051, MM32W051 clock tree', pack('MM32L0xx_DFP'), ['^MM32L05[01]', '^MM32W051'],
             48 * MHZ, False, True),
    pll_cr('mm32l0_pll', 'MM32L061 / L062 / L072 / L073, MM32W0133 / W062 / W073 clock tree', pack('MM32L0xx_DFP'),
           ['^MM32L06[12]', '^MM32L07[23]', '^MM32W0133', '^MM32W06', '^MM32W07'], 48 * MHZ),
    pll_cr('mm32f013', 'MM32F013x, MM32F031 (x8 / xB), MM32F032 clock tree', pack('MM32F013x_DFP'),
           ['^MM32F013', '^MM32F031[A-Z][8B]', '^MM32F032'], 72 * MHZ),
    pll_cr('mm32f103', 'MM32F103, MM32L3, MM32W3, MM32SPIN06 / SPIN2x clock tree', pack('MM32F103_DFP'),
           ['^MM32F103', '^MM32L3', '^MM32W3', '^MM32SPIN06', '^MM32SPIN2'], 96 * MHZ),
    pll_cfgr('mm32f014', 'MM32F0140 clock tree', pack('MM32F0140_DFP'), ['^MM32F014'], 72 * MHZ, 72 * MHZ,
             'HSI / 6 (8 MHz)'),
    pll_cfgr('mm32f027', 'MM32F0270 clock tree', pack('MM32F0270_DFP'), ['^MM32F027'], 96 * MHZ, 48 * MHZ,
             'HSI / 6 (8 MHz)'),
    pll_cfgr('mm32spin0280', 'MM32SPIN0280 clock tree', pack('MM32SPIN0280_DFP'), ['^MM32SPIN0280', '^MM32SPINEBK'],
             96 * MHZ, 48 * MHZ, 'HSI 8 MHz'),
    f012(),
    pll2('mm32f016', 'MM32F0160 clock tree', sdk('MM32F0160'), ['^MM32F016'], 96 * MHZ, True, True),
    hsi_only('mm32g0001', 'MM32G0001 clock tree', sdk('MM32G0001'), ['^MM32G0001'], 48 * MHZ, False, False,
             hsebyp=False),
    pll2('mm32g0020', 'MM32G0020 clock tree', sdk('MM32G0020'), ['^MM32G0020'], 48 * MHZ, True, False),
    pll2('mm32l0020', 'MM32L0020 clock tree', sdk('MM32L0020'), ['^MM32L0020'], 48 * MHZ, False, False),
    spin0230(),
    pll_cfgr('mm32f327', 'MM32F3270 clock tree', pack('MM32F3270_DFP'), ['^MM32F327'], 120 * MHZ, 120 * MHZ,
             'HSI 8 MHz'),
    f5('mm32f527', 'MM32F5270 clock tree', sdk('MM32F5270'), ['^MM32F527'], 120 * MHZ, 120 * MHZ, False, 128),
    f5('mm32f533', 'MM32F5330 clock tree', sdk('MM32F5330'), ['^MM32F533'], 120 * MHZ, 120 * MHZ, True, 256),
    f5('mm32f537', 'MM32F5370 clock tree', sdk('MM32F5370'), ['^MM32F537'], 180 * MHZ, 90 * MHZ, True, 256),
]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('MM32*.json')):
        mcu = path.stem
        hits = [g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])]
        if len(hits) > 1:
            problems.append(f'{mcu}: matched by {", ".join(g["id"] for g in hits)}')
        if not hits:
            if not mcu.startswith('MM32P021'):
                problems.append(f'{mcu}: no graph')
            continue
        item = hits[0]
        data = json.loads(path.read_text())
        if not data.get('config_registers'):
            problems.append(f'{mcu}: matched by {item["id"]} but has no config_registers')
            continue
        values = definition_values(data)
        fields = {k for n in item['nodes'] for o in n.get('options', []) for k in o.get('set', {})}
        missing = sorted(f for f in fields if f not in values)
        if missing:
            problems.append(f'{mcu}: graph {item["id"]} fields not in the definition: {missing}')
            continue
        hz = evaluate(item, values)
        if int(hz // 1000) != int(round(float(data['clock']) * 1000)):
            problems.append(f'{mcu}: graph {item["id"]} gives {hz / 1e6:.4f} MHz, definition clock {data["clock"]}')
        checked += 1
    return checked, problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--defs')
    args = parser.parse_args()
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"mindmotion/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
