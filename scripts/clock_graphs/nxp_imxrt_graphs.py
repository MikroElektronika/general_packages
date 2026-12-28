"""Write the clock graphs of the NXP i.MX RT crossover MCUs (clock_graphs/nxp_imxrt/*.json).

i.MX RT10xx: core clock = 24 MHz crystal, PLL2 (528 MHz), one PLL2 fractional divider, the Arm PLL (RT104x - RT106x) or the
500 MHz PLL6 (RT101x, RT102x); one graph per speed grade. Used by system/src/nxp/imxrt10xx.
i.MX RT115x / RT116x / RT117x: Cortex-M7 from the Arm PLL, Cortex-M4 and buses from PLL3 (480 MHz); system/src/nxp/imxrt11xx.
i.MX RT118x: Cortex-M33 (and Cortex-M7, dual-core parts) from RC oscillator, Arm PLL or PLL3; system/src/nxp/imxrt118x.
i.MX RT7xx: both Cortex-M33 from the internal 192 MHz oscillator; system/src/nxp/imxrt7xx.
i.MX RT5xx / RT6xx: Cortex-M33 from the internal oscillator or the system PLL; system/src/nxp/imxrt5xx6xx.
Sources: MCUXpresso SDK fsl_clock.c and the clock_config.c files of the EVK boards; data sheets IMXRT1010CEC / IEC, IMXRT1015CEC,
IMXRT1020CEC / IEC, IMXRT1024CEC, IMXRT1040CEC, IMXRT1050CEC, IMXRT1060CEC, IMXRT1064CEC.

Run:  python scripts/clock_graphs/nxp_imxrt_graphs.py
"""

from graphlib import check_graph, hexv, write_graph
from stm32_graphs import MHZ, fixed, graph, mux, span

XTAL = 'The 24 MHz crystal is mandatory in every i.MX RT design: boot ROM and PLL reference.'
FLASH = 'The USB1 PLL and the FlexSPI clock stay as the boot ROM configured them, because the code runs from the FlexSPI flash.'


def times(node_id, label, x, y, source, mul=1, div=1):
    return {'id': node_id, 'label': label, 'kind': 'multiplier' if mul >= div else 'divider', 'x': x, 'y': y,
            'options': [{'id': 'on', 'label': label, 'from': source, 'mul': mul, 'div': div}]}


def finish(result, *notes):
    result['vendor'] = 'NXP'
    result['notes'] = [XTAL, *notes]
    return result


def pfd(node_id, index, x, y):
    return span(node_id, f'PLL2 PFD{index} (x 18 / N)', x, y, 'pll2x18', f'CCM_ANALOG_PFD_528.PFD{index}_FRAC', 8 * index, 12, 35, 'div')


