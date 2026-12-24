// Case-insensitive matching of linkify-it 6.1.2, for lab/case_pairs.py.
//
// Input (stdin):  {"chars": ["A", ...]}
// Output (stdout): {"unicode": "...", "chars": {"A": {...}, ...}}
"use strict";

const fs = require("fs");
const path = require("path");
const { REBuilder } = require(
  path.join(__dirname, "..", "test", "upstream", "node_modules", "linkify-it"),
);

function casedChars() {
  const chars = [];
  for (let i = 0; i < 0x10000; i++) {
    if (i >= 0xd800 && i < 0xe000) {
      continue;
    }
    const c = String.fromCharCode(i);
    if (c.toUpperCase() !== c || c.toLowerCase() !== c) {
      chars.push(c);
    }
  }
  return chars;
}

function matches(re, text) {
  // The patterns are composed with the `i` flag, as in get_schema_search and
  // get_tld_search.
  return text.match(new RegExp(re.source, "gi")) || [];
}

function run_upstream() {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));

  // Add the cased characters of this Unicode version too.
  const chars = [...new Set([...input.chars, ...casedChars()])].sort();
  const text = chars.join("");

  const result = {};
  for (const c of chars) {
    result[c] = {
      upper: c.toUpperCase(),
      lower: c.toLowerCase(),
      schema_names: matches(
        new REBuilder({ schema_names: [c] }).get_schema_names(),
        text,
      ),
      tld: matches(new REBuilder({ tlds: [c] }).get_tld(), text),
    };
  }

  process.stdout.write(
    JSON.stringify({ unicode: process.versions.unicode, chars: result }),
  );
}

run_upstream();
