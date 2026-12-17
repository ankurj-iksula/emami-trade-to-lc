/**
 * Module: engine
 * Runs every rule over one source text and drops findings that carry a justified ignore.
 * Scope: tooling (decisions D02, D03, D04, D06)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const { scanLines } = require('./lexer'); // Source text to line records.
const { annotate } = require('./structure'); // Bracket context per line.
const rules = require('./rules'); // The checks.
const { languageOf, isTestFile } = require('./files'); // Language and test-file detection.

// A justified ignore: the rule id, then a reason of at least ten characters.
const IGNORE = /standards-ignore:\s*([A-Z][A-Z-]+)\s+(\S.{9,})/;

/**
 * Purpose:  Check one source text.
 * Inputs:   text - file contents; file - its path (decides language and module); config - thresholds.
 * Output:   array of { file, line, rule, msg }, ignores applied.
 * Errors:   none for unknown languages (empty result).
 * Security: none.
 * Scope:    tooling (D02)
 */
function checkSource(text, file, config) {
  // Language family; unknown files are not checked.
  const lang = languageOf(file);
  // Nothing to check.
  if (!lang) return [];
  // Line records with bracket context.
  const lines = annotate(scanLines(text, lang), lang);
  // Context every rule receives.
  const ctx = { file, lang, config, isTest: isTestFile(file) };
  // Rules the profile switches off (Proto level turns off COMMENT-LINE only; see production-prototype 05).
  const off = new Set(config.disabledRules || []);
  // Run every rule, drop the profile's switched-off rules, then drop the justified ignores.
  return withoutIgnored(runRules(lines, ctx).filter((f) => !off.has(f.rule)), lines);
}

/**
 * Purpose:  Run every rule over the annotated lines.
 * Inputs:   lines - annotated records; ctx - rule context.
 * Output:   array of findings in rule order.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function runRules(lines, ctx) {
  // Each rule returns its own list; together they form the result.
  return [
    ...rules.checkComments(lines, ctx), ...rules.checkFunctions(lines, ctx), ...rules.checkFileSize(lines, ctx),
    ...rules.checkPatterns(lines, ctx), ...rules.checkBoundaries(lines, ctx),
  ];
}

/**
 * Purpose:  Drop findings whose line, or the line above, holds a justified ignore for that rule.
 * Inputs:   findings - rule output; lines - records.
 * Output:   the findings that still stand.
 * Errors:   none.
 * Security: every ignore needs a written reason, which the PR reviewer checks.
 * Scope:    tooling (D02)
 */
function withoutIgnored(findings, lines) {
  // Keep a finding unless one of its two lines ignores its rule.
  return findings.filter((f) => !ignores(lines[f.line - 1], f.rule) && !ignores(lines[f.line - 2], f.rule));
}

/**
 * Purpose:  Tell whether a line ignores a given rule with a reason.
 * Inputs:   line - record or undefined; rule - rule id.
 * Output:   true when the line carries "standards-ignore: RULE reason".
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function ignores(line, rule) {
  // Read the ignore marker, if the line has one.
  const m = line ? IGNORE.exec(line.raw) : null;
  // Only an ignore naming this exact rule counts.
  return Boolean(m) && m[1] === rule;
}

module.exports = { checkSource }; // Public interface of this module.
