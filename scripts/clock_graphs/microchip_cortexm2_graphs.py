"""Write the clock graphs of the newer Microchip Cortex-M parts (clock_graphs/microchip_pic32c and microchip_sam).

Hand-written from the datasheets' clock and electrical chapters; the register sets are those of the NECTO
definitions and are applied by system/src/{pic32,sam}/<lib>/init_clock.c of core_packages. Generic clock
generators are described with their plain divider DIV (the definitions have no DIVSEL field).
Register values are absolute bit values (see clock_graphs/README.md).

Run:  python scripts/clock_graphs/microchip_cortexm2_graphs.py
"""

import copy

from graphlib import REPO_ROOT, check_graph, hexv, write_graph
from stm32_graphs import MHZ, en, external, factors, fixed, fixed_div, mux, rule, span
from microchip_pic32c_graphs import PIC32CX_BZ2, PIC32CX_BZ3, PIC32CX_BZ6
from microchip_sam_graphs import PRES, SAM_C2X, SAM_D5X, SAM_L21, SAM_X7, main_clock, pow2, sam, slow_clock, xtal_input

GRAPHS = []


def add(folder, item):
    GRAPHS.append((folder, item))
    return item


def gen(n, x, y, sources, top=255, **extra):
    """Generic clock generator n (OSCCTRL/GCLK parts): source mux and divider."""
    enable = {} if n == 0 else {'enable': en(f'GENCTRL{n}.GENEN', 1 << 8)}
    return [mux(f'gclk{n}src', f'GCLK{n} source', x, y, f'GENCTRL{n}.SRC', sources, **enable),
            span(f'gclk{n}', f'GCLK{n} /DIV', x + 1, y, f'gclk{n}src', f'GENCTRL{n}.DIV', 16, 1, top, 'div', **extra)]


# ---------------------------------------------------------------------------------------------
# PIC32CK SG/GC and PIC32CM SG00/GC00: DFLL48M or XOSC -> PLL0 (/REFDIV 4-48 MHz, xFBDIV 800-1600 MHz,
# /POSTDIV0 12.7-200 MHz) -> generator 0 -> MCLK divider.
def pll0_graph(graph_id, title, source, devices, cpu_max, tooltip, buses, derive, constraints):
    slow = [('osculp32k', 'OSCULP32K', 'osculp32k', 3), ('xosc32k', 'XOSC32K', 'xosc32k', 4)]
    base = [('xosc', 'XOSC', 'xosc', 0), *slow, ('dfll48m', 'DFLL48M', 'dfll48m', 5)]
    return sam(graph_id, title, source, devices, 'cpu',
               {'xosc': {'label': 'XOSC frequency', 'default': 12 * MHZ, 'min': 4 * MHZ, 'max': 48 * MHZ}},
               [
                   fixed('dfll48m', 'DFLL48M 48 MHz', 0, 0, 48 * MHZ),
                   external('xosc', 'XOSC', 0, 1, en('XOSCCTRLA.ENABLE', 1 << 1), tooltip='Crystal or external clock, 4-48 MHz.'),
                   fixed('xosc32k', 'XOSC32K 32.768 kHz', 0, 2, 32768, en('XOSC32K.ENABLE', 1 << 1)),
                   fixed('osculp32k', 'OSCULP32K 32.768 kHz', 0, 3, 32768),
                   *gen(1, 1, 2, base),
                   mux('pll_gclk', 'PLL0 generator', 3, 2, 'PCHCTRL_PLL0.GEN', [('gclk1', 'GCLK1', 'gclk1', 1)]),
                   mux('pll_ref', 'PLL0 reference', 4, 0, 'PLL0CTRL.REFSEL',
                       [('gclk', 'GCLK', 'pll_gclk', 0), ('xosc', 'XOSC', 'xosc', 1 << 8), ('dfll48m', 'DFLL48M', 'dfll48m', 2 << 8)]),
                   span('pll_pfd', 'PLL0 /REFDIV', 5, 0, 'pll_ref', 'PLL0REFDIV.REFDIV', 0, 1, 63, 'div', min=4 * MHZ, max=48 * MHZ,
                        tooltip='PLL input: 4-48 MHz.'),
                   span('pll_vco', 'PLL0 xFBDIV', 6, 0, 'pll_pfd', 'PLL0FBDIV.FBDIV', 0, 16, 400, 'mul', min=800 * MHZ, max=1600 * MHZ,
                        enable=en('PLL0CTRL.ENABLE', 1 << 1), tooltip='VCO: 800-1600 MHz.'),
                   span('pll_out0', 'PLL0 output 0', 7, 0, 'pll_vco', 'PLL0POSTDIVA.POSTDIV0', 0, 1, 63, 'div', min=12700000, max=200 * MHZ,
                        enable=en('PLL0POSTDIVA.OUTEN0', 1 << 7), tooltip='PLL output: 12.7-200 MHz.'),
                   *gen(0, 8, 0, [*base, ('gclk1', 'GCLK1', 'gclk1', 2), ('pll', 'PLL0 output 0', 'pll_out0', 6)][:]),
                   *[factors(nid, label, 10, y, 'gclk0', *pow2(field), max=top, consumer=True, tooltip=tip)
                     for y, (nid, label, field, top, tip) in enumerate([('cpu', 'CPU and buses', *([buses[0]]), cpu_max, tooltip), *buses[1:]])],
               ],
               settings=['FCR_CTRLA.AUTOWS', 'FCR_CTRLA.ADRWS', 'VREGCTRL.AVREGEN', 'XOSCCTRLA.XTALEN', 'XOSC32K.XTALEN'],
               derive=[{'field': 'PLL0CTRL.BWSEL', 'cases': [{'when': 'f.pll_pfd < 10000000', 'value': hexv(1 << 11)},
                                                             {'when': 'f.pll_pfd < 20000000', 'value': hexv(2 << 11)},
                                                             {'when': 'f.pll_pfd < 30000000', 'value': hexv(3 << 11)}],
                        'default': hexv(4 << 11)}, *derive],
               constraints=[rule("reg('VREGCTRL.AVREGEN') != 0 || reg('PLL0CTRL.ENABLE') == 0", 'PLL0 needs the additional voltage regulator.'),
                            *constraints])


