/**
 * Module: structure
 * Adds bracket context to each line record: is the line a continuation of a statement,
 * how deep in blocks it sits, and its indentation (for Python).
 * Scope: tooling (decisions D02, D03)
 */
'use strict'; // Strict mode: undeclared variables become errors.

// Brackets that open a 'p' (parameter or list) context.
const OPENERS = { '(': 'p', '[': 'p' };
// Characters that close the innermost context.
const CLOSERS = new Set([')', ']', '}']);
// Text before a brace that makes it an object or map literal rather than a code block.
const LITERAL_BEFORE = /(?:[=(,:[?]|\breturn)$/;
// A line that starts by continuing the statement above (method chain, ternary, operator).
const LEADING_CHAIN = /^(?:\.|\?|:|&&|\|\||\+|-(?!-))/;
// A line ending this way leaves its statement open for the next line.
const TRAILING_OPEN = /(?:[=+\-*/,?]|&&|\|\||=>|\band|\bor|\\)$/;
// Lines that carry no logic of their own: lone brackets, else, try, finally, pass.
const STRUCTURAL = /^(?:[{}()[\];,\s]*|(?:\}\s*)?(?:else|try|finally|do)\s*\{?|(?:\}\s*)?catch\s*(?:\([^)]*\))?\s*\{?|(?:pass|else:|try:|finally:))$/;
// Import, export-from, library and decorator lines: explained by the file header.
const DECLARATION = /^(?:#!|import\b|export\s+(?:\*|\{[^}]*\})\s+from\b|from\s+\S+\s+import\b|part\b|library\b|@\w+)/;

/**
 * Purpose:  Add continuation, block depth and indentation to every line record.
 * Inputs:   lines - records from the lexer; lang - 'ts', 'dart' or 'py'.
 * Output:   the same array, each record extended with continuation, depthStart, depthEnd, indent.
 * Errors:   none; unbalanced brackets simply leave the stack non-empty.
 * Security: none.
 * Scope:    tooling (D02)
 */
function annotate(lines, lang) {
  // Open contexts carried across lines: 'p' brackets, 'l' literal brace, 'b' block brace.
  const stack = [];
  // The previous line that held code, for operator-based continuation.
  let prev = null;
  // Annotate the lines in file order; the stack carries over between them.
  for (const line of lines) {
    // Fill in this line's context from the stack and the previous code line.
    annotateLine(line, prev, stack, lang);
    // Remember the last code line.
    if (line.code !== '') prev = line;
  }
  // Same array, now annotated.
  return lines;
}

/**
 * Purpose:  Annotate one line and advance the bracket stack past it.
 * Inputs:   line - the record; prev - previous code line or null; stack - open contexts; lang.
 * Output:   none; the record and the stack are updated in place.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function annotateLine(line, prev, stack, lang) {
  // A continuation starts inside an open bracket or literal, or follows an open operator.
  line.continuation = insideOpen(stack) || chained(line, prev);
  // Block depth at the start of the line.
  line.depthStart = countBlocks(stack);
  // Walk the code and update the stack.
  walkCode(line.code, stack, lang);
  // Block depth after the line; a function body ends where this returns to its start.
  line.depthEnd = countBlocks(stack);
  // Leading spaces, tabs counted as four; Python uses this for blocks.
  line.indent = line.raw.match(/^\s*/)[0].replace(/\t/g, '    ').length;
}

/**
 * Purpose:  Tell whether the innermost open context is a bracket or a literal.
 * Inputs:   stack - open contexts.
 * Output:   true when the next line continues an expression rather than starting a statement.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function insideOpen(stack) {
  // Only the innermost context matters; a block inside a call starts real statements.
  const top = stack[stack.length - 1];
  // Brackets and literals continue; blocks and the top level do not.
  return top === 'p' || top === 'l';
}

/**
 * Purpose:  Tell whether a line continues the statement on the previous code line.
 * Inputs:   line - this record; prev - previous code line or null.
 * Output:   true for method chains, split ternaries and lines after an open operator.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function chained(line, prev) {
  // A line that opens with a chain or an operator continues.
  if (LEADING_CHAIN.test(line.code)) return true;
  // So does a line after one that ends with an operator, a comma or a backslash.
  return prev !== null && TRAILING_OPEN.test(prev.code);
}

/**
 * Purpose:  Count the code blocks currently open.
 * Inputs:   stack - open contexts.
 * Output:   number of 'b' entries.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function countBlocks(stack) {
  // Only block braces count towards nesting.
  return stack.filter((kind) => kind === 'b').length;
}

/**
 * Purpose:  Update the stack with every bracket on a line of code.
 * Inputs:   code - the line's code part; stack - open contexts; lang.
 * Output:   none; the stack is updated in place.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function walkCode(code, stack, lang) {
  // Visit every character in order.
  for (let i = 0; i < code.length; i += 1) step(code, i, stack, lang);
}

/**
 * Purpose:  Apply one character to the stack.
 * Inputs:   code - the line; i - character index; stack - open contexts; lang.
 * Output:   none; the stack is updated in place.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function step(code, i, stack, lang) {
  // The character being looked at.
  const ch = code[i];
  // A paren or square bracket opens a 'p' context.
  if (OPENERS[ch]) stack.push(OPENERS[ch]);
  // A brace opens a literal or a block, decided by what precedes it.
  if (ch === '{') stack.push(braceKind(code.slice(0, i), lang));
  // Any closer ends the innermost context.
  if (CLOSERS.has(ch)) stack.pop();
}

/**
 * Purpose:  Decide whether a brace opens a literal or a code block.
 * Inputs:   before - code on the line before the brace; lang.
 * Output:   'l' for a literal, 'b' for a block.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D02)
 */
function braceKind(before, lang) {
  // Python braces are always dicts or sets.
  if (lang === 'py') return 'l';
  // After an assignment, an opening bracket, a comma, a colon or return, it is a literal.
  return LITERAL_BEFORE.test(before.trimEnd()) ? 'l' : 'b';
}

/**
 * Purpose:  Tell whether a line of code carries no logic of its own.
 * Inputs:   code - the line's code part.
 * Output:   true for lone brackets, else/try/finally lines, imports and decorators.
 * Errors:   none.
 * Security: none.
 * Scope:    tooling (D03)
 */
function isStructural(code) {
  // Either pure structure or a declaration line.
  return STRUCTURAL.test(code) || DECLARATION.test(code);
}

module.exports = { annotate, isStructural }; // Public interface of this module.
