"""Write the Sonix SN32F clock graphs (clock_graphs/sonix/*.json).

Written from the Sonix device family packs (SN32F1_DFP 1.1.2, SN32F2_DFP 1.3.10, SN32F7_DFP 2.1.2, SN32F8_DFP 1.0.5:
Device/Source/system_SN32Fxxx.c configuration wizard limits, SVD/SN32Fxxx.svd SYS0 registers) for the fields the
core_packages system library applies (system/src/sonix/<sub-series>/init_clock.c):
  SYSCLK = IHRC, ILRC, EHS crystal, ELS crystal or PLL (SYS0_CLKCFG.SYSCLKSEL)
  HCLK = SYSCLK (/ 1.5 with SYS0_AHBCP.DIV1P5) / 2^SYS0_AHBCP.AHBPRE
PLL types:
  old  (SN32F100/230/240/700/750/760): F_CLKIN / F x M / P, F = 2^FSEL, M = MSEL 3-31, P = 2 x PSEL (6-14);
       10 MHz <= F_CLKIN <= 25 MHz, 156 MHz <= VCO <= 320 MHz
  new  (SN32F240C/280/290/700B/760C/780/790): F_CLKIN x M / P, M = 4 + 2 x MSEL (4-12), P = 2 or 4;
       96 (72 on SN32F700B) MHz <= VCO <= 144 (120) MHz
  fsel (SN32F240D/750D/760D/800): F_CLKIN / F x M / P, F = FSEL 1-3, M = MSEL 2-31, P = 2 or 4;
       4 MHz <= F_CLKIN / F <= 16 MHz, 96 MHz <= VCO <= 120 MHz
  n250 (SN32F250): 12 MHz x N / P, N = NSEL 8-16, P = 1 or 2; 96 MHz <= VCO <= 192 MHz
SN32F240B/260/760B run from the 48 MHz IHRC only, SN32F770 from a 12/24/48 MHz IHRC. Register values are absolute
bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/sonix_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, graph, mux, span

SOURCES = {
    '1': 'SONiX SN32F1_DFP 1.1.2', '2': 'SONiX SN32F2_DFP 1.3.10', '7': 'SONiX SN32F7_DFP 2.1.2',
    '8': 'SONiX SN32F8_DFP 1.0.5',
}

# sub-series: kind, devices, options
SERIES = [
    ('SN32F100', 'old', ['SN32F107F', 'SN32F108F', 'SN32F109F'], dict(ilrc=16000, ehs=True, els=True, dclk=50)),
    ('SN32F230', 'old', ['SN32F235J', 'SN32F236J', 'SN32F237F', 'SN32F238F', 'SN32F239F'],
     dict(ilrc=32000, ehs=True, els=True, dclk=50, svd='SN32F240')),
    ('SN32F240', 'old', ['SN32F245J', 'SN32F246J', 'SN32F247F', 'SN32F248F', 'SN32F249F'],
     dict(ilrc=32000, ehs=True, els=True, dclk=50)),
    ('SN32F240B', 'ihrc48', ['SN32F2451BJ', 'SN32F246BJ', 'SN32F247BF', 'SN32F248BF'], dict(ilrc=32000, dclk=48)),
    ('SN32F240C', 'new', ['SN32F2451CJ', 'SN32F246CJ', 'SN32F247CF', 'SN32F248CF'],
     dict(ilrc=32000, div15=True, dclk=48, vco=(96, 144))),
    ('SN32F240D', 'fsel', ['SN32F2451DJ', 'SN32F247DF', 'SN32F248DF'],
     dict(ilrc=32000, div15=True, dclk=48, ihrcsel='IHRCFREQ', ihrcbit=1)),
    ('SN32F250', 'n250', ['SN32F2551J', 'SN32F257F', 'SN32F258F'], dict(ilrc=32000, ehs=True, div15=True, dclk=192)),
    ('SN32F260', 'ihrc48', ['SN32F263X', 'SN32F2641J', 'SN32F264S', 'SN32F264X', 'SN32F265J', 'SN32F267J',
                            'SN32F268F'], dict(ilrc=32000, dclk=48)),
    ('SN32F280', 'new', ['SN32F287F', 'SN32F288F', 'SN32F289F'],
     dict(ilrc=32000, ehs=True, els=True, pllsel=True, div15=True, dclk=48, vco=(96, 144))),
    ('SN32F290', 'new', ['SN32F297F', 'SN32F298F', 'SN32F299F'],
     dict(ilrc=32000, ehs=True, els=True, pllsel=True, div15=True, dclk=48, vco=(96, 144))),
    ('SN32F700', 'old', ['SN32F705J', 'SN32F706J', 'SN32F707F'], dict(ilrc=16000, ehs=True, els=True, dclk=50)),
    ('SN32F700B', 'new', ['SN32F705BJ', 'SN32F706BJ', 'SN32F707BF'],
     dict(ilrc=16000, ehs=True, els=True, pllsel=True, dclk=48, vco=(72, 120), ehs_range=(10, 16))),
    ('SN32F750', 'old', ['SN32F755J', 'SN32F756J', 'SN32F757F', 'SN32F758F', 'SN32F759F'],
     dict(ilrc=32000, ehs=True, els=True, dclk=50, svd='SN32F760')),
    ('SN32F750D', 'fsel', ['SN32F7551DJ', 'SN32F7552DJ', 'SN32F757DF', 'SN32F758DF'],
     dict(ilrc=32000, div15=True, dclk=48, ihrcsel='IHRCFREQ', ihrcbit=1)),
    ('SN32F760', 'old', ['SN32F765J', 'SN32F766J', 'SN32F767F', 'SN32F768F', 'SN32F769F'],
     dict(ilrc=32000, ehs=True, els=True, dclk=50)),
    ('SN32F760B', 'ihrc48', ['SN32F7651BJ', 'SN32F7652BJ', 'SN32F7661BF', 'SN32F766BJ', 'SN32F767BF', 'SN32F768BF'],
     dict(ilrc=32000, dclk=48)),
    ('SN32F760C', 'new', ['SN32F7653CJ'], dict(ilrc=32000, div15=True, dclk=48, vco=(96, 144))),
    ('SN32F760D', 'fsel', ['SN32F7655DJ'], dict(ilrc=32000, div15=True, dclk=48, ihrcsel='IHRCFREQ', ihrcbit=1)),
    ('SN32F770', 'i770', ['SN32F773S', 'SN32F773T', 'SN32F7741J', 'SN32F774S', 'SN32F774T'],
     dict(ilrc=16000, dclk=48)),
    ('SN32F780', 'new', ['SN32F785F', 'SN32F785J', 'SN32F787F', 'SN32F788F', 'SN32F789F'],
     dict(ilrc=32000, ehs=True, els=True, pllsel=True, div15=True, dclk=72, vco=(96, 144))),
    ('SN32F790', 'new', ['SN32F795F', 'SN32F795J', 'SN32F7951F', 'SN32F7951J', 'SN32F797F', 'SN32F798F', 'SN32F799F'],
     dict(ilrc=32000, ehs=True, els=True, pllsel=True, div15=True, dclk=72, vco=(96, 144))),
    ('SN32F800', 'fsel', ['SN32F805F', 'SN32F805J'],
     dict(ilrc=32000, ehs=True, els=True, pllsel=True, div15=True, dclk=60, ihrcsel='IHRCDIV', ihrcbit=16,
          ehs_range=(4, 25))),
]

ELS_INPUT = {'label': 'ELS crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768}
PLLEN = en('SYS0_PLLCTRL.PLLEN', 1 << 15)


def sonix(sub, kind, devices, o):
    ilrc = o['ilrc']
    nodes = []
    inputs = {}
    # --- oscillators
    if kind == 'ihrc48':
        nodes.append(fixed('ihrc', 'IHRC 48 MHz', 0, 0, 48 * MHZ))
    elif kind == 'i770':
        nodes.append({'id': 'ihrc', 'label': 'IHRC (IHRCEN)', 'kind': 'source', 'x': 0, 'y': 0, 'options': [
            {'id': '%d' % mhz, 'label': 'IHRC %d MHz' % mhz, 'mul': mhz * MHZ,
             'set': {'SYS0_ANBCTRL.IHRCEN': '%08X' % raw}} for mhz, raw in ((12, 1), (24, 2), (48, 4))]})
    elif o.get('ihrcsel'):
        field = 'SYS0_ANBCTRL.' + o['ihrcsel']
        nodes.append({'id': 'ihrc', 'label': 'IHRC (%s)' % o['ihrcsel'], 'kind': 'source', 'x': 0, 'y': 0, 'options': [
            {'id': '12', 'label': 'IHRC 12 MHz', 'mul': 12 * MHZ, 'set': {field: '00000000'}},
            {'id': '48', 'label': 'IHRC 48 MHz', 'mul': 48 * MHZ, 'set': {field: '%08X' % (1 << o['ihrcbit'])}}],
            'tooltip': 'The PLL is specified for the 12 MHz IHRC'})
    else:
        nodes.append(fixed('ihrc', 'IHRC 12 MHz', 0, 0, 12 * MHZ))
    nodes.append(fixed('ilrc', 'ILRC %d kHz' % (ilrc // 1000), 0, 1, ilrc))
    if o.get('ehs'):
        low, high = (12, 12) if kind == 'n250' else o.get('ehs_range', (10, 25))
        inputs['ehs'] = {'label': 'EHS crystal frequency', 'default': 12 * MHZ, 'min': low * MHZ, 'max': high * MHZ}
        nodes.append(external('ehs', 'EHS crystal', 0, 2, en('SYS0_ANBCTRL.EHSEN', 1 << 4),
                              tooltip='External high-speed crystal on XIN/XOUT' +
                                      (' (12 MHz)' if kind == 'n250' else '')))
    if o.get('els'):
        inputs['els'] = dict(ELS_INPUT)
        nodes.append(external('els', 'ELS 32.768 kHz', 0, 3, en('SYS0_ANBCTRL.ELSEN', 1 << 2),
                              tooltip='External 32.768 kHz crystal on LXIN/LXOUT'))
    # --- PLL
    pll = None
    if kind in ('old', 'new', 'fsel', 'n250'):
        pllsel = o.get('ehs') and (kind in ('old', 'n250') or o.get('pllsel'))
        if pllsel:
            lsb_val = 1 << 12
            extra = {}
            if kind == 'old':
                extra = dict(min=10 * MHZ, max=25 * MHZ, tooltip='PLL input F_CLKIN: 10 to 25 MHz')
            elif kind == 'n250':
                extra = dict(min=12 * MHZ, max=12 * MHZ, tooltip='The PLL input must be 12 MHz')
            nodes.append(mux('pllin', 'PLL input (PLLCLKSEL)', 1, 0, 'SYS0_PLLCTRL.PLLCLKSEL',
                             [('ihrc', 'IHRC', 'ihrc', 0), ('ehs', 'EHS', 'ehs', lsb_val)], **extra))
            src = 'pllin'
        else:
            src = 'ihrc'
        if kind == 'old':
            nodes.append(factors('pllf', 'PLL / F (FSEL)', 2, 0, src, 'SYS0_PLLCTRL.FSEL', 8, [(1, 0), (2, 1)]))
            nodes.append(span('vco', 'PLL VCO x M (MSEL)', 3, 0, 'pllf', 'SYS0_PLLCTRL.MSEL', 0, 3, 31, 'mul',
                              min=156 * MHZ, max=320 * MHZ, tooltip='VCO = F_CLKIN / F x M: 156 to 320 MHz'))
            nodes.append(factors('pll', 'PLL / P (PSEL)', 4, 0, 'vco', 'SYS0_PLLCTRL.PSEL', 5,
                                 [(2 * p, p) for p in range(3, 8)], enable=PLLEN))
        elif kind == 'new':
            low, high = o['vco']
            nodes.append(factors('vco', 'PLL VCO x M (MSEL)', 2, 0, src, 'SYS0_PLLCTRL.MSEL', 0,
                                 [(4 + 2 * m, m) for m in range(5)], op='mul', min=low * MHZ, max=high * MHZ,
                                 tooltip='VCO = F_CLKIN x M: %d to %d MHz' % (low, high)))
            nodes.append(factors('pll', 'PLL / P (PSEL)', 3, 0, 'vco', 'SYS0_PLLCTRL.PSEL', 5, [(2, 0), (4, 1)],
                                 enable=PLLEN))
        elif kind == 'fsel':
            nodes.append(factors('pllf', 'PLL / F (FSEL)', 2, 0, src, 'SYS0_PLLCTRL.FSEL', 8, [(1, 1), (2, 2), (3, 3)],
                                 min=4 * MHZ, max=16 * MHZ, tooltip='F_CLKIN / F: 4 to 16 MHz'))
            nodes.append(span('vco', 'PLL VCO x M (MSEL)', 3, 0, 'pllf', 'SYS0_PLLCTRL.MSEL', 0, 2, 31, 'mul',
                              min=96 * MHZ, max=120 * MHZ, tooltip='VCO = F_CLKIN / F x M: 96 to 120 MHz'))
            nodes.append(factors('pll', 'PLL / P (PSEL)', 4, 0, 'vco', 'SYS0_PLLCTRL.PSEL', 5, [(2, 0), (4, 1)],
                                 enable=PLLEN))
        else:
            nodes.append(span('vco', 'PLL VCO x N (NSEL)', 2, 0, src, 'SYS0_PLLCTRL.NSEL', 0, 8, 16, 'mul',
                              min=96 * MHZ, max=192 * MHZ, tooltip='VCO = 12 MHz x N: 96 to 192 MHz'))
            nodes.append(factors('pll', 'PLL / P (PSEL)', 3, 0, 'vco', 'SYS0_PLLCTRL.PSEL', 8, [(1, 0), (2, 1)],
                                 enable=en('SYS0_ANBCTRL.PLLEN', 1 << 15)))
        pll = 'pll'
    # --- SYSCLK, HCLK
    choices = [('ihrc', 'IHRC', 'ihrc', 0), ('ilrc', 'ILRC', 'ilrc', 1)]
    if o.get('ehs'):
        choices.append(('ehs', 'EHS', 'ehs', 2))
    if o.get('els'):
        choices.append(('els', 'ELS', 'els', 3))
    if pll:
        choices.append(('pll', 'PLL', 'pll', 4))
    x = 5
    nodes.append(mux('sysclk', 'SYSCLK (SYSCLKSEL)', x, 1, 'SYS0_CLKCFG.SYSCLKSEL', choices))
    src = 'sysclk'
    if o.get('div15'):
        nodes.append(factors('div15', 'SYSCLK / 1.5 (DIV1P5)', x + 1, 1, 'sysclk', 'SYS0_AHBCP.DIV1P5', 3,
                             [(1, 0), (1.5, 1)]))
        src = 'div15'
    n = 10 if kind == 'old' else 8
    nodes.append(factors('hclk', 'HCLK / core clock (AHBPRE)', x + 2, 1, src, 'SYS0_AHBCP.AHBPRE', 0,
                         [(1 << i, i) for i in range(n)], max=o['dclk'] * MHZ, consumer=True))
    pack = {'SN32F1': '1', 'SN32F2': '2', 'SN32F7': '7', 'SN32F8': '8'}[sub[:6]]
    svd = o.get('svd', sub)
    item = graph(sub.lower(), '%s clock tree' % sub,
                 '%s (system_%s.c, %s SVD)' % (SOURCES[pack], svd, svd), ['^%s$' % d for d in devices], 'hclk',
                 inputs, nodes)
    item['vendor'] = 'SONiX'
    return item


GRAPHS = [sonix(sub, kind, devices, o) for sub, kind, devices, o in SERIES]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('SN32F*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            problems.append(f'{mcu}: no graph')
            continue
        data = json.loads(path.read_text())
        if not data.get('config_registers'):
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
        print(f'wrote {write_graph(item, f"sonix/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
