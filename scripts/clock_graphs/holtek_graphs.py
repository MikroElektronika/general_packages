"""Write the Holtek clock graphs (clock_graphs/holtek/*.json).

Written from the Holtek HT32_DFP 1.0.81 system files (system_ht32f5xxxx_NN.c, system_ht32l5xxxx_01.c,
system_ht32f1xxxx_NN.c, system_ht32f175x_275x.c, system_ht32f0006.c, system_ht32f5826.c, system_ht32f125x.c,
system_ht32f4xxxx_01.c, system_ht32f7xxxx_01.c) and the HT32 headers for
the fields the core_packages system library applies (system/src/holtek/<folder>/init_clock.c):
  HT32 CKCU (HT32F0 / F5 / L5 / F6 / F1, HT50, HF5032, MXTX, KW32, NW32):
       PLL input = HSE (4-16 MHz) or HSI (CKCU_GCFGR.PLLSRC), optionally / 2 (CKCU_PLLCFGR.REFDIV, 4-16 MHz after it);
       VCO = PLL input x NF2 (CKCU_PLLCFGR.PFBD, 1..16, 1..32 or 1..64); PLL = VCO / NO2 (CKCU_PLLCFGR.POTD, 1/2/4/8);
       CK_SYS = PLL, HSE, HSI or LSI 32 kHz (CKCU_GCCR.SW; the HT32F165x/175x SW field is 2 bits and has no LSI);
       CK_AHB (HCLK) = CK_SYS / AHBPRE (CKCU_AHBCFGR, /1../32, HT32F165x/175x /1../8).
       The VCO and PLL output ranges are the system file limits:
         system_ht32f5xxxx_01/02/07, system_ht32f0006/5826, _10/_12 (REFDIV), L5: VCO 24-48 MHz, CK_AHB 48 MHz;
         system_ht32f5xxxx_03/05/06/08/09/11/14/15/17/18/19: VCO 24-60 MHz, CK_AHB 60 MHz;
         system_ht32f5xxxx_16: VCO 64-96 MHz, PLL 8-96 MHz, CK_AHB 80 MHz;
         system_ht32f5xxxx_04 / _13: no PLL, HSI 20 / 16 MHz;
         system_ht32f1xxxx_01, system_ht32f175x_275x: VCO 64-144 MHz, CK_AHB 72 MHz;
         system_ht32f1xxxx_02: VCO 64-96 MHz, CK_AHB 96 MHz; system_ht32f1xxxx_03 (REFDIV): VCO 64-76 MHz, CK_AHB 76 MHz;
         system_ht32f125x: as system_ht32f1xxxx_01 (2-bit SW, VCO 64-144 MHz, CK_AHB 72 MHz);
         system_ht32f5xxxx_20 (HT32F68040 / 68045): PLL from HSI only (no HSE), VCO 24-64 MHz, CK_AHB 64 MHz;
         system_ht32f7xxxx_01 (HT32F72388): REFDIV / 2 or / 4, VCO 24-72 MHz, CK_AHB 72 MHz;
         system_ht32f4xxxx_01 (HT32F42366 / 42386, Cortex-M4F): NF2 1..32, VCO 128-168 MHz, PLL 16-168 MHz, CK_AHB
         168 MHz / 1..128, CK_APB0 / CK_APB1 = CK_AHB / APB0PRE / APB1PRE (CKCU_GCFGR), at most 84 MHz.
       One graph per (system file group, maximum CK_AHB): the maximum is the database max_speed where it is lower than
       the system file limit.
  HT32F675x5 (HT32F67575 / HT32F67595, Cortex-M33 + Cortex-M0+ BLE co-processor) and HT32F67593 (Cortex-M0+): the
       boot ROM sets the CPU clock to 64 MHz (pdsc Dclock); the Holtek packs (HT32F675x5_DFP 1.0.7 system_ARMCM33.c,
       HT32_DFP 1.0.81 system_ARMCM0plus.c) document no clock registers, so the graph is the fixed 64 MHz clock.
  HT32F490x1 / HT32F491x3 / HT32F493x5 are register compatible with the ArteryTek AT32F425 / AT32F423 / AT32F403A
       (same CRM block, Holtek HT32F490x1 / HT32F491x3 / HT32F493x5 DFPs): their graphs use the artery_graphs builders.
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/holtek_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from artery_graphs import mult_fref, mult_range, ns_pll
from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, fixed_div, graph, mux, rule

HSE_RANGE = {'label': 'HSE crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 16 * MHZ}
DFP = 'Holtek HT32_DFP 1.0.81 (%s)'

# system file group: HSI MHz, PLL (VCO range, PLL output range, NF2 maximum, REFDIV) or None, old 2-bit SW, AHB steps
CKCU = {
    'ht32f5_pll48': dict(hsi=8, vco=(24, 48), pllr=(4, 48), nf2=16, refdiv=False, old=False, ahbn=6,
                         src='system_ht32f5xxxx_01/02/07.c, system_ht32f0006.c, system_ht32f5826.c'),
    'ht32f5_pll48r': dict(hsi=8, vco=(24, 48), pllr=(4, 48), nf2=16, refdiv=True, old=False, ahbn=6,
                          src='system_ht32f5xxxx_10/12.c'),
    'ht32f5_pll60': dict(hsi=8, vco=(24, 60), pllr=(4, 60), nf2=16, refdiv=True, old=False, ahbn=6,
                         src='system_ht32f5xxxx_03/05/06/08/09/11/14/15/17/18/19.c'),
    'ht32f5_pll80': dict(hsi=8, vco=(64, 96), pllr=(8, 96), nf2=32, refdiv=True, old=False, ahbn=6,
                         src='system_ht32f5xxxx_16.c'),
    'ht32f5_hsi20': dict(hsi=20, vco=None, old=False, ahbn=6, src='system_ht32f5xxxx_04.c'),
    'ht32f5_hsi16': dict(hsi=16, vco=None, old=False, ahbn=6, src='system_ht32f5xxxx_13.c'),
    'ht32l5': dict(hsi=8, vco=(24, 48), pllr=(4, 48), nf2=16, refdiv=True, old=False, ahbn=6,
                   src='system_ht32l5xxxx_01.c'),
    'ht32f1_pll72': dict(hsi=8, vco=(64, 144), pllr=(8, 144), nf2=64, refdiv=False, old=True, ahbn=4,
                         src='system_ht32f1xxxx_01.c, system_ht32f175x_275x.c'),
    'ht32f1_pll96': dict(hsi=8, vco=(64, 96), pllr=(8, 96), nf2=32, refdiv=False, old=False, ahbn=6,
                         src='system_ht32f1xxxx_02.c'),
    'ht32f1_pll76': dict(hsi=8, vco=(64, 76), pllr=(8, 76), nf2=32, refdiv=True, old=False, ahbn=6,
                         src='system_ht32f1xxxx_03.c'),
    'ht32f125x': dict(hsi=8, vco=(64, 144), pllr=(8, 144), nf2=64, refdiv=False, old=True, ahbn=4,
                      src='system_ht32f125x.c'),
    'ht32f5_pll64': dict(hsi=8, vco=(24, 64), pllr=(4, 64), nf2=16, refdiv=True, old=False, ahbn=6, hse=False,
                         src='system_ht32f5xxxx_20.c'),
    'ht32f7_pll72': dict(hsi=8, vco=(24, 72), pllr=(4, 72), nf2=16, refdiv=True, refdivs=(2, 4), old=False, ahbn=6,
                         src='system_ht32f7xxxx_01.c'),
    'ht32f4_pll168': dict(hsi=8, vco=(128, 168), pllr=(16, 168), nf2=32, refdiv=True, old=False, ahbn=8, apb=84,
                          src='system_ht32f4xxxx_01.c'),
}

# (system file group, maximum CK_AHB MHz) -> part numbers (the MCU name before its package suffix)
DEVICES = {
    ('ht32f1_pll72', 72): ['HT32F1653', 'HT32F1654', 'HT32F1655', 'HT32F1656', 'HT32F1755', 'HT32F1765', 'HT32F2755'],
    ('ht32f1_pll76', 76): ['HT32F12364'],
    ('ht32f1_pll96', 96): ['HT32F12345', 'HT32F12365', 'HT32F12366', 'HT32F22366'],
    ('ht32f125x', 72): ['HT32F1251', 'HT32F1251B', 'HT32F1252', 'HT32F1253'],
    ('ht32f4_pll168', 168): ['HT32F42366', 'HT32F42386'],
    ('ht32f5_pll64', 64): ['HT32F68040', 'HT32F68045'],
    ('ht32f7_pll72', 72): ['HT32F72388'],
    ('ht32f5_hsi16', 16): ['HT32F50020', 'HT32F50030', 'HT32F61030', 'HT32F61031', 'HT32F61630', 'HT32F61730',
                           'MXTX5030'],
    ('ht32f5_hsi20', 16): ['HT32F61041', 'HT32F61641'],
    ('ht32f5_hsi20', 20): ['HF5032L', 'HF5032Q', 'HF5032S', 'HT32F50220', 'HT32F50230', 'HT32F50231', 'HT32F50241',
                           'HT32F59041', 'HT32F59043', 'HT32F61741', 'HT50F32002', 'HT50F32034'],
    ('ht32f5_pll48', 20): ['HT32F59045'],
    ('ht32f5_pll48', 40): ['HT32F52220', 'HT32F52230', 'HT32F52231', 'HT32F52241', 'HT32F52243', 'HT32F52253',
                           'HT32F62030', 'HT32F62040', 'HT32F62050', 'HT32F62132', 'HT32F62143', 'HT32F67232',
                           'HT32F67233', 'HT32F67741', 'HT50F32016', 'HT50F32022', 'HT50F32023', 'MXTX52231'],
    ('ht32f5_pll48', 48): ['HT32F0006', 'HT32F52331', 'HT32F52341', 'HT32F52342', 'HT32F52352', 'HT32F5826', 'HT32F61352',
                           'HT32F61355', 'HT32F61356', 'HT32F61357', 'HT50F32003', 'MXTX52352'],
    ('ht32f5_pll48r', 48): ['HT32F61141', 'HT32F61152', 'HT32F61244', 'HT32F61245', 'NW32F61242'],
    ('ht32f5_pll60', 40): ['HT32F52234', 'HT32F52244', 'HT32F62140', 'HT50F3200U'],
    ('ht32f5_pll60', 60): ['HT32F0008', 'HT32F50343', 'HT32F50431', 'HT32F50441', 'HT32F50442', 'HT32F50452',
                           'HT32F52142', 'HT32F52344', 'HT32F52354', 'HT32F52357', 'HT32F52367', 'HT32F53231',
                           'HT32F53241', 'HT32F53242', 'HT32F53252', 'HT32F53742', 'HT32F53752', 'HT32F54231', 'HT32F54241', 'HT32F54243',
                           'HT32F54253', 'HT32F57331', 'HT32F57341', 'HT32F57342', 'HT32F57352', 'HT32F57541',
                           'HT32F57552', 'HT32F5828', 'HT32F59740', 'HT32F59741', 'HT32F59746', 'HT32F59750',
                           'HT32F61049', 'HT32F61052', 'HT32F61930', 'HT32F61940', 'HT32F65230', 'HT32F65232',
                           'HT32F64951', 'HT32F65233', 'HT32F65240', 'HT32F67041', 'HT32F67051', 'HT32F67742', 'HT50F3200S',
                           'HT50F3200T', 'KW32F55', 'MXTX6232', 'MXTX6306'],
    ('ht32f5_pll80', 80): ['HT32F66246', 'HT32F66256'],
    ('ht32l5', 48): ['HT32L52231', 'HT32L52241', 'HT32L52343', 'HT32L52353', 'HT32L57231', 'HT32L57241', 'HT32L59046',
                     'HT32L62141', 'HT32L64041', 'HT32L64141', 'HT50L3200U', 'HT50L3200W', 'HT50L3200X'],
}


def ckcu(group, hclk_max, parts):
    """HT32 CKCU (see the module docstring)."""
    p = CKCU[group]
    hsi = p['hsi'] * MHZ
    has_hse = p.get('hse', True)
    nodes = [fixed('hsi', 'HSI %d MHz' % p['hsi'], 0, 0, hsi, tooltip='%d MHz internal RC' % p['hsi'])]
    if has_hse:
        nodes.append(external('hse', 'HSE', 0, 2, en('CKCU_GCCR.HSEEN', 1 << 10),
                              tooltip='External crystal 4-16 MHz on XTALIN / XTALOUT'))
    constraints = []
    sys_choices = []
    if p['vco']:
        nodes.append(mux('pllsrc', 'PLL source (PLLSRC)', 1, 1, 'CKCU_GCFGR.PLLSRC',
                         ([('hse', 'HSE', 'hse', 0)] if has_hse else []) + [('hsi', 'HSI', 'hsi', 1 << 8)]))
        pllin = 'pllsrc'
        rds = p.get('refdivs', (1, 2))
        if p['refdiv']:
            nodes.append(factors('refdiv', 'PLL input divider (REFDIV)', 2, 1, 'pllsrc', 'CKCU_PLLCFGR.REFDIV', 28,
                                 [(rds[0], 0), (rds[1], 1)],
                                 tooltip='PLL input after REFDIV must be 4-16 MHz' if 'refdivs' not in p else
                                 'PLL input = source / 2 or / 4'))
            pllin = 'refdiv'
        bits = {16: 4, 32: 5, 64: 6}[p['nf2']]
        nodes += [
            factors('vco', 'PLL VCO x NF2 (PFBD)', 3, 1, pllin, 'CKCU_PLLCFGR.PFBD', 23,
                    [(n, n & ((1 << bits) - 1)) for n in range(1, p['nf2'] + 1)], op='mul',
                    tooltip='VCO = PLL input x NF2 must be %d-%d MHz' % p['vco']),
            factors('pll', 'PLL / NO2 (POTD)', 4, 1, 'vco', 'CKCU_PLLCFGR.POTD', 21,
                    [(1, 0), (2, 1), (4, 2), (8, 3)], enable=en('CKCU_GCCR.PLLEN', 1 << 9)),
        ]
        sys_choices.append(('pll', 'PLL', 'pll', 1))
        constraints = ([] if 'refdivs' in p else [
            rule("sel.sysclk != 'pll' || (f.%s >= 4000000 && f.%s <= 16000000)" % (pllin, pllin),
                 'PLL input must be 4-16 MHz.')]) + [
            rule("sel.sysclk != 'pll' || (f.vco >= %d && f.vco <= %d)" % (p['vco'][0] * MHZ, p['vco'][1] * MHZ),
                 'PLL VCO must be %d-%d MHz.' % p['vco']),
            rule("sel.sysclk != 'pll' || (f.pll >= %d && f.pll <= %d)" % (p['pllr'][0] * MHZ, p['pllr'][1] * MHZ),
                 'PLL output must be %d-%d MHz.' % p['pllr']),
        ]
    sys_choices += ([('hse', 'HSE', 'hse', 2)] if has_hse else []) + [('hsi', 'HSI', 'hsi', 3)]
    if not p['old']:
        nodes.append(fixed('lsi', 'LSI 32 kHz', 0, 4, 32000, tooltip='32 kHz internal RC'))
        sys_choices.append(('lsi', 'LSI', 'lsi', 7))
    nodes += [
        mux('sysclk', 'CK_SYS (SW)', 5, 1, 'CKCU_GCCR.SW', sys_choices),
        factors('hclk', 'CK_AHB / HCLK (AHBPRE)', 6, 1, 'sysclk', 'CKCU_AHBCFGR.AHBPRE', 0,
                [(1 << n, n) for n in range(p['ahbn'])], max=hclk_max * MHZ, consumer=True),
    ]
    if p.get('apb'):
        apbs = [(1 << n, n) for n in range(5)]
        nodes += [factors('pclk0', 'CK_APB0 (APB0PRE)', 7, 0, 'hclk', 'CKCU_GCFGR.APB0PRE', 16, apbs,
                          max=p['apb'] * MHZ, consumer=True),
                  factors('pclk1', 'CK_APB1 (APB1PRE)', 7, 2, 'hclk', 'CKCU_GCFGR.APB1PRE', 19, apbs,
                          max=p['apb'] * MHZ, consumer=True)]
    graph_id = '%s_%d' % (group, hclk_max)
    title = 'Holtek %s clock tree (CK_AHB %d MHz)' % (group.split('_')[0].upper(), hclk_max)
    devices = ['^%s-' % re.escape(part) for part in parts]
    item = graph(graph_id, title, DFP % p['src'], devices, 'hclk', {'hse': dict(HSE_RANGE)} if has_hse else {}, nodes,
                 constraints=constraints)
    item['vendor'] = 'Holtek'
    return item


def rom_clock():
    """HT32F675x5 / HT32F67593: CPU clock fixed by the boot ROM (see the module docstring)."""
    nodes = [
        fixed('rom', 'CPU clock 64 MHz (set by the boot ROM)', 0, 0, 64 * MHZ,
              tooltip='The boot ROM configures the clock system; the Holtek packs document no clock registers'),
        dict(fixed_div('hclk', 'HCLK / core clock', 1, 0, 'rom', 1), max=64 * MHZ, consumer=True),
    ]
    item = graph('ht32f675', 'Holtek HT32F675x5 / HT32F67593 clock tree',
                 'Holtek HT32F675x5_DFP 1.0.7 (system_ARMCM33.c), HT32_DFP 1.0.81 (system_ARMCM0plus.c, HT32F67593)',
                 ['^HT32F675', '^HT32F67593-'], 'hclk', {}, nodes)
    item['vendor'] = 'Holtek'
    return item


def holtek(item, graph_id, title, source, devices):
    item.update(id=graph_id, title=title, source=source, devices=devices, vendor='Holtek')
    return item


GRAPHS = [ckcu(group, hclk_max, parts) for (group, hclk_max), parts in sorted(DEVICES.items())] + [
    rom_clock(),
    holtek(mult_fref('x', '', '', [], 96 * MHZ, 96 * MHZ), 'ht32f490', 'Holtek HT32F490x1 clock tree',
           'Holtek HT32F490x1 DFP 1.0.3 (register compatible with ArteryTek AT32F425)', ['^HT32F490']),
    holtek(ns_pll('x', '', '', [], 150 * MHZ, 1000, half=True), 'ht32f491', 'Holtek HT32F491x3 clock tree',
           'Holtek HT32F491x3 DFP 1.0.6 (register compatible with ArteryTek AT32F423)', ['^HT32F491']),
    holtek(mult_range('x', '', '', [], 240 * MHZ), 'ht32f493', 'Holtek HT32F493x5 clock tree',
           'Holtek HT32F493x5 DFP 1.0.8 (register compatible with ArteryTek AT32F403A)', ['^HT32F493']),
]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            continue
        data = json.loads(path.read_text())
        if not data.get('config_registers') and any('set' in o for n in item['nodes'] for o in n.get('options', [])):
            problems.append(f'{mcu}: matched by {item["id"]} but has no config_registers')
            continue
        hz = evaluate(item, definition_values(data))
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
        print(f'wrote {write_graph(item, f"holtek/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
