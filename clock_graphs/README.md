# Clock graphs

Graphical clock-tree descriptions for the MikroE VS Code extension (and any other tool that
edits NECTO `def/<MCU>.json` clock registers). A graph never replaces the register
definitions: every choice in the diagram resolves to `config_registers` field values of the
MCU's definition, so the generated `core_header.h` (`VALUE_<REG>` + `FOSC_KHZ_VALUE`) and the
core's `systemInit` stay exactly as they are.

```
clock_graphs/
  manifest.json        packaging manifest: scripts/package.py releases this folder as clock_graphs.7z
  index.json           generated: which graph serves which MCU (scripts/clock_graphs/build_index.py)
  stm32/*.json         written by scripts/clock_graphs/stm32_graphs.py
  microchip_sam/*.json written by scripts/clock_graphs/microchip_sam_graphs.py
  ti/*.json            written by scripts/clock_graphs/ti_graphs.py
                       (also ti_am13, ti_cc2538, ti_cc32xx, ti_msp432e4, ti_mspm0h, ti_mspm33 and ti_simplelink _graphs.py)
  nxp_kinetis/*.json   written by scripts/clock_graphs/nxp_kinetis_graphs.py
  nxp_lpc/*.json       written by scripts/clock_graphs/nxp_lpc_graphs.py (LPC8xx, LPC11xx-LPC15xx SYSCON / FRO, LPC17xx / LPC40xx PLL0, LPC18xx / LPC43xx CGU, LPC51U68 / LPC5410x / LPC5411x / LPC546xx encoded SYSPLL, LPC55xx PLL0)
  nxp_mcx/*.json       written by scripts/clock_graphs/nxp_mcx_graphs.py (MCX C151 / C161 / C162 and MCX A SCG FRO12M / FRO_HF, SYSCON AHBCLKDIV)
  nxp_mcxn/*.json      written by scripts/clock_graphs/nxp_mcxn_graphs.py (MCX N)
  nxp_mcxe/*.json      written by scripts/clock_graphs/nxp_mcxe_graphs.py (MCX E)
  nxp_mcxl/*.json      written by scripts/clock_graphs/nxp_mcxl_graphs.py (MCX L)
  nxp_mcxw/*.json      written by scripts/clock_graphs/nxp_mcxw_graphs.py (MCX W, KW47, K32W148)
  nxp_kea/*.json       written by scripts/clock_graphs/nxp_kea_graphs.py (S9KEA)
  nxp_k70/*.json       written by scripts/clock_graphs/nxp_k70_graphs.py (MK70F)
  nxp_k32l3/*.json     written by scripts/clock_graphs/nxp_k32l3_graphs.py (K32L3A60)
  nxp_k32w0/*.json     written by scripts/clock_graphs/nxp_k32w0_graphs.py (K32W0x1, JN518x, QN90x0)
  nxp_lpc540/*.json    written by scripts/clock_graphs/nxp_lpc540_graphs.py (LPC540xx / LPC54S0xx)
  nxp_qn908x/*.json    written by scripts/clock_graphs/nxp_qn908x_graphs.py (QN908x)
  nxp_rw61x/*.json     written by scripts/clock_graphs/nxp_rw61x_graphs.py (RW61x)
  nxp_imxrt/*.json     written by scripts/clock_graphs/nxp_imxrt_graphs.py (i.MX RT)
  nxp_s32k/*.json      written by scripts/clock_graphs/nxp_s32k_graphs.py (S32K1, S32K3)
  toshiba/*.json       written by scripts/clock_graphs/toshiba_graphs.py
  nuvoton/*.json       written by scripts/clock_graphs/nuvoton_graphs.py
                       (km1m*.json: nuvoton_km1m_graphs.py)
  adi/*.json           written by scripts/clock_graphs/adi_graphs.py
                       (also adi_aducm_graphs.py: ADuCM36x, adi_max_graphs.py: MAX32xxx / MAX78xxx)
  nordic/*.json        written by scripts/clock_graphs/nordic_graphs.py
  espressif/*.json     written by scripts/clock_graphs/espressif_graphs.py (RISC-V ESP32-C/H/P/S31)
  gigadevice/*.json    written by scripts/clock_graphs/gigadevice_graphs.py (GD32, Arm and RISC-V)
                       (also gigadevice_new_graphs.py: GD32E53x, GD32H77x, GD32H78x)
  silabs/*.json        written by scripts/clock_graphs/silabs_graphs.py (EFM32, EFR32, EZR32, SIxG301 and modules)
  hpmicro/*.json       written by scripts/clock_graphs/hpmicro_graphs.py (HPM5301, RISC-V)
  renesas_rx/*.json    written by scripts/clock_graphs/renesas_rx_graphs.py
  renesas_rl78/*.json  written by scripts/clock_graphs/renesas_rl78_graphs.py
  renesas_synergy/*.json    written by scripts/clock_graphs/renesas_synergy_graphs.py
  renesas_smartbond/*.json  written by scripts/clock_graphs/renesas_smartbond_graphs.py
  infineon/*.json      written by scripts/clock_graphs/infineon_graphs.py (XMC1/XMC4, PSOC 4, FM0+/FM3/FM4)
                       (also infineon_analog_graphs.py: PMG1 / CCG, original PSoC 4, TLE98xx, IMC300 / IMD700, CYW20829; infineon_cat1_graphs.py: PSoC 6, PSOC C3, XMC5000 / XMC7000, TRAVEO T2G, EZ-USB FX)
  microchip_pic32/*.json written by scripts/clock_graphs/microchip_pic32_graphs.py (mikroC and XC32)
  microchip_pic32c/*.json written by scripts/clock_graphs/microchip_pic32c_graphs.py (ARM PIC32C)
  avr/*.json           converted from the mikroC AVR definitions by scripts/clock_graphs/convert_avr.py
  microchip_pic/*.json converted from the mikroC/XC8 PIC definitions by scripts/clock_graphs/convert_pic.py
  microchip_pic_usb/*.json written by scripts/clock_graphs/microchip_pic_usb_graphs.py (USB PIC16/PIC18: CPUDIV/PLLDIV)
  microchip_dspic/*.json written by scripts/clock_graphs/microchip_dspic_graphs.py (dsPIC30F/dsPIC33F/E, PIC24F/H/E)
  renesas_ra/*.json    converted from Renesas FSP packs by scripts/clock_graphs/convert_fsp_ra.py
                       (ra6b1.json: written by scripts/clock_graphs/renesas_rafw_graphs.py, RA for Wireless)
  sonix/*.json         written by scripts/clock_graphs/sonix_graphs.py (SN32F1/F2/F7/F8)
                       (also sonix_new_graphs.py: SN32F22x, SN32F71x/B, SN32F73x)
  hdsc/*.json          written by scripts/clock_graphs/hdsc_graphs.py (HC32 Cortex-M0+ and Cortex-M4)
                       (also hdsc_new_graphs.py: HC32A136, HC32A4A0, HC32F4A2, HC32F4A8, HC32F467, HC32M423)
  cmsemicon/*.json     written by scripts/clock_graphs/cms_graphs.py (BAT32/CMS32 Cortex-M0+, BAT32G439)
  geehy/*.json         written by scripts/clock_graphs/geehy_graphs.py (APM32 / G32)
                       (also geehy_new_graphs.py: APM32A003, APM32A072, G32F002, G32F037, G32F401)
  holtek/*.json        written by scripts/clock_graphs/holtek_graphs.py (HT32 CKCU, HT32F49x Artery-compatible CRM)
```

