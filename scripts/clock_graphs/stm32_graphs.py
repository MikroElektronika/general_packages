"""Write the STM32 clock graphs (clock_graphs/stm32/*.json).

Hand-written from the STM32 reference manuals and datasheets; no STM32CubeMX data is used.
Register values are absolute bit values (see clock_graphs/README.md). Only the system clock
path is described (oscillators, PLL, SYSCLK, AHB and APB prescalers); peripheral kernel clock
muxes stay in the register view.

Run:  python scripts/clock_graphs/stm32_graphs.py
"""

from graphlib import REPO_ROOT, check_graph, hexv, write_graph

MHZ = 1000000

# AHB (HPRE) and APB (PPRE) prescaler encodings, identical across the STM32 families here.
AHB = [(1, 0), (2, 8), (4, 9), (8, 10), (16, 11), (64, 12), (128, 13), (256, 14), (512, 15)]
APB = [(1, 0), (2, 4), (4, 5), (8, 6), (16, 7)]


def option_id(factor):
    return str(factor).replace('.', '_')


def en(field, on, off=0, auto='both'):
    return {'field': field, 'on': hexv(on), 'off': hexv(off), 'auto': auto}


def fixed(node_id, label, x, y, hz, enable=None, tooltip=None):
    node = {'id': node_id, 'label': label, 'kind': 'source', 'x': x, 'y': y,
            'options': [{'id': 'on', 'label': label, 'mul': hz}]}
    if enable:
        node['enable'] = enable
    if tooltip:
        node['tooltip'] = tooltip
    return node


def external(node_id, label, x, y, enable, tooltip=None):
    node = {'id': node_id, 'label': label, 'kind': 'source', 'x': x, 'y': y, 'input': node_id, 'enable': enable}
    if tooltip:
        node['tooltip'] = tooltip
    return node


def mux(node_id, label, x, y, field, choices, **extra):
    """choices: (option id, label, source node, absolute value)."""
    return {'id': node_id, 'label': label, 'kind': 'mux', 'x': x, 'y': y,
            'options': [{'id': oid, 'label': text, 'from': source, 'set': {field: hexv(value)}}
                        for oid, text, source, value in choices], **extra}


def factors(node_id, label, x, y, source, field, lsb, pairs, op='div', extra_set=None, **extra):
    """pairs: (factor, raw field value). A '/1.5' factor is written mul 2 div 3."""
    options = []
    for factor, raw in pairs:
        option = {'id': option_id(factor), 'label': f'{"/" if op == "div" else "x"}{factor}', 'from': source,
                  'set': {field: hexv(raw << lsb)}}
        if extra_set:
            option['set'].update(extra_set(factor, raw))
        if op == 'div':
            if factor == 1.5:
                option.update(mul=2, div=3)
            else:
                option['div'] = factor
        else:
            if factor == 6.5:
                option.update(mul=13, div=2)
            else:
                option['mul'] = factor
        options.append(option)
    return {'id': node_id, 'label': label, 'kind': 'divider' if op == 'div' else 'multiplier', 'x': x, 'y': y,
            'options': options, **extra}


def span(node_id, label, x, y, source, field, lsb, low, high, op, scale=1, offset=0, **extra):
    return {'id': node_id, 'label': label, 'kind': 'divider' if op == 'div' else 'multiplier', 'x': x, 'y': y,
            'range': {'from': source, 'op': op, 'min': low, 'max': high, 'field': field, 'lsb': lsb,
                      'scale': scale, 'offset': offset}, **extra}


def fixed_div(node_id, label, x, y, source, div):
    return {'id': node_id, 'label': label, 'kind': 'divider', 'x': x, 'y': y,
            'options': [{'id': option_id(div), 'label': f'/{div}', 'from': source, 'div': div}]}


def ahb(node_id, label, x, y, source, field, lsb, maximum, **extra):
    return factors(node_id, label, x, y, source, field, lsb, AHB, max=maximum, consumer=True, **extra)


def apb(node_id, label, x, y, source, field, lsb, maximum, **extra):
    return factors(node_id, label, x, y, source, field, lsb, APB, max=maximum, consumer=True, **extra)


def limit(*pairs):
    return {node: {'max': value} for node, value in pairs}


def graph(graph_id, title, source, devices, fosc, inputs, nodes, settings=(), constraints=(), variants=(), derive=()):
    result = {
        'schema': 1, 'id': graph_id, 'title': title, 'vendor': 'STMicroelectronics', 'source': source,
        'devices': list(devices), 'fosc': fosc, 'inputs': inputs, 'settings': list(settings), 'nodes': nodes,
    }
    if derive:
        result['derive'] = list(derive)
    if constraints:
        result['constraints'] = list(constraints)
    if variants:
        result['variants'] = list(variants)
    return result


def hse_input(low, high, default=8 * MHZ):
    return {'hse': {'label': 'HSE frequency', 'default': default, 'min': low, 'max': high}}


def rule(expr, message):
    return {'expr': expr, 'message': message}


# ---------------------------------------------------------------------------------------------

def f2_f4_f7(graph_id, title, source, devices, sys_max, apb1_max, apb2_max, vco_min, variants):
    """F2/F4/F7: HSI 16 MHz, HSE, one main PLL (M, N, P, Q)."""
    nodes = [
        fixed('hsi', 'HSI 16 MHz', 0, 0, 16 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 1, 1, 'RCC_PLLCFGR.PLLSRC', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1 << 22)]),
        span('pllm', '/M', 2, 1, 'pllsrc', 'RCC_PLLCFGR.PLLM', 0, 2, 63, 'div', min=950000, max=2100000,
             tooltip='VCO input: 0.95-2.1 MHz (2 MHz limits PLL jitter).'),
        span('plln', 'xN', 3, 1, 'pllm', 'RCC_PLLCFGR.PLLN', 6, 50, 432, 'mul', min=vco_min, max=432 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24), tooltip='VCO output frequency.'),
        factors('pllp', '/P', 4, 1, 'plln', 'RCC_PLLCFGR.PLLP', 16, [(2, 0), (4, 1), (6, 2), (8, 3)], max=sys_max),
        span('pllq', '/Q', 4, 3, 'plln', 'RCC_PLLCFGR.PLLQ', 24, 2, 15, 'div', max=48 * MHZ,
             tooltip='PLL48CK: USB OTG FS, SDIO and RNG need 48 MHz.'),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pllp', 2)],
            max=sys_max),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, sys_max),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 10, apb1_max),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 13, apb2_max),
    ]
    return graph(graph_id, title, source, devices, 'hclk', hse_input(4 * MHZ, 26 * MHZ), nodes,
                 settings=['RCC_CR.HSEBYP', 'SVRANGE.VRANGE'], variants=variants)


STM32F2 = f2_f4_f7('stm32f2', 'STM32F2 system clock tree', 'RM0033, DS6329', ['^STM32F2'],
                   120 * MHZ, 30 * MHZ, 60 * MHZ, 192 * MHZ, [])

STM32F4 = f2_f4_f7('stm32f4', 'STM32F4 system clock tree', 'RM0090, RM0368, RM0383, RM0390, RM0386, RM0401, RM0402, RM0430',
                   ['^STM32F4'], 180 * MHZ, 45 * MHZ, 90 * MHZ, 100 * MHZ, [
                       {'devices': ['^STM32F401'], 'limits': {**limit(('sysclk', 84 * MHZ), ('pllp', 84 * MHZ), ('hclk', 84 * MHZ),
                                                                      ('pclk1', 42 * MHZ), ('pclk2', 84 * MHZ)), 'plln': {'min': 192 * MHZ}}},
                       {'devices': ['^STM32F41[0-3]', '^STM32F423'],
                        'limits': limit(('sysclk', 100 * MHZ), ('pllp', 100 * MHZ), ('hclk', 100 * MHZ), ('pclk1', 50 * MHZ), ('pclk2', 100 * MHZ))},
                       {'devices': ['^STM32F4[01][57]'],
                        'limits': {**limit(('sysclk', 168 * MHZ), ('pllp', 168 * MHZ), ('hclk', 168 * MHZ), ('pclk1', 42 * MHZ), ('pclk2', 84 * MHZ)),
                                   'plln': {'min': 192 * MHZ}}},
                   ])

STM32F7 = f2_f4_f7('stm32f7', 'STM32F7 system clock tree', 'RM0385, RM0410, RM0431', ['^STM32F7'],
                   216 * MHZ, 54 * MHZ, 108 * MHZ, 100 * MHZ, [])


def f1_common_tail(pll_node, sys_max, apb1_max, adc_max):
    return [
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', pll_node, 2)],
            max=sys_max),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, sys_max),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, apb1_max),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, sys_max),
        factors('adcclk', 'ADC prescaler', 8, 1, 'pclk2', 'RCC_CFGR.ADCPRE', 14, [(2, 0), (4, 1), (6, 2), (8, 3)], max=adc_max),
    ]


PLL_MUL_2_16 = [(n, n - 2) for n in range(2, 17)]