def rt10xx(graph_id, title, devices, small, mhz):
    nodes = [fixed('xtal', 'Crystal 24 MHz', 0, 0, 24 * MHZ), times('pll2', 'PLL2 528 MHz', 1, 1, 'xtal', 22), times('pll2x18', 'PFD input x 18', 2, 2, 'pll2', 18)]
    if small:
        nodes += [pfd('pfd3', 3, 3, 2), {'id': 'pll6', 'label': 'PLL6 500 MHz', 'kind': 'multiplier', 'x': 1, 'y': 3, 'options': [{'id': 'on', 'label': 'x 125 / 6', 'from': 'xtal', 'mul': 125, 'div': 6}]}]
        choices = [('pll2', 'PLL2 (528 MHz)', 'pll2', 0), ('pfd3', 'PLL2 PFD3', 'pfd3', 2 << 18), ('pll6', 'PLL6 (500 MHz)', 'pll6', 3 << 18)]
    else:
        nodes += [pfd('pfd0', 0, 3, 2), pfd('pfd2', 2, 3, 3), times('half', '24 MHz / 2', 1, 4, 'xtal', 1, 2),
                  span('pll1', 'Arm PLL (DIV_SELECT / 2)', 2, 4, 'half', 'CCM_ANALOG_PLL_ARM.DIV_SELECT', 0, 54, 108, 'mul', min=648 * MHZ, max=1296 * MHZ),
                  span('arm', 'ARM_PODF', 3, 4, 'pll1', 'CCM_CACRR.ARM_PODF', 0, 1, 8, 'div', offset=-1)]
        choices = [('pll2', 'PLL2 (528 MHz)', 'pll2', 0), ('pfd2', 'PLL2 PFD2', 'pfd2', 1 << 18), ('pfd0', 'PLL2 PFD0', 'pfd0', 2 << 18), ('pll1', 'Arm PLL', 'arm', 3 << 18)]
    nodes += [mux('pre', 'PLL clock (PRE_PERIPH_CLK_SEL)', 4, 2, 'CCM_CBCMR.PRE_PERIPH_CLK_SEL', choices),
              mux('periph', 'Core clock source (PERIPH_CLK_SEL)', 5, 1, 'CCM_CBCDR.PERIPH_CLK_SEL', [('pre', 'PLL clock', 'pre', 0), ('xtal', '24 MHz crystal', 'xtal', 1 << 25)]),
              span('core', 'Core clock (AHB_CLK_ROOT)', 6, 1, 'periph', 'CCM_CBCDR.AHB_PODF', 10, 1, 8, 'div', offset=-1, max=mhz * MHZ, consumer=True),
              span('ipg', 'Peripheral bus (IPG_CLK_ROOT)', 7, 1, 'core', 'CCM_CBCDR.IPG_PODF', 8, 1, 4, 'div', offset=-1, max=150 * MHZ, consumer=True),
              mux('persel', 'Timer clock source (PERCLK_CLK_SEL)', 8, 0, 'CCM_CSCMR1.PERCLK_CLK_SEL', [('ipg', 'IPG clock', 'ipg', 0), ('xtal', '24 MHz crystal', 'xtal', 0x40)]),
              span('perclk', 'Timer clock (PERCLK_CLK_ROOT)', 9, 0, 'persel', 'CCM_CSCMR1.PERCLK_PODF', 0, 1, 64, 'div', offset=-1, max=75 * MHZ, consumer=True)]
    return finish(graph(graph_id, title, 'MCUXpresso SDK fsl_clock.c, clock_config.c of the EVK boards; NXP data sheets of the parts', devices, 'core', {}, nodes), FLASH,
                  'The core voltage is raised by SystemInit when the core clock needs the overdrive range.')


def rt11xx(graph_id, title, devices, dual, big, mhz):
    def root(name, label, y, field, sources, limit, consumer=True):
        base = [('rc48', '24 MHz (48 MHz RC / 2)', 'rc48', 0), ('xtal', '24 MHz crystal', 'xtal', 1), ('rc400', '400 MHz RC', 'rc400', 2)]
        return [mux(name + 'mux', label + ' source', 4, y, f'{field}.MUX', [(o, text, node, value << 8) for o, text, node, value in base + sources]),
                span(name, label, 5, y, name + 'mux', f'{field}.DIV', 0, 1, 16, 'div', offset=-1, max=limit * MHZ, consumer=consumer)]
    pll3 = ('pll3', 'PLL3 (480 MHz)', 'pll3')
    nodes = [fixed('xtal', 'Crystal 24 MHz', 0, 0, 24 * MHZ), fixed('rc48', '48 MHz RC / 2', 0, 1, 24 * MHZ), fixed('rc400', '400 MHz RC', 0, 2, 400 * MHZ),
             times('half', '24 MHz / 2', 1, 0, 'xtal', 1, 2), span('armvco', 'Arm PLL (DIV_SELECT)', 2, 0, 'half', 'ANADIG_PLL_ARM_PLL_CTRL.DIV_SELECT', 0, 104, 208, 'mul'),
             {'id': 'armpll', 'label': 'Arm PLL output divider', 'kind': 'divider', 'x': 3, 'y': 0, 'options': [
                 {'id': str(d), 'label': f'/{d}', 'from': 'armvco', 'div': d, 'set': {'ANADIG_PLL_ARM_PLL_CTRL.POST_DIV_SEL': hexv(v << 15)}} for d, v in ((1, 3), (2, 0), (4, 1), (8, 2))]},
             times('pll3', 'PLL3 480 MHz', 1, 3, 'xtal', 20)]
    nodes += root('core', 'Cortex-M7 clock', 0, 'CCM_ROOT_M7', [('arm', 'Arm PLL', 'armpll', 4), (*pll3, 6)], mhz)
    if dual:
        nodes += [times('pll3x18', 'PFD input x 18', 2, 3, 'pll3', 18), span('pfd3', 'PLL3 PFD3 (/ N)', 3, 3, 'pll3x18', 'ANADIG_PLL_SYS_PLL3_PFD.PFD3_FRAC', 24, 12, 35, 'div')]
        nodes += root('m4', 'Cortex-M4 clock', 2, 'CCM_ROOT_M4', [('pfd3', 'PLL3 PFD3', 'pfd3', 4), (*pll3, 5)], 400 if big else 240)
    nodes += root('bus', 'Bus clock', 4, 'CCM_ROOT_BUS', [(*pll3, 4)], 240 if big else 200)
    nodes += root('lpsr', 'LPSR bus clock', 6, 'CCM_ROOT_BUS_LPSR', [(*pll3, 5)], 160 if big else 120)
    return finish(graph(graph_id, title, 'MCUXpresso SDK fsl_clock.c, clock_config.c of the EVK / FRDM boards; data sheets IMXRT1170CEC / IEC / AEC, AN14952', devices, 'core', {}, nodes), FLASH,
                  *(['SystemInit raises the core supply (internal DC-DC converter) to 1.1 V and enables the forward body bias above 600 MHz (Cortex-M7) or 240 MHz (Cortex-M4).'] if big else []))