Do not edit the JSON files by hand: change the generator and run it again, then
`python scripts/clock_graphs/build_index.py` and `python scripts/clock_graphs/validate.py`.
The `Clock graphs` workflow fails a pull request whose `index.json` is stale or whose graphs
do not validate.

## Data sources and licensing

* **STM32** graphs are written by hand from the STM32 reference manuals and datasheets. No
  STM32CubeMX database content is used (its SLA0048 license forbids open-source
  redistribution).
* **Toshiba** graphs (TMPM3H, TMPM4K, TMPM4L) and **NXP Kinetis** MCG graphs (K20/K5x/K60, K22F/K64F, K65/K66,
  K80/K82, KV4x, KV5x) are written by hand from the reference manuals. The NXP Kinetis KE02 / KE04 / KE06 (ICS),
  KE1xZ / KE1xF / KL28 / K32 L2A and KW45 (SCG) graphs, and the internal-source MCG graphs of the other Kinetis
  families (MCG_Lite HIRC; MCG FEI for KL / K1x-K6x / KM / KV1x / KV46 / KW; IRC48M FEE / PEE for K02F / KV3x / KS2x /
  K24 / K26-K28 / K8x / KL82) follow the NXP data sheets (device clock specifications) and the MCUXpresso SDK
  fsl_clock.c / board clock_config.c files. The Toshiba TMPM4G, TMPM4GN/GQ/GR, TMPM4N,
  TMPM4K0-K4 (xA / xB), TMPM4KH, TMPM4KL-KQ, TMPM4M and TMPM4H graphs follow the Toshiba DFPs (system_TMPM4*.c,
  SVD), the TMPM471 graph the TX04-M471 DFP; the TX03 graphs (TMPM33x, TMPM34x, TMPM361-369, TMPM37x, TMPM38x,
  TMPM3U, TMPM3V) use only the PLLSET constants of the Toshiba system_TMPM3xx.c files (Toshiba GitHub CMSIS
  packages, TX03 DFPs); the TMPM36BFY graph uses the PLLSET constants of Toshiba's system_TMPM36B.c (Keil TMPM3
  DFP), the TMPM36BF10 graph (64 MHz PLL) those of the IAR TMPM36BF10-SK example (register value = PLLSET << 1). The
  TMPM390 / 395 graph (no PLL) follows Toshiba's system_TMPM390.c / system_TMPM395.c: internal oscillator about 9.91
  MHz and GEAR only. The TMPM4L1 / L2 (non-A) graph follows the TXZ4-M4L1 DFP and the TMPM4V graph the
  TXZplus4E-M4V DFP; the TMPM4L (xA) and TMPM4V PLL0SELCORR values are Toshiba's TXZ+4E constants (Fosc / 333 kHz).
  The TX04 (TMPM440, TMPM461 / 462, TMPM46B, TMPM470 / 475) and TX00 (TMPM036 / 037, TMPM061, TMPM066-068,
  TMPM072-074) graphs use the PLLSET / PLL0SET constants of the Toshiba system files in the Keil TMPM4 / TMPM0 DFPs
  (TMPM461 / 462: the datasheet PLLSET table); TMPM061 has no PLL and on TMPM066-068 fc = fPLL / 4.
  `toshiba_graphs.py --defs` checks every Toshiba definition against its graph.
