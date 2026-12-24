// A rule with an empty schema name in linkify-it 6.1.2, for
// lab/empty_schema_name.py.
//
// Usage: node lab/empty_schema_name.cjs <method>
// Output (stdout): the result of the method as JSON.
"use strict";

const path = require("path");
const { LinkifyIt } = require(
  path.join(__dirname, "..", "test", "upstream", "node_modules", "linkify-it"),
);

// Same as TEXT in lab/empty_schema_name.py.
const TEXT = "abc";

function run(method) {
  // The validator accepts one character after every position.
  const linkify = new LinkifyIt().add("", { validate: () => 1 });

  if (method === "test") {
    return linkify.test(TEXT);
  }

  if (method === "match_at_start") {
    const match = linkify.matchAtStart(TEXT);
    return match ? match.raw : null;
  }

  // match() never returns here. The caller stops it with a timeout.
  const matches = linkify.match(TEXT);
  return matches ? matches.map((m) => m.raw) : null;
}

function run_upstream() {
  const [method] = process.argv.slice(2);
  process.stdout.write(JSON.stringify(run(method)));
}

run_upstream();
