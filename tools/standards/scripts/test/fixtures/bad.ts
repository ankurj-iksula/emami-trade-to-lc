/**
 * Every rule broken on purpose. The test expects exactly the rule set listed in run-tests.js.
 */
import { charge } from '../../billing/internal/charge';

const apiKey = 'sk_live_51HxQabcdefgh';

/**
 * Purpose: missing the other tags on purpose.
 */
export async function saveEverything(a: any, b: string, c: string, d: string, e: string) {
  const sql = "SELECT * FROM users WHERE id = '" + a + "'";
  console.log(sql);
  try {
    eval(b);
  } catch (err) {}
  if (a) {
    if (b) {
      if (c) {
        return d && e;
      }
    }
  }
  const x1 = 1;
  const x2 = 2;
  const x3 = 3;
  const x4 = 4;
  const x5 = 5;
  const x6 = 6;
  const x7 = 7;
  const x8 = 8;
  const x9 = 9;
  const x10 = 10;
  const x11 = 11;
  const x12 = 12;
  const x13 = 13;
  const all = await payload.find({ collection: 'profiles', pagination: false, depth: 5 });
  const tpl = readFileSync('tpl.html');
  return charge(x1 + x2 + x3 + x4 + x5 + x6 + x7 + x8 + x9);
}