* **Texas Instruments** graphs (TM4C123, TM4C129, MSPM0, MSPM0C1103/C1104), **Nuvoton** (M2354) and **Analog
  Devices** (MAX32690) graphs are written by hand from the datasheets / reference manuals.
* **Nuvoton** classic Cortex-M0 graphs (NUC100/120/130/140, NUC122, NUC123, NUC200/220, NUC2201, NUC230/240,
  NUC131/1311, NUC029xAN/xDE/xEE, M051/M058S, M0518, M0519, NM1330, NM1500, M071M, M071R/S), Mini51/52/54,
  NUC029FAE, Mini55, Mini57, Mini58 (+ NM1100/NM1120/NM1200/NM12x0/NM1810), Nano100A/B, Nano102/112, Nano103,
  M0564/NUC126/NUC1261/NUC029xGE/M071Q/V, NUC121/125, M031/M032, M031G, M030G/M029G, M091, M0A21/M0A23,
  M251/M252/M253/M254/M256/M258, CM2052/CM2053, M261/M262/M263, M2351, NUC1262/NUC1263, M2003, M2003xI/xJ,
  CM2003, M2A23, M2L31, M2U51/M2U54/CM2U5x, M451/M452/M453/M4TK/M4521/M471M, NUC472/442, M471, M480, M433,
  M460, NUC505, M3331, CM3031 and M3351 graphs are written from the
  OpenNuvoton BSPs (device headers, clk.c PLL limits) for the registers the core_packages system library applies
  (`system/src/nuvoton/<folder>/init_clock.c`); `nuvoton_graphs.py --defs` checks graph HCLK == definition clock.
* **Microchip SAM** graphs (SAM E70/S70/V70/V71/V71RT, G51/G53/G54/G55, SAM4E/4N/4S/4SA/4SD, SAM4L,
  D09/D10/D11/D20/D21/DA1/R21/HA0/HA1, C20/C21, L21/L22/R30/R34/R35, D51/E51/E53/E54, RH71/RH707) are
  written by hand from the datasheets' clock chapters (PMC, SYSCTRL/GCLK/PM, OSCCTRL/GCLK/MCLK, SCIF/PM/BPM).