add('microchip_pic32c', pll0_graph(
    'pic32ck_sg_gc', 'PIC32CK SG/GC clock tree', 'PIC32CK SG01/SG00/GC01/GC00 datasheet DS60001795, OSCCTRL/GCLK/MCLK/FCR',
    ['^PIC32CK'], 120 * MHZ, 'CPU and bus clock: at most 120 MHz up to 85 C (100 MHz up to 125 C).', ['CLKDIV.DIV'],
    # Flash: 20 MHz per wait state (used when the automatic wait states are off).
    [{'field': 'FCR_CTRLA.FWS', 'cases': [{'when': f'f.cpu <= {20 * (n + 1)}000000', 'value': hexv(n << 8)} for n in range(5)], 'default': hexv(5 << 8)}],
    [rule("reg('FCR_CTRLA.ADRWS') != 0 || f.cpu < 60000000", 'From 60 MHz the flash needs the address wait state (ADRWS).')]))
add('microchip_pic32c', pll0_graph(
    'pic32cm_sg00_gc00', 'PIC32CM SG00/GC00 clock tree', 'PIC32CM GC00/SG00 datasheet (onlinedocs), OSCCTRL/GCLK/MCLK/FCR',
    ['^PIC32CM5112(SG|GC)00'], 72 * MHZ, 'CPU, AHB, APB0 and APB1 clock: at most 72 MHz.',
    ['CLKDIV0.DIV', ('apb2', 'APB2 bus', 'CLKDIV1.DIV', 53 * MHZ, 'APB2 clock: at most 53 MHz.')], [],
    [rule("reg('FCR_CTRLA.AUTOWS') != 0", 'Keep the automatic flash wait states on.')]))


def derived(base, graph_id, title, source, devices, **changes):
    """A family that carries the clock system (and the NECTO register set) of a SAM family."""
    result = copy.deepcopy(base)
    result.update({'id': graph_id, 'title': title, 'source': source, 'devices': list(devices), **changes})
    return result


# PIC32CM JH00/JH01 and MC00: OSC48M / OSC48MDIV -> generator 0 -> CPUDIV as on SAM C20/C21. The wait state
# bounds of SAM C2x (19/38 MHz) are at or below those of both datasheets (20/40 and 20/41 MHz up to 125 C).
JH = derived(SAM_C2X, 'pic32cm_jh_mc', 'PIC32CM JH00/JH01/MC00 clock tree',
                                'PIC32CM JH00/JH01 DS60001632, PIC32CM MC00 DS60001638, OSCCTRL/GCLK/MCLK',
                                ['^PIC32CM[0-9]{4}(JH0[01]|MC00)'])
next(item for item in JH['nodes'] if item['id'] == 'osc48m').pop('enable')  # OSC48M stays on: ENABLE is hidden in the definitions
add('microchip_pic32c', JH)


