# CPU candidates for vm-host-02

Researched 2026-12-18 (Intel ARK, PassMark, Intel's 8th/9th-gen datasheet; prices from search
results). **[I]** marks inference.

**Prices are asking prices**, seen in search-result summaries of eBay listings on 2026-12-18.
eBay's pages refused automated reads, so no sold listing was read. Treat them as rough.

## T parts (35 W)

- All have UHD 630 graphics and VT-d.
- "Dell" means on Dell's 3070 Micro list.
- × is relative to the i3-9100T, on PassMark's averages.

| CPU | Dell | Cores/threads | Base/turbo GHz | DDR4 | PassMark multi | × | Single | × | Asking USD |
|---|---|---|---|---|---|---|---|---|---|
| i3-9100T (now) | yes | 4/4 | 3.1/3.7 | 2400 | 5,636 | 1.00 | 2,116 | 1.00 | 20–25 |
| i3-9300T | yes | 4/4 | 3.2/3.8 | 2400 | 6,287 | 1.12 | 2,296 | 1.09 | 41–45 |
| i5-9400T | yes | 6/6 | 1.8/3.4 | 2666 | 8,082 | 1.43 | 2,055 | 0.97 | 40–75 |
| i5-9500T | yes | 6/6 | 2.2/3.7 | 2666 | 8,012 | 1.42 | 2,107 | 1.00 | 35–40 |
| i5-9600T | no | 6/6 | 2.3/3.9 | 2666 | 9,564 | 1.70 | 2,416 | 1.14 | 40–125 (one sale: 47) |
| i7-9700T | yes | 8/8 | 2.0/4.3 | 2666 | 10,587 | 1.88 | 2,421 | 1.14 | 80–150 |
| i9-9900T | no | 8/16 | 2.1/4.4 | 2666 | 13,016 | 2.31 | 2,457 | 1.16 | 230–290 |
| i5-8500T | yes | 6/6 | 2.1/3.5 | 2666 | 7,721 | 1.37 | 1,995 | 0.94 | 30–35 |
| i5-8600T | no | 6/6 | 2.3/3.7 | 2666 | 9,144 | 1.62 | 2,260 | 1.07 | 33–40 |
| i7-8700T | yes | 6/12 | 2.4/4.0 | 2666 | 10,203 | 1.81 | 2,298 | 1.09 | 70–137 |

- **PassMark averages mix systems with different power limits,** so T-part scores say little about
  this box.
  - [I] That is the likely reason the i5-9500T averages below the slower-clocked i5-9400T.
  - [I] Under the 3070's own 35 W limit, the six-core T parts should land close together on
    sustained multi-thread work, and differ mainly in single-core turbo.
- **Per core:** the i5-9400T, i5-9500T and i5-8500T are no faster than the i3-9100T.
- **Memory:** every i5, i7 and i9 runs DDR4-2666; the i3s run 2400.

## 65 W parts, for comparison

Dell lists none of them for the 3070 Micro.

| CPU | Cores/threads | Base/turbo GHz | PassMark multi | × | Single | × | Asking USD | T part asking USD |
|---|---|---|---|---|---|---|---|---|
| i5-9500 | 6/6 | 3.0/4.4 | 9,840 | 1.75 | 2,564 | 1.21 | 40–55 | 35–40 |
| i5-9600 | 6/6 | 3.1/4.6 | 10,327 | 1.83 | 2,687 | 1.27 | 54–82 | 40–125 |
| i7-9700 | 8/8 | 3.0/4.7 | 13,161 | 2.34 | 2,741 | 1.30 | 70–120 | 80–150 |
| i9-9900 | 8/16 | 3.1/5.0 | 16,316 | 2.89 | 2,799 | 1.32 | 164–220 | 230–290 |
| i7-8700 | 6/12 | 3.2/4.6 | 12,732 | 2.26 | 2,624 | 1.24 | 60–100 | 70–137 |

- **Their PassMark lead over the T parts:** +8% to +25% multi-thread.
  - [I] It comes from running above 35 W.
  - [I] Held to 35 W, both chips in a pair are power-limited, and should land near each other.
    Nobody has published that comparison.
  - ARK shows the same stepping within the 9700/9700T and 9900/9900T pairs (R0).
- **Prices:** T and 65 W asking prices overlap, except the i9s. The i9-9900T asks about $50–70 more
  than the i9-9900.

## Steppings and hardware fixes

Three of Intel's transient-execution issues matter most on a VM host: Meltdown, L1TF and MDS.
Whether a part is affected depends on its stepping.