* **Microchip PIC32C** (ARM) graphs (PIC32CX SG41/SG60/SG61, PIC32CZ CA70/MC70, PIC32CX MTG and dual-core MTC/MTSH (both cores),
  PIC32CX SG12, PIC32CX BZ2/BZ3/BZ6, PIC32CZ CA80/CA90/CA91) are written by hand from the datasheets'
  clock chapters; SG41/SG6x and CA70/MC70 reuse the SAM D5x/E5x and SAM E70 clock trees they share.
  MPLAB Harmony csp clock plibs were used only to cross-check defaults and limits.
* **Nordic Semiconductor** graphs (nRF51, nRF52, nRF5340 application core, nRF91, nRF54L) are written by hand
  from the product specifications' CLOCK/OSCILLATORS chapters; register addresses and reset values were
  checked against the Nordic MDK (https://github.com/NordicSemiconductor/nrfx, bsp/stable/mdk).
* **Espressif** graphs (ESP32-C2, C3, C5, C6, C61, H2, P4, S31) are written by hand from the technical reference
  manuals' Reset and Clock chapters and cross-checked against ESP-IDF (https://github.com/espressif/esp-idf,
  Apache-2.0): rtc_clk_cpu_freq_mhz_to_config() and clk_tree_ll.h of each chip.
* **HPMicro** graphs (HPM5301) are written by hand from the register definitions and clock drivers of the
  HPM SDK (https://github.com/hpmicro/hpm_sdk, BSD-3-Clause): PLLCTLV2, SYSCTL clock nodes and PCFG DCDC.
* **Infineon** graphs (XMC1100/1200/1300, XMC1400, XMC4000, PSOC 4 with and without EXCO, FM0+ S6E1A/S6E1C,
  FM3 MB9A/MB9B, FM4 S6E2/MB9B160-560) are written by hand from the reference manuals' clock chapters (SCU,
  SRSS/EXCO, CRG) and the data sheets' operating limits, for the registers the core_packages system library
  applies (`system/src/infineon/<group>/init_clock.c`). The FM graphs also check the headroom the trimmed
  high-speed CR needs when it feeds the PLL (3-5 % below the data sheet maximum).
* **Renesas RX/RL78**, **GigaDevice GD32VF103** and **Microchip PIC32** graphs are written by hand from
  the hardware manuals / family reference manuals (Renesas Smart Configurator data was used only to
  cross-check limits, never copied).
* **AVR** and **PIC10/12/16/18** graphs are converted from the oscillator fuses of MikroE's own NECTO
  definitions (`convert_avr.py`, `convert_pic.py`, run locally against core_packages); their
  internal-oscillator frequency, when chosen at runtime, is entered by the user.
* **Microchip USB PIC16/PIC18** graphs (PIC18F2455/2550/4455/4550 family, PIC18FxxJ50/J53/J13, PIC18F8xJ5x,
  PIC18FxxJ94/J99, PIC18F13K50/14K50, PIC18F2xK50/45K50, PIC16F145x) and **dsPIC/PIC24** graphs (dsPIC30F,
  dsPIC33F/PIC24H, dsPIC33E/PIC24E/dsPIC33EV, PIC24F) are written by hand from the data sheets and family
  reference manuals (Oscillator sections). Their fuse values come from the parts' EDC files (`<MCU>.PIC`, `edc/`
  folder of the Microchip device family packs, Apache-2.0), run locally with `--edc`. Settings programmed in code
  stay runtime choices: the dsPIC33/PIC24H/E PLL output (CLKDIV/PLLFBD) and the internal oscillator frequency are
  entered, FRC postscalers (FRCDIV/RCDIV) are dropdowns with their reset value.
* **Sonix** graphs (SN32F100, SN32F230/240/240B/240C/240D, SN32F250, SN32F260, SN32F280/290, SN32F700/700B,
  SN32F750/750D, SN32F760/760B/760C/760D, SN32F770, SN32F780/790, SN32F800) are written by hand from the Sonix
  device family packs (SN32F1/F2/F7/F8_DFP: `system_SN32Fxxx.c` configuration-wizard PLL limits and the SVD SYS0
  registers) for the registers the core_packages system library applies (`system/src/sonix/<sub-series>/init_clock.c`);
  `sonix_graphs.py --defs` checks graph HCLK == definition clock.