def rt5xx_6xx(graph_id, title, devices, five, limit):
    fro = fixed('fro', 'FRO 192 MHz', 0, 0, 192 * MHZ) if five else fixed('fro', 'FFRO 48 MHz', 0, 0, 48 * MHZ)
    nodes = [fro, times('ref', 'PLL reference 24 MHz', 1, 2, 'fro', 1, 8 if five else 2),
             span('pll', 'System PLL (MULT)', 2, 2, 'ref', 'CLKCTL0_SYSPLL0CTL0.MULT', 16, 16, 22, 'mul'), times('pllx18', 'PFD input x 18', 3, 2, 'pll', 18),
             span('pfd0', 'Main PLL clock (PFD0)', 4, 2, 'pllx18', 'CLKCTL0_SYSPLL0PFD.PFD0', 0, 12, 35, 'div')]
    choices = [('fro', 'FRO 192 MHz' if five else 'FFRO 48 MHz', 'fro', 0)]
    if not five:
        nodes.append(fixed('sfro', 'SFRO 16 MHz', 0, 1, 16 * MHZ))
        choices.append(('sfro', 'SFRO 16 MHz', 'sfro', 1))
    choices.append(('pll', 'Main PLL', 'pfd0', 1 if five else 2))
    nodes += [mux('main', 'Main clock', 5, 0, 'CLKCTL0_MAINCLKSELB.SEL', choices),
              span('core', 'CPU / AHB clock (SYSCPUAHBCLKDIV)', 6, 0, 'main', 'CLKCTL0_SYSCPUAHBCLKDIV.DIV', 0, 1, 256, 'div', offset=-1, max=limit * MHZ, consumer=True)]
    result = finish(graph(graph_id, title, 'MCUXpresso SDK fsl_clock.c, clock_config.c of the EVK boards; data sheets IMXRT500EC, RT600', devices, 'core', {}, nodes),
                    'The FlexSPI clock is moved to the free running oscillator, so it does not depend on this tree.')
    result['notes'][0] = 'The clocks come from the internal oscillators, no crystal is needed.'
    if not five:
        result['notes'].append('275 MHz is the limit at 1.0 V core voltage. 300 MHz needs 1.13 V, which SystemInit does not set.')
    return result

