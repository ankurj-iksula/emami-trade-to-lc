/**
 * Tests for check-standards. Each case states what the checker must report; the negative
 * controls prove a rule really fires, so a checker that reports nothing cannot pass.
 * Run: node scripts/test/run-tests.js     Exit 1 on any failure.
 * Scope: tooling (decisions D02 to D06)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const fs = require('fs'); // Reads the fixtures.
const path = require('path'); // Builds fixture paths.
const { checkSource } = require('../lib/engine'); // The checker under test.
const { loadConfig } = require('../lib/config'); // Default thresholds.
const { listFiles } = require('../lib/files'); // For the self-check.

// Fixture folder.
const FIX = path.join(__dirname, 'fixtures');
// Default thresholds used by every case.
const CONFIG = loadConfig();
// Virtual paths: module rules read the path, so each fixture is checked as if it sat in a real repo.
const VIRTUAL = {
  'good.ts': 'services/api/src/modules/profiles/internal/profile.service.ts',
  'bad.ts': 'services/api/src/modules/profiles/internal/save.ts',
  'good.dart': 'app/packages/feature_profile/lib/src/profile_card.dart',
  'bad.dart': 'app/packages/feature_profile/lib/src/price_badge.dart',
  'good.py': 'services/ticker/ingestion/dedupe.py',
  'bad.py': 'services/ticker/ingestion/fetch.py',
};
// A file inside the Flutter app shell, where feature modules must be imported deferred.
const SHELL = 'app/apps/retailopedia/lib/router.dart';
// Exact rule sets each bad fixture must produce: nothing missing, nothing extra.
const EXPECTED = {
  'bad.ts': ['COMMENT-LINE', 'ERR-SWALLOW', 'FN-COMPLEXITY', 'FN-HEADER', 'FN-LENGTH', 'FN-NESTING', 'FN-PARAMS', 'LOG-PRINT', 'MOD-BOUNDARY', 'PERF-DEPTH', 'PERF-SELECT-STAR', 'PERF-SYNC-IO', 'PERF-UNBOUNDED', 'SEC-EVAL', 'SEC-SECRET', 'SEC-SQL-CONCAT', 'TS-ANY'],
  'bad.dart': ['COMMENT-LINE', 'FN-HEADER', 'LOG-PRINT', 'MOD-BOUNDARY', 'SEC-RANDOM', 'UI-RAW-IMAGE', 'UI-RAW-STYLE'],
  'bad.py': ['COMMENT-LINE', 'ERR-SWALLOW', 'FN-HEADER', 'FN-PARAMS', 'LOG-PRINT', 'NET-NO-TIMEOUT', 'PERF-SELECT-STAR', 'SEC-SHELL', 'SEC-SQL-CONCAT', 'SEC-UNSAFE-LOAD'],
};

/**
 * Purpose:  Check a fixture under its virtual path.
 * Inputs:   name - fixture file name; text - optional replacement source (for negative controls).
 * Output:   the findings.
 * Errors:   throws when the fixture is missing.
 * Security: none.
 * Scope:    tooling
 */
function check(name, text) {
  // Use the given text, or the fixture as it is on disk.
  const source = text === undefined ? fs.readFileSync(path.join(FIX, name), 'utf8') : text;
  // Run the checker as if the file sat at its virtual path.
  return checkSource(source, VIRTUAL[name], CONFIG);
}

/**
 * Purpose:  Sorted, de-duplicated rule ids of a findings list.
 * Inputs:   findings - checker output.
 * Output:   array of rule ids.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling
 */
function ruleSet(findings) {
  // One entry per rule, alphabetical.
  return [...new Set(findings.map((f) => f.rule))].sort();
}

/**
 * Purpose:  Replace one exact piece of text, failing when it is not there exactly once.
 * Inputs:   text - source; from - text to find; to - replacement.
 * Output:   the edited source.
 * Errors:   throws when the anchor is missing or repeated, so a control can never pass vacuously.
 * Security: none.
 * Scope:    tooling
 */
function swap(text, from, to) {
  // How often the anchor occurs.
  const count = text.split(from).length - 1;
  // Exactly one occurrence is required.
  if (count !== 1) throw new Error(`anchor found ${count} times: ${from}`);
  // The edited text.
  return text.replace(from, to);
}

