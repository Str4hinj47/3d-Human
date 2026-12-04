/* rng.js — seeded PRNG (mulberry32) so the Daily Run is identical for everyone */
(function () {
  const OMR = window.OMR;
  OMR.RNG = function (seed) {
    let a = (seed >>> 0) || 0x9e3779b9;
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
  OMR.randomSeed = () => (Math.random() * 0xffffffff) >>> 0;
  // UTC date → integer seed YYYYMMDD
  OMR.dailySeed = function (d) {
    d = d || new Date();
    return d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
  };
  OMR.dailyKey = function (d) { d = d || new Date(); return String(OMR.dailySeed(d)); };
  // Human "Daily #N" counter from a fixed epoch
  OMR.dailyNumber = function (d) {
    d = d || new Date();
    const epoch = Date.UTC(2026, 0, 5);
    const now = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
    return Math.floor((now - epoch) / 86400000) + 1;
  };
})();
