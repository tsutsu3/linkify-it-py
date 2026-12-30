# Benchmark

This page compares `linkify-it-py` v2.2.3 with v3.

## Environment

Both versions were measured on the same machine.

| | |
| --- | --- |
| CPU | AMD Ryzen 5 5600 |
| OS | WSL2 |
| Python | uv-managed CPython 3.10.21, 3.11.16, 3.12.14, 3.13.18, 3.14.7, 3.15.3 |

## Summary

- `match()` is about 4 to 6 times faster than in v2.2.3.
- `test()` is about 2.5 to 5 times faster.
- The inputs from past security advisories still take linear time.
- Two repeated inputs are slower. `a@b.com ` takes about 2.7 times longer, and `http://example.com/a` about 1.4 times. Both still grow linearly.
- The first `match()` in a process is slower. It takes about 54 ms, up from 18 ms, because v3 compiles more regexps.

## Speed on sample texts (Python 3.13)

### `match()`

| Sample | v2.2.3 (ms) | v3 (ms) | Speedup |
| --- | ---: | ---: | ---: |
| `email_fuzzy.txt` | 2.340 | 0.504 | 4.6x |
| `link_fuzzy.txt` | 2.400 | 0.506 | 4.7x |
| `link_normal.txt` | 2.896 | 0.498 | 5.8x |
| `many.txt` | 2.579 | 0.565 | 4.6x |
| `many_fast.txt` | 2.475 | 0.595 | 4.2x |
| `spec.txt` | 113.923 | 26.435 | 4.3x |
| `http_email_200k.txt` | - | 152.094 | - |

### `test()`

| Sample | v2.2.3 (ms) | v3 (ms) | Speedup |
| --- | ---: | ---: | ---: |
| `email_fuzzy.txt` | 2.337 | 0.496 | 4.7x |
| `link_fuzzy.txt` | 2.378 | 0.502 | 4.7x |
| `link_normal.txt` | 1.180 | 0.384 | 3.1x |
| `many.txt` | 0.424 | 0.153 | 2.8x |
| `many_fast.txt` | 0.168 | 0.065 | 2.6x |
| `spec.txt` | 0.046 | 0.018 | 2.6x |
| `http_email_200k.txt` | - | 0.007 | - |

## Growth with input size

`bench_quadratic.py` doubles the input on each row and times `match()`.
The growth is the mean time ratio per doubling.
About 2x means linear time. About 4x means quadratic time.
The table shows Python 3.13.

| Input | Advisory | Size | v2.2.3 | Growth | v3 | Growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `a@b.com ` repeated | [GHSA-8m2q-wq3r-6hq8](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-8m2q-wq3r-6hq8) | 32 KB | 0.022 s | 2.01x | 0.060 s | 2.00x |
| `mailto:` repeated | [GHSA-8m2q-wq3r-6hq8](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-8m2q-wq3r-6hq8) | 32 KB | 0.010 s | 1.91x | 0.004 s | 1.91x |
| `(example.com/` repeated | [GHSA-5p95-xj9j-q66f](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-5p95-xj9j-q66f) | 24 KB | 0.065 s | 1.73x | 0.017 s | 2.00x |
| `http://example.com/(` repeated | [GHSA-86qm-mc9q-cjmp](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-86qm-mc9q-cjmp) | 32 KB | 0.053 s | 2.09x | 0.028 s | 2.00x |
| `http://example.com/a` repeated | [GHSA-86qm-mc9q-cjmp](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-86qm-mc9q-cjmp) | 32 KB | 0.011 s | 1.84x | 0.015 s | 1.94x |
| `a$a.` repeated | [GHSA-whwg-fj98-2r65](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-whwg-fj98-2r65) | 32 KB | 0.108 s | 2.00x | 0.012 s | 1.88x |
| `a$a$...a.` repeated (long labels) | [GHSA-whwg-fj98-2r65](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-whwg-fj98-2r65) | 32 KB | 3.235 s | 2.03x | 0.004 s | 1.74x |
| `skype:-` repeated (custom schema) | [GHSA-h7gc-wg7m-9242](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-h7gc-wg7m-9242) | 1024 KB | - | - | 0.229 s | 2.00x |
| `git:` repeated (custom schema) | [GHSA-h7gc-wg7m-9242](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-h7gc-wg7m-9242) | 32 KB | - | - | 0.326 s | 2.18x |

The custom schema rows are not compared, because the suites changed in v3.

The suites that run markdown-it-py are skipped for v3.
markdown-it-py 4.4.0 does not support v3.