# ---------------------------------------------------------------------------------------------
# SAM L10/L11 and PIC32CM LE00/LS00/LS60: OSC16M (4/8/12/16 MHz), XOSC and the 32 kHz oscillators ->
# generator 1 -> FDPLL96M (x(LDR + 1), 32-96 MHz) -> DPLLPRESC -> generator 0 -> CPUDIV.
def m23_dpll_graph(graph_id, title, source, devices, dpll, cpu_max, pl0_max, bounds):
    base = [('osc16m', 'OSC16M', 'osc16m', 5), ('xosc', 'XOSC', 'xosc', 0), ('osculp32k', 'OSCULP32K', 'osculp32k', 3), ('xosc32k', 'XOSC32K', 'xosc32k', 4)]
    return sam(graph_id, title, source, devices, 'cpu',
               {'xosc': {'label': 'XOSC frequency', 'default': 16 * MHZ, 'min': 400000, 'max': 32 * MHZ}},
               [
                   {'id': 'osc16m', 'label': 'OSC16M', 'kind': 'source', 'x': 0, 'y': 0,
                    'options': [{'id': str(hz), 'label': f'OSC16M {hz} MHz', 'mul': hz * MHZ, 'set': {'OSC16MCTRL.FSEL': hexv(code << 2)}}
                                for code, hz in enumerate([4, 8, 12, 16])]},
                   external('xosc', 'XOSC', 0, 1, en('XOSCCTRL.ENABLE', 1 << 1), tooltip='Crystal or external clock, 0.4-32 MHz.'),
                   fixed('xosc32k', 'XOSC32K 32.768 kHz', 0, 2, 32768, en('XOSC32K.ENABLE', 1 << 1)),
                   fixed('osculp32k', 'OSCULP32K 32.768 kHz', 0, 3, 32768),
                   *gen(1, 1, 4, base),
                   mux('dpll_gclk', 'FDPLL96M generator', 3, 4, 'PCHCTRL_FDPLL.GEN', [('gclk1', 'GCLK1', 'gclk1', 1)], enable=en('PCHCTRL_FDPLL.CHEN', 1 << 6)),
                   fixed_div('xosc_half', 'XOSC /2', 1, 6, 'xosc', 2),
                   span('xosc_dpll', 'XOSC /(DIV + 1)', 2, 6, 'xosc_half', 'DPLLCTRLB.DIV', 16, 1, 2048, 'div', offset=-1),
                   mux('dpll_ref', 'FDPLL96M reference', 4, 4, 'DPLLCTRLB.REFCLK',
                       [('xosc32k', 'XOSC32K', 'xosc32k', 0), ('xosc', 'XOSC', 'xosc_dpll', 1 << 4), ('gclk', 'GCLK', 'dpll_gclk', 2 << 4)],
                       min=32000, max=2 * MHZ, tooltip='FDPLL96M reference: 32 kHz-2 MHz.'),
                   span('fdpll96m', 'FDPLL96M x(LDR + 1)', 5, 4, 'dpll_ref', 'DPLLRATIO.LDR', 0, 1, 4096, 'mul', offset=-1, min=32 * MHZ, max=96 * MHZ,
                        enable=en('DPLLCTRLA.ENABLE', 1 << 1), tooltip='Output 32-96 MHz (the fractional part LDRFRAC is set in the register view).'),
                   factors('dpll_presc', 'DPLLPRESC', 6, 4, 'fdpll96m', 'DPLLPRESC.PRESC', 0, [(1, 0), (2, 1), (4, 2)]),
                   *gen(0, 7, 1, [*base, ('gclk1', 'GCLK1', 'gclk1', 2), ('dpll', 'FDPLL96M', 'dpll_presc', dpll)]),
                   factors('cpu', 'CPU (CPUDIV)', 9, 1, 'gclk0', *pow2('CPUDIV.CPUDIV'), max=cpu_max, consumer=True,
                           tooltip=f'CPU and bus clock: at most {cpu_max // MHZ} MHz in performance level PL2.'),
               ],
               settings=['PLCFG.PLSEL', 'XOSCCTRL.XTALEN', 'XOSC32K.XTALEN'],
               # Wait states of the lowest supply voltage at PL2; PL0 runs at a clock where they are enough as well.
               derive=[{'field': 'NVMCTRL_CTRLB.RWS', 'cases': [{'when': f'f.cpu <= {hz}000000', 'value': hexv(ws << 1)} for ws, hz in enumerate(bounds)],
                        'default': hexv(len(bounds) << 1)}],
               constraints=[rule(f"reg('PLCFG.PLSEL') == 2 || f.cpu <= {pl0_max}", f'Performance level PL0 allows at most {pl0_max // MHZ} MHz: select PL2.')])


add('microchip_sam', m23_dpll_graph('sam_l10_l11', 'SAM L10/L11 clock tree', 'SAM L10/L11 datasheet DS60001513, OSCCTRL/GCLK/MCLK',
                                    ['^ATSAML1[01]'], 7, 32 * MHZ, 8 * MHZ, [6, 28]))
add('microchip_pic32c', m23_dpll_graph('pic32cm_le_ls', 'PIC32CM LE00/LS00/LS60 clock tree', 'PIC32CM LE00/LS00/LS60 datasheet DS60001615, OSCCTRL/GCLK/MCLK',
                                       ['^PIC32CM[0-9]{4}L[ES][06]0'], 8, 48 * MHZ, 12 * MHZ, [6, 22, 35]))


