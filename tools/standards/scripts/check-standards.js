#!/usr/bin/env node
/**
 * check-standards: enforces the production build standards on TypeScript/JavaScript, Dart and Python.
 * Usage:  node check-standards.js [--config standards.config.json] [--json] <file-or-folder> ...
 * Exit:   0 when clean, 1 when any finding stands, 2 on a usage error.
 * Scope:  tooling (decisions D02, D03, D04, D06, D08)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const fs = require('fs'); // Reads the files to check.
const { loadConfig } = require('./lib/config'); // Thresholds.
const { listFiles } = require('./lib/files'); // File discovery.
const { checkSource } = require('./lib/engine'); // The rules.

/**
 * Purpose:  Read the command line.
 * Inputs:   argv - arguments after the script name.
 * Output:   { config, json, paths }.
 * Errors:   throws when --config has no value.
 * Security: none.
 * Scope:    tooling (D02)
 */
function parseArgs(argv) {
  // The config file named after --config, or undefined for the default.
  const config = flagValue(argv, '--config');
  // Everything that is not a flag or the config value is a path.
  const paths = argv.filter((a) => !a.startsWith('--') && a !== config);
  // Default to the current folder.
  return { config, json: argv.includes('--json'), paths: paths.length ? paths : ['.'] };
}

/**
 * Purpose:  Read the value that follows a flag.
 * Inputs:   argv - arguments; flag - e.g. '--config'.
 * Output:   the value, or undefined when the flag is absent.
 * Errors:   throws when the flag is present without a value.
 * Security: none.
 * Scope:    tooling (D02)
 */
function flagValue(argv, flag) {
  // Position of the flag.
  const at = argv.indexOf(flag);
  // Absent flag: no value.
  if (at < 0) return undefined;
  // A flag without a value is a usage error.
  if (!argv[at + 1]) throw new Error(`${flag} needs a value`);
  // The next argument is the value.
  return argv[at + 1];
}

/**
 * Purpose:  Check every file under the given paths.
 * Inputs:   opts - from parseArgs.
 * Output:   { files, findings }.
 * Errors:   throws when a path does not exist.
 * Security: reads only the paths named by the operator.
 * Scope:    tooling (D02)
 */
function run(opts) {
  // Thresholds for this run.
  const config = loadConfig(opts.config);
  // Every checkable file.
  const files = opts.paths.flatMap((p) => listFiles(p));
  // All findings across all files.
  const findings = files.flatMap((f) => checkSource(fs.readFileSync(f, 'utf8'), f, config));
  // Both counts are reported.
  return { files, findings };
}

/**
 * Purpose:  Print the findings and a summary.
 * Inputs:   result - from run; json - true for machine-readable output.
 * Output:   none; writes to standard output.
 * Errors:   none.
 * Security: prints file paths and rule ids only, never file contents.
 * Scope:    tooling (D05)
 */
function report(result, json) {
  // Machine-readable form for CI annotations and the daily report.
  if (json) return void process.stdout.write(JSON.stringify(result.findings, null, 2) + '\n');
  // One line per finding, clickable as file:line.
  result.findings.forEach((f) => process.stdout.write(`${f.file}:${f.line}  ${f.rule}  ${f.msg}\n`));
  // Summary line.
  process.stdout.write(`\n${result.files.length} files checked, ${result.findings.length} findings\n`);
}

/**
 * Purpose:  Entry point: parse, run, report, set the exit code.
 * Inputs:   argv - arguments after the script name.
 * Output:   none; sets process.exitCode.
 * Errors:   a usage error prints the message and exits with 2.
 * Security: none.
 * Scope:    tooling (D02)
 */
function main(argv) {
  try {
    // Run the whole check.
    const result = run(parseArgs(argv));
    // Print what was found.
    report(result, argv.includes('--json'));
    // Fail the build when anything stands.
    process.exitCode = result.findings.length ? 1 : 0;
  } catch (err) {
    // Usage or file errors: say what went wrong and stop with a distinct code.
    process.stderr.write(`check-standards: ${err.message}\n`);
    // Distinct exit code so CI can tell a broken run from a failed check.
    process.exitCode = 2;
  }
}

main(process.argv.slice(2)); // Run with the real command line.
