/**
 * Module: rules
 * The checks themselves: a description on every code line, function header and size limits,
 * file size, forbidden patterns (OWASP Top 10:2025 and house rules) and module boundaries.
 * Scope: tooling (decisions D02, D03, D04, D06, D08)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const path = require('path'); // Resolves relative import paths.
const { isStructural } = require('./structure'); // Lone brackets and imports need no comment.
const { findFunctions, measure } = require('./functions'); // Function discovery and metrics.

// Forbidden patterns. raw: true checks the whole line (strings and comments included).
const PATTERNS = [
  { id: 'SEC-SECRET', langs: ['ts', 'dart', 'py'], raw: true, re: /(?:api[_-]?key|secret|passw(?:or)?d|token|private[_-]?key)\w*['"]?\s*[:=]\s*['"][^'"\s]{8,}['"]/i, msg: 'literal credential in code; read it from the managed secret store (OWASP A04, SOW row 106)' },
  // standards-ignore: SEC-SQL-CONCAT this line defines the pattern, it does not use it
  { id: 'SEC-SQL-CONCAT', langs: ['ts', 'dart', 'py'], raw: true, re: /\b(?:SELECT|INSERT INTO|UPDATE|DELETE FROM)\b.*(?:["'`]\s*\+|\$\{|\$\w|%s|\{\w*\}|\.format\()/, msg: 'SQL built from strings; use the ORM or bound parameters (OWASP A05)' },
  { id: 'SEC-EVAL', langs: ['ts', 'py'], re: /(?<![.\w])eval\s*\(|\bnew\s+Function\s*\(|(?<![.\w])exec\s*\(/, msg: 'dynamic code execution (OWASP A05)' },
  { id: 'SEC-SHELL', langs: ['ts', 'py'], re: /shell\s*=\s*True|\bexecSync\s*\(|\bspawnSync\s*\([^)]*shell/, msg: 'shell command built at run time; call the program with an argument list (OWASP A05)' },
  { id: 'SEC-HTML', langs: ['ts'], re: /\.innerHTML\s*=|dangerouslySetInnerHTML|\.outerHTML\s*=/, msg: 'raw HTML injection point (OWASP A05)' },
  // standards-ignore: SEC-TLS-OFF this line defines the pattern, it does not use it
  { id: 'SEC-TLS-OFF', langs: ['ts', 'dart', 'py'], raw: true, re: /verify\s*=\s*False|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED|badCertificateCallback/, msg: 'certificate checks switched off (OWASP A04)' },
  { id: 'SEC-WEAK-HASH', langs: ['ts', 'dart', 'py'], raw: true, re: /createHash\(\s*['"](?:md5|sha1)['"]|hashlib\.(?:md5|sha1)\(|\b(?:md5|sha1)\.convert\(/, msg: 'weak hash; use SHA-256 or better, and a password hash (argon2/bcrypt) for passwords (OWASP A04)' },
  { id: 'SEC-RANDOM', langs: ['ts', 'dart', 'py'], re: /Math\.random\(\)|\bRandom\(\)|\brandom\.(?:random|randint|choice)\(/, msg: 'non-cryptographic random; use crypto.randomUUID / Random.secure() / secrets for anything security-related (OWASP A04)' },
  { id: 'SEC-UNSAFE-LOAD', langs: ['py'], re: /\bpickle\.loads?\(|\byaml\.load\((?![^)]*SafeLoader)/, msg: 'unsafe deserialisation (OWASP A08)' },
  { id: 'ERR-SWALLOW', langs: ['ts', 'dart'], re: /catch\s*(?:\([^)]*\))?\s*\{\s*\}/, msg: 'empty catch hides the failure; log it and fail closed (OWASP A10)' },
  { id: 'ERR-SWALLOW', langs: ['py'], re: /except(?:\s+\w+)?\s*:\s*pass\b/, msg: 'except: pass hides the failure; log it and fail closed (OWASP A10)' },
  { id: 'LOG-PRINT', langs: ['ts'], re: /\bconsole\.(?:log|debug|info)\(/, msg: 'use the shared logger, not console (OWASP A09)' },
  { id: 'LOG-PRINT', langs: ['dart', 'py'], re: /^print\(|\bdebugPrint\(/, msg: 'use the shared logger, not print (OWASP A09)' },
  { id: 'TS-ANY', langs: ['ts'], re: /:\s*any\b|\bas\s+any\b|<any>/, msg: 'any switches type checking off; name the type' },
  // standards-ignore: TS-SUPPRESS this line defines the pattern, it does not use it
  { id: 'TS-SUPPRESS', langs: ['ts'], raw: true, re: /@ts-ignore|@ts-nocheck/, msg: 'type checks suppressed; fix the type or use standards-ignore with a reason' },
  { id: 'PERF-UNBOUNDED', langs: ['ts'], path: /services[\\/]api[\\/]/, re: /pagination\s*:\s*false|\blimit\s*:\s*0\b/, msg: 'unbounded list query; paginate with a maximum page size (09, 1,000 online)' },
  { id: 'PERF-DEPTH', langs: ['ts'], path: /services[\\/]api[\\/]/, re: /\bdepth\s*:\s*(?:[3-9]|\d{2,})\b/, msg: 'Payload depth above 2 multiplies queries; select the fields the screen needs (09)' },
  // standards-ignore: PERF-SELECT-STAR this line defines the pattern, it does not use it
  { id: 'PERF-SELECT-STAR', langs: ['ts', 'py'], raw: true, re: /\bSELECT\s+\*/, msg: 'SELECT * reads columns nobody uses; name the columns (09)' },
  { id: 'PERF-SYNC-IO', langs: ['ts'], path: /services[\\/]/, re: /\b(?:readFileSync|writeFileSync|existsSync|execSync|spawnSync|readdirSync)\s*\(/, msg: 'synchronous I/O blocks every request on this instance; use the async API (09)' },
  { id: 'NET-NO-TIMEOUT', langs: ['py'], re: /\brequests\.(?:get|post|put|patch|delete|head)\((?![^)]*timeout)/, msg: 'HTTP call without a timeout can hold a worker forever (09, OWASP A10)' },
  { id: 'PERF-EAGER-FEATURE', langs: ['dart'], path: /apps[\\/]/, raw: true, re: /^\s*import\s+['"]package:feature_\w+\/[^'"]+['"]\s*;/, msg: 'feature module imported eagerly by the app shell; import it "deferred as" so the web build loads it on first use (09, D14)' },
  { id: 'UI-RAW-IMAGE', langs: ['dart'], ui: true, re: /\bImage\.network\(|\bNetworkImage\(/, msg: 'raw network image; use DsImage so every screen gets sized CDN variants, lazy loading and caching (09, D14)' },
  { id: 'UI-RAW-STYLE', langs: ['dart'], ui: true, re: /\bColor\(0x|\bColors\.\w|\bTextStyle\(|fontSize\s*:\s*\d|EdgeInsets\.\w+\(\s*\d/, msg: 'raw colour, size or text style in a feature; use design-system tokens so a redesign touches one package (D06)' },
];
// Imports that reach into another module's internals, per language.
const BOUNDARY = { ts: /['"](?:[^'"]*\/)?modules\/([\w-]+)\/internal\//, dart: /['"]package:(\w+)\/src\//, py: /^(?:from|import)\s+(?:[\w.]*\.)?(\w+)\.internal\b/ };
// The module specifier inside a TypeScript/JavaScript import, export-from or require.
const TS_SPEC = /(?:\bfrom\s+|\brequire\(\s*|\bimport\(\s*)['"]([^'"]+)['"]/;
// Where a file's own module name sits in its path, per language.
const OWN_MODULE = { ts: /modules[\\/]([\w-]+)[\\/]/, dart: /(?:packages|features)[\\/](\w+)[\\/]/, py: /[\\/](\w+)[\\/](?:internal[\\/])?[^\\/]+\.py$/ };

/**
 * Purpose:  Build one violation record.
 * Inputs:   ctx - { file }; line - line number; rule - rule id; msg - explanation.
 * Output:   { file, line, rule, msg }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function violation(ctx, line, rule, msg) {
  // Flat record so reports and JSON output stay simple.
  return { file: ctx.file, line, rule, msg };
}

/**
 * Purpose:  Every code line must carry a description, on it or on the line directly above.
 * Inputs:   lines - annotated records; ctx - { file }.
 * Output:   array of COMMENT-LINE violations.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function checkComments(lines, ctx) {
  // Lines that break the rule.
  const bad = lines.filter((line, i) => needsComment(lines, i));
  // One violation per line.
  return bad.map((line) => violation(ctx, line.no, 'COMMENT-LINE', 'code line has no description comment on it or directly above it'));
}

/**
 * Purpose:  Decide whether one line still needs a comment.
 * Inputs:   lines - all records; i - index of the line.
 * Output:   true when the line is code and nothing explains it.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function needsComment(lines, i) {
  // Lines without code need nothing.
  if (lines[i].code === '') return false;
  // Otherwise it needs one unless covered or exempt.
  return !(covered(lines, i) || exempt(lines[i]));
}

/**
 * Purpose:  Tell whether a comment explains a line.
 * Inputs:   lines - all records; i - index of the line.
 * Output:   true for a trailing comment, a comment directly above (decorators may sit between),
 *           or a Python def/class whose docstring sits directly below.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function covered(lines, i) {
  // A trailing comment, or a comment-only line right above (no blank line between).
  return lines[i].trailing || commentAbove(lines, i) || docstringBelow(lines, i);
}

/**
 * Purpose:  Tell whether a comment line sits directly above a line, skipping decorators.
 * Inputs:   lines - all records; i - index of the line.
 * Output:   true when the nearest non-decorator line above is a comment.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function commentAbove(lines, i) {
  // Start directly above the line.
  let k = i - 1;
  // Decorators (@override, @Get) sit between a header and its definition.
  while (k >= 0 && lines[k].code.startsWith('@')) k -= 1;
  // Covered when the line reached is a comment.
  return k >= 0 && lines[k].commentOnly;
}

/**
 * Purpose:  Tell whether a Python def or class is explained by the docstring under it.
 * Inputs:   lines - all records; i - index of the line.
 * Output:   true for a def/class line followed directly by a docstring line.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function docstringBelow(lines, i) {
  // Python's convention puts the description under the signature.
  const next = lines[i + 1];
  // Only definition lines qualify.
  return /^(?:async\s+)?(?:def|class)\s/.test(lines[i].code) && Boolean(next && next.commentOnly);
}

/**
 * Purpose:  Tell whether a line is exempt from needing its own comment.
 * Inputs:   line - annotated record.
 * Output:   true for continuations of a commented statement and for structural lines.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function exempt(line) {
  // A continuation is explained by its statement's comment; structure carries no logic.
  return line.continuation || isStructural(line.code);
}

/**
 * Purpose:  Check every function's header and size against the thresholds.
 * Inputs:   lines - annotated records; ctx - { file, lang, config, isTest }.
 * Output:   array of FN-* violations.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02, D03, D08)
 */
function checkFunctions(lines, ctx) {
  // Every definition in the file, each checked on its own.
  return findFunctions(lines, ctx.lang).flatMap((fn) => [...headerFindings(fn, ctx), ...sizeFindings(lines, fn, ctx)]);
}

/**
 * Purpose:  Check that a function's header carries every required tag.
 * Inputs:   fn - definition; ctx - { file, config, isTest }.
 * Output:   zero or one FN-HEADER violation.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function headerFindings(fn, ctx) {
  // Test files describe each case in their test names and step comments instead.
  if (ctx.isTest) return [];
  // Tags the header does not contain.
  const missing = ctx.config.headerTags.filter((tag) => !fn.header.includes(tag));
  // Report them together on the definition line.
  return missing.length ? [violation(ctx, fn.line, 'FN-HEADER', `${fn.name}: header is missing ${missing.join(' ')}`)] : [];
}

/**
 * Purpose:  Check a function's length, parameters, nesting and branch count.
 * Inputs:   lines - records; fn - definition; ctx - { file, lang, config }.
 * Output:   array of FN-LENGTH / FN-PARAMS / FN-NESTING / FN-COMPLEXITY violations.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02, D08)
 */
function sizeFindings(lines, fn, ctx) {
  // The measured numbers.
  const m = measure(lines, fn, ctx.lang);
  // Threshold table: rule, measured value, limit, wording.
  const limits = [
    ['FN-LENGTH', m.length, ctx.config.maxFunctionLines, 'code lines'],
    ['FN-PARAMS', m.params, ctx.config.maxParams, 'parameters'],
    ['FN-NESTING', m.nesting, ctx.config.maxNesting, 'levels of nesting'],
    ['FN-COMPLEXITY', m.complexity, ctx.config.maxComplexity, 'branch complexity'],
  ];
  // Report each limit that is exceeded.
  return limits.filter(([, value, max]) => value > max).map(([rule, value, max, what]) => violation(ctx, fn.line, rule, `${fn.name}: ${value} ${what}, limit ${max}`));
}

/**
 * Purpose:  Check the file's total code lines.
 * Inputs:   lines - records; ctx - { file, config }.
 * Output:   zero or one FILE-LENGTH violation.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02, D08)
 */
function checkFileSize(lines, ctx) {
  // Lines that hold code.
  const count = lines.filter((l) => l.code !== '').length;
  // Over the limit: split the file by responsibility.
  return count > ctx.config.maxFileLines ? [violation(ctx, 1, 'FILE-LENGTH', `${count} code lines, limit ${ctx.config.maxFileLines}; split by responsibility`)] : [];
}

/**
 * Purpose:  Look for forbidden patterns on every line.
 * Inputs:   lines - records; ctx - { file, lang, config }.
 * Output:   array of pattern violations.
 * Errors:   none.
 * Security: this is the static half of the OWASP review (D04); it does not replace it.
 * Scope:    tooling (D04, D06)
 */
function checkPatterns(lines, ctx) {
  // Patterns that apply to this file.
  const active = PATTERNS.filter((p) => appliesTo(p, ctx));
  // Every line against every active pattern.
  return lines.flatMap((line) => active.filter((p) => p.re.test(p.raw ? line.raw : line.code)).map((p) => violation(ctx, line.no, p.id, p.msg)));
}

/**
 * Purpose:  Tell whether a pattern applies to a file.
 * Inputs:   pattern - entry of PATTERNS; ctx - { file, lang, config }.
 * Output:   true when the language matches, the file is inside the rule's path (if any) and,
 *           for UI rules, the file is outside the design system.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D06)
 */
function appliesTo(pattern, ctx) {
  // Wrong language: not applicable.
  if (!pattern.langs.includes(ctx.lang)) return false;
  // Path-scoped rules (for example service code only) skip files outside their path.
  if (pattern.path && !pattern.path.test(ctx.file)) return false;
  // UI style rules do not apply inside the design-system package itself.
  return !pattern.ui || !inDesignSystem(ctx);
}

/**
 * Purpose:  Tell whether a file belongs to the design-system package.
 * Inputs:   ctx - { file, config }.
 * Output:   true when the path matches one of config.designSystemPaths.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D06)
 */
function inDesignSystem(ctx) {
  // Compare with forward slashes on every platform.
  const file = ctx.file.replace(/\\/g, '/');
  // Any configured marker in the path.
  return ctx.config.designSystemPaths.some((marker) => file.includes(marker));
}

/**
 * Purpose:  Flag imports that reach into another module's internals.
 * Inputs:   lines - records; ctx - { file, lang }.
 * Output:   array of MOD-BOUNDARY violations.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D06)
 */
function checkBoundaries(lines, ctx) {
  // The module this file belongs to, if any.
  const own = (OWN_MODULE[ctx.lang].exec(ctx.file) || [])[1];
  // Lines whose import targets a different module's internals.
  const bad = lines.filter((line) => crosses(line, ctx, own));
  // One violation per offending import.
  return bad.map((line) => violation(ctx, line.no, 'MOD-BOUNDARY', 'imports another module\'s internals; use its public interface (index / lib / __init__)'));
}

/**
 * Purpose:  Tell whether one line imports another module's internals.
 * Inputs:   line - record; ctx - { file, lang }; own - this file's module name or undefined.
 * Output:   true for a cross-module internal import.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D06)
 */
function crosses(line, ctx, own) {
  // Imports are read from the raw line because the path sits inside a string.
  const m = BOUNDARY[ctx.lang].exec(importText(line, ctx));
  // An internal import is fine only from inside the same module.
  return Boolean(m) && m[1] !== own;
}

/**
 * Purpose:  The text an import rule is matched against, with relative TypeScript paths resolved.
 * Inputs:   line - record; ctx - { file, lang }.
 * Output:   the trimmed raw line (Dart, Python) or the quoted resolved specifier (TypeScript).
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D06)
 */
function importText(line, ctx) {
  // Dart and Python imports are absolute already.
  if (ctx.lang !== 'ts') return line.raw.trim();
  // The quoted specifier, if this line imports anything.
  const spec = (TS_SPEC.exec(line.raw) || [])[1];
  // Quoted so the boundary pattern reads it like a written import.
  return `'${spec ? resolveSpec(spec, ctx.file) : ''}'`;
}

/**
 * Purpose:  Resolve a relative import against the importing file's folder.
 * Inputs:   spec - the import specifier; file - path of the importing file.
 * Output:   the resolved path with forward slashes, or the specifier unchanged when not relative.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D06)
 */
function resolveSpec(spec, file) {
  // Package imports are kept as written.
  if (!spec.startsWith('.')) return spec;
  // Join with the folder of the importing file, in forward-slash form.
  return path.posix.join(path.posix.dirname(file.replace(/\\/g, '/')), spec);
}

module.exports = { checkComments, checkFunctions, checkFileSize, checkPatterns, checkBoundaries }; // Public interface.
