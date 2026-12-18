// Purpose: fixes the date for the test data, whose trades ship in Aug to Oct 2025. The day is
// 26 Aug 2025; the time of day is real. Loaded first by test/main.tsx.
const Real = Date;
const now = new Real();
const shift = new Real(2025, 7, 26, now.getHours(), now.getMinutes(), now.getSeconds()).getTime() - now.getTime();
class TestDate extends Real {
  constructor(...a: unknown[]) {
    if (a.length) super(...(a as [number])); else super(Real.now() + shift);
  }
  static now() { return Real.now() + shift; }
}
globalThis.Date = TestDate as DateConstructor;
