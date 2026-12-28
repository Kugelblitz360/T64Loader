// Only override settings that differ from the distributed ACME source.
export const profiles = [
  { name: 'T64Loader_V6', size: 768, options: {} },
  { name: 'T64Loader_V6_C128', size: 768, options: { C128_FAST: 1 } },
]
for (const bank of [0, 8, 10, 11]) {
  const suffix = bank.toString(16).toUpperCase().padStart(2, '0')
  const common = {
    COMPILEFORBANK: bank, ENABLEAUTOSTART: 1, ZP_END_ADDRESS: 1, LOAD_UNDER_0400: 0,
  }
  profiles.push({
    name: 'T64Loader_V6_512_Bank' + suffix, size: 512,
    options: { ...common, ALT_CRT_INIT: 0 },
  }, {
    name: 'T64Loader_V6_Full_Bank' + suffix, size: 768,
    options: {
      ...common, ENABLEDIRECTORY: 1, COLORRAMFIX: 1, FLICKER: 1,
      SECOND_ADDR: 1, C128_FAST: 1,
    },
  })
}