* **HDSC** HC32 Cortex-M0+ graphs (HC32F003/F005/L110 SYSCTRL, HC32F030/F072/L07x/L13x/F17x/L17x/F19x/L19x
  SYSCTRL + PLL, HC32F115/F120/M120 CMU, HC32L15/F14x/M14x/F15x reset clock) and Cortex-M4 graphs
  (HC32F334/F448/F451/F452/F460/F472/F4A0 CMU: HRC/MRC/LRC/XTAL/PLL, bus dividers; PLL sources from the XHSC LL
  clk driver and the RT-Thread EV board SystemClock_Config) are written by hand from the HDSC
  device packs (github.com/hdscmcu/pack: device headers, `system_*.c`) and the HDSC DDL sysctrl/flash/clk/efm
  drivers, for the registers the core_packages system library applies (`system/src/hdsc/<folder>/init_clock.c`).
  `RCH_CR.RCH_FREQ`/`RCL_CR.RCL_FREQ` are factory-trim slot numbers; PLL/XTH range fields are derived.
  `hdsc_graphs.py --defs` checks graph HCLK == definition clock.
* **CMSemicon** BAT32/CMS32 Cortex-M0+ graphs (RL78-style CGC) and the BAT32G439 (Star-MC1) graph are written by
  hand from the vendor `system_<part>.c` files (user option byte tables, `SystemInit`, `CLK_GetCoreFreq`; the
  CMSemicon packs themselves could not be downloaded) for the registers the core_packages system library applies
  (`system/src/cmsemicon/<folder>/init_clock.c`). fCLK = fIH, the HOCO output selected by the user option byte at
  flash + 0xC2 (`OPT_HOCO.FRQSEL`, programmed with the image); three FRQSEL encodings (BAT32 line, CMS32 line,
  CMS32M67xx); families without a public vendor file use their product line's encoding (graph `source` says so).
  BAT32G439: option byte at flash + 0x402 and fIH / PLLD x PLLM / PDIV (CGC_PLLCR/CGC_MCKC). The Cortex-M0
  CMS32F030/F033/F035/M5xxx/MEBIKE (SYSCON) parts have no graph. `cms_graphs.py --defs` checks graph fCLK ==
  definition clock.
* **GigaDevice** GD32 graphs (all except the GD32VF103) are written by hand from the GigaDevice firmware libraries
  (`system_gd32<series>.c`, `gd32<series>_rcu.h`, `rcu_clock_freq_get`) and the data sheets (clock limits) for the
  registers the core_packages system library applies (`system/src/gigadevice/<folder>/init_clock.c`): the classic RCU
  (IRC8M / 2, HXTAL or IRC48M / PREDV x PLLMF; connectivity-line parts with PLL1 before PREDV0), the L23x, M53x and
  F50x variants of it, the RCU_PLL parts (F4xx, F527, A490, W515, F5HC, G5x3, H7xx PLL0), the C2x1 (IRC48M divider, no
  PLL) and the RISC-V GD32VW553 (PLLDIG, VCO fixed at 960 MHz). `gigadevice_graphs.py --defs` checks graph CK_AHB
  (GD32H7: CK_SYS) == definition clock.
* **Silicon Labs** graphs (EFM32, EFR32, EZR32, SiBG301 / SiMG301 and the BGM / FGM / MGM / ZGM / WGM / RM21Z modules) are
  written by hand from the Silicon Labs device headers and clock drivers (Gecko SDK / Simplicity SDK `em_cmu.c`, clock
  manager) and the data sheets (clock limits) for the registers the core_packages system library applies
  (`system/src/silabs/<folder>/init_clock.c`): Series 0 CMU (HFRCO band, HFXO, USHFRCO / 2 on the HG; HFCLKDIV,
  HFCORECLKDIV), Series 1 CMU (HFRCO band or HFXO / HFPRESC / HFCOREPRESC), Series 2 (FSRCO, HFRCODPLL free running or
  locked to HFXO, HFXO; HCLKPRESC, PCLKPRESC) and Series 3 (the same plus SOCPLL). The 8051 (EFM8, C8051) and SiWG917
  parts have no graph. `silabs_graphs.py --defs` checks graph core clock == definition clock and that graph and
  definition offer the same values.