# ---------------------------------------------------------------------------------------------
# SYSCTRL parts (PIC32CM GV00, SAM W25): OSC8M, XOSC, the 32 kHz oscillators and the DFLL48M (closed loop
# on generator 1: OSC8M / 256 = 31.25 kHz x 1536 = 48 MHz) -> generator 0 -> CPUDIV / APBxDIV.
def sysctrl_plain(graph_id, title, source, devices, bounds):
    base = [('osc8m', 'OSC8M', 'osc8m_presc', 6 << 8), ('xosc', 'XOSC', 'xosc', 0), ('xosc32k', 'XOSC32K', 'xosc32k', 5 << 8),
            ('osc32k', 'OSC32K', 'osc32k', 4 << 8), ('osculp32k', 'OSCULP32K', 'osculp32k', 3 << 8)]
    log2 = [(1 << n, n) for n in range(8)]
    return sam(graph_id, title, source, devices, 'cpu',
               {'xosc': {'label': 'XOSC frequency', 'default': 16 * MHZ, 'min': 400000, 'max': 32 * MHZ}},
               [
                   fixed('osc8m', 'OSC8M 8 MHz', 0, 0, 8 * MHZ, en('OSC8M.ENABLE', 1 << 1, auto='on')),
                   factors('osc8m_presc', 'OSC8M prescaler', 1, 0, 'osc8m', 'OSC8M.PRESC', 8, log2[:4]),
                   external('xosc', 'XOSC', 0, 1, en('XOSC.ENABLE', 1 << 1), tooltip='Crystal or external clock, 0.4-32 MHz.'),
                   fixed('xosc32k', 'XOSC32K 32.768 kHz', 0, 2, 32768, en('XOSC32K.ENABLE', 1 << 1)),
                   fixed('osc32k', 'OSC32K 32.768 kHz', 0, 3, 32768, en('OSC32K.ENABLE', 1 << 1)),
                   fixed('osculp32k', 'OSCULP32K 32.768 kHz', 0, 4, 32768),
                   mux('gclk1src', 'GCLK1 source', 2, 4, 'GENCTRL1.SRC', base, enable=en('GENCTRL1.GENEN', 1 << 16)),
                   span('gclk1', 'GCLK1 /DIV', 3, 4, 'gclk1src', 'GENDIV1.DIV', 8, 1, 1024, 'div'),
                   mux('dfll_ref', 'DFLL48M reference', 4, 4, 'CLKCTRL.GEN', [('gclk1', 'GCLK1', 'gclk1', 1 << 8)],
                       enable=en('CLKCTRL.CLKEN', 1 << 14), max=33000, tooltip='Closed-loop reference: at most 33 kHz.'),
                   span('dfll_mul', 'DFLL48M xMUL', 5, 4, 'dfll_ref', 'DFLLMUL.MUL', 0, 1440, 2048, 'mul'),
                   {'id': 'dfll48m', 'label': 'DFLL48M', 'kind': 'mux', 'x': 6, 'y': 3, 'enable': en('DFLLCTRL.ENABLE', 1 << 1), 'max': 48048000,
                    'tooltip': 'Closed loop locks to reference x DFLLMUL.MUL (48 MHz).',
                    'options': [{'id': 'closed', 'label': 'Closed loop', 'from': 'dfll_mul', 'set': {'DFLLCTRL.MODE': hexv(1 << 2)}}]},
                   mux('gclk0src', 'GCLK0 source', 7, 1, 'GENCTRL0.SRC', [*base, ('gclk1', 'GCLK1', 'gclk1', 2 << 8), ('dfll48m', 'DFLL48M', 'dfll48m', 7 << 8)]),
                   span('gclk0', 'GCLK0 /DIV', 8, 1, 'gclk0src', 'GENDIV0.DIV', 8, 1, 255, 'div'),
                   factors('cpu', 'CPU (CPUDIV)', 9, 0, 'gclk0', 'CPUSEL.CPUDIV', 0, log2, max=48 * MHZ, consumer=True,
                           tooltip='CPU clock: at most 48 MHz up to 85 C (see the datasheet for higher temperature grades).'),
                   *[factors(f'apb{b.lower()}', f'APB{b}', 10, y, 'cpu', f'APB{b}SEL.APB{b}DIV', 0, log2, max=48 * MHZ, consumer=True) for y, b in enumerate('ABC')],
               ],
               settings=['XOSC.XTALEN', 'XOSC32K.XTALEN'],
               derive=[{'field': 'NVMCTRL_CTRLB.RWS', 'cases': [{'when': f'f.cpu <= {hz}000000', 'value': hexv(ws << 1)} for ws, hz in enumerate(bounds)],
                        'default': hexv(len(bounds) << 1)},
                       {'field': 'XOSC.GAIN', 'cases': [{'when': f'in.xosc <= {limit}', 'value': hexv(code << 8)}
                                                        for code, limit in enumerate([2 * MHZ, 4 * MHZ, 8 * MHZ, 16 * MHZ])], 'default': hexv(4 << 8)}])


add('microchip_pic32c', sysctrl_plain('pic32cm_gv00', 'PIC32CM GV00 clock tree', 'PIC32CM16/32 GV00 datasheet (onlinedocs), SYSCTRL/GCLK/PM',
                                      ['^PIC32CM[0-9]{4}GV00'], [14, 28, 42]))


