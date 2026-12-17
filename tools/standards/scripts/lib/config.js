/**
 * Module: config
 * Loads the thresholds the checker enforces. The numbers are proposals (register D08, Open)
 * until the user confirms them; a project keeps its own copy at its repo root.
 * Scope: tooling (decision D08)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const fs = require('fs'); // Reads the JSON config.
const path = require('path'); // Locates the default config.

// Default config shipped with the skill, used when the project names none.
const DEFAULT_FILE = path.join(__dirname, '..', '..', 'standards.config.json');

/**
 * Purpose:  Read the thresholds for this run.
 * Inputs:   file - path to a JSON config, or undefined for the skill default.
 * Output:   the parsed config object.
 * Errors:   throws when the file is missing or not valid JSON; the run must never guess limits.
 * Security: reads a local file named by the operator only.
 * Scope:    tooling (D08)
 */
function loadConfig(file) {
  // Fall back to the shipped default.
  const target = file || DEFAULT_FILE;
  // Parse errors propagate to the caller on purpose.
  return JSON.parse(fs.readFileSync(target, 'utf8'));
}

module.exports = { loadConfig }; // Public interface of this module.