* **Geehy** APM32 / G32 graphs are written by hand from the Geehy device packs (Keil index: `system_<part>.c`,
  RCM drivers, SVD files) for the registers the core_packages system library applies
  (`system/src/geehy/<folder>/init_clock.c`): the STM32F0-style RCM of the APM32F030/F051/F07x/F091/A091/E030/F035/
  M3514 (HSI 8 MHz, HSE, HSI48 where present, PLL = HSI / 2 or source / PLLDIV x 2..16), the STM32F1-style RCM of the
  APM32F103/E103/A103/S103/F402/F403 (PLL = HSI / 2 or HSE / 1-2 x 2..16) and of the APM32F105/F107 connectivity
  line (PLLPSC1 from HSE or PLL2, PLL x 4..9 or 6.5), the STM32F4-style RCM of the APM32F405/F407/F411/F415/F417/
  F423/F425/F427/F465, APM32A407 and G32F462/F463/F464 (HSI 16 MHz or HSE / PLLB x PLL1A / PLL1C, USB clock VCO /
  PLLD, APB3 on the G32F46x), the S32K-style SCG of the APM32F445/F446 (RUN mode: HSI 48 MHz or LSI 8 MHz / core,
  bus and slow dividers), the G32F031/G32M3114/G32M3115/G32M3122 RCC (HSI 64 MHz / HSIDIV, AHB / APB dividers) and
  G32M3101 SCU (HSI 64 MHz or LSI 32.768 kHz, HDIV / PDIV), the APM32F003 master clock
  switch (HIRC 48 MHz / HIRCDIV, HXT, LIRC; / CPUDIV) and the BMP561 dividers (HSICLK 4 MHz). `geehy_graphs.py --defs`
  checks graph HCLK == definition clock.
* **Holtek** graphs are written by hand from the Holtek HT32_DFP 1.0.81 system files (`system_ht32f5xxxx_NN.c`,
  `system_ht32l5xxxx_01.c`, `system_ht32f1xxxx_NN.c`, `system_ht32f175x_275x.c`, `system_ht32f0006.c`,
  `system_ht32f5826.c`, `system_ht32f125x.c`, `system_ht32f4xxxx_01.c`, `system_ht32f7xxxx_01.c`) for the registers
  the core_packages system library applies
  (`system/src/holtek/<folder>/init_clock.c`): the HT32 CKCU (PLL input HSE or HSI, optionally / 2 by REFDIV, VCO =
  input x NF2, PLL = VCO / NO2, CK_SYS = PLL, HSE, HSI or LSI, CK_AHB = CK_SYS / AHBPRE), with the VCO, PLL and CK_AHB
  limits of each system file; one graph per system file group and maximum CK_AHB (the database max_speed where it is
  below the system file limit). The HT32F490x1 / HT32F491x3 / HT32F493x5 (Holtek DFPs 1.0.3 / 1.0.6 / 1.0.8) are
  register compatible with the ArteryTek AT32F425 / AT32F423 / AT32F403A and use the artery_graphs builders. The
  HT32F675x5 / HT32F67593 graph is the fixed 64 MHz CPU clock set by the boot ROM (the packs document no clock
  registers).
