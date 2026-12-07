"""Write the HDSC (XHSC) HC32 Cortex-M0+ and Cortex-M4 clock graphs (clock_graphs/hdsc/*.json).

Written from the HDSC device family packs (github.com/hdscmcu/pack: Device/Include/<part>.h register maps,
Device/Source/system_*.c) and the HDSC DDL drivers (sysctrl, flash, clk, efm) for the fields the core_packages
system library applies (system/src/hdsc/<folder>/init_clock.c):
  sys  (HC32F003/F005/L110): SYSCLK = RCH (4-24 MHz, factory trim), XTH crystal (4-32 MHz) or RCL (SYSCTRL0.CLKSW)
  pll  (HC32F030/F072/L07x/L13x/F17x/L17x/F19x/L19x): + XTL crystal and PLL = F_IN x DIVN (F_IN 4-24 MHz, PLL
       <= 48 MHz from XTH or RCH, PLL_CR.REFSEL); PLL_CR.FRSEL/FOSC and XTH_CR.XTH_FSEL follow the frequencies
  HCLK = SYSCLK / 2^HCLK_PRS, PCLK = HCLK / 2^PCLK_PRS
  cmu  (HC32F115/F120/M120): SYSCLK = HRC (48 MHz / 2^HRCFREQS, ICG0 48 MHz group) or XTAL 4-20 MHz
       (CMU_CKSWR.CKSW), HCLK = SYSCLK / 2^SCKDIV
  fm   (HC32L15/F14x/M14x/F15x): reset clock only, high-speed CR 4 MHz (no published CRG field encodings)
  M4   (HC32F334/F448/F451/F452/F460/F472/F4A0, from the packs, the XHSC LL clk driver and the EV board
       SystemClock_Config): SYSCLK = HRC 16 MHz, MRC 8 MHz, LRC, XTAL 4-25 MHz or PLL P (CMU_CKSWR.CKSW),
       PLL = (XTAL or HRC) / M x N / P (CMU_PLLCFGR or CMU_PLLHCFGR, register value = divider - 1),
       HCLK, PCLK0-4 and EXCLK = SYSCLK / 2^n (CMU_SCFGR)
RCH_CR.RCH_FREQ and RCL_CR.RCL_FREQ are trim-slot numbers the system library resolves to the factory trim values
(RCH trim at 0x00100C00 + 2 x slot, RCL trim at 0x00100C20 + 2 x slot). Register values are absolute bit values
(see clock_graphs/README.md).

Run:  python scripts/clock_graphs/hdsc_graphs.py [--defs <core_packages>/ARM/gcc_clang/def]
      (--defs also checks that every graph's HCLK equals the definition's clock for each MCU)
"""
import argparse
import json
import re
from pathlib import Path

from graphlib import check_graph, write_graph
from nuvoton_graphs import definition_values, evaluate
from stm32_graphs import MHZ, en, external, factors, fixed, fixed_div, graph, hexv, mux, span

PACKS = {
    'HC32F003': '1.0.1', 'HC32F005': '1.0.1', 'HC32L110': '1.0.3', 'HC32F030': '1.0.1', 'HC32L130': '1.0.1',
    'HC32L136': '1.0.1', 'HC32F072': '1.1.0', 'HC32L072': ('HC32L07X', '1.1.0'), 'HC32L073': ('HC32L07X', '1.1.0'),
    'HC32F170': ('HC32F17X', '1.0.1'), 'HC32F176': ('HC32F17X', '1.0.1'), 'HC32L170': ('HC32L17X', '1.0.1'),
    'HC32L176': ('HC32L17X', '1.0.1'), 'HC32F190': ('HC32F19X', '1.0.1'), 'HC32F196': ('HC32F19X', '1.0.1'),
    'HC32L190': ('HC32L19X', '1.0.1'), 'HC32L196': ('HC32L19X', '1.0.1'), 'HC32F115': '1.0.0', 'HC32F120': '1.0.8',
    'HC32M120': '1.0.10', 'HC32F14': ('HC32F_M14', '1.0.0'), 'HC32M14': ('HC32F_M14', '1.0.0'),
    'HC32L15': '1.0.4', 'HC32F15': '1.0.1',
}

XTH_OLD = ([6, 12, 20], '4-6, 6-12, 12-20, 20-32 MHz')
XTH_NEW = ([8, 16, 24], '4-8, 8-16, 16-24, 24-32 MHz')