# PIC32CM PL10: OSCHF (1-24 MHz) or a 32 kHz oscillator -> generator 0 -> CPUDIV; 24 MHz at every supply voltage.
PL_BASE = [('oschf', 'OSCHF', 'oschf', 0), ('osc32k', 'OSC32K', 'osc32k', 3), ('xosc32k', 'XOSC32K', 'xosc32k', 4)]
add('microchip_pic32c', sam(
    'pic32cm_pl10', 'PIC32CM PL10 clock tree', 'PIC32CM PL10 datasheet DS40002667, OSCCTRL/GCLK/MCLK', ['^PIC32CM[0-9]{4}PL10'], 'cpu', {},
    [
        {'id': 'oschf', 'label': 'OSCHF', 'kind': 'source', 'x': 0, 'y': 0,
         'options': [{'id': str(hz), 'label': f'OSCHF {hz} MHz', 'mul': hz * MHZ, 'set': {'OSCHFCTRL.FRQSEL': hexv(code << 10)}}
                     for hz, code in ((1, 0), (2, 1), (3, 2), (4, 3), (8, 5), (12, 6), (16, 7), (20, 8), (24, 9))]},
        fixed('osc32k', 'OSC32K 32.768 kHz', 0, 1, 32768),
        fixed('xosc32k', 'XOSC32K 32.768 kHz', 0, 2, 32768, en('XOSC32KCTRL.ENABLE', 1 << 1)),
        *gen(1, 1, 2, PL_BASE),
        *gen(0, 3, 0, [*PL_BASE, ('gclk1', 'GCLK1', 'gclk1', 2)]),
        factors('cpu', 'CPU (CPUDIV)', 5, 0, 'gclk0', *pow2('CPUDIV.CPUDIV'), max=24 * MHZ, consumer=True, tooltip='CPU and bus clock: at most 24 MHz.'),
    ],
    settings=['XOSC32KCTRL.XTALEN'],
    constraints=[rule("reg('OSCHFCTRL.AUTOTUNE') == 0 || reg('XOSC32KCTRL.ENABLE') != 0", 'The automatic tuning of OSCHF needs the 32.768 kHz crystal.')]))


# SAM3: main RC 4/8/12 MHz or crystal 3-20 MHz -> PLLA = MAINCK / DIVA x (MULA + 1) -> PLLADIV2 -> CSS -> PRES.
# second: 'pllb' (SAM3S), 'upll' (SAM3U/X: 12 MHz crystal x 40) or None. waits: highest clock per flash wait state (VDDCORE 1.62 V).
def sam3_pmc(graph_id, title, source, devices, cpu_max, pll_in, pll_out, waits, second=None, usb=False, limit60=False):
    lo, hi = pll_in
    srcs = [('slck', 'SLCK', 'slck', 0), ('mainck', 'MAINCK', 'mainck', 1), ('plla', 'PLLA', 'pllack', 2)]
    nodes = [
        *main_clock([4 * MHZ, 8 * MHZ, 12 * MHZ]), slow_clock(6),
        span('diva', 'PLLA /DIVA', 2, 1, 'mainck', 'CKGR_PLLAR.DIVA', 0, 1, 255, 'div', min=lo, max=hi, tooltip=f'PLLA input: {lo / MHZ:g}-{hi / MHZ:g} MHz.'),
        span('mula', 'PLLA xMULA', 3, 1, 'diva', 'CKGR_PLLAR.MULA', 16, 2, 63, 'mul', offset=-1, min=pll_out[0] * MHZ, max=pll_out[1] * MHZ,
             tooltip=f'PLLA output: {pll_out[0]}-{pll_out[1]} MHz.'),
        factors('pllack', 'PLLADIV2', 4, 1, 'mula', 'PMC_MCKR.PLLADIV2', 12, [(1, 0), (2, 1)]),
    ]
    constraints = []
    if second == 'pllb':
        nodes += [span('divb', 'PLLB /DIVB', 2, 3, 'mainck', 'CKGR_PLLBR.DIVB', 0, 1, 255, 'div', min=lo, max=hi, tooltip='PLLB input: as PLLA.'),
                  span('mulb', 'PLLB xMULB', 3, 3, 'divb', 'CKGR_PLLBR.MULB', 16, 2, 63, 'mul', offset=-1, min=pll_out[0] * MHZ, max=pll_out[1] * MHZ,
                       tooltip='PLLB output: as PLLA. 96 MHz gives the 48 MHz USB clock with USBDIV /2.'),
                  factors('pllbck', 'PLLBDIV2', 4, 3, 'mulb', 'PMC_MCKR.PLLBDIV2', 13, [(1, 0), (2, 1)])]
        srcs.append(('pllb', 'PLLB', 'pllbck', 3)); usbs = ('pllb', 'PLLB', 'pllbck')
    elif second == 'upll':
        nodes += [{'id': 'upll', 'label': 'UPLL x40', 'kind': 'multiplier', 'x': 3, 'y': 3, 'min': 480 * MHZ, 'max': 480 * MHZ, 'enable': en('CKGR_UCKR.UPLLEN', 1 << 16),
                   'options': [{'id': '40', 'label': 'x40', 'from': 'mainck', 'mul': 40, 'set': {}}], 'tooltip': 'USB PLL: 480 MHz, needs a 12 MHz crystal.'},
                  factors('upllck', 'UPLLDIV2', 4, 3, 'upll', 'PMC_MCKR.UPLLDIV2', 13, [(1, 0), (2, 1)])]
        srcs.append(('upll', 'UPLL', 'upllck', 3)); usbs = ('upll', 'UPLL', 'upllck')
        constraints.append(rule("reg('CKGR_UCKR.UPLLEN') == 0 || reg('CKGR_MOR.MOSCSEL') != 0", 'The USB PLL needs the 12 MHz crystal as main clock.'))
    nodes += [mux('css', 'Master clock source', 5, 1, 'PMC_MCKR.CSS', srcs),
              factors('hclk', 'MCK (PRES)', 6, 1, 'css', 'PMC_MCKR.PRES', 4, PRES, max=cpu_max * MHZ, consumer=True, tooltip=f'Master/processor clock: at most {cpu_max} MHz.')]
    if usb:
        nodes += [mux('usbsrc', 'USB source', 5, 4, 'PMC_USB.USBS', [('plla', 'PLLA', 'pllack', 0), (*usbs, 1)]),
                  span('usbclk', 'USB /USBDIV', 6, 4, 'usbsrc', 'PMC_USB.USBDIV', 8, 1, 16, 'div', offset=-1, max=48 * MHZ, tooltip='The USB controller needs exactly 48 MHz.')]
    if limit60:
        constraints.append(rule("f.hclk <= 60000000 || reg('PMC_MCKR.PRES') == 16", 'Above 60 MHz the PLL must run at 120-128 MHz with PRES = /2.'))
    return add('microchip_sam', sam(graph_id, title, source, devices, 'hclk', xtal_input(12 * MHZ), nodes,
                                    settings=['CKGR_MOR.MOSCXTBY', 'CKGR_MOR.CFDEN', 'SUPC_MR.OSCBYPASS'], constraints=constraints,
                                    derive=[{'field': 'EEFC_FMR.FWS', 'cases': [{'when': f'f.hclk <= {top * MHZ}', 'value': hexv(code << 8)} for code, top in enumerate(waits)],
                                             'default': hexv(len(waits) << 8)}]))