STM32F1 = graph(
    'stm32f1', 'STM32F101/F102/F103 system clock tree', 'RM0008, DS5319', ['^STM32F10[123]'], 'hclk',
    hse_input(4 * MHZ, 16 * MHZ),
    [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
        fixed_div('hsi_div2', 'HSI/2', 1, 0, 'hsi', 2),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        factors('pllxtpre', 'HSE prescaler', 1, 2, 'hse', 'RCC_CFGR.PLLXTPRE', 17, [(1, 0), (2, 1)]),
        mux('pllsrc', 'PLL source', 2, 1, 'RCC_CFGR.PLLSRC', [('hsi2', 'HSI/2', 'hsi_div2', 0), ('hse', 'HSE', 'pllxtpre', 1 << 16)]),
        factors('pllmul', 'PLLMUL', 3, 1, 'pllsrc', 'RCC_CFGR.PLLMUL', 18, PLL_MUL_2_16, op='mul', max=72 * MHZ,
                enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('usbclk', 'USB prescaler', 4, 3, 'pllmul', 'RCC_CFGR.USBPRE', 22, [(1.5, 0), (1, 1)], max=48 * MHZ,
                tooltip='USB needs exactly 48 MHz.'),
        *f1_common_tail('pllmul', 72 * MHZ, 36 * MHZ, 14 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP'],
    constraints=[rule("sel.sysclk != 'pll' || f.pllmul >= 16000000", 'PLL output must be at least 16 MHz.')],
    variants=[
        {'devices': ['^STM32F101'], 'limits': limit(('sysclk', 36 * MHZ), ('pllmul', 36 * MHZ), ('hclk', 36 * MHZ), ('pclk2', 36 * MHZ))},
        {'devices': ['^STM32F102'], 'limits': limit(('sysclk', 48 * MHZ), ('pllmul', 48 * MHZ), ('hclk', 48 * MHZ), ('pclk2', 48 * MHZ),
                                                    ('pclk1', 24 * MHZ))},
    ])

STM32F100 = graph(
    'stm32f100', 'STM32F100 value line system clock tree', 'RM0041, DS6517', ['^STM32F100'], 'hclk',
    hse_input(4 * MHZ, 24 * MHZ),
    [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
        fixed_div('hsi_div2', 'HSI/2', 1, 0, 'hsi', 2),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        span('prediv1', 'PREDIV1', 1, 2, 'hse', 'RCC_CFGR2.PREDIV1', 0, 1, 16, 'div', offset=-1),
        mux('pllsrc', 'PLL source', 2, 1, 'RCC_CFGR.PLLSRC', [('hsi2', 'HSI/2', 'hsi_div2', 0), ('prediv1', 'PREDIV1', 'prediv1', 1 << 16)]),
        factors('pllmul', 'PLLMUL', 3, 1, 'pllsrc', 'RCC_CFGR.PLLMUL', 18, PLL_MUL_2_16, op='mul', min=16 * MHZ, max=24 * MHZ,
                enable=en('RCC_CR.PLLON', 1 << 24)),
        *f1_common_tail('pllmul', 24 * MHZ, 24 * MHZ, 12 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP'])

STM32F105_107 = graph(
    'stm32f105_107', 'STM32F105/F107 connectivity line system clock tree', 'RM0008, DS6014', ['^STM32F10[57]'], 'hclk',
    hse_input(3 * MHZ, 25 * MHZ, 25 * MHZ),
    [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
        fixed_div('hsi_div2', 'HSI/2', 2, 0, 'hsi', 2),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        span('prediv2', 'PREDIV2', 1, 4, 'hse', 'RCC_CFGR2.PREDIV2', 4, 1, 16, 'div', offset=-1, min=3 * MHZ, max=5 * MHZ,
             tooltip='PLL2 input: 3-5 MHz.'),
        factors('pll2mul', 'PLL2MUL', 2, 4, 'prediv2', 'RCC_CFGR2.PLL2MUL', 8,
                [(8, 6), (9, 7), (10, 8), (11, 9), (12, 10), (13, 11), (14, 12), (16, 14), (20, 15)], op='mul',
                min=40 * MHZ, max=74 * MHZ, enable=en('RCC_CR.PLL2ON', 1 << 26)),
        mux('prediv1src', 'PREDIV1 source', 1, 2, 'RCC_CFGR2.PREDIV1SRC', [('hse', 'HSE', 'hse', 0), ('pll2', 'PLL2', 'pll2mul', 1 << 16)]),
        span('prediv1', 'PREDIV1', 2, 2, 'prediv1src', 'RCC_CFGR2.PREDIV1', 0, 1, 16, 'div', offset=-1),
        mux('pllsrc', 'PLL source', 3, 1, 'RCC_CFGR.PLLSRC', [('hsi2', 'HSI/2', 'hsi_div2', 0), ('prediv1', 'PREDIV1', 'prediv1', 1 << 16)],
            min=3 * MHZ, max=12 * MHZ, tooltip='PLL input: 3-12 MHz.'),
        factors('pllmul', 'PLLMUL', 4, 1, 'pllsrc', 'RCC_CFGR.PLLMUL', 18,
                [(4, 2), (5, 3), (6, 4), (6.5, 13), (7, 5), (8, 6), (9, 7)], op='mul', min=18 * MHZ, max=72 * MHZ,
                enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('otgfsclk', 'USB OTG prescaler', 5, 3, 'pllmul', 'RCC_CFGR.OTGFSPRE', 22, [(1.5, 0), (1, 1)], max=48 * MHZ,
                tooltip='USB OTG FS needs exactly 48 MHz.'),
        *f1_common_tail('pllmul', 72 * MHZ, 36 * MHZ, 14 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP'])


def predivided(source_field, choices, sys_max, apb1_max, prediv_field, pllxtpre=False, hsi48=False, pll_min=16 * MHZ):
    """F0/F3: PLLSRC chooses HSI/2 (no PREDIV) or a source divided by PREDIV."""
    mirror = (lambda factor, raw: {'RCC_CFGR.PLLXTPRE': hexv((raw & 1) << 17)}) if pllxtpre else None
    nodes = [
        fixed('hsi', 'HSI 8 MHz', 0, 0, 8 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
        fixed_div('hsi_div2', 'HSI/2', 1, 0, 'hsi', 2),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
    ]
    if hsi48:
        nodes.append(fixed('hsi48', 'HSI48 48 MHz', 0, 4, 48 * MHZ, en('RCC_CR2.HSI48ON', 1 << 16)))
    nodes += [
        mux('pllsrc', 'PLL source', 2, 1, source_field, choices),
        factors('prediv', 'PREDIV', 3, 1, 'pllsrc', prediv_field, 0, [(n, n - 1) for n in range(1, 17)], extra_set=mirror,
                bypass="sel.pllsrc == 'hsi2'", tooltip='Not used with HSI/2.'),
        factors('pllmul', 'PLLMUL', 4, 1, 'prediv', 'RCC_CFGR.PLLMUL', 18, PLL_MUL_2_16, op='mul', min=pll_min, max=sys_max,
                enable=en('RCC_CR.PLLON', 1 << 24)),
    ]
    sys_choices = [('hsi', 'HSI', 'hsi', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLL', 'pllmul', 2)]
    if hsi48:
        sys_choices.append(('hsi48', 'HSI48', 'hsi48', 3))
    nodes.append(mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', sys_choices, max=sys_max))
    nodes.append(ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, sys_max))
    return nodes


STM32F0 = graph(
    'stm32f0', 'STM32F0 system clock tree', 'RM0360, RM0091, DS9773', ['^STM32F0'], 'hclk',
    hse_input(4 * MHZ, 32 * MHZ),
    [
        *predivided('RCC_CFGR.PLLSRC', [('hsi2', 'HSI/2', 'hsi_div2', 0), ('hsi', 'HSI', 'hsi', 1 << 15),
                                        ('hse', 'HSE', 'hse', 2 << 15), ('hsi48', 'HSI48', 'hsi48', 3 << 15)],
                    48 * MHZ, 48 * MHZ, 'RCC_CFGR2.PREDIV', hsi48=True),
        apb('pclk', 'PCLK (APB)', 7, 0, 'hclk', 'RCC_CFGR.PPRE', 8, 48 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP'],
    constraints=[rule("sel.sysclk != 'pll' || (f.prediv >= 1000000 && f.prediv <= 24000000)", 'PLL input must be 1-24 MHz.')])

STM32F3 = graph(
    'stm32f3', 'STM32F3 system clock tree', 'RM0316, RM0313, RM0364, RM0365, RM0366', ['^STM32F3'], 'hclk',
    hse_input(4 * MHZ, 32 * MHZ),
    [
        *predivided('RCC_CFGR.PLLSRC', [('hsi2', 'HSI/2', 'hsi_div2', 0), ('hsi', 'HSI', 'hsi', 1 << 15), ('hse', 'HSE', 'hse', 2 << 15)],
                    72 * MHZ, 36 * MHZ, 'RCC_CFGR2.PREDIV|RCC_CFGR2.PREDIV1', pllxtpre=True),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 36 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 72 * MHZ),
        factors('usbclk', 'USB prescaler', 5, 3, 'pllmul', 'RCC_CFGR.USBPRE', 22, [(1.5, 0), (1, 1)], max=48 * MHZ,
                tooltip='USB needs exactly 48 MHz.'),
    ],
    settings=['RCC_CR.HSEBYP'],
    constraints=[rule("sel.sysclk != 'pll' || (f.prediv >= 1000000 && f.prediv <= 24000000)", 'PLL input must be 1-24 MHz.')])


HSIDIV = [(1 << n, n) for n in range(8)]

def c0(graph_id, title, devices, sysdiv=False, usb48=False):
    """C011/C031: SYSCLK straight from the switch. C051/C071/C091/C092 add SYSDIV (and HSIUSB48 on C071)."""
    sw = [('hsisys', 'HSISYS', 'hsisys', 0), ('hse', 'HSE', 'hse', 1)]
    if usb48:
        sw.append(('hsiusb48', 'HSIUSB48', 'hsiusb48', 2))
    sw += [('lsi', 'LSI', 'lsi', 3), ('lse', 'LSE', 'lse', 4)]
    nodes = [
        fixed('hsi48', 'HSI48 48 MHz', 0, 0, 48 * MHZ, en('RCC_CR.HSION', 1 << 8, auto='on')),
        factors('hsisys', 'HSIDIV', 1, 0, 'hsi48', 'RCC_CR.HSIDIV', 11, HSIDIV),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        fixed('lsi', 'LSI 32 kHz', 0, 3, 32000, en('RCC_CSR2.LSION', 1)),
        fixed('lse', 'LSE 32.768 kHz', 0, 4, 32768, en('RCC_CSR1.LSEON', 1)),
    ]
    if usb48:
        nodes.append(fixed('hsiusb48', 'HSIUSB48 48 MHz', 0, 1, 48 * MHZ, en('RCC_CR.HSIUSB48ON', 1 << 22)))
    if sysdiv:
        nodes += [mux('sysmux', 'SW', 2, 0, 'RCC_CFGR.SW', sw),
                  factors('sysclk', 'SYSCLK (SYSDIV)', 3, 0, 'sysmux', 'RCC_CR.SYSDIV', 2, [(n, n - 1) for n in range(1, 9)],
                          max=48 * MHZ)]
    else:
        nodes.append(mux('sysclk', 'SYSCLK', 2, 0, 'RCC_CFGR.SW', sw, max=48 * MHZ))
    nodes += [ahb('hclk', 'HCLK (AHB)', 4, 0, 'sysclk', 'RCC_CFGR.HPRE', 8, 48 * MHZ),
              apb('pclk', 'PCLK (APB)', 5, 0, 'hclk', 'RCC_CFGR.PPRE', 12, 48 * MHZ)]
    return graph(graph_id, title, 'RM0490, DS13866, DS14593', devices, 'hclk', hse_input(4 * MHZ, 48 * MHZ), nodes,
                 settings=['RCC_CR.HSEBYP'])


STM32C0 = c0('stm32c0', 'STM32C011/C031 system clock tree', ['^STM32C0[13]'])
STM32C0X1 = c0('stm32c0x1', 'STM32C051/C091/C092 system clock tree', ['^STM32C0(51|9[12])'], sysdiv=True)
STM32C071 = c0('stm32c071', 'STM32C071 system clock tree', ['^STM32C071'], sysdiv=True, usb48=True)

STM32G0 = graph(
    'stm32g0', 'STM32G0 system clock tree', 'RM0444, RM0454', ['^STM32G0'], 'hclk', hse_input(4 * MHZ, 48 * MHZ),
    [
        fixed('hsi16', 'HSI16 16 MHz', 0, 0, 16 * MHZ, en('RCC_CR.HSION', 1 << 8, auto='on')),
        factors('hsisys', 'HSIDIV', 1, 0, 'hsi16', 'RCC_CR.HSIDIV', 11, HSIDIV),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        fixed('lsi', 'LSI 32 kHz', 0, 4, 32000, en('RCC_CSR.LSION', 1)),
        fixed('lse', 'LSE 32.768 kHz', 0, 5, 32768, en('RCC_BDCR.LSEON', 1)),
        mux('pllsrc', 'PLL source', 1, 2, 'RCC_PLLSYSCFGR.PLLSRC|RCC_PLLCFGR.PLLSRC', [('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE', 'hse', 3)]),
        factors('pllm', '/M', 2, 2, 'pllsrc', 'RCC_PLLSYSCFGR.PLLM|RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 9)], min=2660000, max=16 * MHZ,
                tooltip='VCO input: 2.66-16 MHz.'),
        span('plln', 'xN', 3, 2, 'pllm', 'RCC_PLLSYSCFGR.PLLN|RCC_PLLCFGR.PLLN', 8, 8, 86, 'mul', min=64 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('pllr', '/R', 4, 2, 'plln', 'RCC_PLLSYSCFGR.PLLR|RCC_PLLCFGR.PLLR', 29, [(n, n - 1) for n in range(2, 9)], max=64 * MHZ,
                enable=en('RCC_PLLSYSCFGR.PLLREN|RCC_PLLCFGR.PLLREN', 1 << 28)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('hsisys', 'HSISYS', 'hsisys', 0), ('hse', 'HSE', 'hse', 1), ('pll', 'PLLRCLK', 'pllr', 2),
                                                     ('lsi', 'LSI', 'lsi', 3), ('lse', 'LSE', 'lse', 4)], max=64 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 8, 64 * MHZ),
        apb('pclk', 'PCLK (APB)', 7, 0, 'hclk', 'RCC_CFGR.PPRE', 12, 64 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_CR1.VCORE'],
    constraints=[rule('reg("PWR_CR1.VCORE") != 0x400 || f.sysclk <= 16000000', 'Voltage range 2 limits SYSCLK to 16 MHz.')])

STM32G4 = graph(
    'stm32g4', 'STM32G4 system clock tree', 'RM0440, DS12288', ['^STM32G4'], 'hclk', hse_input(4 * MHZ, 48 * MHZ),
    [
        fixed('hsi16', 'HSI16 16 MHz', 0, 0, 16 * MHZ, en('RCC_CR.HSION', 1 << 8, auto='on')),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 1, 1, 'RCC_PLLCFGR.PLLSRC', [('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE', 'hse', 3)]),
        factors('pllm', '/M', 2, 1, 'pllsrc', 'RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 17)], min=2660000, max=16 * MHZ,
                tooltip='VCO input: 2.66-16 MHz.'),
        span('plln', 'xN', 3, 1, 'pllm', 'RCC_PLLCFGR.PLLN', 8, 8, 127, 'mul', min=96 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('pllr', '/R', 4, 1, 'plln', 'RCC_PLLCFGR.PLLR', 25, [(2, 0), (4, 1), (6, 2), (8, 3)], max=170 * MHZ,
                enable=en('RCC_PLLCFGR.PLLREN', 1 << 24)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE', 'hse', 2), ('pll', 'PLL', 'pllr', 3)],
            max=170 * MHZ, tooltip='Above 150 MHz the core runs in range 1 boost mode.'),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, 170 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 170 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 170 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP'])

MSI_RANGES = [100000, 200000, 400000, 800000, 1 * MHZ, 2 * MHZ, 4 * MHZ, 8 * MHZ, 16 * MHZ, 24 * MHZ, 32 * MHZ, 48 * MHZ]


def msi_label(hz):
    return f'MSI {hz // 1000} kHz' if hz < MHZ else f'MSI {hz // MHZ} MHz'


STM32L4 = graph(
    'stm32l4', 'STM32L4/L4+ system clock tree', 'RM0394, RM0351, RM0432', ['^STM32L4'], 'hclk', hse_input(4 * MHZ, 48 * MHZ),
    [
        {'id': 'msi', 'label': 'MSI', 'kind': 'source', 'x': 0, 'y': 0, 'enable': en('RCC_CR.MSION', 1, auto='on'),
         'options': [{'id': str(index), 'label': msi_label(hz), 'mul': hz,
                      'set': {'RCC_CR.MSIRANGE': hexv(index << 4), 'RCC_CR.MSIRGSEL': hexv(1 << 3)}}
                     for index, hz in enumerate(MSI_RANGES)]},
        fixed('hsi16', 'HSI16 16 MHz', 0, 2, 16 * MHZ, en('RCC_CR.HSION', 1 << 8)),
        external('hse', 'HSE', 0, 3, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 1, 2, 'RCC_PLLCFGR.PLLSRC', [('msi', 'MSI', 'msi', 1), ('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE', 'hse', 3)]),
        factors('pllm', '/M', 2, 2, 'pllsrc', 'RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 17)], min=4 * MHZ, max=16 * MHZ,
                tooltip='VCO input: 4-16 MHz (2.66-16 MHz on L4+).'),
        span('plln', 'xN', 3, 2, 'pllm', 'RCC_PLLCFGR.PLLN', 8, 8, 127, 'mul', min=64 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('pllr', '/R', 4, 2, 'plln', 'RCC_PLLCFGR.PLLR', 25, [(2, 0), (4, 1), (6, 2), (8, 3)], max=80 * MHZ,
                enable=en('RCC_PLLCFGR.PLLREN', 1 << 24)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('msi', 'MSI', 'msi', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll', 'PLL', 'pllr', 3)], max=80 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, 80 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 80 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 80 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_CR1.VCORE'],
    constraints=[rule('reg("PWR_CR1.VCORE") != 0x400 || f.sysclk <= 26000000', 'Voltage range 2 limits SYSCLK to 26 MHz.')],
    variants=[{'devices': ['^STM32L4[RSPQ]'],
               'limits': {**limit(('pllr', 120 * MHZ), ('sysclk', 120 * MHZ), ('hclk', 120 * MHZ), ('pclk1', 120 * MHZ), ('pclk2', 120 * MHZ)),
                          'pllm': {'min': 2660000}}}])


def l0_l1(graph_id, title, source, devices, hsi_enable, hsi_divider, hse_max, vcore_field, vcore_limits):
    nodes = [
        fixed('msi', 'MSI 2.097 MHz', 0, 0, 2097000, en('RCC_CR.MSION', 1 << 8, auto='on'),
              tooltip='MSI range 5 (reset value); other MSI ranges are set in RCC_ICSCR.'),
        fixed('hsi16', 'HSI16 16 MHz', 0, 1, 16 * MHZ, hsi_enable),
    ]
    hsi_out = 'hsi16'
    if hsi_divider:
        nodes.append({'id': 'hsi16div', 'label': 'HSI16 divider', 'kind': 'divider', 'x': 1, 'y': 1,
                      'options': [{'id': '1', 'label': '/1', 'from': 'hsi16', 'set': {'RCC_CR.HSI16DIVEN': hexv(0)}},
                                  {'id': '4', 'label': '/4', 'from': 'hsi16', 'div': 4, 'set': {'RCC_CR.HSI16DIVEN': hexv(1 << 3)}}]})
        hsi_out = 'hsi16div'
    nodes += [
        external('hse', 'HSE', 0, 3, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 2, 2, 'RCC_CFGR.PLLSRC', [('hsi16', 'HSI16', hsi_out, 0), ('hse', 'HSE', 'hse', 1 << 16)],
            min=2 * MHZ, max=24 * MHZ, tooltip='PLL input: 2-24 MHz.'),
        factors('pllmul', 'PLLMUL', 3, 2, 'pllsrc', 'RCC_CFGR.PLLMUL', 18,
                [(3, 0), (4, 1), (6, 2), (8, 3), (12, 4), (16, 5), (24, 6), (32, 7), (48, 8)], op='mul', max=96 * MHZ,
                enable=en('RCC_CR.PLLON', 1 << 24), tooltip='PLLVCO: at most 96 MHz (48 MHz in range 2, 24 MHz in range 3).'),
        factors('plldiv', 'PLLDIV', 4, 2, 'pllmul', 'RCC_CFGR.PLLDIV', 22, [(2, 1), (3, 2), (4, 3)], max=32 * MHZ),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('msi', 'MSI', 'msi', 0), ('hsi16', 'HSI16', hsi_out, 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll', 'PLL', 'plldiv', 3)], max=32 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, 32 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 32 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 32 * MHZ),
    ]
    constraints = []
    for value, sys_max, vco_max, name in vcore_limits:
        constraints.append(rule(f'reg("{vcore_field}") != {value} || (f.sysclk <= {sys_max} && (sel.sysclk != \'pll\' || f.pllmul <= {vco_max}))',
                                f'{name} limits SYSCLK to {sys_max / MHZ:g} MHz and PLLVCO to {vco_max / MHZ:g} MHz.'))
    return graph(graph_id, title, source, devices, 'hclk', hse_input(1 * MHZ, hse_max), nodes,
                 settings=['RCC_CR.HSEBYP', vcore_field], constraints=constraints)


STM32L0 = l0_l1('stm32l0', 'STM32L0 system clock tree', 'RM0451, RM0377, RM0367, RM0376', ['^STM32L0'],
                en('RCC_CR.HSI16ON', 1), True, 32 * MHZ, 'PWR_CR.VCORE',
                [(0x1000, 16 * MHZ, 48 * MHZ, 'Range 2 (1.5 V)'), (0x1800, 4200000, 24 * MHZ, 'Range 3 (1.2 V)')])

STM32L1 = l0_l1('stm32l1', 'STM32L1 system clock tree', 'RM0038', ['^STM32L1'],
                en('RCC_CR.HSION', 1), False, 24 * MHZ, 'SVCORE.VCORE',
                [(1, 16 * MHZ, 48 * MHZ, 'Range 2 (1.5 V)'), (0, 4200000, 24 * MHZ, 'Range 3 (1.2 V)')])

DIVP1 = [(n, n - 1) for n in range(2, 129, 2)]

STM32H7 = graph(
    'stm32h7', 'STM32H72x/H73x/H742/H743/H750/H753 system clock tree', 'RM0433, RM0468, DS12110, DS13313', ['^STM32H7([23]|4[23]|5[03])'], 'sysclk',
    hse_input(4 * MHZ, 48 * MHZ, 25 * MHZ),
    [
        fixed('hsi', 'HSI 64 MHz', 0, 0, 64 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
        factors('hsidiv', 'HSIDIV', 1, 0, 'hsi', 'RCC_CR.HSIDIV', 3, [(1, 0), (2, 1), (4, 2), (8, 3)]),
        fixed('csi', 'CSI 4 MHz', 0, 1, 4 * MHZ, en('RCC_CR.CSION', 1 << 7)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 2, 1, 'RCC_PLLCKSELR.PLLSRC', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2)]),
        span('divm1', '/M1', 3, 1, 'pllsrc', 'RCC_PLLCKSELR.DIVM1', 4, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL1 input: 1-16 MHz. PLL1RGE and PLL1VCOSEL follow it automatically.'),
        span('divn1', 'xN1', 4, 1, 'divm1', 'RCC_PLL1DIVR.DIVN1', 0, 4, 512, 'mul', offset=-1, min=150 * MHZ, max=960 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        factors('divp1', '/P1', 5, 1, 'divn1', 'RCC_PLL1DIVR.DIVP1', 9, DIVP1, max=480 * MHZ, enable=en('RCC_PLLCFGR.DIVP1EN', 1 << 16)),
        mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll1', 'PLL1 P', 'divp1', 3)], max=480 * MHZ),
        ahb('cpuclk', 'CPU clock (D1CPRE)', 7, 0, 'sysclk', 'RCC_D1CFGR.D1CPRE', 8, 480 * MHZ),
        ahb('hclk', 'HCLK (HPRE)', 8, 0, 'cpuclk', 'RCC_D1CFGR.HPRE', 0, 240 * MHZ),
        apb('pclk3', 'PCLK3 (D1PPRE)', 9, 0, 'hclk', 'RCC_D1CFGR.D1PPRE', 4, 120 * MHZ),
        apb('pclk1', 'PCLK1 (D2PPRE1)', 9, 1, 'hclk', 'RCC_D2CFGR.D2PPRE1', 4, 120 * MHZ),
        apb('pclk2', 'PCLK2 (D2PPRE2)', 9, 2, 'hclk', 'RCC_D2CFGR.D2PPRE2', 8, 120 * MHZ),
        apb('pclk4', 'PCLK4 (D3PPRE)', 9, 3, 'hclk', 'RCC_D3CFGR.D3PPRE', 4, 120 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_D3CR.VRANGE'],
    derive=[
        {'field': 'RCC_PLLCFGR.PLL1RGE', 'cases': [{'when': 'f.divm1 < 2000000', 'value': hexv(0)},
                                                   {'when': 'f.divm1 < 4000000', 'value': hexv(1 << 2)},
                                                   {'when': 'f.divm1 < 8000000', 'value': hexv(2 << 2)}],
         'default': hexv(3 << 2)},
        {'field': 'RCC_PLLCFGR.PLL1VCOSEL', 'cases': [{'when': 'f.divm1 < 2000000', 'value': hexv(1 << 1)}], 'default': hexv(0)},
    ],
    constraints=[
        rule("sel.sysclk != 'pll1' || f.divm1 < 2000000 || f.divn1 >= 192000000",
             'Wide VCO range (PLL1 input >= 2 MHz) needs 192-960 MHz.'),
        rule("sel.sysclk != 'pll1' || f.divm1 >= 2000000 || f.divn1 <= 420000000",
             'Medium VCO range (PLL1 input < 2 MHz) needs 150-420 MHz.'),
        rule('reg("PWR_D3CR.VRANGE") != 0xC000 || (f.cpuclk <= 400000000 && f.hclk <= 200000000 && f.pclk1 <= 100000000 && f.pclk2 <= 100000000 && f.pclk3 <= 100000000 && f.pclk4 <= 100000000)',
             'VOS1 limits the CPU to 400 MHz, HCLK to 200 MHz and the APB clocks to 100 MHz.'),
        rule('reg("PWR_D3CR.VRANGE") != 0x8000 || (f.cpuclk <= 300000000 && f.hclk <= 150000000 && f.pclk1 <= 75000000 && f.pclk2 <= 75000000 && f.pclk3 <= 75000000 && f.pclk4 <= 75000000)',
             'VOS2 limits the CPU to 300 MHz, HCLK to 150 MHz and the APB clocks to 75 MHz.'),
        rule('reg("PWR_D3CR.VRANGE") != 0x4000 || (f.cpuclk <= 200000000 && f.hclk <= 100000000 && f.pclk1 <= 50000000 && f.pclk2 <= 50000000 && f.pclk3 <= 50000000 && f.pclk4 <= 50000000)',
             'VOS3 limits the CPU to 200 MHz, HCLK to 100 MHz and the APB clocks to 50 MHz.'),
    ],
    variants=[{'devices': ['^STM32H7[23]'],
               'limits': limit(('divp1', 520 * MHZ), ('sysclk', 520 * MHZ), ('cpuclk', 520 * MHZ), ('hclk', 275 * MHZ),
                               ('pclk3', 137500000), ('pclk1', 137500000), ('pclk2', 137500000), ('pclk4', 137500000))}])

# ---------------------------------------------------------------------------------------------
# MSI/HSI16 families with one PLL: U0, WL, L5 (MSI at its reset range: 4 MHz).
def lsx(lsi_field, lsi_on, y=4):
    return [fixed('lsi', 'LSI 32 kHz', 0, y, 32000, en(lsi_field, lsi_on)),
            fixed('lse', 'LSE 32.768 kHz', 0, y + 1, 32768, en('RCC_BDCR.LSEON', 1))]


STM32U0 = graph(
    'stm32u0', 'STM32U0 system clock tree', 'RM0503, DS14581', ['^STM32U0'], 'hclk', hse_input(4 * MHZ, 48 * MHZ),
    [
        fixed('msi', 'MSI 4 MHz', 0, 0, 4 * MHZ, en('RCC_CR.MSION', 1), tooltip='MSI at its reset range (4 MHz).'),
        fixed('hsi16', 'HSI16 16 MHz', 0, 1, 16 * MHZ, en('RCC_CR.HSION', 1 << 8)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        *lsx('RCC_CSR.LSION', 1),
        mux('pllsrc', 'PLL source', 1, 2, 'RCC_PLLCFGR.PLLSRC', [('msi', 'MSI', 'msi', 1), ('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE', 'hse', 3)]),
        factors('pllm', '/M', 2, 2, 'pllsrc', 'RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 9)], min=4 * MHZ, max=16 * MHZ,
                tooltip='VCO input: 4-16 MHz.'),
        span('plln', 'xN', 3, 2, 'pllm', 'RCC_PLLCFGR.PLLN', 8, 4, 127, 'mul', min=96 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('pllr', '/R', 4, 2, 'plln', 'RCC_PLLCFGR.PLLR', 29, [(n, n - 1) for n in range(2, 9)], max=56 * MHZ,
                enable=en('RCC_PLLCFGR.PLLREN', 1 << 28)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('msi', 'MSI', 'msi', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll', 'PLLRCLK', 'pllr', 3), ('lsi', 'LSI', 'lsi', 4), ('lse', 'LSE', 'lse', 5)], max=56 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 8, 56 * MHZ),
        apb('pclk', 'PCLK (APB)', 7, 0, 'hclk', 'RCC_CFGR.PPRE', 12, 56 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_CR1.VOS'],
    constraints=[rule('reg("PWR_CR1.VOS") != 0x400 || f.sysclk <= 16000000', 'Range 2 limits SYSCLK to 16 MHz.')])

STM32WL = graph(
    'stm32wl', 'STM32WLE/WL5x system clock tree (CPU1)', 'RM0461, RM0453, DS13105, DS13293', ['^STM32WL[E5]'], 'hclk', {},
    [
        fixed('msi', 'MSI 4 MHz', 0, 0, 4 * MHZ, en('RCC_CR.MSION', 1), tooltip='MSI at its reset range (4 MHz).'),
        fixed('hsi16', 'HSI16 16 MHz', 0, 1, 16 * MHZ, en('RCC_CR.HSION', 1 << 8)),
        fixed('hse', 'HSE32 32 MHz', 0, 2, 32 * MHZ, en('RCC_CR.HSEON', 1 << 16), tooltip='32 MHz crystal or TCXO (HSEBYPPWR).'),
        factors('hsesys', 'HSEPRE', 1, 3, 'hse', 'RCC_CR.HSEPRE', 20, [(1, 0), (2, 1)]),
        *lsx('RCC_CSR.LSION', 1, 5),
        mux('pllsrc', 'PLL source', 1, 1, 'RCC_PLLCFGR.PLLSRC', [('msi', 'MSI', 'msi', 1), ('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE32', 'hse', 3)]),
        factors('pllm', '/M', 2, 1, 'pllsrc', 'RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 9)], min=2660000, max=16 * MHZ,
                tooltip='VCO input: 2.66-16 MHz.'),
        span('plln', 'xN', 3, 1, 'pllm', 'RCC_PLLCFGR.PLLN', 8, 6, 127, 'mul', min=96 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('pllr', '/R', 4, 1, 'plln', 'RCC_PLLCFGR.PLLR', 29, [(n, n - 1) for n in range(2, 9)], max=48 * MHZ,
                enable=en('RCC_PLLCFGR.PLLREN', 1 << 28)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('msi', 'MSI', 'msi', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE32', 'hsesys', 2),
                                                     ('pll', 'PLLRCLK', 'pllr', 3)], max=48 * MHZ),
        ahb('hclk', 'HCLK1 (CPU)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, 48 * MHZ),
        ahb('hclk3', 'HCLK3 (shared AHB, flash)', 6, 1, 'sysclk', 'RCC_EXTCFGR.SHDHPRE', 0, 48 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 48 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 48 * MHZ),
    ],
    settings=['RCC_CR.HSEBYPPWR', 'PWR_CR1.VOS'],
    constraints=[rule('reg("PWR_CR1.VOS") != 0x400 || f.sysclk <= 16000000', 'Range 2 limits SYSCLK to 16 MHz.')])

# STM32WB AHB prescalers also have /3, /5, /6, /10 and /32.
AHB_WB = [(1, 0), (2, 8), (3, 1), (4, 9), (5, 2), (6, 5), (8, 10), (10, 6), (16, 11), (32, 7), (64, 12), (128, 13), (256, 14), (512, 15)]


def stm32wb(graph_id, title, devices, has_vos):
    """STM32WB, CPU1. Only WB35/WB55/WB5M have a voltage scaling range to choose."""
    return graph(
        graph_id, title, 'RM0434, RM0471, RM0473, RM0478', devices, 'hclk', {},
        [
            fixed('msi', 'MSI 4 MHz', 0, 0, 4 * MHZ, en('RCC_CR.MSION', 1), tooltip='MSI at its reset range (4 MHz).'),
            fixed('hsi16', 'HSI16 16 MHz', 0, 1, 16 * MHZ, en('RCC_CR.HSION', 1 << 8)),
            fixed('hse', 'HSE32 32 MHz', 0, 2, 32 * MHZ, en('RCC_CR.HSEON', 1 << 16), tooltip='32 MHz crystal, also used by the radio.'),
            factors('hsesys', 'HSEPRE', 1, 2, 'hse', 'RCC_CR.HSEPRE', 20, [(1, 0), (2, 1)]),
            *lsx('RCC_CSR.LSI1ON', 1, 5),
            mux('pllsrc', 'PLL source', 2, 1, 'RCC_PLLCFGR.PLLSRC', [('msi', 'MSI', 'msi', 1), ('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE32', 'hsesys', 3)]),
            factors('pllm', '/M', 3, 1, 'pllsrc', 'RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 9)], min=2660000, max=16 * MHZ,
                    tooltip='VCO input: 2.66-16 MHz.'),
            span('plln', 'xN', 4, 1, 'pllm', 'RCC_PLLCFGR.PLLN', 8, 6, 127, 'mul', min=96 * MHZ, max=344 * MHZ,
                 enable=en('RCC_CR.PLLON', 1 << 24)),
            factors('pllr', '/R', 5, 1, 'plln', 'RCC_PLLCFGR.PLLR', 29, [(n, n - 1) for n in range(2, 9)], max=64 * MHZ,
                    enable=en('RCC_PLLCFGR.PLLREN', 1 << 28)),
            mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR.SW', [('msi', 'MSI', 'msi', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE32', 'hsesys', 2),
                                                         ('pll', 'PLLRCLK', 'pllr', 3)], max=64 * MHZ),
            factors('hclk', 'HCLK1 (CPU1)', 7, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, AHB_WB, max=64 * MHZ, consumer=True),
            factors('hclk2', 'HCLK2 (CPU2)', 7, 2, 'sysclk', 'RCC_EXTCFGR.C2HPRE', 4, AHB_WB, max=32 * MHZ, consumer=True,
                    tooltip='CPU2 and its AHB run at 32 MHz at most.'),
            factors('hclk4', 'HCLK4 (shared AHB, flash)', 7, 3, 'sysclk', 'RCC_EXTCFGR.SHDHPRE', 0, AHB_WB, max=64 * MHZ, consumer=True),
            apb('pclk1', 'PCLK1 (APB1)', 8, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 64 * MHZ),
            apb('pclk2', 'PCLK2 (APB2)', 8, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 64 * MHZ),
        ],
        settings=['PWR_CR1.VOS'] if has_vos else [],
        constraints=[rule('reg("PWR_CR1.VOS") != 0x400 || f.sysclk <= 16000000', 'Range 2 limits SYSCLK to 16 MHz.')] if has_vos else [])


STM32WB = stm32wb('stm32wb', 'STM32WB35/WB55/WB5M system clock tree (CPU1)', ['^STM32WB(35|55|5M)'], True)
STM32WB_VALUE = stm32wb('stm32wb_value', 'STM32WB10/WB15/WB1M/WB30/WB50 system clock tree (CPU1)', ['^STM32WB(10|15|1M|30|50)'], False)

STM32L5 = graph(
    'stm32l5', 'STM32L5 system clock tree', 'RM0438, DS12736', ['^STM32L5'], 'hclk', hse_input(4 * MHZ, 48 * MHZ),
    [
        fixed('msi', 'MSI 4 MHz', 0, 0, 4 * MHZ, en('RCC_CR.MSION', 1), tooltip='MSI at its reset range (4 MHz).'),
        fixed('hsi16', 'HSI16 16 MHz', 0, 1, 16 * MHZ, en('RCC_CR.HSION', 1 << 8)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        *lsx('RCC_CSR.LSION', 1),
        mux('pllsrc', 'PLL source', 1, 2, 'RCC_PLLCFGR.PLLSRC', [('msi', 'MSI', 'msi', 1), ('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE', 'hse', 3)]),
        factors('pllm', '/M', 2, 2, 'pllsrc', 'RCC_PLLCFGR.PLLM', 4, [(n, n - 1) for n in range(1, 17)], min=4 * MHZ, max=16 * MHZ,
                tooltip='VCO input: 4-16 MHz.'),
        span('plln', 'xN', 3, 2, 'pllm', 'RCC_PLLCFGR.PLLN', 8, 8, 86, 'mul', min=64 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLLON', 1 << 24)),
        factors('pllr', '/R', 4, 2, 'plln', 'RCC_PLLCFGR.PLLR', 25, [(2, 0), (4, 1), (6, 2), (8, 3)], max=110 * MHZ,
                enable=en('RCC_PLLCFGR.PLLREN', 1 << 24)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR.SW', [('msi', 'MSI', 'msi', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll', 'PLL', 'pllr', 3)], max=110 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR.HPRE', 4, 110 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR.PPRE1', 8, 110 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR.PPRE2', 11, 110 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_CR1.VOS'],
    constraints=[rule('reg("PWR_CR1.VOS") != 0x200 || f.sysclk <= 80000000', 'Range 1 limits SYSCLK to 80 MHz.'),
                 rule('reg("PWR_CR1.VOS") != 0x400 || f.sysclk <= 26000000', 'Range 2 limits SYSCLK to 26 MHz.')])

STM32U5 = graph(
    'stm32u5', 'STM32U5 system clock tree', 'RM0456', ['^STM32U5'], 'hclk', hse_input(4 * MHZ, 50 * MHZ, 16 * MHZ),
    [
        fixed('msis', 'MSIS 4 MHz', 0, 0, 4 * MHZ, en('RCC_CR.MSISON', 1), tooltip='MSIS at its reset range (4 MHz).'),
        fixed('hsi16', 'HSI16 16 MHz', 0, 1, 16 * MHZ, en('RCC_CR.HSION', 1 << 8)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        fixed('lsi', 'LSI 32 kHz', 0, 4, 32000, en('RCC_BDCR.LSION', 1 << 26)),
        fixed('lse', 'LSE 32.768 kHz', 0, 5, 32768, en('RCC_BDCR.LSEON', 1)),
        mux('pllsrc', 'PLL1 source', 1, 2, 'RCC_PLL1CFGR.PLL1SRC', [('msis', 'MSIS', 'msis', 1), ('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE', 'hse', 3)]),
        factors('pllm', '/M', 2, 2, 'pllsrc', 'RCC_PLL1CFGR.PLL1M', 8, [(n, n - 1) for n in range(1, 17)], min=4 * MHZ, max=16 * MHZ,
                tooltip='PLL1 input: 4-16 MHz. PLL1RGE follows it automatically.'),
        span('plln', 'xN', 3, 2, 'pllm', 'RCC_PLL1DIVR.PLL1N', 0, 4, 512, 'mul', offset=-1, min=64 * MHZ, max=344 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        span('pllr', '/R', 4, 2, 'plln', 'RCC_PLL1DIVR.PLL1R', 24, 1, 128, 'div', offset=-1, max=160 * MHZ,
             enable=en('RCC_PLL1CFGR.PLL1REN', 1 << 18)),
        mux('sysclk', 'SYSCLK', 5, 0, 'RCC_CFGR1.SW', [('msis', 'MSIS', 'msis', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE', 'hse', 2),
                                                      ('pll', 'PLL1 R', 'pllr', 3)], max=160 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 6, 0, 'sysclk', 'RCC_CFGR2.HPRE', 0, 160 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 7, 0, 'hclk', 'RCC_CFGR2.PPRE1', 4, 160 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 7, 1, 'hclk', 'RCC_CFGR2.PPRE2', 8, 160 * MHZ),
        apb('pclk3', 'PCLK3 (APB3)', 7, 2, 'hclk', 'RCC_CFGR3.PPRE3', 4, 160 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_VOSR.VOS', 'PWR_VOSR.BOOSTEN', 'RCC_PLL1CFGR.PLL1MBOOST'],
    derive=[{'field': 'RCC_PLL1CFGR.PLL1RGE', 'cases': [{'when': 'f.pllm < 8000000', 'value': hexv(0)}], 'default': hexv(3 << 2)}],
    constraints=[
        rule('reg("PWR_VOSR.VOS") != 0x20000 || f.sysclk <= 110000000', 'Range 2 limits SYSCLK to 110 MHz.'),
        rule('reg("PWR_VOSR.VOS") != 0x10000 || f.sysclk <= 55000000', 'Range 3 limits SYSCLK to 55 MHz.'),
        rule('reg("PWR_VOSR.VOS") != 0 || f.sysclk <= 25000000', 'Range 4 limits SYSCLK to 25 MHz.'),
        rule('f.sysclk <= 55000000 || reg("PWR_VOSR.BOOSTEN") == 0x40000', 'Above 55 MHz the EPOD booster (BOOSTEN) must be on.'),
    ])


STM32U3 = graph(
    'stm32u3', 'STM32U3 system clock tree', 'RM0487', ['^STM32U3'], 'hclk', hse_input(4 * MHZ, 50 * MHZ, 16 * MHZ),
    [
        fixed('msirc0', 'MSIRC0 96 MHz', 0, 0, 96 * MHZ),
        fixed('msirc1', 'MSIRC1 24 MHz', 0, 1, 24 * MHZ),
        mux('msissel', 'MSIS oscillator', 1, 0, 'RCC_ICSCR1.MSISSEL', [('rc0', 'MSIRC0', 'msirc0', 0), ('rc1', 'MSIRC1', 'msirc1', 1 << 31)]),
        factors('msis', 'MSIS', 2, 0, 'msissel', 'RCC_ICSCR1.MSISDIV', 29, [(1, 0), (2, 1), (4, 2), (8, 3)],
                enable=en('RCC_CR.MSISON', 1), tooltip='MSIS = MSIRC0 (96 MHz) or MSIRC1 (24 MHz) / MSISDIV.'),
        fixed('hsi16', 'HSI16 16 MHz', 0, 2, 16 * MHZ, en('RCC_CR.HSION', 1 << 11)),
        external('hse', 'HSE', 0, 3, en('RCC_CR.HSEON', 1 << 16)),
        fixed('lse', 'LSE 32.768 kHz', 0, 4, 32768, en('RCC_BDCR.LSEON', 1)),
        mux('sysclk', 'SYSCLK', 3, 0, 'RCC_CFGR1.SW', [('msis', 'MSIS', 'msis', 0), ('hsi16', 'HSI16', 'hsi16', 1), ('hse', 'HSE', 'hse', 2)],
            max=96 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 4, 0, 'sysclk', 'RCC_CFGR2.HPRE', 0, 96 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 5, 0, 'hclk', 'RCC_CFGR2.PPRE1', 4, 96 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 5, 1, 'hclk', 'RCC_CFGR2.PPRE2', 8, 96 * MHZ),
        apb('pclk3', 'PCLK3 (APB3)', 5, 2, 'hclk', 'RCC_CFGR3.PPRE3', 4, 96 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_VOSR.R1EN', 'RCC_CFGR4.BOOSTSEL', 'RCC_CFGR4.BOOSTDIV'],
    constraints=[
        rule('reg("PWR_VOSR.R1EN") == 0x1 || f.sysclk <= 48000000', 'Range 2 limits SYSCLK to 48 MHz.'),
        rule('f.sysclk <= 24000000 || reg("RCC_CFGR4.BOOSTSEL") != 0', 'Above 24 MHz the EPOD booster needs a clock source (BOOSTSEL).'),
    ])


# ---------------------------------------------------------------------------------------------
# H5 and the H7A3/B, H7R/S variants: HSI 64 MHz + CSI + HSE, PLL1 M/N/P with input range and VCO select.
def pll_derive(rge_field, rge_lsb, vcosel_field, vcosel_on, node):
    return [
        {'field': rge_field, 'cases': [{'when': f'f.{node} < 2000000', 'value': hexv(0)},
                                       {'when': f'f.{node} < 4000000', 'value': hexv(1 << rge_lsb)},
                                       {'when': f'f.{node} < 8000000', 'value': hexv(2 << rge_lsb)}],
         'default': hexv(3 << rge_lsb)},
        {'field': vcosel_field, 'cases': [{'when': f'f.{node} < 2000000', 'value': hexv(vcosel_on)}], 'default': hexv(0)},
    ]


def vco_rules(node_in, node_vco, wide_min, wide_max):
    return [
        rule(f"sel.sysclk != 'pll1' || f.{node_in} < 2000000 || (f.{node_vco} >= {wide_min} && f.{node_vco} <= {wide_max})",
             f'Wide VCO range (PLL1 input >= 2 MHz) needs {wide_min // MHZ}-{wide_max // MHZ} MHz.'),
        rule(f"sel.sysclk != 'pll1' || f.{node_in} >= 2000000 || (f.{node_vco} >= 150000000 && f.{node_vco} <= 420000000)",
             'Medium VCO range (PLL1 input < 2 MHz) needs 150-420 MHz.'),
    ]


def hsi64(field='RCC_CR.HSIDIV'):
    return [fixed('hsi', 'HSI 64 MHz', 0, 0, 64 * MHZ, en('RCC_CR.HSION', 1, auto='on')),
            factors('hsidiv', 'HSIDIV', 1, 0, 'hsi', field, 3, [(1, 0), (2, 1), (4, 2), (8, 3)])]


STM32H5 = graph(
    'stm32h5', 'STM32H5 system clock tree', 'RM0492, RM0481', ['^STM32H5'], 'hclk', hse_input(4 * MHZ, 50 * MHZ),
    [
        *hsi64(),
        fixed('csi', 'CSI 4 MHz', 0, 1, 4 * MHZ, en('RCC_CR.CSION', 1 << 8)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        fixed('lsi', 'LSI 32 kHz', 0, 4, 32000, en('RCC_BDCR.LSION', 1 << 26)),
        fixed('lse', 'LSE 32.768 kHz', 0, 5, 32768, en('RCC_BDCR.LSEON', 1)),
        mux('pllsrc', 'PLL1 source', 2, 1, 'RCC_PLL1CFGR.PLL1SRC', [('hsi', 'HSI', 'hsidiv', 1), ('csi', 'CSI', 'csi', 2), ('hse', 'HSE', 'hse', 3)]),
        span('pllm', '/M', 3, 1, 'pllsrc', 'RCC_PLL1CFGR.PLL1M', 8, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL1 input: 1-16 MHz. PLL1RGE and PLL1VCOSEL follow it automatically.'),
        span('plln', 'xN', 4, 1, 'pllm', 'RCC_PLL1DIVR.PLL1N', 0, 4, 512, 'mul', offset=-1, min=150 * MHZ, max=836 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        factors('pllp', '/P', 5, 1, 'plln', 'RCC_PLL1DIVR.PLL1P', 9, DIVP1, max=250 * MHZ, enable=en('RCC_PLL1CFGR.PLL1PEN', 1 << 16)),
        mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR1.SW', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2),
                                                      ('pll1', 'PLL1 P', 'pllp', 3)], max=250 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 7, 0, 'sysclk', 'RCC_CFGR2.HPRE', 0, 250 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 8, 0, 'hclk', 'RCC_CFGR2.PPRE1', 4, 250 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 8, 1, 'hclk', 'RCC_CFGR2.PPRE2', 8, 250 * MHZ),
        apb('pclk3', 'PCLK3 (APB3)', 8, 2, 'hclk', 'RCC_CFGR2.PPRE3', 12, 250 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_VOSCR.VOS'],
    derive=pll_derive('RCC_PLL1CFGR.PLL1RGE', 2, 'RCC_PLL1CFGR.PLL1VCOSEL', 1 << 5, 'pllm'),
    constraints=[
        *vco_rules('pllm', 'plln', 192 * MHZ, 836 * MHZ),
        rule('reg("PWR_VOSCR.VOS") != 0x20 || f.sysclk <= 200000000', 'VOS1 limits SYSCLK to 200 MHz.'),
        rule('reg("PWR_VOSCR.VOS") != 0x10 || f.sysclk <= 150000000', 'VOS2 limits SYSCLK to 150 MHz.'),
        rule('reg("PWR_VOSCR.VOS") != 0 || f.sysclk <= 100000000', 'VOS3 limits SYSCLK to 100 MHz.'),
    ])

STM32H7AB = graph(
    'stm32h7ab', 'STM32H7A3/H7B0/H7B3 system clock tree', 'RM0455', ['^STM32H7[AB]'], 'sysclk', hse_input(4 * MHZ, 50 * MHZ, 24 * MHZ),
    [
        *hsi64(),
        fixed('csi', 'CSI 4 MHz', 0, 1, 4 * MHZ, en('RCC_CR.CSION', 1 << 7)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 2, 1, 'RCC_PLLCKSELR.PLLSRC', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2)]),
        span('divm1', '/M1', 3, 1, 'pllsrc', 'RCC_PLLCKSELR.DIVM1', 4, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL1 input: 1-16 MHz. PLL1RGE and PLL1VCOSEL follow it automatically.'),
        span('divn1', 'xN1', 4, 1, 'divm1', 'RCC_PLL1DIVR.N1', 0, 4, 512, 'mul', offset=-1, min=128 * MHZ, max=560 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        factors('divp1', '/P1', 5, 1, 'divn1', 'RCC_PLL1DIVR.P1', 9, DIVP1, max=280 * MHZ, enable=en('RCC_PLLCFGR.DIVP1EN', 1 << 16)),
        mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll1', 'PLL1 P', 'divp1', 3)], max=280 * MHZ),
        ahb('cpuclk', 'CPU clock (CDCPRE)', 7, 0, 'sysclk', 'RCC_CDCFGR1.CDCPRE', 8, 280 * MHZ),
        ahb('hclk', 'HCLK (HPRE)', 8, 0, 'cpuclk', 'RCC_CDCFGR1.HPRE', 0, 280 * MHZ),
        apb('pclk3', 'PCLK3 (CDPPRE)', 9, 0, 'hclk', 'RCC_CDCFGR1.CDPPRE', 4, 140 * MHZ),
        apb('pclk1', 'PCLK1 (CDPPRE1)', 9, 1, 'hclk', 'RCC_CDCFGR2.CDPPRE1', 4, 140 * MHZ),
        apb('pclk2', 'PCLK2 (CDPPRE2)', 9, 2, 'hclk', 'RCC_CDCFGR2.CDPPRE2', 8, 140 * MHZ),
        apb('pclk4', 'PCLK4 (SRDPPRE)', 9, 3, 'hclk', 'RCC_SRDCFGR.SRDPPRE', 4, 140 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_SRDCR.VOS'],
    derive=pll_derive('RCC_PLLCFGR.PLL1RGE', 2, 'RCC_PLLCFGR.PLL1VCOSEL', 1 << 1, 'divm1'),
    constraints=[
        rule("sel.sysclk != 'pll1' || f.divm1 < 2000000 || (f.divn1 >= 128000000 && f.divn1 <= 560000000)",
             'Wide VCO range (PLL1 input >= 2 MHz) needs 128-560 MHz.'),
        rule("sel.sysclk != 'pll1' || f.divm1 >= 2000000 || (f.divn1 >= 150000000 && f.divn1 <= 420000000)",
             'Medium VCO range (PLL1 input < 2 MHz) needs 150-420 MHz.'),
        rule('reg("PWR_SRDCR.VOS") != 0x8000 || (f.cpuclk <= 225000000 && f.hclk <= 225000000)', 'VOS1 limits the CPU and HCLK to 225 MHz.'),
        rule('reg("PWR_SRDCR.VOS") != 0x4000 || (f.cpuclk <= 160000000 && f.hclk <= 160000000)', 'VOS2 limits the CPU and HCLK to 160 MHz.'),
        rule('reg("PWR_SRDCR.VOS") != 0 || (f.cpuclk <= 88000000 && f.hclk <= 88000000)', 'VOS3 limits the CPU and HCLK to 88 MHz.'),
    ])

STM32H7RS = graph(
    'stm32h7rs', 'STM32H7R/H7S system clock tree', 'RM0477, DS14359', ['^STM32H7[RS]'], 'sysclk', hse_input(4 * MHZ, 50 * MHZ, 24 * MHZ),
    [
        *hsi64(),
        fixed('csi', 'CSI 4 MHz', 0, 1, 4 * MHZ, en('RCC_CR.CSION', 1 << 7)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 2, 1, 'RCC_PLLCKSELR.PLLSRC', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2)]),
        span('divm1', '/M1', 3, 1, 'pllsrc', 'RCC_PLLCKSELR.DIVM1', 4, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL1 input: 1-16 MHz. PLL1RGE and PLL1VCOSEL follow it automatically.'),
        span('divn1', 'xN1', 4, 1, 'divm1', 'RCC_PLL1DIVR1.DIVN', 0, 4, 512, 'mul', offset=-1, min=150 * MHZ, max=1600 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        factors('divp1', '/P1', 5, 1, 'divn1', 'RCC_PLL1DIVR1.DIVP', 9, [(1, 0)] + DIVP1, max=600 * MHZ,
                enable=en('RCC_PLLCFGR.PLL1PEN', 1 << 5)),
        mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll1', 'PLL1 P', 'divp1', 3)], max=600 * MHZ),
        ahb('cpuclk', 'CPU clock (CPRE)', 7, 0, 'sysclk', 'RCC_CDCFGR.CPRE', 0, 600 * MHZ),
        ahb('hclk', 'HCLK (BMPRE)', 8, 0, 'cpuclk', 'RCC_BMCFGR.BMPRE', 0, 300 * MHZ),
        apb('pclk1', 'PCLK1 (PPRE1)', 9, 0, 'hclk', 'RCC_APBCFGR.PPRE1', 0, 150 * MHZ),
        apb('pclk2', 'PCLK2 (PPRE2)', 9, 1, 'hclk', 'RCC_APBCFGR.PPRE2', 4, 150 * MHZ),
        apb('pclk4', 'PCLK4 (PPRE4)', 9, 2, 'hclk', 'RCC_APBCFGR.PPRE4', 8, 150 * MHZ),
        apb('pclk5', 'PCLK5 (PPRE5)', 9, 3, 'hclk', 'RCC_APBCFGR.PPRE5', 12, 150 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_CSR4.VOS'],
    derive=pll_derive('RCC_PLLCFGR.PLL1RGE', 3, 'RCC_PLLCFGR.PLL1VCOSEL', 1 << 1, 'divm1'),
    constraints=[
        rule("sel.sysclk != 'pll1' || f.divm1 < 2000000 || (f.divn1 >= 400000000 && f.divn1 <= 1600000000)",
             'Wide VCO range (PLL1 input >= 2 MHz) needs 400-1600 MHz.'),
        rule("sel.sysclk != 'pll1' || f.divm1 >= 2000000 || (f.divn1 >= 150000000 && f.divn1 <= 420000000)",
             'Medium VCO range (PLL1 input < 2 MHz) needs 150-420 MHz.'),
        rule('reg("PWR_CSR4.VOS") != 0 || (f.cpuclk <= 400000000 && f.hclk <= 200000000 && f.pclk1 <= 100000000 && '
             'f.pclk2 <= 100000000 && f.pclk4 <= 100000000 && f.pclk5 <= 100000000)',
             'VOS low limits the CPU to 400 MHz, HCLK to 200 MHz and the APB clocks to 100 MHz.'),
    ])


def stm32c5(graph_id, title, source, devices, hsi_mhz, div, sys_max, psi):
    """STM32C5: no PLL; HSIS and the PSI (locked to HSE, LSE or HSI) give the full speed. There is no voltage scaling."""
    refs = [(8, 1), (16, 2), (24, 3), (25, 4), (32, 5), (48, 6), (50, 7)]
    return graph(
        graph_id, title, source, devices, 'hclk', hse_input(4 * MHZ, 50 * MHZ, 16 * MHZ),
        [
            fixed('hsis', f'HSIS {hsi_mhz} MHz', 0, 0, hsi_mhz * MHZ, en('RCC_CR1.HSISON', 1)),
            fixed('hsidiv', f'HSI / {div} 48 MHz', 0, 1, 48 * MHZ, en(f'RCC_CR1.HSIDIV{div}ON', 2, auto='on'), tooltip='System clock after reset.'),
            external('hse', 'HSE', 0, 2, en('RCC_CR1.HSEON', 1 << 16)),
            fixed('lse', 'LSE 32.768 kHz', 0, 3, 32768, en('RCC_RTCCR.LSEON', 1)),
            {'id': 'psiref', 'label': 'PSI reference', 'kind': 'mux', 'x': 1, 'y': 2,
             'tooltip': 'PSIREF follows the reference frequency automatically.',
             'options': [{'id': 'hse', 'label': 'HSE', 'from': 'hse', 'set': {'RCC_CR2.PSIREFSRC': hexv(0)}},
                         {'id': 'lse', 'label': 'LSE', 'from': 'lse', 'set': {'RCC_CR2.PSIREFSRC': hexv(1 << 16)}},
                         {'id': 'hsi', 'label': f'HSI / {hsi_mhz // 8} (8 MHz)', 'from': 'hsidiv', 'div': 6, 'set': {'RCC_CR2.PSIREFSRC': hexv(2 << 16)}}]},
            {'id': 'psis', 'label': 'PSIS', 'kind': 'multiplier', 'x': 2, 'y': 2, 'enable': en('RCC_CR1.PSISON', 1 << 8),
             'tooltip': 'Programmable speed oscillator, locked to its reference.',
             'options': [{'id': str(mhz), 'label': f'{mhz} MHz', 'mul': mhz * MHZ, 'set': {'RCC_CR2.PSIFREQ': hexv(code << 28)}, 'keeps': ['psiref']}
                         for mhz, code in psi]},
            mux('sysclk', 'SYSCLK', 3, 0, 'RCC_CFGR1.SW', [('hsidiv', f'HSI / {div}', 'hsidiv', 0), ('hsis', 'HSIS', 'hsis', 1),
                                                          ('hse', 'HSE', 'hse', 2), ('psis', 'PSIS', 'psis', 3)], max=sys_max),
            ahb('hclk', 'HCLK (AHB)', 4, 0, 'sysclk', 'RCC_CFGR2.HPRE', 0, sys_max),
            apb('pclk1', 'PCLK1 (APB1)', 5, 0, 'hclk', 'RCC_CFGR2.PPRE1', 4, sys_max),
            apb('pclk2', 'PCLK2 (APB2)', 5, 1, 'hclk', 'RCC_CFGR2.PPRE2', 8, sys_max),
            apb('pclk3', 'PCLK3 (APB3)', 5, 2, 'hclk', 'RCC_CFGR2.PPRE3', 12, sys_max),
        ],
        settings=['RCC_CR1.HSEBYP', 'RCC_CR1.HSEEXT'],
        derive=[{'field': 'RCC_CR2.PSIREF', 'cases': [{'when': "sel.psiref == 'lse'", 'value': hexv(0)}] +
                 [{'when': f'f.psiref == {mhz * MHZ}', 'value': hexv(code << 20)} for mhz, code in refs[1:]], 'default': hexv(1 << 20)}],
        constraints=[rule("sel.sysclk != 'psis' || sel.psiref != 'hse' || " + ' || '.join(f'f.hse == {mhz * MHZ}' for mhz, _ in refs),
                          'The PSI accepts an HSE of 8, 16, 24, 25, 32, 48 or 50 MHz.')])


C5_SOURCE = 'ST stm32c5xx_dfp 2.2.0 and stm32c5xx HAL/LL drivers'
STM32C5 = stm32c5('stm32c5', 'STM32C53x/C54x/C55x/C56x/C59x/C5A3 system clock tree', f'DS15125, DS15135, DS14928, DS14927, DS15136, DS15137, {C5_SOURCE}',
                  ['^STM32C5([3-9]|A)'], 144, 3, 144 * MHZ, [(100, 0), (144, 1)])
STM32C5_200 = stm32c5('stm32c5_200', 'STM32C5J1/C5K1/C5P1/C5Q1 system clock tree', C5_SOURCE, ['^STM32C5[JKPQ]'], 192, 4, 200 * MHZ,
                      [(200, 0), (144, 1), (160, 2), (192, 3)])

STM32G5 = graph(
    'stm32g5', 'STM32G5 system clock tree', 'DS14920, DS15237, ST stm32g5xx_dfp 2.0.0 and stm32g5xx HAL/LL drivers', ['^STM32G5'], 'hclk',
    hse_input(4 * MHZ, 50 * MHZ, 24 * MHZ),
    [
        *hsi64(),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        fixed('lsi', 'LSI 32 kHz', 0, 4, 32000, en('RCC_RTCCR.LSION', 1 << 26)),
        fixed('lse', 'LSE 32.768 kHz', 0, 5, 32768, en('RCC_RTCCR.LSEON', 1)),
        mux('pllsrc', 'PLL1 source', 2, 1, 'RCC_PLL1CFGR.PLL1SRC', [('hsi', 'HSI', 'hsidiv', 1), ('hse', 'HSE', 'hse', 2)]),
        span('pllm', '/M', 3, 1, 'pllsrc', 'RCC_PLL1CFGR.PLL1M', 8, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL1 input: 1-16 MHz. PLL1RGE and PLL1VCOSEL follow it automatically.'),
        span('plln', 'xN', 4, 1, 'pllm', 'RCC_PLL1DIVR.PLL1N', 0, 4, 512, 'mul', offset=-1, min=128 * MHZ, max=560 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        factors('pllp', '/P', 5, 1, 'plln', 'RCC_PLL1DIVR.PLL1P', 9, DIVP1, max=280 * MHZ, enable=en('RCC_PLL1CFGR.PLL1PEN', 1 << 16)),
        mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR1.SYSSW', [('hsi', 'HSI', 'hsidiv', 0), ('hse', 'HSE', 'hse', 1), ('pll1', 'PLL1 P', 'pllp', 2)],
            max=280 * MHZ),
        ahb('hclk', 'HCLK (AHB)', 7, 0, 'sysclk', 'RCC_CFGR2.HPRE', 0, 280 * MHZ),
        apb('pclk1', 'PCLK1 (APB1)', 8, 0, 'hclk', 'RCC_CFGR2.PPRE1', 4, 280 * MHZ),
        apb('pclk2', 'PCLK2 (APB2)', 8, 1, 'hclk', 'RCC_CFGR2.PPRE2', 8, 280 * MHZ),
        apb('pclk3', 'PCLK3 (APB3)', 8, 2, 'hclk', 'RCC_CFGR2.PPRE3', 12, 280 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_VOSCR.VOS'],
    derive=pll_derive('RCC_PLL1CFGR.PLL1RGE', 2, 'RCC_PLL1CFGR.PLL1VCOSEL', 1 << 5, 'pllm'),
    constraints=[
        *vco_rules('pllm', 'plln', 128 * MHZ, 560 * MHZ),
        rule('reg("PWR_VOSCR.VOS") != 0x20 || f.sysclk <= 220000000', 'VOS1 limits SYSCLK to 220 MHz.'),
        rule('reg("PWR_VOSCR.VOS") != 0x10 || f.sysclk <= 150000000', 'VOS2 limits SYSCLK to 150 MHz.'),
    ])

STM32H7P = graph(
    'stm32h7p', 'STM32H7P system clock tree', 'DS15208, ST stm32h7pxx_dfp 2.0.0 and stm32h7pxx HAL/LL drivers', ['^STM32H7P'], 'sysclk',
    hse_input(4 * MHZ, 50 * MHZ, 24 * MHZ),
    [
        *hsi64(),
        fixed('csi', 'CSI 4 MHz', 0, 1, 4 * MHZ, en('RCC_CR.CSION', 1 << 7)),
        external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 1 << 16)),
        mux('pllsrc', 'PLL source', 2, 1, 'RCC_PLLCKSELR.PLLSRC', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2)]),
        span('divm1', '/M1', 3, 1, 'pllsrc', 'RCC_PLLCKSELR.DIVM1', 4, 1, 63, 'div', min=1 * MHZ, max=16 * MHZ,
             tooltip='PLL1 input: 1-16 MHz. PLL1RGE and PLL1VCOSEL follow it automatically.'),
        span('divn1', 'xN1', 4, 1, 'divm1', 'RCC_PLL1DIVR1.DIVN', 0, 4, 512, 'mul', offset=-1, min=150 * MHZ, max=1672 * MHZ,
             enable=en('RCC_CR.PLL1ON', 1 << 24)),
        factors('divp1', '/P1', 5, 1, 'divn1', 'RCC_PLL1DIVR1.DIVP', 9, [(1, 0)] + DIVP1, max=520 * MHZ,
                enable=en('RCC_PLLCFGR.PLL1PEN', 1 << 5)),
        mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR.SW', [('hsi', 'HSI', 'hsidiv', 0), ('csi', 'CSI', 'csi', 1), ('hse', 'HSE', 'hse', 2),
                                                     ('pll1', 'PLL1 P', 'divp1', 3)], max=520 * MHZ),
        ahb('cpuclk', 'CPU clock (CPRE)', 7, 0, 'sysclk', 'RCC_CDCFGR.CPRE', 0, 520 * MHZ,
            tooltip='520 MHz (VOS0) needs the RAM ECC option off; with ECC on the CPU limit is 465 MHz.'),
        ahb('hclk', 'HCLK (BMPRE)', 8, 0, 'cpuclk', 'RCC_BMCFGR.BMPRE', 0, 260 * MHZ),
        apb('pclk1', 'PCLK1 (PPRE1)', 9, 0, 'hclk', 'RCC_APBCFGR.PPRE1', 0, 130 * MHZ),
        apb('pclk2', 'PCLK2 (PPRE2)', 9, 1, 'hclk', 'RCC_APBCFGR.PPRE2', 4, 260 * MHZ),
        apb('pclk4', 'PCLK4 (PPRE4)', 9, 2, 'hclk', 'RCC_APBCFGR.PPRE4', 8, 130 * MHZ),
    ],
    settings=['RCC_CR.HSEBYP', 'PWR_CSR4.VOS'],
    derive=pll_derive('RCC_PLLCFGR.PLL1RGE', 3, 'RCC_PLLCFGR.PLL1VCOSEL', 1 << 1, 'divm1'),
    constraints=[
        *vco_rules('divm1', 'divn1', 384 * MHZ, 1672 * MHZ),
        rule('reg("PWR_CSR4.VOS") != 2 || (f.cpuclk <= 435000000 && f.hclk <= 200000000 && f.pclk1 <= 100000000 && f.pclk4 <= 100000000)',
             'VOS1 limits the CPU to 435 MHz (ECC on: 370 MHz), HCLK to 200 MHz and PCLK1 / PCLK4 to 100 MHz.'),
        rule('reg("PWR_CSR4.VOS") != 1 || (f.cpuclk <= 350000000 && f.hclk <= 150000000 && f.pclk1 <= 75000000 && f.pclk4 <= 75000000)',
             'VOS2 limits the CPU to 350 MHz (ECC on: 300 MHz), HCLK to 150 MHz and PCLK1 / PCLK4 to 75 MHz.'),
    ])

def stm32wba(graph_id, title, source, devices, sys_max):
    """STM32WBA: HSI16, HSE32 and PLL1. AHB5 (radio bus) may not exceed 32 MHz."""
    bus = [(1, 0), (2, 4), (4, 5), (8, 6), (16, 7)]
    low = 'reg("PWR_VOSR.VOS") != 0'
    return graph(
        graph_id, title, source, devices, 'hclk', {},
        [
            fixed('hsi16', 'HSI16 16 MHz', 0, 0, 16 * MHZ, en('RCC_CR.HSION', 1 << 8, auto='on')),
            fixed('hse', 'HSE32 32 MHz', 0, 2, 32 * MHZ, en('RCC_CR.HSEON', 1 << 16), tooltip='32 MHz crystal, also used by the radio.'),
            fixed('lsi1', 'LSI1 32 kHz', 0, 4, 32000, en('RCC_BDCR1.LSI1ON', 1 << 26)),
            fixed('lse', 'LSE 32.768 kHz', 0, 5, 32768, en('RCC_BDCR1.LSEON', 1)),
            factors('hsesys', 'HSEPRE', 1, 2, 'hse', 'RCC_CR.HSEPRE', 20, [(1, 0), (2, 1)]),
            mux('pllsrc', 'PLL1 source', 2, 1, 'RCC_PLL1CFGR.PLL1SRC', [('hsi16', 'HSI16', 'hsi16', 2), ('hse', 'HSE32', 'hsesys', 3)]),
            factors('pllm', '/M', 3, 1, 'pllsrc', 'RCC_PLL1CFGR.PLL1M', 8, [(n, n - 1) for n in range(1, 9)], min=4 * MHZ, max=16 * MHZ,
                    tooltip='PLL1 input: 4-16 MHz. PLL1RGE follows it automatically.'),
            span('plln', 'xN', 4, 1, 'pllm', 'RCC_PLL1DIVR.PLL1N', 0, 4, 512, 'mul', offset=-1, min=128 * MHZ, max=544 * MHZ,
                 enable=en('RCC_CR.PLL1ON', 1 << 24)),
            factors('pllr', '/R', 5, 1, 'plln', 'RCC_PLL1DIVR.PLL1R', 24, DIVP1, max=sys_max, enable=en('RCC_PLL1CFGR.PLL1REN', 1 << 18)),
            mux('sysclk', 'SYSCLK', 6, 0, 'RCC_CFGR1.SW', [('hsi16', 'HSI16', 'hsi16', 0), ('hse', 'HSE32', 'hsesys', 2), ('pll1', 'PLL1 R', 'pllr', 3)],
                max=sys_max),
            factors('hclk', 'HCLK1 (CPU)', 7, 0, 'sysclk', 'RCC_CFGR2.HPRE', 0, bus, max=sys_max, consumer=True),
            factors('hclk5', 'HCLK5 (radio)', 7, 3, 'sysclk', 'RCC_CFGR4.HPRE5', 0, [(1, 0), (2, 4), (3, 5), (4, 6), (6, 7)], max=32 * MHZ, consumer=True,
                    tooltip='The hardware uses HPRE5 only while PLL1 is SYSCLK; with HSI16 or HSE32 it uses HDIV5.'),
            factors('pclk1', 'PCLK1 (APB1)', 8, 0, 'hclk', 'RCC_CFGR2.PPRE1', 4, bus, max=sys_max, consumer=True),
            factors('pclk2', 'PCLK2 (APB2)', 8, 1, 'hclk', 'RCC_CFGR2.PPRE2', 8, bus, max=sys_max, consumer=True),
            factors('pclk7', 'PCLK7 (APB7)', 8, 2, 'hclk', 'RCC_CFGR3.PPRE7', 4, bus, max=sys_max, consumer=True),
        ],
        settings=['PWR_VOSR.VOS', 'RCC_CFGR4.HDIV5', 'RCC_BDCR1.LSEBYP'],
        derive=[{'field': 'RCC_PLL1CFGR.PLL1RGE', 'cases': [{'when': 'f.pllm > 8000000', 'value': hexv(0xC)}], 'default': hexv(0)}],
        constraints=[rule(low + ' || f.sysclk <= 16000000', 'Range 2 limits SYSCLK to 16 MHz.'),
                     rule(low + " || sel.sysclk == 'pll1' || reg(\"RCC_CFGR4.HDIV5\") == 0x10", 'Range 2 needs HDIV5 = /2 (HCLK5 at most 12 MHz).'),
                     rule(low + " || sel.sysclk != 'pll1' || f.hclk5 <= 12000000", 'Range 2 limits HCLK5 to 12 MHz.')])


STM32WBA = stm32wba('stm32wba', 'STM32WBA5x/WBA6x system clock tree', 'RM0493, RM0515, DS14127, DS14736, DS14688', ['^STM32WBA[56]'], 100 * MHZ)
STM32WBA2 = stm32wba('stm32wba2', 'STM32WBA2x system clock tree', 'RM0521, DS15003', ['^STM32WBA2'], 64 * MHZ)

def rc64mpll(graph_id, title, source, devices, hse_mhz, direct):
    """STM32WB0x, STM32WL3x, BlueNRG-LP/LPS: one divider (CLKSYSDIV) behind the RC64MPLL block or the HSE itself."""
    pll = {'mul': 2} if hse_mhz == 32 else {'mul': 4, 'div': 3}
    both = lambda raw, hse: {'RCC_CFGR.CLKSYSDIV': hexv(raw << 5), 'RCC_CFGR.HSESEL': hexv(hse)}
    return graph(
        graph_id, title, source, devices, 'hclk', {},
        [
            fixed('hsi', 'HSI 64 MHz RC', 0, 0, 64 * MHZ),
            fixed('hse', f'HSE {hse_mhz} MHz', 0, 1, hse_mhz * MHZ, en('RCC_CR.HSEON', 1 << 16), tooltip=f'{hse_mhz} MHz crystal, also used by the radio.'),
            fixed('lsi', 'LSI 32 kHz', 0, 3, 32000, en('RCC_CR.LSION', 1 << 2), tooltip='Low speed RC oscillator (not calibrated).'),
            fixed('lse', 'LSE 32.768 kHz', 0, 4, 32768, en('RCC_CR.LSEON', 1 << 4)),
            {'id': 'rc64mpll', 'label': 'RC64MPLL 64 MHz', 'kind': 'mux', 'x': 1, 'y': 0, 'tooltip': 'Free running RC oscillator, or locked to the HSE for crystal accuracy.',
             'options': [{'id': 'hsi', 'label': 'HSI (RC)', 'from': 'hsi', 'set': {'RCC_CR.HSIPLLON': hexv(0)}},
                         {'id': 'hse', 'label': 'PLL locked to HSE', 'from': 'hse', **pll, 'set': {'RCC_CR.HSIPLLON': hexv(1 << 13)}}]},
            {'id': 'sysclk', 'label': 'SYSCLK', 'kind': 'mux', 'x': 2, 'y': 0, 'max': 64 * MHZ, 'tooltip': 'Direct HSE stops the RC64MPLL.',
             'options': [{'id': f'rc{1 << n}', 'label': f'RC64MPLL /{1 << n}', 'from': 'rc64mpll', 'div': 1 << n, 'set': both(n, 0)} for n in range(7)] +
                        [{'id': f'hse{div}', 'label': f'HSE /{div}', 'from': 'hse', 'div': div, 'set': both(raw, 2)} for div, raw in direct]},
            {'id': 'hclk', 'label': 'HCLK / PCLK (CPU and buses)', 'kind': 'divider', 'x': 3, 'y': 0, 'consumer': True, 'max': 64 * MHZ,
             'tooltip': 'The CPU, AHB and APB run at SYSCLK.', 'options': [{'id': '1', 'label': '/1', 'from': 'sysclk', 'div': 1}]},
        ],
        settings=['RCC_CR.LSEBYP', 'RCC_CFGR.CLKSLOWSEL', 'RCC_CFGR.SMPSDIV', 'PWR_CR5.SMPSBOMSEL', 'PWR_CR5.NOSMPS', 'PWR_CR5.SMPSLPOPEN'])


HSE32_DIRECT = [(1 << n, n + 1) for n in range(6)]
STM32WB0 = rc64mpll('stm32wb0', 'STM32WB05/06/07/09 system clock tree', 'RM0505, RM0529, RM0530, ST stm32wb0x HAL/LL drivers', ['^STM32WB0'], 32, HSE32_DIRECT)
STM32WL3 = rc64mpll('stm32wl3', 'STM32WL3x system clock tree', 'DS14221, DS14836, DS14855, DS15018, ST stm32wl3x HAL/LL drivers', ['^STM32WL3'], 48,
                    [(1, 0), (2, 1), (3, 2), (6, 3), (12, 4), (24, 5), (48, 6)])
BLUENRG_LP = rc64mpll('bluenrg_lp', 'BlueNRG-LP and BlueNRG-LPS system clock tree', 'DS13282, DS13819, Keil.STBlueNRG-LP_DFP drivers', ['^BLUENRG-3'], 32, HSE32_DIRECT)

BLUENRG_1_2 = graph(
    'bluenrg_1_2', 'BlueNRG-1 and BlueNRG-2 system clock tree', 'DS11481, DS12166, DM00399302', ['^BLUENRG-[12]'], 'sysclk', {},
    [
        fixed('ro', 'Ring oscillator 16 MHz', 0, 0, 16 * MHZ),
        fixed('xo32', 'Crystal 32 MHz', 0, 1, 32 * MHZ, en('SYSTEM_CTRL_CTRL.MHZ32_SEL', 1),
              tooltip='Needs a 32 MHz crystal. With a 16 MHz crystal keep the 16 MHz system clock.'),
        mux('sysclk', 'System clock (CPU, DMA, APB)', 1, 0, 'AHBUPCONV_COMMAND.COMMAND', [('ro', '16 MHz', 'ro', 0x14), ('xo32', '32 MHz', 'xo32', 0x15)],
            max=32 * MHZ, consumer=True),
        factors('uartclk', 'UART clock', 1, 1, 'ro', 'CKGEN_SOC_CONTROL.UART_CKDIV', 10, [(n, n - 1) for n in range(1, 17)], consumer=True,
                tooltip='Always derived from the 16 MHz clock (the 32 MHz crystal divided by two after the switch).'),
    ])

def stm32n6():
    """STM32N6: HSI, MSI, HSE and PLL1 (integer mode); IC1 drives the CPU, IC2, IC6 and IC11 the buses."""
    p2 = [(1 << i, i) for i in range(8)]
    ic = lambda n, x, y, label, maximum, **extra: span(f'ic{n}', label, x, y, 'plln', f'RCC_IC{n}CFGR.IC{n}INT', 16, 1, 256, 'div', offset=-1, max=maximum, **extra)
    switch = lambda nid, label, y, field, lsb, node, maximum, **extra: mux(nid, label, 6, y, field, [
        ('hsi', 'HSI', 'hsidiv', 0), ('msi', 'MSI', 'msi', 1 << lsb), ('hse', 'HSE', 'hse', 2 << lsb), ('ic', node.upper(), node, 3 << lsb)],
        max=maximum, consumer=True, **extra)
    apb_node = lambda n, y, lsb: factors(f'pclk{n}', f'PCLK{n} (APB{n})', 9, y, 'hclk', f'RCC_CFGR2.PPRE{n}', lsb, p2, max=200 * MHZ, consumer=True)
    return graph(
        'stm32n6', 'STM32N6 system clock tree', 'RM0486, DS14791', ['^STM32N6'], 'cpuclk', hse_input(16 * MHZ, 48 * MHZ, 48 * MHZ),
        [
            fixed('hsi', 'HSI 64 MHz', 0, 0, 64 * MHZ, en('RCC_CR.HSION', 8, auto='on')),
            {'id': 'msi', 'label': 'MSI', 'kind': 'source', 'x': 0, 'y': 1, 'enable': en('RCC_CR.MSION', 4),
             'options': [{'id': '4m', 'label': '4 MHz', 'mul': 4 * MHZ, 'set': {'RCC_MSICFGR.MSIFREQSEL': hexv(0)}},
                         {'id': '16m', 'label': '16 MHz', 'mul': 16 * MHZ, 'set': {'RCC_MSICFGR.MSIFREQSEL': hexv(0x200)}}]},
            external('hse', 'HSE', 0, 2, en('RCC_CR.HSEON', 0x10)),
            fixed('lsi', 'LSI 32 kHz', 0, 4, 32000, en('RCC_CR.LSION', 1)),
            fixed('lse', 'LSE 32.768 kHz', 0, 5, 32768, en('RCC_CR.LSEON', 2)),
            factors('hsidiv', 'HSIDIV', 1, 0, 'hsi', 'RCC_HSICFGR.HSIDIV', 7, p2[:4]),
            mux('pllsrc', 'PLL1 source', 2, 1, 'RCC_PLL1CFGR1.PLL1SEL',
                [('hsi', 'HSI', 'hsidiv', 0), ('msi', 'MSI', 'msi', 0x10000000), ('hse', 'HSE', 'hse', 0x20000000)]),
            span('pllm', '/M', 3, 1, 'pllsrc', 'RCC_PLL1CFGR1.PLL1DIVM', 20, 1, 63, 'div', min=5 * MHZ, max=50 * MHZ),
            span('plln', 'xN', 4, 1, 'pllm', 'RCC_PLL1CFGR1.PLL1DIVN', 8, 16, 640, 'mul', min=800 * MHZ, max=3200 * MHZ,
                 enable=en('RCC_CR.PLL1ON', 0x100)),
            ic(1, 5, 0, 'IC1', 800 * MHZ), ic(2, 5, 1, 'IC2', 400 * MHZ),
            ic(6, 5, 2, 'IC6 (NPU)', 1000 * MHZ, consumer=True, tooltip='Used while the bus clock switch selects IC2, IC6, IC11.'),
            ic(11, 5, 3, 'IC11 (NPU RAM)', 900 * MHZ, consumer=True, tooltip='Used while the bus clock switch selects IC2, IC6, IC11.'),
            switch('cpuclk', 'CPU clock', 0, 'RCC_CFGR1.CPUSW', 16, 'ic1', 800 * MHZ),
            switch('sysbus', 'System bus (AXI)', 1, 'RCC_CFGR1.SYSSW', 24, 'ic2', 400 * MHZ),
            factors('hclk', 'HCLK (AHB)', 8, 1, 'sysbus', 'RCC_CFGR2.HPRE', 20, p2, max=200 * MHZ, consumer=True),
            apb_node(1, 1, 0), apb_node(2, 2, 4), apb_node(4, 3, 12), apb_node(5, 4, 16),
            factors('timg', 'Timer clock', 8, 0, 'sysbus', 'RCC_CFGR2.TIMPRE', 24, p2[:4], max=400 * MHZ, consumer=True),
        ],
        settings=['PWR_VOSCR.VOS', 'RCC_HSECFGR.HSEBYP'],
        constraints=[rule('reg("PWR_VOSCR.VOS") == 1 || f.cpuclk <= 600000000', 'VOS low limits the CPU to 600 MHz.'),
                     rule('reg("PWR_VOSCR.VOS") == 1 || f.ic6 <= 800000000', 'VOS low limits the NPU to 800 MHz.'),
                     rule("sel.pllsrc != 'msi' || f.msi > 4000000", 'The 4 MHz MSI cannot drive PLL1.')])


STM32N6 = stm32n6()

def same_die(item, graph_id, title, source, devices, without=()):
    """The graph of an STM32 for a system-in-package that contains the same die. without: sources that die does not have."""
    def resolve(value):   # 'A|B' (register name depends on the STM32) -> A
        if isinstance(value, dict):
            return {resolve(k): resolve(v) for k, v in value.items()}
        if isinstance(value, list):
            return [resolve(v) for v in value if not (isinstance(v, dict) and v.get('from') in without)]
        return value.split('|')[0] if isinstance(value, str) and '.' in value and ' ' not in value else value
    result = resolve({k: v for k, v in item.items() if k not in ('nodes', 'constraints')})
    result['nodes'] = [resolve(node) for node in item['nodes'] if node['id'] not in without]
    if 'constraints' in item:
        result['constraints'] = item['constraints']
    return {**result, 'id': graph_id, 'title': title, 'source': f'{source}, {item["source"]}', 'devices': devices}


STSPIN32F0 = same_die(STM32F0, 'stspin32f0', 'STSPIN32F0x (STM32F031) system clock tree', 'DS12907, DS13048, DS12981', ['^STSPIN32F0'], without=('hsi48',))
for _node in STSPIN32F0['nodes']:   # the STM32F031 has no undivided HSI input, and PREDIV is in the HSE path only
    if _node['id'] == 'pllsrc':
        _node['options'] = [o for o in _node['options'] if o['id'] != 'hsi']
STSPIN32F0['constraints'] = STSPIN32F0.get('constraints', []) + [
    rule("sel.pllsrc != 'hsi2' || sel.prediv == '1'", 'PREDIV divides only the HSE: keep /1 with HSI/2.')]
STSPIN32G0 = same_die(STM32G0, 'stspin32g0', 'STSPIN32G0x (STM32G031) system clock tree', 'DS14714, DS14504, DS14489, DS14512', ['^STSPIN32G0'])
STSPIN32G4 = same_die(STM32G4, 'stspin32g4', 'STSPIN32G4 (STM32G431) system clock tree', 'DS13630', ['^STSPIN32G4'])

GRAPHS = [STM32C0, STM32C0X1, STM32C071, STM32C5, STM32C5_200, STM32F0, STM32F1, STM32F100, STM32F105_107, STM32F2, STM32F3, STM32F4, STM32F7,
          STM32G0, STM32G4, STM32G5, STM32H5, STM32H7, STM32H7AB, STM32H7P, STM32H7RS, STM32L0, STM32L1, STM32L4,
          STM32L5, STM32U0, STM32U3, STM32U5, STM32WB, STM32WB_VALUE, STM32WBA, STM32WBA2, STM32WB0, STM32N6, STM32WL, STM32WL3, BLUENRG_1_2, BLUENRG_LP,
          STSPIN32F0, STSPIN32G0, STSPIN32G4]


def main():
    failed = False
    for item in GRAPHS:
        problems = check_graph(item)
        for problem in problems:
            print(f'{item["id"]}: {problem}')
        failed = failed or bool(problems)
        print(f'wrote {write_graph(item, f"stm32/{item["id"]}.json").relative_to(REPO_ROOT)}')
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