# sub-series: kind, devices, options
SERIES = [
    ('HC32F003', 'sys', ['HC32F003C4PA', 'HC32F003C4UA'], dict(xth=XTH_OLD, pins='P01/P02', dclk=32)),
    ('HC32F005', 'sys', ['HC32F005C6PA', 'HC32F005C6UA'], dict(xth=XTH_OLD, pins='P01/P02', dclk=32)),
    ('HC32L110', 'sys', ['HC32L110B4PA', 'HC32L110B6PA', 'HC32L110C4PA', 'HC32L110C4UA', 'HC32L110C6PA',
                         'HC32L110C6UA'], dict(xth=XTH_OLD, pins='P01/P02', dclk=32)),
    ('HC32F030', 'pll', ['HC32F030E8PA', 'HC32F030F8TA', 'HC32F030F8UA', 'HC32F030J8TA', 'HC32F030K8TA'],
     dict(xth=XTH_OLD, pins='PD00/PD01', divn=1)),
    ('HC32L130', 'pll', ['HC32L130E8PA', 'HC32L130F8UA', 'HC32L130J8TA'], dict(xth=XTH_OLD, pins='PD00/PD01', divn=1)),
    ('HC32L136', 'pll', ['HC32L136J8TA', 'HC32L136K8TA'], dict(xth=XTH_OLD, pins='PD00/PD01', divn=1)),
    ('HC32F072', 'pll', ['HC32F072FAUA', 'HC32F072JATA', 'HC32F072KATA', 'HC32F072PATA'], dict()),
    ('HC32L072', 'pll', ['HC32L072FAUA', 'HC32L072JATA', 'HC32L072KATA', 'HC32L072PATA'], dict()),
    ('HC32L073', 'pll', ['HC32L073JATA', 'HC32L073KATA', 'HC32L073PATA'], dict()),
    ('HC32F170', 'pll', ['HC32F170FAUA', 'HC32F170JATA'], dict()),
    ('HC32F176', 'pll', ['HC32F176JATA', 'HC32F176KATA', 'HC32F176MATA', 'HC32F176PATA'], dict()),
    ('HC32L170', 'pll', ['HC32L170FAUA', 'HC32L170JATA'], dict()),
    ('HC32L176', 'pll', ['HC32L176JATA', 'HC32L176KATA', 'HC32L176MATA', 'HC32L176PATA'], dict()),
    ('HC32F190', 'pll', ['HC32F190FCUA', 'HC32F190JCTA'], dict()),
    ('HC32F196', 'pll', ['HC32F196JCTA', 'HC32F196KCTA', 'HC32F196MCTA', 'HC32F196PCTA'], dict()),
    ('HC32L190', 'pll', ['HC32L190FCUA', 'HC32L190JCTA'], dict()),
    ('HC32L196', 'pll', ['HC32L196JCTA', 'HC32L196KCTA', 'HC32L196MCTA', 'HC32L196PCTA'], dict()),
    ('HC32F115', 'cmu', ['HC32F115F8TH', 'HC32F115H8TH'], dict()),
    ('HC32F120', 'cmu', ['HC32F120F6TA', 'HC32F120F8TA', 'HC32F120H6TA', 'HC32F120H8TA'], dict()),
    ('HC32M120', 'cmu', ['HC32M120F6TB', 'HC32M120J6TB'], dict()),
    ('HC32F14', 'fm', ['HC32F146F8', 'HC32F146J8', 'HC32F146KA'], dict()),
    ('HC32M14', 'fm', ['HC32M140F8', 'HC32M140J8', 'HC32M140KA'], dict()),
    ('HC32L15', 'fm', ['HC32L150F8', 'HC32L150FA', 'HC32L150J8', 'HC32L150JA', 'HC32L150K8', 'HC32L150KA',
                       'HC32L156J8', 'HC32L156JA', 'HC32L156K8', 'HC32L156KA'], dict()),
    ('HC32F15', 'fm', ['HC32F150F8', 'HC32F150J8', 'HC32F150KA', 'HC32F156F8', 'HC32F156J8', 'HC32F156KA'], dict()),
]

RCH = [('24', '24 MHz', 24000000, 0), ('22', '22.12 MHz', 22120000, 1), ('16', '16 MHz', 16000000, 2),
       ('8', '8 MHz', 8000000, 3), ('4', '4 MHz', 4000000, 4)]