| Stepping (ARK) | CPUID | Candidates | Meltdown | L1TF | MDS |
|---|---|---|---|---|---|
| U0 | 906EA | i5-9400T, i5-9500T, i5-9600T, i5-8500T, i5-8600T, i7-8700T | software fix | microcode + software | microcode + software |
| R0 | 906ED [I] | i7-9700T, i9-9900T | not affected | not affected | not affected |

- **Status:** from Intel's affected-processor list, read 2026-12-18. MDS covers its three
  variants (fill buffer, store buffer, load port).
- **CPUIDs:**
  - Microsoft's microcode KB lists the i7-8700T, i5-8500T and i5-8600T under 906EA.
  - [I] R0 is 906ED. R0 followed P0 (AnandTech), and Intel's list has 906EC, then 906ED, for
    Coffee Lake S.
  - If R0 were 906EC instead: that row is also not affected by Meltdown or L1TF, but is affected
    by MDS.
- **The current nodes:** vm-host-01's i5-9500T is U0. ARK lists the i3-9300T as B0; [I] the i3s are
  CPUID 906EB, which has no row in Intel's list.
- **What the kernel does on an affected part** (v7.0 docs):
  - **Meltdown:** page-table isolation, which has a runtime cost on kernel entry and exit.
  - **L1TF:**
    - Its default flushes the L1D on VM entry, conditionally, and leaves SMT on.
    - With SMT on, the status reads "VMX: SMT vulnerable".
    - Preventing the SMT issues may need SMT off.
  - **MDS:**
    - Its mitigation is on by default, and SMT is left on.
    - For most affected CPUs, full protection needs SMT off.
- [I] So Hyper-Threading on a U0 part leaves guests on sibling threads not fully isolated. That
  matters only if a guest is untrusted.
- **The 65 W twins** share their T parts' steppings (ARK: i7-9700 and i9-9900 are R0).

## Intel's default power limits

From the 8th/9th-gen desktop datasheet (337344-009, Table 5-7, S-processor lines):
- PL1 = TDP.
- PL2 hardware default = 1.25 × PL1: 43.75 W for 35 W parts, 81.25 W for 65 W parts.
- Tau 28 s recommended.
- The BIOS may override all of these.
- Intel's recommended PL2 is not public.
- ARK lists cTDP-down at 25 W for the T parts, and none for the 65 W parts.

## Buying cautions

- **i9-9900T:**
  - It's the rarest: 109 PassMark samples, against the 9700T's 402.
  - Engineering and qualification samples are listed: codes QQC0 and QQZ6, 1.7/3.8 GHz. One was
    listed under the retail code SRG1B in its title.
  - Intel says chips marked "Intel Confidential" are engineering samples, not sold to the public
    and without warranty.
- **Mislabelled listings:**
  - an "i5-9400T SR3X8" described as 4C/8T at 3.6/4.2 GHz;
  - an "i7-9700T SRGL7" with 8 MB cache, where ARK has SRG17 and 12 MB;
  - listings with SRG13, which is the 65 W i7-9700.
- **Retail sSpecs (ARK):** i5-9500T SRF4D, i5-9600T SRF4F, i7-9700T SRG17, i9-9900T SRG1B.

## F-series

- They have no integrated graphics. Intel says an F part on a board's integrated video ports won't
  boot without a discrete card.
- The Micro has no slot, and every F part is 65 W.
- Not an option.

## Idle power

- **Same-machine T vs non-T:** no idle measurement found.
- **ServeTheHome wall readings:**
  - 3070 Micro, i3-9100T, 65 W adapter: ~10 W idle, ~40 W loaded.
  - 7070 Micro, i5-9500T, 90 W adapter: ~13 W idle, over 60 W loaded.
- [I] A T part and its 65 W twin are the same die with the same idle states, so the CPU's share of
  idle power should match.

## Sources