def rt118x(graph_id, title, devices, dual):
    def root(name, label, y, field, sources, limit):
        base = [('rc24', '24 MHz RC', 'rc24', 0), ('rc400', '400 MHz RC', 'rc400', 1)]
        return [mux(name + 'mux', label + ' source', 4, y, f'{field}.MUX', [(o, text, node, value << 8) for o, text, node, value in base + sources]),
                span(name, label, 5, y, name + 'mux', f'{field}.DIV', 0, 1, 16, 'div', offset=-1, max=limit * MHZ, consumer=True)]
    nodes = [fixed('xtal', 'Crystal 24 MHz', 0, 0, 24 * MHZ), fixed('rc24', '24 MHz RC', 0, 1, 24 * MHZ), fixed('rc400', '400 MHz RC', 0, 2, 400 * MHZ),
             times('pll3', 'PLL3 480 MHz', 1, 3, 'xtal', 20)]
    if dual:
        nodes += [times('half', '24 MHz / 2', 1, 0, 'xtal', 1, 2), span('armvco', 'Arm PLL (DIV_SELECT)', 2, 0, 'half', 'ANADIG_PLL_ARM_PLL_CTRL.DIV_SELECT', 0, 104, 208, 'mul'),
                  {'id': 'armpll', 'label': 'Arm PLL output divider', 'kind': 'divider', 'x': 3, 'y': 0, 'options': [
                      {'id': str(d), 'label': f'/{d}', 'from': 'armvco', 'div': d, 'set': {'ANADIG_PLL_ARM_PLL_CTRL.POST_DIV_SEL': hexv(v << 15)}} for d, v in ((1, 3), (2, 0), (4, 1), (8, 2))]}]
        nodes += root('m7', 'Cortex-M7 clock', 0, 'CCM_ROOT_M7', [('arm', 'Arm PLL', 'armpll', 2), ('pll3', 'PLL3 (480 MHz)', 'pll3', 3)], 800)
    nodes += root('core', 'Cortex-M33 clock', 2, 'CCM_ROOT_M33', [('pll3', 'PLL3 (480 MHz)', 'pll3', 2)] + ([('arm', 'Arm PLL', 'armpll', 3)] if dual else []), 300)
    return finish(graph(graph_id, title, 'MCUXpresso SDK fsl_clock.c, clock_config.c of the EVK / FRDM boards; data sheet IMXRT1180EC', devices, 'core', {}, nodes),
                  'The FlexSPI clock stays as the boot ROM configured it, because the code runs from the FlexSPI flash.',
                  'SystemInit raises the core supply (internal DC-DC converter) above ' + ('600 MHz (Cortex-M7) or 240 MHz (Cortex-M33).' if dual else '240 MHz.'))


def rt7xx(graph_id, title, devices):
    dividers = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 192]
    nodes = [fixed('fro1', 'Internal oscillator FRO1 (192 MHz)', 0, 0, 192 * MHZ),
             {'id': 'core', 'label': 'Core clock (both Cortex-M33)', 'kind': 'divider', 'x': 1, 'y': 0, 'max': 192 * MHZ, 'consumer': True, 'options': [
                 {'id': str(d), 'label': f'/{d}', 'from': 'fro1', 'div': d, 'set': {'CLKCTL0_MAINCLKDIV.DIV': hexv(d - 1)}} for d in dividers]}]
    result = finish(graph(graph_id, title, 'MCUXpresso SDK fsl_clock.c, board.c of the EVK; data sheet IMXRT700EC', devices, 'core', {}, nodes),
                    'The XSPI clock stays as the boot ROM configured it, because the code runs from the XSPI flash.',
                    'Up to 192 MHz: faster clocks need a higher core voltage (compute core above 250 MHz, sense core above 205 MHz) and the PLL or FRO0.')
    result['notes'].remove(XTAL)
    return result


