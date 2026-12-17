/**
 * Module: functions
 * Finds function and method definitions and measures them: header, parameters,
 * body length, nesting and branch count.
 * Scope: tooling (decisions D02, D03, D08)
 */
'use strict'; // Strict mode: undeclared variables become errors.

const { isStructural } = require('./structure'); // Tells lone brackets apart from real code.

// Arrow function assigned to a name: const save = async (a) => { ... }.
const ARROW_DEF = /^(?:export\s+)?(?:const|let|var|final)\s+(\w+)\s*(?::[^=]*)?=\s*(?:async\s*)?\(/;
// Named function, method or Dart function: modifiers and return type, then name, then a paren.
const NAMED_DEF = /^((?:[\w<>?,[\]*]+\s+)*?)(?:function\s*\*?\s*)?(\w+)\s*(?:<[^()]*>)?\s*\(/;
// Python definition.
const PY_DEF = /^(async\s+)?def\s+(\w+)\s*\(/;
// What must follow the parameter list for it to be a definition: optional type, then a body.
const DEF_REST = /^\s*(?::\s*[^{;]*?)?\s*(?:async\*?|sync\*)?\s*(?:\{|=>)/;
// Words that look like names before a paren but are control flow or expressions.
const KEYWORDS = new Set(['if', 'for', 'while', 'switch', 'catch', 'return', 'await', 'new', 'throw', 'else', 'do', 'try', 'typeof', 'case', 'yield', 'delete', 'in', 'of', 'super', 'function', 'assert']);
// How far a parameter list may run before we stop looking for its end.
const MAX_PARAM_LINES = 15;
// Paren depth change per character.
const PAREN_STEP = { '(': 1, ')': -1 };
// Nesting depth change per character when splitting parameters.
const NEST_STEP = { '(': 1, '[': 1, '{': 1, '<': 1, ')': -1, ']': -1, '}': -1, '>': -1 };
// Python parameters that are not real inputs.
const PY_SKIP = new Set(['self', 'cls', '*', '/']);
// Branch points for the complexity count, per language.
const BRANCHES = { c: /\bif\b|\bfor\b|\bwhile\b|\bcase\b|\bcatch\b|&&|\|\||\?\?|\s\?\s/g, py: /\b(?:if|elif|for|while|except|and|or)\b/g };

/**
 * Purpose:  Find every function definition in a file.
 * Inputs:   lines - annotated line records; lang - 'ts', 'dart' or 'py'.
 * Output:   array of { name, line, index, params, header, bodyStart, bodyEnd, base }.
 * Errors:   none; anything that cannot be read as a definition is skipped.
 * Security: none.
 * Scope:    tooling (D02)
 */
function findFunctions(lines, lang) {
  // Definitions found, in file order.
  const found = [];
  // Every line is a possible start of a definition.
  for (let i = 0; i < lines.length; i += 1) {
    // Try to read a definition starting on this line.
    const fn = lang === 'py' ? pyDef(lines, i) : cDef(lines, i);
    // Keep it when one was found.
    if (fn) found.push(fn);
  }
  // All definitions.
  return found;
}

/**
 * Purpose:  Read a TypeScript, JavaScript or Dart definition starting at a line.
 * Inputs:   lines - annotated records; i - index of the candidate line.
 * Output:   the definition, or null.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function cDef(lines, i) {
  // Only statement lines can start a definition.
  if (!isStatement(lines[i])) return null;
  // Name and opening paren, if the line looks like a definition.
  const head = defHead(lines[i].code);
  // Not shaped like a definition.
  if (!head) return null;
  // Read the parameter list, which may span lines.
  const params = closeParams(lines, i, head.paren);
  // The text after the parameters must open a body.
  if (!params || !DEF_REST.test(params.rest)) return null;
  // Measure the body and collect the header.
  return buildC(lines, i, head.name, params);
}

/**
 * Purpose:  Tell whether a line starts a statement (holds code and continues nothing).
 * Inputs:   line - annotated record.
 * Output:   true for statement lines.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function isStatement(line) {
  // Code present and not a continuation of the line above.
  return line.code !== '' && !line.continuation;
}

/**
 * Purpose:  Extract the name and opening paren position from a candidate line.
 * Inputs:   code - the line's code part.
 * Output:   { name, paren } or null.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function defHead(code) {
  // Arrow functions assigned to a name.
  const arrow = ARROW_DEF.exec(code);
  // The paren is the last character of the match.
  if (arrow) return { name: arrow[1], paren: arrow[0].length - 1 };
  // Named functions and methods.
  const named = NAMED_DEF.exec(code);
  // Reject calls and control statements that only look like definitions.
  if (!named || !plausible(named[1], named[2])) return null;
  // The paren is the last character of the match.
  return { name: named[2], paren: named[0].length - 1 };
}

/**
 * Purpose:  Reject candidates whose name or prefix is a keyword.
 * Inputs:   prefix - modifiers and return type; name - the candidate name.
 * Output:   true when the candidate can be a definition.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function plausible(prefix, name) {
  // Words before the name.
  const words = prefix.split(/\s+/).filter(Boolean);
  // Neither the name nor any prefix word may be a keyword.
  return !KEYWORDS.has(name) && words.every((w) => !KEYWORDS.has(w));
}

/**
 * Purpose:  Find where a parameter list closes, across lines if needed.
 * Inputs:   lines - records; i - first line; from - index of the opening paren on that line.
 * Output:   { line, text, rest } (closing line index, parameter text, code after the paren) or null.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function closeParams(lines, i, from) {
  // Paren depth and parameter text gathered so far.
  const acc = { depth: 0, text: '' };
  // Look ahead line by line, up to the window limit.
  for (let k = i; k < Math.min(lines.length, i + MAX_PARAM_LINES); k += 1) {
    // From the opening paren on the first line, the whole code on later lines.
    const text = k === i ? lines[k].code.slice(from) : lines[k].code;
    // Where the parens balance on this line, if they do.
    const at = balanceAt(text, acc.depth);
    // Balanced: report the line, the parameters (opening paren dropped) and what follows.
    if (at.closed) return { line: k, text: (acc.text + text.slice(0, at.index)).slice(1), rest: text.slice(at.index + 1) };
    // Not yet: carry the depth and the text forward.
    Object.assign(acc, { depth: at.depth, text: acc.text + text + ' ' });
  }
  // Never balanced inside the window.
  return null;
}

/**
 * Purpose:  Scan one line for the point where the paren depth returns to zero.
 * Inputs:   text - code to scan; depth - depth carried in from earlier lines.
 * Output:   { closed, index, depth }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function balanceAt(text, depth) {
  // Running depth.
  let d = depth;
  // Visit each character in order.
  for (let i = 0; i < text.length; i += 1) {
    // Opening paren goes deeper; closing paren comes back up.
    d += PAREN_STEP[text[i]] || 0;
    // Back at zero on a closer: the parameter list ends here.
    if (d === 0 && text[i] === ')') return { closed: true, index: i, depth: 0 };
  }
  // Still open at the end of the line.
  return { closed: false, index: -1, depth: d };
}

/**
 * Purpose:  Assemble a C-style definition: header, parameters and body range.
 * Inputs:   lines - records; i - definition line; name; params - from closeParams.
 * Output:   the definition record.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function buildC(lines, i, name, params) {
  // The body opens on the line where the parameters close.
  const open = params.line;
  // A brace after the parameters opens a block body (an empty {} included); otherwise it is one expression.
  const brace = params.rest.includes('{');
  // Last line of the function.
  const end = brace ? braceEnd(lines, open, lines[i].depthStart) : exprEnd(lines, open);
  // Everything later checks need.
  return {
    name, line: lines[i].no, index: i, params: params.text, header: headerAbove(lines, i),
    bodyStart: brace ? open + 1 : open, bodyEnd: brace ? end - 1 : end, base: lines[open].depthEnd,
  };
}

/**
 * Purpose:  Find the line where a block body closes.
 * Inputs:   lines - records; from - line the body opens on; base - depth before the definition.
 * Output:   index of the closing line.
 * Errors:   none; an unbalanced file ends at its last line.
 * Security: none.
 * Scope:    tooling (D02)
 */
function braceEnd(lines, from, base) {
  // The body closes where the block depth returns to the depth before the definition.
  for (let k = from; k < lines.length; k += 1) if (lines[k].depthEnd <= base) return k;
  // Unbalanced file: the rest of it counts as the body.
  return lines.length - 1;
}

/**
 * Purpose:  Find the line where an expression body ends.
 * Inputs:   lines - records; from - line the body starts on.
 * Output:   index of the line ending in a semicolon.
 * Errors:   none; falls back to the starting line.
 * Security: none.
 * Scope:    tooling (D02)
 */
function exprEnd(lines, from) {
  // The expression ends at the first semicolon at the end of a line.
  for (let k = from; k < lines.length; k += 1) if (lines[k].code.endsWith(';')) return k;
  // No semicolon found: treat it as a one-line body.
  return from;
}

/**
 * Purpose:  Collect the comment block directly above a definition.
 * Inputs:   lines - records; i - definition line.
 * Output:   the header text (raw lines joined), empty when there is none.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function headerAbove(lines, i) {
  // Header lines, collected bottom-up.
  const parts = [];
  // Walk up over comment lines and decorators; stop at the first other line.
  for (let k = i - 1; k >= 0 && isHeaderLine(lines[k]); k -= 1) parts.unshift(lines[k].raw);
  // One block of text.
  return parts.join('\n');
}

/**
 * Purpose:  Tell whether a line can belong to a header block.
 * Inputs:   line - record.
 * Output:   true for comment lines and decorators.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function isHeaderLine(line) {
  // Comments make up the header; decorators may sit between it and the definition.
  return line.commentOnly || line.code.startsWith('@');
}

/**
 * Purpose:  Read a Python definition starting at a line.
 * Inputs:   lines - annotated records; i - index of the candidate line.
 * Output:   the definition, or null.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function pyDef(lines, i) {
  // Python definitions start with def or async def.
  const m = PY_DEF.exec(lines[i].code);
  // Not a definition.
  if (!m) return null;
  // Parameters may span lines; find where they close.
  const params = closeParams(lines, i, m[0].length - 1);
  // Unreadable signature.
  if (!params) return null;
  // Everything later checks need; the docstring under the signature is the header.
  return {
    name: m[2], line: lines[i].no, index: i, params: params.text, header: docBelow(lines, params.line + 1),
    bodyStart: params.line + 1, bodyEnd: pyEnd(lines, i), base: null,
  };
}

/**
 * Purpose:  Collect the docstring directly under a Python signature.
 * Inputs:   lines - records; from - first line after the signature.
 * Output:   the docstring text, empty when there is none.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function docBelow(lines, from) {
  // Docstring lines, collected top-down.
  const parts = [];
  // Walk down over comment lines.
  for (let k = from; k < lines.length && lines[k].commentOnly; k += 1) parts.push(lines[k].raw);
  // One block of text.
  return parts.join('\n');
}

/**
 * Purpose:  Find the last line of a Python function by indentation.
 * Inputs:   lines - records; def - index of the def line.
 * Output:   index of the last body line.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function pyEnd(lines, def) {
  // The body is everything indented deeper than the def line.
  const indent = lines[def].indent;
  // Last body line seen so far.
  let last = def;
  // Walk the lines after the def until the body ends.
  for (let k = def + 1; k < lines.length; k += 1) {
    // A non-blank, non-continuation line at the def's indentation or less ends the body.
    if (endsPyBody(lines[k], indent)) break;
    // Otherwise blank lines are skipped and real lines extend the body.
    if (!lines[k].blank) last = k;
  }
  // The final body line.
  return last;
}

/**
 * Purpose:  Tell whether a line ends a Python function body.
 * Inputs:   line - record; indent - the def line's indentation.
 * Output:   true when the line sits at or left of the def.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function endsPyBody(line, indent) {
  // Blank lines and continuations never end a body.
  return !line.blank && !line.continuation && line.indent <= indent;
}

/**
 * Purpose:  Measure a definition.
 * Inputs:   lines - records; fn - definition; lang.
 * Output:   { length, params, nesting, complexity }.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02, D08)
 */
function measure(lines, fn, lang) {
  // Body lines that hold real code.
  const body = lines.slice(fn.bodyStart, fn.bodyEnd + 1).filter((l) => l.code !== '' && !isStructural(l.code));
  // Branch pattern for the language family.
  const pattern = lang === 'py' ? BRANCHES.py : BRANCHES.c;
  // The four numbers the thresholds apply to.
  return {
    length: body.length, params: countParams(fn.params, lang), nesting: nestingOf(body, fn, lang),
    complexity: 1 + body.reduce((n, l) => n + (l.code.match(pattern) || []).length, 0),
  };
}

/**
 * Purpose:  Deepest block nesting inside a body.
 * Inputs:   body - code lines of the body; fn - definition; lang.
 * Output:   nesting depth, 0 for a flat body.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function nestingOf(body, fn, lang) {
  // An empty body has no nesting.
  if (body.length === 0) return 0;
  // Python: indentation steps of four below the first body line.
  if (lang === 'py') return Math.max(...body.map((l) => l.indent - body[0].indent)) / 4;
  // Others: block depth beyond the depth just inside the function.
  return Math.max(...body.map((l) => l.depthStart - fn.base));
}

/**
 * Purpose:  Count the parameters of a definition.
 * Inputs:   text - the parameter list without its parens; lang.
 * Output:   number of parameters; an options object counts as one.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function countParams(text, lang) {
  // Arrows inside type annotations would upset the bracket count.
  const parts = splitTopLevel(text.replace(/=>/g, '  ')).map((p) => p.trim()).filter(Boolean);
  // Python receivers and markers are not inputs.
  return parts.filter((p) => !(lang === 'py' && PY_SKIP.has(p.split(/[:=]/)[0].trim()))).length;
}

/**
 * Purpose:  Split a parameter list on its top-level commas.
 * Inputs:   text - the parameter list.
 * Output:   array of parameter texts.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function splitTopLevel(text) {
  // Pieces so far, starting with an empty one.
  const parts = [''];
  // Bracket and generic depth.
  let depth = 0;
  // Visit each character in order.
  for (const ch of text) {
    // Track nesting so inner commas are ignored.
    depth += NEST_STEP[ch] || 0;
    // A top-level comma starts a new piece; any other character extends the current one.
    if (ch === ',' && depth === 0) parts.push(''); else parts[parts.length - 1] += ch;
  }
  // All pieces, empty ones included (the caller filters them).
  return parts;
}

module.exports = { findFunctions, measure }; // Public interface of this module.
