// A rule with an empty schema name in linkify-it 6.1.2, for
// lab/empty_schema_name.py.
//
// Usage: node lab/empty_schema_name.cjs <method> <text>
// Output (stdout): the result of the method as JSON.
"use strict";

const path = require("path");
const { LinkifyIt } = require(
  path.join(__dirname, "..", "test", "upstream", "node_modules", "linkify-it"),
);

function run(method, text) {
  // The validator accepts one character after every position.
  const linkify = new LinkifyIt().add("", { validate: () => 1 });

  if (method === "test") {
    return linkify.test(text);
  }

  if (method === "match_at_start") {
    const match = linkify.matchAtStart(text);
    return match ? match.raw : null;
  }

  // match() never returns here. The caller stops it with a timeout.
  const matches = linkify.match(text);
  return matches ? matches.map((m) => m.raw) : null;
}

function run_upstream() {
  const [method, text] = process.argv.slice(2);
  process.stdout.write(JSON.stringify(run(method, text)));
}

run_upstream();
