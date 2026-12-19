// Runs linkify-it on cases read from stdin and prints the results as JSON.
//
// Input:  [{"text": "...", "options": {...}}, ...]
// Output: [{"test": bool, "matches": ["text", ...]}, ...]
'use strict'

const fs = require('fs')
const { LinkifyIt } = require('linkify-it')

const cases = JSON.parse(fs.readFileSync(0, 'utf8'))

const results = cases.map(({ text, options }) => {
  const l = new LinkifyIt(options)
  return {
    test: l.test(text),
    matches: (l.match(text) || []).map((m) => m.text)
  }
})

process.stdout.write(JSON.stringify(results))