GRAPHS = {
    'imxrt101x_102x_500': rt10xx('imxrt101x_102x_500', 'NXP i.MX RT101x / RT102x clock tree (500 MHz)', [r'^MIMXRT10(11|15|21|24)[A-Z]{3}5[AB]$'], True, 500),
    'imxrt101x_102x_396': rt10xx('imxrt101x_102x_396', 'NXP i.MX RT101x / RT102x clock tree (396 MHz industrial)', [r'^MIMXRT10(11|15|21|24)[A-Z]{3}4[AB]$'], True, 396),
    'imxrt104x_106x_600': rt10xx('imxrt104x_106x_600', 'NXP i.MX RT104x / RT105x / RT106x clock tree (600 MHz)', [r'^MIMXRT10(4[1236]|5[12]|6[124])[A-Z]{3}6[AB]$'], False, 600),
    'imxrt104x_106x_528': rt10xx('imxrt104x_106x_528', 'NXP i.MX RT104x / RT105x / RT106x clock tree (528 MHz industrial)', [r'^MIMXRT10(4[1236]|5[12]|6[124])[A-Z]{3}5[AB]$'], False, 528),
    'imxrt115x_800': rt11xx('imxrt115x_800', 'NXP i.MX RT1151 / RT1152 clock tree (800 MHz)', [r'^MIMXRT115[12][A-Z]{3}8B$'], False, True, 800),
    'imxrt115x_600': rt11xx('imxrt115x_600', 'NXP i.MX RT1152 clock tree (600 MHz automotive)', [r'^MIMXRT1152A[HV]M6B$'], False, True, 600),
    'imxrt116x_600': rt11xx('imxrt116x_600', 'NXP i.MX RT1165 / RT1166 clock tree (600 / 240 MHz)', [r'^MIMXRT116[56]DVM6A$'], True, False, 600),
    'imxrt116x_500': rt11xx('imxrt116x_500', 'NXP i.MX RT1165 / RT1166 clock tree (500 / 240 MHz industrial)', [r'^MIMXRT116[56][CX]VM5A$'], True, False, 500),
    'imxrt1171_1172_1000': rt11xx('imxrt1171_1172_1000', 'NXP i.MX RT1171 / RT1172 clock tree (1 GHz)', [r'^MIMXRT117[12]DVMA[AB]$'], False, True, 1000),
    'imxrt1171_1172_800': rt11xx('imxrt1171_1172_800', 'NXP i.MX RT1171 / RT1172 clock tree (800 MHz)', [r'^MIMXRT117[12][AC]VM8[AB]$'], False, True, 800),
    'imxrt117x_1000': rt11xx('imxrt117x_1000', 'NXP i.MX RT1175 / RT1176 clock tree (1 GHz / 400 MHz)', [r'^MIMXRT117[56]D[HV]MA[AB]$'], True, True, 1000),
    'imxrt117x_800': rt11xx('imxrt117x_800', 'NXP i.MX RT1173 / RT1175 / RT1176 clock tree (800 / 400 MHz)', [r'^MIMXRT117[356][AC][HV]M8[AB]$'], True, True, 800),
    'imxrt118x': rt118x('imxrt118x', 'NXP i.MX RT118x clock tree (Cortex-M33 / Cortex-M7)', [r'^MIMXRT118([5679]|[CDE])[CX][VH][JM]8[BC]$'], True),
    'imxrt1181_1182': rt118x('imxrt1181_1182', 'NXP i.MX RT1181 / RT1182 clock tree (Cortex-M33)', [r'^MIMXRT118[12][CX]VP2[BC]$'], False),
    'imxrt7xx': rt7xx('imxrt7xx', 'NXP i.MX RT7xx clock tree (192 MHz)', [r'^MIMXRT7(35|58|98)SV?G(AWBR|FOB)$', r'^MIMXRT798SGVKB$']),
    'imxrt5xx': rt5xx_6xx('imxrt5xx', 'NXP i.MX RT5xx clock tree (200 MHz)', [r'^MIMXRT5(33|55|95)S(FFOC|FAWC|VFFOC)$'], True, 200),
    'imxrt6xx': rt5xx_6xx('imxrt6xx', 'NXP i.MX RT6xx clock tree (275 MHz at 1.0 V)', [r'^MIMXRT6(33|85)S(FFOB|FVKB|FAWBR|VFVKB)$'], False, 275),
}

if __name__ == '__main__':
    for name, item in GRAPHS.items():
        for problem in check_graph(item) or []:
            print(item['id'], problem)
        print(write_graph(item, f'nxp_imxrt/{name}.json'))