/**
 * Purpose:  The list of test cases: name and a function returning [actual, expected].
 * Inputs:   none.
 * Output:   array of [name, fn].
 * Errors:   none.
 * Security: none.
 * Scope:    tooling
 */
function cases() {
  // The good TypeScript fixture, reused by the negative controls.
  const good = fs.readFileSync(path.join(FIX, 'good.ts'), 'utf8');
  // Clean fixtures, bad fixtures, controls and the self-check.
  return [
    ...['good.ts', 'good.dart', 'good.py'].map((n) => [`${n} is clean`, () => [ruleSet(check(n)), []]]),
    ...Object.keys(EXPECTED).map((n) => [`${n} breaks exactly its rules`, () => [ruleSet(check(n)), EXPECTED[n]]]),
    ['control: removed comment is caught', () => [ruleSet(check('good.ts', swap(good, '    // Refuse anyone who is not the owner.\n', ''))), ['COMMENT-LINE']]],
    ['control: missing header tag is caught', () => [ruleSet(check('good.ts', swap(good, '   * Security: OWASP A01 and A09', '   * Note: OWASP A01 and A09'))), ['FN-HEADER']]],
    ['control: justified ignore removes it', () => [ruleSet(check('good.ts', swap(good, '// Fields an owner', '// standards-ignore: SEC-RANDOM demo of a justified ignore\nconst r = Math.random();\n// Fields an owner'))), []]],
    ['control: ignore without reason does not', () => [ruleSet(check('good.ts', swap(good, '// Fields an owner', '// standards-ignore: SEC-RANDOM\nconst r = Math.random();\n// Fields an owner'))), ['SEC-RANDOM']]],
    ['control: eager feature import in the app shell is caught', () => [ruleSet(checkSource('import \'package:feature_profile/feature_profile.dart\';\n', SHELL, CONFIG)), ['PERF-EAGER-FEATURE']]],
    ['control: deferred feature import passes', () => [ruleSet(checkSource('import \'package:feature_profile/feature_profile.dart\' deferred as profile;\n', SHELL, CONFIG)), []]],
    // Proto profile: only the line-comment rule is off; a missing header is still caught.
    ['control: proto profile drops only COMMENT-LINE', () => [ruleSet(checkSource(swap(swap(good, '    // Refuse anyone who is not the owner.\n', ''), '   * Security: OWASP A01 and A09', '   * Note: OWASP A01 and A09'), VIRTUAL['good.ts'], { ...CONFIG, disabledRules: ['COMMENT-LINE'] })), ['FN-HEADER']]],
    ['self-check: checker source is clean', () => [ruleSet(listFiles(path.join(__dirname, '..')).flatMap((f) => checkSource(fs.readFileSync(f, 'utf8'), f, CONFIG))), []]],
  ];
}

/**
 * Purpose:  Run one case and print its result.
 * Inputs:   name - case name; fn - returns [actual, expected].
 * Output:   true when the case passed.
 * Errors:   an exception inside the case counts as a failure.
 * Security: none.
 * Scope:    tooling
 */
function runCase(name, fn) {
  try {
    // Compare as JSON so arrays compare by content.
    const [actual, expected] = fn();
    // Pass when both rule sets are identical.
    const ok = JSON.stringify(actual) === JSON.stringify(expected);
    // One line per case; failures show both sides.
    process.stdout.write(ok ? `PASS ${name}\n` : `FAIL ${name}\n  got      ${actual}\n  expected ${expected}\n`);
    // Result for the summary.
    return ok;
  } catch (err) {
    // A crash is a failure, with the reason.
    process.stdout.write(`FAIL ${name}\n  error ${err.message}\n`);
    // Counted as failed.
    return false;
  }
}

// Run every case, then report and set the exit code.
const results = cases().map(([name, fn]) => runCase(name, fn));
// Number of failed cases.
const failed = results.filter((ok) => !ok).length;
// Summary line.
process.stdout.write(`\n${results.length - failed}/${results.length} passed\n`);
// Non-zero exit when anything failed.
process.exitCode = failed ? 1 : 0;