sam3_pmc('sam3n_pmc', 'SAM3N clock tree', 'SAM3N datasheet Atmel-11011, PMC', ['^ATSAM3N'], 48, (3500000, 20 * MHZ), (60, 130), [21, 32])
sam3_pmc('sam3s_pmc', 'SAM3S/SD8 clock tree', 'SAM3S datasheets Atmel-6500 and Atmel-11090, PMC', ['^ATSAM3S'], 64, (3500000, 20 * MHZ), (60, 130), [17, 30, 54],
         'pllb', True, True)
sam3_pmc('sam3u_pmc', 'SAM3U clock tree', 'SAM3U datasheet Atmel-6430, PMC', ['^ATSAM3U'], 96, (1 * MHZ, 40 * MHZ), (80, 240), [24, 40, 72], 'upll')
sam3_pmc('sam3x_pmc', 'SAM3X/3A clock tree', 'SAM3X/A datasheet Atmel-11057, PMC', ['^ATSAM3(A|X)'], 84, (1 * MHZ, 40 * MHZ), (80, 240), [17, 45, 58, 70], 'upll', True)


# SAM4C / SAM4CM / SAM4CP (dual-core): PLLA = 32 kHz x (MULA + 1) = 8.192 MHz, PLLB from the main clock or PLLA;
# core 0 = CSS / PRES, core 1 = CPCSS / (CPPRES + 1), both at most 120 MHz (VDDCORE 1.2 V, up to 85 C).
SAM4C_SRC = [('slck', 'SLCK', 'slck', 0), ('mainck', 'MAINCK', 'mainck', 1), ('plla', 'PLLA', 'pllack', 2), ('pllb', 'PLLB', 'pllbck', 3)]
add('microchip_sam', sam(
    'sam4c_pmc', 'SAM4C/4CM/4CP dual-core clock tree', 'SAM4C datasheet DS60001717B, SAM4CM Atmel-11203, SAM4CP16 Atmel-43051/43080, PMC', ['^ATSAM4C'],
    'hclk', xtal_input(12 * MHZ),
    [
        *main_clock([4 * MHZ, 8 * MHZ, 12 * MHZ]), slow_clock(6),
        {'id': 'mula', 'label': 'PLLA xMULA', 'kind': 'multiplier', 'x': 2, 'y': 5, 'min': 7500000, 'max': 8500000, 'enable': en('CKGR_PLLAR.PLLAEN', 1),
         'options': [{'id': str(n + 1), 'label': f'x{n + 1}', 'from': 'slck', 'mul': n + 1, 'set': {'CKGR_PLLAR.MULA': hexv(n << 16)}} for n in range(249, 200, -1)] +
                    [{'id': str(n + 1), 'label': f'x{n + 1}', 'from': 'slck', 'mul': n + 1, 'set': {'CKGR_PLLAR.MULA': hexv(n << 16)}} for n in range(250, 255)],
         'tooltip': 'PLLA: 32 kHz x 250 = 8.192 MHz (7.5-8.5 MHz).'},
        factors('pllack', 'PLLADIV2', 4, 5, 'mula', 'PMC_MCKR.PLLADIV2', 12, [(1, 0), (2, 1)]),
        mux('srcb', 'PLLB source', 2, 1, 'CKGR_PLLBR.SRCB', [('mainck', 'MAINCK', 'mainck', 0), ('plla', 'PLLA', 'mula', 1 << 29)]),
        span('divb', 'PLLB /DIVB', 3, 1, 'srcb', 'CKGR_PLLBR.DIVB', 0, 1, 255, 'div', min=3 * MHZ, max=32 * MHZ, tooltip='PLLB input: 3-32 MHz.'),
        span('mulb', 'PLLB xMULB', 4, 1, 'divb', 'CKGR_PLLBR.MULB', 16, 2, 63, 'mul', offset=-1, min=80 * MHZ, max=240 * MHZ, tooltip='PLLB output: 80-240 MHz.'),
        factors('pllbck', 'PLLBDIV2', 5, 1, 'mulb', 'PMC_MCKR.PLLBDIV2', 13, [(1, 0), (2, 1)]),
        mux('css', 'Core 0 clock source', 6, 0, 'PMC_MCKR.CSS', SAM4C_SRC),
        factors('hclk', 'Core 0 MCK (PRES)', 7, 0, 'css', 'PMC_MCKR.PRES', 4, PRES, max=120 * MHZ, consumer=True, tooltip='Core 0 and its buses: at most 120 MHz.'),
        mux('cpcss', 'Core 1 clock source', 8, 2, 'PMC_MCKR.CPCSS', [*[(i, l, f, n << 16) for i, l, f, n in SAM4C_SRC], ('mck', 'MCK', 'hclk', 4 << 16)]),
        span('cpmck', 'Core 1 CPMCK (CPPRES)', 9, 2, 'cpcss', 'PMC_MCKR.CPPRES', 20, 1, 16, 'div', offset=-1, max=120 * MHZ, consumer=True, tooltip='Core 1 and its buses: at most 120 MHz.'),
    ],
    settings=['CKGR_MOR.MOSCXTBY', 'CKGR_MOR.CFDEN', 'SUPC_MR.OSCBYPASS'],
    derive=[{'field': 'EEFC_FMR.FWS', 'cases': [{'when': f'f.hclk <= {top * MHZ} && f.cpmck <= 120000000', 'value': hexv(code << 8)} for code, top in enumerate([16, 33, 50, 67, 84, 100])],
             'default': hexv(6 << 8)}]))