* **MindMotion** MM32 graphs are written by hand from the MindMotion device packs (Keil index: `system_<part>.c`,
  SVD files) and the MindMotion SDKs (github.com/mm32) for the registers the core_packages system library applies
  (`system/src/mindmotion/<folder>/init_clock.c`): the HSI-only RCC of the MM32F0010/F003/F031 (x4/x6)/L050/L051/
  W051/SPIN05 (HSI 48 or 72 MHz with RCC_CR.HSI_72M; SYSCLK = HSI / 6, HSE, HSI or LSI), the classic PLL in RCC_CR of
  the MM32F0130/F031 (x8/xB)/F032/F103/L06x/L07x/L3/W0133/W06/W07/W3/SPIN06/SPIN2x (PLL = HSI / 4 or HSE / 1-2 x
  (PLLMUL + 1) / (PLLDIV + 1)) and the RCC_PLLCFGR PLL of the MM32F0140/F0270/F3270/SPIN0280 (PLL = HSI 8 MHz or
  HSE / 1-2 x (PLL_DN + 1) / (PLL_DP + 1)). The MM32F0120 (HSI 144 MHz / 2), MM32F0160/G0020/L0020 (RCC_PLLCFGR PLL
  = input / (PLLDIV + 1) x (PLLMUL + 1)), MM32G0001 (HSI 48 MHz) and MM32SPIN0230 (HSI 60 MHz) graphs come from the
  MindMotion SDKs, as do the MM32F5270/F5330/F5370 (Star-MC1) graphs (RCC_PLL1CFGR PLL1 = input
  [/ (PLL1PDIV + 1)] / (PLL1DIV + 1) x (PLL1MUL + 1)). MM32P021 (OTP) has no graph. `mindmotion_graphs.py --defs` checks graph
  HCLK == definition clock.
* **Renesas RA** graphs are converted from the `<clock>` section of the FSP MCU packs
  (`.module_descriptions/Renesas##BSP##<family>##fsp####<version>.xml`), part of the RA MCU BSP
  released by Renesas under BSD-3-Clause (see https://github.com/renesas/fsp/blob/master/LICENSE.md).
  Each converted file names its FSP version in `source`. RA6B1 (RA for Wireless) has its own clock generator
  (CRG_TOP) and no `<clock>` section in the FSP pack: `renesas_rafw_graphs.py` writes its graph by hand from the
  datasheet (sys_clk = RCHS / XTAL32M / XTAL64M / PLL 128 MHz, HCLK = sys_clk / HCLK_DIV, PCLK = HCLK / PCLK_DIV,
  lp_clk = RCLP / RCX / XTAL32K); `--defs` checks graph HCLK == definition clock.

## Graph format (schema 1)

A graph is a directed graph of nodes. Every node outputs one frequency (Hz). Frequencies flow
from sources through muxes, dividers and multipliers to outputs.

```jsonc
{
  "schema": 1,
  "id": "stm32f4",                       // unique, also the file name
  "title": "STM32F4 system clock tree",
  "vendor": "STMicroelectronics",
  "source": "RM0090 / RM0368 / RM0383 / RM0390 / RM0402 / RM0430",
  "devices": ["^STM32F4"],               // regular expressions on the MCU name (MCU_NAME)
  "fosc": "hclk",                        // node whose frequency becomes FOSC_KHZ_VALUE
  "inputs": {                            // user-entered frequencies, one per source node
    "hse": { "label": "HSE", "default": 8000000, "min": 4000000, "max": 26000000 }
  },
  "settings": ["RCC_CR.HSEBYP", "SVRANGE.VRANGE"],  // plain field dropdowns shown with the diagram
  "nodes": [ ... ],
  "derive": [ ... ],
  "constraints": [ ... ],
  "variants": [ ... ]
}
```

### Nodes

```jsonc
{
  "id": "pllm",                 // [a-z0-9_]+
  "label": "/M",
  "kind": "divider",            // source | mux | divider | multiplier | output (drawing hint only)
  "x": 2, "y": 3,               // grid position (column, row)
  "tooltip": "VCO input must be 1-2 MHz",
  "options": [ ... ],           // or "range", or "input" (source fed by inputs[id])
  "default": "8",               // option chosen when no bound field decides (unbound nodes)
  "min": 950000, "max": 2100000,  // allowed output frequency (Hz)
  "consumer": true,             // the clock is used: keeps everything feeding it enabled
  "enable": { "field": "RCC_CR.PLLON", "on": "01000000", "off": "00000000", "auto": "both" },
  "bypass": "sel.pllsrc == 'hsi2'"  // expression: when true the node passes its input through
}
```

**Options.** The node outputs `base * mul / div` of its selected option, where `base` is the
frequency of node `from`, or 1 Hz when `from` is absent (so a fixed oscillator is an option
with `"mul": 16000000`). `"mul": 0` turns the clock off.

```jsonc
{ "id": "hse", "label": "HSE", "from": "hse", "mul": 1, "div": 1,
  "set": { "RCC_PLLCFGR.PLLSRC": "00400000" } }
```

`when` (optional) is an expression: the option is offered only while it holds. Use it when one
field value means different factors depending on another choice, e.g. the Kinetis FLL divider
`MCG_C1.FRDIV` (/1-128 from the 32 kHz oscillator, /32-1536 from a MHz oscillator).

`keeps` (optional) lists nodes the option needs running although it does not take its frequency
from them, e.g. a 480 MHz USB PLL that needs the main crystal: `"keeps": ["main_xtal"]`.

`set` lists the register field values the option writes. **Values are absolute register bit
values in hex**, exactly like `config_registers[].fields[].settings[].value` in the NECTO
definitions (already shifted into position), so one value fits every MCU of a family even when
a field is wider on some parts. A field written `A|B` means "field A, or field B on MCUs that
name it so"; a leading `?` (`?MCLKCFG.USEHSCLK`) means "write it when the MCU has it" (a missing
optional field does not make the option unavailable). A value written `VALUE/MASK`
(`00000008/0000000E`) sets only the masked bits and keeps the rest of the field, e.g. an AVR clock
source inside `SUT_CKSEL` that keeps the chosen start-up time.

