/**
 * Module: lexer
 * Turns source text into line records: the code part, and whether the line holds a comment.
 * String and regex literals are blanked first, so markers inside them are not mistaken for code.
 * Scope: tooling (decision D03)
 */
'use strict'; // Strict mode: undeclared variables become errors.

// A string literal in any quote style (escapes honoured), or a JavaScript regex literal.
const LITERAL_JS = /(["'`])(?:\\.|(?!\1)[^\\])*\1|(?<=(?:^|[=(,:!&|?{};])\s*|\breturn\s+)\/(?![*/])(?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\])+\/[gimsuy]*/g;
// A string literal only; Dart and Python have no regex literals.
const LITERAL_OTHER = /(["'`])(?:\\.|(?!\1)[^\\])*\1/g;

/**
 * Purpose:  Blank the contents of string and regex literals on one line.
 * Inputs:   text - one line of source; lang - 'ts', 'dart' or 'py'.
 * Output:   the line with each string replaced by an empty pair of quotes and each regex by /r/.
 * Errors:   none; an unterminated literal is left as it is.
 * Security: none.
 * Scope:    tooling (D03)
 */
function blankLiterals(text, lang) {
  // Pick the pattern for the language.
  const pattern = lang === 'ts' ? LITERAL_JS : LITERAL_OTHER;
  // Strings keep their quote character; regexes become a fixed placeholder.
  return text.replace(pattern, (match, quote) => (quote ? quote + quote : '/r/'));
}

/**
 * Purpose:  Find where the first comment marker on a C-style line starts.
 * Inputs:   text - line with literals blanked.
 * Output:   { kind: 'line' | 'block', at } or null when the line has no marker.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function firstMarker(text) {
  // Position of a line comment; a missing marker sorts last.
  const line = position(text, '//');
  // Position of a block comment, same convention.
  const block = position(text, '/*');
  // Neither marker is present.
  if (line === Infinity && block === Infinity) return null;
  // Whichever starts first decides.
  return line < block ? { kind: 'line', at: line } : { kind: 'block', at: block };
}

/**
 * Purpose:  Position of a marker in a line, with "absent" sorting last.
 * Inputs:   text - the line; marker - the text to find.
 * Output:   index of the marker, or Infinity when absent.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function position(text, marker) {
  // indexOf gives -1 when absent.
  const at = text.indexOf(marker);
  // Map -1 to Infinity so comparisons pick the marker that is present.
  return at < 0 ? Infinity : at;
}

/**
 * Purpose:  Split one TypeScript, JavaScript or Dart line into code and comment.
 * Inputs:   text - line with literals blanked; state - { inBlock } carried between lines.
 * Output:   { code, comment } where comment is true when the line holds comment text.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function splitC(text, state) {
  // Inside a block comment the line is comment until the closing marker.
  if (state.inBlock) return closeBlock(text, state);
  // Find the first comment marker on the line.
  const marker = firstMarker(text);
  // No marker: the whole line is code.
  if (!marker) return { code: text, comment: false };
  // A line comment ends the code part.
  if (marker.kind === 'line') return { code: text.slice(0, marker.at), comment: true };
  // A block comment opens: read past it and remember whether it stays open.
  const rest = closeBlock(text.slice(marker.at + 2), state);
  // Code is what came before the block plus anything after a same-line close.
  return { code: text.slice(0, marker.at) + rest.code, comment: true };
}

/**
 * Purpose:  Consume text that sits inside a block comment.
 * Inputs:   text - remaining line text; state - { inBlock }, updated in place.
 * Output:   { code, comment: true } where code is whatever follows the closing marker.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function closeBlock(text, state) {
  // Look for the end of the block comment on this line.
  const end = text.indexOf('*/');
  // The block stays open when no end marker is found.
  state.inBlock = end < 0;
  // Everything after the end marker is code again.
  return { code: end < 0 ? '' : text.slice(end + 2), comment: true };
}

/**
 * Purpose:  Split one Python line into code and comment, treating docstrings as comments.
 * Inputs:   text - line with literals blanked; raw - the original line; state - { doc }.
 * Output:   { code, comment }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function splitPy(text, raw, state) {
  // Inside a docstring the line is comment until the closing delimiter.
  if (state.doc) return closeDoc(raw, state);
  // A line that starts with triple quotes opens a docstring.
  const opener = docOpener(raw);
  // Docstring start: comment line; note whether it also closes here.
  if (opener) return openDoc(raw, opener, state);
  // A hash starts a comment; everything before it is code.
  const at = text.indexOf('#');
  // Split at the hash, or keep the whole line as code when there is none.
  return at < 0 ? { code: text, comment: false } : { code: text.slice(0, at), comment: true };
}

/**
 * Purpose:  Tell whether a Python line opens a docstring, and with which delimiter.
 * Inputs:   raw - the original line.
 * Output:   the delimiter (three double or three single quotes), or null.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function docOpener(raw) {
  // Leading spaces do not matter.
  const t = raw.trim();
  // Double-quote docstrings are the convention; single-quote ones are accepted too.
  if (t.startsWith('"""')) return '"""';
  // Single-quote form, or no docstring at all.
  return t.startsWith("'''") ? "'''" : null;
}

/**
 * Purpose:  Record a docstring opening line.
 * Inputs:   raw - the line; delim - its delimiter; state - { doc }, updated in place.
 * Output:   { code: '', comment: true }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function openDoc(raw, delim, state) {
  // Text after the opening delimiter.
  const after = raw.trim().slice(3);
  // The docstring stays open unless the same delimiter closes it on this line.
  state.doc = after.includes(delim) ? null : delim;
  // A docstring line is comment-only.
  return { code: '', comment: true };
}

/**
 * Purpose:  Record a line inside an open docstring.
 * Inputs:   raw - the line; state - { doc }, updated in place.
 * Output:   { code: '', comment: true }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function closeDoc(raw, state) {
  // The docstring closes on the line holding its delimiter.
  if (raw.includes(state.doc)) state.doc = null;
  // Either way this line belongs to the docstring.
  return { code: '', comment: true };
}

/**
 * Purpose:  Build one record per line of a source file.
 * Inputs:   text - whole file; lang - 'ts', 'dart' or 'py'.
 * Output:   array of { no, raw, code, blank, commentOnly, trailing }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function scanLines(text, lang) {
  // Block-comment and docstring state carried from line to line.
  const state = { inBlock: false, doc: null };
  // Normalise line endings, then build the records in order.
  return text.replace(/\r\n?/g, '\n').split('\n').map((raw, i) => record({ raw, index: i, lang }, state));
}

/**
 * Purpose:  Build the record for one line.
 * Inputs:   line - { raw, index, lang }; state - carried comment state.
 * Output:   { no, raw, code, blank, commentOnly, trailing }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function record(line, state) {
  // Blank literals so markers inside them do not count.
  const text = blankLiterals(line.raw, line.lang);
  // Split with the rules of the file's language.
  const part = line.lang === 'py' ? splitPy(text, line.raw, state) : splitC(text, state);
  // Code with surrounding spaces removed; every later check reads this.
  const code = part.code.trim();
  // The record itself.
  return { no: line.index + 1, raw: line.raw, code, blank: line.raw.trim() === '', commentOnly: part.comment && code === '', trailing: part.comment && code !== '' };
}

module.exports = { scanLines }; // Public interface of this module.