# Parts with the clock system of an existing family.
add('microchip_pic32c', derived(SAM_X7, 'pic32cz_x70_sizes', 'PIC32CZ1038/5125 CA70/MC70 clock tree', 'PIC32CZ CA70/MC70 datasheet, PMC', ['^PIC32CZ(1038|5125)(CA|MC)70']))
LAN = derived(SAM_D5X, 'lan9255', 'LAN9255 clock tree', 'LAN9255 datasheet (SAM E53 clock system)', ['^LAN9255'])
# Shorter lists than SAM E5x (which is very slow to solve): the usual generator dividers, DPLL0 and XOSC0 only (DPLL1 and XOSC1
# are set in the register view), DPLL0 dividers up to 64 and multipliers up to 400.
LAN['nodes'] = [item for item in LAN['nodes'] if not item['id'].startswith(('dpll1', 'xosc1')) and not item['id'].endswith('1')
                or item['id'] in ('gclk1', 'gclk0src')]
for item in LAN['nodes']:
    if item['id'] in ('gclk0', 'gclk1', 'gclk2'):
        item['options'] = [o for o in item['options'] if o['id'] in ('1', '1_div1', '2', '3', '4', '6', '8', '12', '16', '24', '32', '48', '64')]
    elif 'range' in item:
        item['range'].update({'dfll_mul': {'min': 1400, 'max': 1500}, 'dpll0': {'max': 400}}.get(item['id'], {'max': 64}))
LAN_IDS = {item['id'] for item in LAN['nodes']} | {None}
for item in LAN['nodes']:
    if 'options' in item:
        item['options'] = [o for o in item['options'] if o.get('from') in LAN_IDS]
del LAN['inputs']['xosc1']
LAN['settings'].remove('XOSCCTRL1.XTALEN')
add('microchip_pic32c', LAN)
add('microchip_pic32c', derived(SAM_L21, 'wlr089', 'WLR089U0 clock tree', 'WLR089U0 datasheet (SAM R34 clock system)', ['^WLR089']))
add('microchip_sam', sysctrl_plain('samw25', 'SAMW25 module clock tree', 'SAM D21 datasheet DS40001882, SYSCTRL/GCLK/PM', ['^ATSAMW25'], [24]))

