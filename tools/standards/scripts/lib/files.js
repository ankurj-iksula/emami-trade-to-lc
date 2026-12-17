/**
 * Module: files
 * Finds the source files to check and says what language and kind each one is.
 * Scope: tooling (decisions D02, D03)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const fs = require('fs'); // File system access for walking folders.
const path = require('path'); // Path helpers for extensions and joins.

// Language family for each file extension the checker understands.
const LANG_BY_EXT = { '.ts': 'ts', '.tsx': 'ts', '.js': 'ts', '.mjs': 'ts', '.cjs': 'ts', '.dart': 'dart', '.py': 'py' };
// Folders that never hold hand-written source.
const SKIP_DIRS = new Set(['node_modules', '.git', '.next', 'build', 'dist', '.dart_tool', '__pycache__', '.venv', 'venv', 'coverage', 'fixtures']);
// Generated files: written by tools, so the human standards do not apply.
// Django migrations written by makemigrations (*_initial, and *_auto by project convention) count as generated.
const GENERATED = /\.(g|freezed|gr|mocks)\.dart$|payload-types\.ts$|\.d\.ts$|[\\/]generated[\\/]|[\\/]migrations[\\/]\d{4}_(initial|\w+_auto)\.py$/;
// Test files: same comment rules, but no function header tags.
const TEST_FILE = /\.(test|spec)\.[jt]sx?$|_test\.dart$|(^|[\\/])test_[^\\/]*\.py$|_test\.py$/;

/**
 * Purpose:  Name the language family of a file.
 * Inputs:   file - path of the file.
 * Output:   'ts' (TypeScript and JavaScript), 'dart', 'py', or null when not checked.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function languageOf(file) {
  // Look the extension up; unknown extensions are not checked.
  return LANG_BY_EXT[path.extname(file).toLowerCase()] || null;
}

/**
 * Purpose:  Say whether a file is a test file.
 * Inputs:   file - path of the file.
 * Output:   true for test files.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D05)
 */
function isTestFile(file) {
  // Match the naming conventions of all three languages.
  return TEST_FILE.test(file);
}

/**
 * Purpose:  List every checkable file under a path.
 * Inputs:   target - a file or a folder.
 * Output:   array of file paths, generated files left out.
 * Errors:   throws if the path does not exist, so a typo is not reported as a clean run.
 * Security: reads only below the path the operator named.
 * Scope:    tooling (D02)
 */
function listFiles(target) {
  // A single file named on the command line is checked even inside a skipped folder.
  if (fs.statSync(target).isFile()) return keep(target) ? [target] : [];
  // A folder is walked entry by entry.
  return fs.readdirSync(target, { withFileTypes: true }).flatMap((entry) => fromEntry(target, entry));
}

/**
 * Purpose:  Expand one folder entry into the files it holds.
 * Inputs:   dir - parent folder; entry - the directory entry.
 * Output:   array of file paths.
 * Errors:   none beyond those of listFiles.
 * Security: none.
 * Scope:    tooling (D02)
 */
function fromEntry(dir, entry) {
  // Full path of the entry.
  const full = path.join(dir, entry.name);
  // Skipped folders contribute nothing.
  if (entry.isDirectory()) return SKIP_DIRS.has(entry.name) ? [] : listFiles(full);
  // A file is kept only when it is checkable.
  return keep(full) ? [full] : [];
}

/**
 * Purpose:  Decide whether a file is checked at all.
 * Inputs:   file - path of the file.
 * Output:   true when the language is known and the file is hand-written.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function keep(file) {
  // Known language and not generated.
  return languageOf(file) !== null && !GENERATED.test(file);
}

module.exports = { languageOf, isTestFile, listFiles }; // Public interface of this module.