The selected option is the one whose `set` matches the current register values; an option
whose values the MCU definition does not offer is unavailable on that MCU.

**Range.** Long numeric factors are written as a range instead of a list:

```jsonc
"range": { "from": "pllm", "op": "mul", "min": 50, "max": 432,
           "field": "RCC_PLLCFGR.PLLN", "lsb": 6, "scale": 1, "offset": 0 }
```

Factor `n` writes `(n * scale + offset) << lsb` to `field`.

**Enable.** Oscillators, PLLs and PLL outputs are switched by usage. A node is *active* when a
`consumer` node reaches it through the selected options and its frequency is not 0. An active
node writes `enable.on`; an inactive one writes `enable.off` when `auto` is `both` (`on` never
switches the clock off, for clocks the reset code runs from).

### Symbolic fuses

XC compilers name configuration fuses (`config_words`, field `<label_group>.<key>`) with symbols
instead of numbers (`DEVCFG1.FNOSC = PRIPLL`). A graph lists them once, mapped to the numeric
values it is written in, so the same graph drives mikroC (numeric `config_registers`) and XC:

```jsonc
"symbols": { "DEVCFG1.FNOSC": { "FRC": "00000000", "FRCPLL": "00000001", "PRI": "00000002", "PRIPLL": "00000003" } }
```

### Derived fields

Fields that follow from frequencies (for example the H7 PLL input range) are written by the
graph, never by the user:

```jsonc
{ "field": "RCC_PLLCFGR.PLL1RGE", "cases": [
    { "when": "f.divm1 < 2000000", "value": "00000000" },
    { "when": "f.divm1 < 4000000", "value": "00000004" } ],
  "default": "0000000C" }
```

### Constraints

```jsonc
{ "expr": "f.pllm >= 950000 && f.pllm <= 2100000", "message": "VCO input must be 0.95-2.1 MHz" }
```

Expressions use numbers (`48e6`, `0x400`), strings (`'hse'`), `f.<node>` (frequency in Hz),
`sel.<node>` (selected option id), `in.<input>` (input frequency), `reg("REG.FIELD")`
(current absolute field value), `!`, unary `-`, `* / %`, `+ -`, `< <= > >=`, `== !=`, `&&`,
`||` and parentheses. A false constraint is shown as an error and blocks the build.

### Variants

Per-part limits inside a family; every variant whose `devices` match applies, in order:

```jsonc
{ "devices": ["^STM32F401"], "limits": { "hclk": { "max": 84000000 } },
  "constraints": [ ... ], "inputs": { "hse": { "max": 26000000 } } }
```

## Compilers

A graph only drives definition fields, so it serves every compiler whose definition has them:
GCC/Clang/LLVM cores apply the values in their system code, mikroC writes `config_registers`
itself (from the generated `.jcfg`), and XC8/XC32 turn `config_words` into fuse pragmas (through
`symbols`).

## index.json

Generated, never edited:

```json
{ "schema": 1, "graphs": [ { "id": "stm32f4", "file": "stm32/stm32f4.json", "vendor": "STMicroelectronics", "devices": ["^STM32F4"] } ] }
```

A tool picks the first graph with a `devices` expression matching the MCU name, then checks
every bound field against the MCU definition. MCUs without a matching graph keep the register
view.