# PIC32CX-BZ modules and further packages. PIC32CX2051BZ66048 already matches the existing graph pic32cx_bz6.
add('microchip_pic32c', derived(PIC32CX_BZ2, 'wbz45', 'WBZ450/WBZ451 clock tree', PIC32CX_BZ2['source'], ['^WBZ45[01]']))
add('microchip_pic32c', derived(PIC32CX_BZ3, 'pic32cx_bz36_wbz35', 'PIC32CX-BZ36, WBZ35x and PIC32WM-BZ36 clock tree', PIC32CX_BZ3['source'],
                                ['^(PIC32CX5109BZ36|WBZ35[01]|PIC32WM_BZ36)']))
add('microchip_pic32c', derived(PIC32CX_BZ6, 'pic32wm_bz6', 'PIC32WM-BZ6 module clock tree', PIC32CX_BZ6['source'], ['^PIC32WM_BZ6[26]']))

# MEC17xx embedded controllers: PLL from the 32 kHz clock (internal silicon oscillator, started by the boot ROM), CPU divider.
def mec(graph_id, title, source, devices, pll, dividers, field='PROC_CLK_CTRL.DIV'):
    maximum = 48 if graph_id in ('mec170x', 'mec15xx', 'mec155x', 'cec17x2', 'cec1302') else 96
    add('microchip_pic32c', sam(graph_id, title, source, devices, 'cpu', {}, [
        pll,
        factors('cpu', f'CPU ({field.split(".")[0]})', 1, 0, 'pll', field, 0, [(n, n) for n in dividers], max=maximum * MHZ, consumer=True,
                tooltip=f'Processor clock: at most {maximum} MHz.')]))


mec('mec170x', 'MEC170x clock tree', 'MEC170x datasheet DS00002206D, PCR chapter', ['^MEC170[1345]'], fixed('pll', 'PLL 48 MHz', 0, 0, 48 * MHZ), (1, 3, 4, 16, 48))
mec('mec172x', 'MEC172x clock tree', 'MEC172x datasheet DS00003583A, PCR chapter', ['^MEC172[13457]N'],
    {'id': 'pll', 'label': 'PLL (TURBO_CLK)', 'kind': 'source', 'x': 0, 'y': 0,
     'options': [{'id': str(hz), 'label': f'PLL {hz} MHz', 'mul': hz * MHZ, 'set': {'TURBO_CLK.FAST_CLK': hexv(value)}} for hz, value in ((48, 0), (96, 4))]},
    (1, 2, 4, 16, 48))
mec('mec174x_175x', 'MEC174x/MEC175x clock tree', 'hal_microchip mec5 (Apache-2.0), PCR', ['^MEC17(43Q|5[379][BQ])'], fixed('pll', 'PLL 96 MHz', 0, 0, 96 * MHZ), (1, 2, 4, 16, 48))

# MEC15xx embedded controllers and CEC17xx security controllers: same clock system, the PLL output is fixed.
mec('mec15xx', 'MEC150x/MEC151x/MEC152x/MEC154x clock tree', 'Microchip MEC15xx_DFP 1.5.204 (ATDF), PCR', ['^MEC15(0[137]|15|2[137]|47)[HK]'], fixed('pll', 'PLL 48 MHz', 0, 0, 48 * MHZ), (1, 3, 4, 16, 48))
mec('mec155x', 'MEC155x clock tree', 'Microchip MEC15xx_DFP 1.5.204 (ATDF), PCR', ['^MEC1551K'], fixed('pll', 'PLL 48 MHz', 0, 0, 48 * MHZ), (1, 2, 4, 16, 48))
mec('cec17x2', 'CEC1702/CEC1712 clock tree', 'Microchip CEC_DFP 2.0.261 (ATDF), PCR', ['^CEC17(02$|12H)'], fixed('pll', 'PLL 48 MHz', 0, 0, 48 * MHZ), (1, 3, 4, 16, 48))
mec('cec173x', 'CEC1734/CEC1736 clock tree', 'Microchip CEC_DFP 2.0.261 (ATDF), PCR', ['^CEC173[46]'], fixed('pll', 'PLL 96 MHz', 0, 0, 96 * MHZ), (1, 2, 4, 16, 48))
# The same field in the mikroC and GCC & Clang definitions. Clock dividers of the datasheet: 1, 4, 16 and 48.
mec('cec1302', 'CEC1302 clock tree', 'CEC1302 datasheet DS00002022B, PCR chapter', ['^CEC1302$'], fixed('pll', 'Ring oscillator 48 MHz', 0, 0, 48 * MHZ), (1, 4, 16, 48),
    'PROC_CLK_CNTRL.Clock_Divide')

add('microchip_pic32c', sysctrl_plain('upd301', 'UPD301B/C clock tree', 'SAM D20 datasheet DS60001504, SYSCTRL/GCLK/PM', ['^UPD301[BC]'], [24]))

# --- next families ---


def main():
    failed = False
    for folder, item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"{folder}/{item["id"]}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