def ranges(field, expr, limits, lsb):
    """Derived range field: value i while expr <= limits[i] (MHz), the last value above."""
    cases = [{'when': '%s <= %de6' % (expr, lim), 'value': hexv(i << lsb)} for i, lim in enumerate(limits)]
    return {'field': field, 'cases': cases, 'default': hexv(len(limits) << lsb)}


def sysctrl(sub, kind, devices, o):
    pll = kind == 'pll'
    xth_limits, xth_text = o.get('xth', XTH_NEW)
    pins = o.get('pins', 'PF00/PF01')
    nodes, inputs, derive = [], {}, []
    nodes.append({'id': 'rch', 'label': 'RCH (RCH_FREQ)', 'kind': 'source', 'x': 0, 'y': 0, 'options': [
        {'id': oid, 'label': 'RCH ' + text, 'mul': hz, 'set': {'RCH_CR.RCH_FREQ': hexv(raw)}}
        for oid, text, hz, raw in RCH], 'tooltip': 'Internal high-speed RC, factory trimmed (reset: 4 MHz)'})
    inputs['xth'] = {'label': 'XTH crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 32 * MHZ}
    nodes.append(external('xth', 'XTH crystal', 0, 1, en('SYSCTRL0.XTH_EN', 1 << 1),
                          tooltip='External high-speed crystal on %s, 4-32 MHz' % pins))
    derive.append(ranges('XTH_CR.XTH_FSEL', 'in.xth', [v for v in xth_limits], 2))
    rcl = {'id': 'rcl', 'label': 'RCL (RCL_FREQ)', 'kind': 'source', 'x': 0, 'y': 2, 'options': [
        {'id': '38k4', 'label': 'RCL 38.4 kHz', 'mul': 38400, 'set': {'RCL_CR.RCL_FREQ': hexv(0)}},
        {'id': '32k768', 'label': 'RCL 32.768 kHz', 'mul': 32768, 'set': {'RCL_CR.RCL_FREQ': hexv(1)}}],
        'enable': en('SYSCTRL0.RCL_EN', 1 << 2), 'tooltip': 'Internal low-speed RC, factory trimmed'}
    nodes.append(rcl)
    choices = [('rch', 'RCH', 'rch', 0), ('xth', 'XTH', 'xth', 1), ('rcl', 'RCL', 'rcl', 2)]
    if pll:
        inputs['xtl'] = {'label': 'XTL crystal frequency', 'default': 32768, 'min': 32768, 'max': 32768}
        nodes.append(external('xtl', 'XTL 32.768 kHz', 0, 3, en('SYSCTRL0.XTL_EN', 1 << 3),
                              tooltip='External 32.768 kHz crystal on PC14/PC15'))
        nodes.append(mux('pllin', 'PLL input (REFSEL)', 1, 0, 'PLL_CR.REFSEL',
                         [('xth', 'XTH crystal', 'xth', 0), ('xthin', 'XTH clock input (%s)' % pins.split('/')[0],
                                                              'xth', 2), ('rch', 'RCH', 'rch', 3)],
                         min=4 * MHZ, max=24 * MHZ, tooltip='PLL input: 4 to 24 MHz'))
        nodes.append(span('pll', 'PLL x DIVN', 2, 0, 'pllin', 'PLL_CR.DIVN', 5, o.get('divn', 2), 12, 'mul',
                          max=48 * MHZ, enable=en('SYSCTRL0.PLL_EN', 1 << 4), tooltip='PLL output: up to 48 MHz'))
        derive.append(ranges('PLL_CR.FRSEL', 'f.pllin', [6, 12, 20], 13))
        derive.append(ranges('PLL_CR.FOSC', 'f.pll', [12, 18, 24, 36], 2))
        choices += [('xtl', 'XTL', 'xtl', 3), ('pll', 'PLL', 'pll', 4)]
        sw, hp, pp = 5, 8, 11
    else:
        sw, hp, pp = 4, 6, 9
    nodes.append(mux('sysclk', 'SYSCLK (CLKSW)', 3, 1, 'SYSCTRL0.CLKSW', [(a, b, c, v << sw) for a, b, c, v in choices]))
    dclk = o.get('dclk', 48)
    nodes.append(factors('hclk', 'HCLK / core clock (HCLK_PRS)', 4, 1, 'sysclk', 'SYSCTRL0.HCLK_PRS', hp,
                         [(1 << i, i) for i in range(8)], max=dclk * MHZ, consumer=True))
    nodes.append(factors('pclk', 'PCLK (PCLK_PRS)', 5, 1, 'hclk', 'SYSCTRL0.PCLK_PRS', pp,
                         [(1 << i, i) for i in range(4)]))
    return nodes, inputs, derive, 'XTH_FSEL range %s' % xth_text


def cmu(sub):
    nodes, inputs = [], {}
    nodes.append({'id': 'hrc', 'label': 'HRC (HRCFREQS)', 'kind': 'source', 'x': 0, 'y': 0, 'options': [
        {'id': oid, 'label': 'HRC %s MHz' % text, 'mul': hz, 'set': {'EFM_HRCCFGR.HRCFREQS': hexv(raw)}}
        for oid, text, hz, raw in (('48', '48', 48 * MHZ, 0), ('24', '24', 24 * MHZ, 1), ('12', '12', 12 * MHZ, 2),
                                   ('6', '6', 6 * MHZ, 3), ('3', '3', 3 * MHZ, 4), ('1m5', '1.5', 1500000, 5))],
        'tooltip': 'Internal high-speed RC, 48 MHz group (ICG0.HRCFREQS[3] = 1 in the startup ICG words)'})
    inputs['xtal'] = {'label': 'XTAL crystal frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 20 * MHZ}
    nodes.append(external('xtal', 'XTAL crystal', 0, 1, en('CMU_XTALCR.XTALSTP', 0, 1),
                          tooltip='External high-speed crystal or clock input, 4-20 MHz'))
    derive = [{'field': 'CMU_XTALCFGR.XTALDRV', 'cases': [
        {'when': 'in.xtal <= 4e6', 'value': hexv(3 << 4)}, {'when': 'in.xtal < 10e6', 'value': hexv(2 << 4)},
        {'when': 'in.xtal < 20e6', 'value': hexv(1 << 4)}], 'default': hexv(0)}]
    nodes.append(mux('sysclk', 'SYSCLK (CKSW)', 1, 0, 'CMU_CKSWR.CKSW', [('hrc', 'HRC', 'hrc', 0),
                                                                        ('xtal', 'XTAL', 'xtal', 1)]))
    nodes.append(factors('hclk', 'HCLK / core clock (SCKDIV)', 2, 0, 'sysclk', 'CMU_SCKDIVR.SCKDIV', 0,
                         [(1 << i, i) for i in range(7)], max=48 * MHZ, consumer=True))
    return nodes, inputs, derive


def hdsc(sub, kind, devices, o):
    derive = []
    if kind in ('sys', 'pll'):
        nodes, inputs, derive, _ = sysctrl(sub, kind, devices, o)
    elif kind == 'cmu':
        nodes, inputs, derive = cmu(sub)
    else:
        nodes = [{'id': 'hcr', 'label': 'High-speed CR 4 MHz', 'kind': 'source', 'x': 0, 'y': 0,
                  'options': [{'id': 'on', 'label': 'High-speed CR 4 MHz', 'mul': 4 * MHZ}],
                  'tooltip': 'Reset clock; the system library does not change the CRG settings'}]
        hclk = fixed_div('hclk', 'HCLK / core clock', 1, 0, 'hcr', 1)
        hclk['consumer'] = True
        nodes.append(hclk)
        inputs = {}
    pack = PACKS[sub]
    name, ver = pack if isinstance(pack, tuple) else (sub, pack)
    item = graph(sub.lower(), '%s clock tree' % sub, 'HDSC.%s %s pack (device headers, system_*.c), HDSC DDL' % (name, ver),
                 ['^%s$' % d for d in devices], 'hclk', inputs, nodes, derive=derive)
    item['vendor'] = 'HDSC'
    return item


# Cortex-M4 (HC32F4/F3, CMU): (sub, pack version, devices, options). PLL register value = divider - 1.
_F46 = dict(pll='CMU_PLLCFGR', m=24, n=(20, 480), vin=(1, 25), vco=(240, 480), dclk=200, xtalms=6,
            lim=dict(HCLKS=200, EXCKS=100, PCLK0S=200, PCLK1S=100, PCLK2S=50, PCLK3S=50, PCLK4S=100), pins='PH00/PH01')
_F4A = dict(pll='CMU_PLLHCFGR', m=4, n=(25, 150), vin=(8, 25), vco=(600, 1200), xtalms=6, pins='PH00/PH01')
_F3 = dict(pll='CMU_PLLHCFGR', m=24, n=(20, 480), vin=(1, 25), vco=(240, 480), dclk=120, xtalms=3, pins='PF00/PF01')
SERIES_M4 = [
    ('HC32F334', '1.0.0', ['HC32F334F8UI', 'HC32F334FAUI', 'HC32F334J8TI', 'HC32F334J8UI', 'HC32F334JATI',
                           'HC32F334JAUI', 'HC32F334K8TI', 'HC32F334KATI'],
     dict(_F3, lim=dict(HCLKS=120, PCLK0S=120, PCLK1S=60, PCLK2S=60, PCLK3S=60, PCLK4S=60))),
    ('HC32F448', '1.0.1', ['HC32F448FAUI', 'HC32F448FCUI', 'HC32F448JATI', 'HC32F448JAUI', 'HC32F448JCTI',
                           'HC32F448JCUI', 'HC32F448KATI', 'HC32F448KCTI', 'HC32F448MATI', 'HC32F448MCTI'],
     dict(_F4A, dclk=200, lim=dict(HCLKS=200, EXCKS=60, PCLK0S=200, PCLK1S=100, PCLK2S=60, PCLK3S=50, PCLK4S=100))),
    ('HC32F451', '1.0.2', ['HC32F451FEUB', 'HC32F451JEUB', 'HC32F451KETB', 'HC32F451PETB'], _F46),
    ('HC32F452', '1.0.2', ['HC32F452FEUB', 'HC32F452JEUB', 'HC32F452KETB', 'HC32F452PETB'], _F46),
    ('HC32F460', '1.0.11', ['HC32F460JCTA', 'HC32F460JETA', 'HC32F460JEUA', 'HC32F460KCTA', 'HC32F460KETA',
                            'HC32F460KEUA', 'HC32F460PCTB', 'HC32F460PEHB', 'HC32F460PETB'], _F46),
    ('HC32F472', '1.1.0', ['HC32F472JCTI', 'HC32F472JETI', 'HC32F472KCHI', 'HC32F472KEHI', 'HC32F472PCTI',
                           'HC32F472PETI'],
     dict(_F3, lim=dict(HCLKS=120, EXCKS=60, PCLK0S=120, PCLK1S=60, PCLK2S=60, PCLK3S=60, PCLK4S=60))),
    ('HC32F4A0', '1.0.8', ['HC32F4A0PGHB', 'HC32F4A0PGTB', 'HC32F4A0PIHB', 'HC32F4A0PITB', 'HC32F4A0RGTB',
                           'HC32F4A0RITB', 'HC32F4A0SGHB', 'HC32F4A0SGTB', 'HC32F4A0SIHB', 'HC32F4A0SITB',
                           'HC32F4A0TIHB'],
     dict(_F4A, dclk=240, lim=dict(HCLKS=240, EXCKS=120, PCLK0S=240, PCLK1S=120, PCLK2S=60, PCLK3S=60, PCLK4S=120))),
]
SCFG = [('HCLKS', 24, 'hclk', 'HCLK / core clock (HCLKS)'), ('PCLK0S', 0, 'pclk0', 'PCLK0 (PCLK0S)'),
        ('PCLK1S', 4, 'pclk1', 'PCLK1 (PCLK1S)'), ('PCLK2S', 8, 'pclk2', 'PCLK2 (PCLK2S)'),
        ('PCLK3S', 12, 'pclk3', 'PCLK3 (PCLK3S)'), ('PCLK4S', 16, 'pclk4', 'PCLK4 (PCLK4S)'),
        ('EXCKS', 20, 'exclk', 'EXCLK (EXCKS)')]


def hdsc_m4(sub, ver, devices, o):
    pll = o['pll']
    nodes, inputs = [], {}
    nodes.append(fixed('hrc', 'HRC 16 MHz', 0, 0, 16 * MHZ,
                       tooltip='Internal high-speed RC, 16 MHz (ICG words all ones in the startup)'))
    nodes.append(fixed('mrc', 'MRC 8 MHz', 0, 1, 8 * MHZ, tooltip='Internal middle-speed RC (reset clock)'))
    nodes.append(fixed('lrc', 'LRC 32.768 kHz', 0, 2, 32768, tooltip='Internal low-speed RC'))
    inputs['xtal'] = {'label': 'XTAL frequency', 'default': 8 * MHZ, 'min': 4 * MHZ, 'max': 25 * MHZ}
    nodes.append(external('xtal', 'XTAL', 0, 3, en('CMU_XTALCR.XTALSTP', 0, 1),
                          tooltip='External high-speed crystal or clock input on %s, 4-25 MHz' % o['pins']))
    derive = [{'field': 'CMU_XTALCFGR.XTALDRV', 'cases': [
        {'when': 'in.xtal <= 8e6', 'value': hexv(3 << 4)}, {'when': 'in.xtal <= 16e6', 'value': hexv(2 << 4)},
        {'when': 'in.xtal <= 20e6', 'value': hexv(1 << 4)}], 'default': hexv(0)}]
    nodes.append(mux('pllsrc', 'PLL source (PLLSRC)', 1, 1, '%s.PLLSRC' % pll,
                     [('xtal', 'XTAL', 'xtal', 0), ('hrc', 'HRC', 'hrc', 1 << 7)]))
    vin, vco = o['vin'], o['vco']
    nodes.append(span('pllm', 'PLL input / M', 2, 1, 'pllsrc', '%s.PLLM' % pll, 0, 1, o['m'], 'div', offset=-1,
                      min=vin[0] * MHZ, max=vin[1] * MHZ, tooltip='PLL input after M: %d-%d MHz' % vin))
    nodes.append(span('vco', 'PLL VCO x N', 3, 1, 'pllm', '%s.PLLN' % pll, 8, o['n'][0], o['n'][1], 'mul', offset=-1,
                      min=vco[0] * MHZ, max=vco[1] * MHZ, tooltip='PLL VCO: %d-%d MHz' % vco))
    for i, (k, lsb) in enumerate((('PLLP', 28), ('PLLQ', 24), ('PLLR', 20))):
        tip = 'System clock source' if k == 'PLLP' else 'Peripheral clock source (USB, I2S, ADC, ...)'
        nodes.append(span(k.lower(), 'PLL %s output / %s' % (k[-1], k[-1]), 4, i, 'vco', '%s.%s' % (pll, k), lsb, 2,
                          16, 'div', offset=-1, max=o['dclk'] * MHZ, tooltip=tip))
    nodes.append(mux('sysclk', 'SYSCLK (CKSW)', 5, 1, 'CMU_CKSWR.CKSW',
                     [('hrc', 'HRC', 'hrc', 0), ('mrc', 'MRC', 'mrc', 1), ('lrc', 'LRC', 'lrc', 2),
                      ('xtal', 'XTAL', 'xtal', 3), ('pll', 'PLL P', 'pllp', 5)]))
    y = 0
    for key, lsb, nid, label in SCFG:
        if key not in o['lim']:
            continue
        nodes.append(factors(nid, label, 6, y, 'sysclk', 'CMU_SCFGR.%s' % key, lsb, [(1 << i, i) for i in range(7)],
                             max=o['lim'][key] * MHZ, consumer=True))
        y += 1
    item = graph(sub.lower(), '%s clock tree' % sub, 'HDSC.%s %s pack (device headers), XHSC LL clk driver, '
                 'EV board SystemClock_Config' % (sub, ver), ['^%s$' % d for d in devices], 'hclk', inputs, nodes,
                 derive=derive)
    item['vendor'] = 'HDSC'
    return item


GRAPHS = [hdsc(sub, kind, devices, o) for sub, kind, devices, o in SERIES] + \
    [hdsc_m4(*s) for s in SERIES_M4]


def check_definitions(def_dir):
    problems, checked = [], 0
    for path in sorted(Path(def_dir).glob('HC32*.json')):
        mcu = path.stem
        item = next((g for g in GRAPHS if any(re.search(d, mcu) for d in g['devices'])), None)
        if item is None:
            problems.append(f'{mcu}: no graph')
            continue
        data = json.loads(path.read_text())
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
        print(f'wrote {write_graph(item, f"hdsc/{item["id"]}.json").relative_to(write_graph.__globals__["REPO_ROOT"])}')
    if args.defs:
        checked, problems = check_definitions(args.defs)
        for problem in problems:
            print(problem)
        print(f'{checked} definitions match their graph')
        failed = failed or bool(problems)
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