- Intel ARK specification pages:
  - [i3-9100T](https://www.intel.com/content/www/us/en/products/sku/134871/intel-core-i39100t-processor-6m-cache-up-to-3-70-ghz/specifications.html),
    [i3-9300T](https://www.intel.com/content/www/us/en/products/sku/134875/intel-core-i39300t-processor-8m-cache-up-to-3-80-ghz/specifications.html),
    [i5-9400T](https://www.intel.com/content/www/us/en/products/sku/134893/intel-core-i59400t-processor-9m-cache-up-to-3-40-ghz/specifications.html),
    [i5-9500T](https://www.intel.com/content/www/us/en/products/sku/191052/intel-core-i59500t-processor-9m-cache-up-to-3-70-ghz/specifications.html),
    [i5-9600T](https://www.intel.com/content/www/us/en/products/sku/191051/intel-core-i59600t-processor-9m-cache-up-to-3-90-ghz/specifications.html),
    [i7-9700T](https://www.intel.com/content/www/us/en/products/sku/191048/intel-core-i79700t-processor-12m-cache-up-to-4-30-ghz/specifications.html),
    [i9-9900T](https://www.intel.com/content/www/us/en/products/sku/191044/intel-core-i99900t-processor-16m-cache-up-to-4-40-ghz/specifications.html)
  - [i5-8500T](https://www.intel.com/content/www/us/en/products/sku/129941/intel-core-i58500t-processor-9m-cache-up-to-3-50-ghz/specifications.html),
    [i5-8600T](https://www.intel.com/content/www/us/en/products/sku/129938/intel-core-i58600t-processor-9m-cache-up-to-3-70-ghz/specifications.html),
    [i7-8700T](https://www.intel.com/content/www/us/en/products/sku/129948/intel-core-i78700t-processor-12m-cache-up-to-4-00-ghz/specifications.html)
  - [i5-9500](https://www.intel.com/content/www/us/en/products/sku/134895/intel-core-i59500-processor-9m-cache-up-to-4-40-ghz/specifications.html),
    [i5-9600](https://www.intel.com/content/www/us/en/products/sku/134900/intel-core-i59600-processor-9m-cache-up-to-4-60-ghz/specifications.html),
    [i7-9700](https://www.intel.com/content/www/us/en/products/sku/191792/intel-core-i79700-processor-12m-cache-up-to-4-70-ghz/specifications.html),
    [i9-9900](https://www.intel.com/content/www/us/en/products/sku/191789/intel-core-i99900-processor-16m-cache-up-to-5-00-ghz/specifications.html),
    [i7-8700](https://www.intel.com/content/www/us/en/products/sku/126686/intel-core-i78700-processor-12m-cache-up-to-4-60-ghz/specifications.html)
  - sSpecs come from the same paths, with `ordering.html` in place of `specifications.html`.
- PassMark, fetched 2026-12-18:
  - `https://www.cpubenchmark.net/cpu.php?cpu=Intel+Core+<model>+%40+<base>GHz`
  - for example [i7-9700T](https://www.cpubenchmark.net/cpu.php?cpu=Intel+Core+i7-9700T+%40+2.00GHz)
- [Intel datasheet 337344-009](https://cdrdv2-public.intel.com/337344/337344_8th-gen-core-family-datasheet-vol-1_Rev009.pdf), Table 5-7
- Steppings and hardware fixes:
  - [Intel's affected-processor list](https://github.com/intel/Intel-affected-processor-list)
    (`Intel_affected_processor_list.csv`), read 2026-12-18
  - [Microsoft KB4589211, Intel microcode updates](https://support.microsoft.com/en-us/help/4589211/intel-microcode-updates):
    the 906EA rows
  - [AnandTech: a new stepping of 9th-gen Core](https://www.anandtech.com/show/14128)
  - Linux v7.0 docs:
    [`l1tf.rst`](https://github.com/torvalds/linux/blob/v7.0/Documentation/admin-guide/hw-vuln/l1tf.rst),
    [`mds.rst`](https://github.com/torvalds/linux/blob/v7.0/Documentation/admin-guide/hw-vuln/mds.rst),
    [`pti.rst`](https://github.com/torvalds/linux/blob/v7.0/Documentation/arch/x86/pti.rst)
- Intel support articles:
  - [engineering samples](https://www.intel.com/content/www/us/en/support/articles/000056190/processors.html)
  - [F-series list](https://www.intel.com/content/www/us/en/support/articles/000027144/processors/intel-core-processors.html)
  - [F-series without a graphics card](https://www.intel.com/content/www/us/en/support/articles/000058487/processors.html)
- eBay:
  - Asking prices come from search results on 2026-12-18.
  - Mislabelled examples: [156922043170](https://www.ebay.com/itm/156922043170),
    [277265673653](https://www.ebay.com/itm/277265673653), [186692437576](https://www.ebay.com/itm/186692437576).
- ServeTheHome:
  - [3070 Micro review](https://www.servethehome.com/project-tinyminimicro-dell-optiplex-3070-micro-review/2/)
  - [7070 Micro review](https://www.servethehome.com/dell-optiplex-7070-micro-project-tinyminimicro-guide-and-review/3/)
