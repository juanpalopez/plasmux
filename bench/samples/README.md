# Recorded terminal output

What programs really wrote to a terminal of 160 columns and 50 rows, escape sequences included, for benchmarks and tests. Repetitive made-up text packs better than this and hides costs, so measure with these.

| File | What it is | Bytes | Lines |
|---|---|---|---|
| `build.gz` | `cargo install ripgrep --version 14.1.1`, with its progress bar | 23,192 | 77 |
| `tests.gz` | plasmux's own `blood test`, `check`, `lint` and `build`, then `e2e/drive.py` and `e2e/fuzz.py` | 17,701 | 200 |
| `diff.gz` | `git diff --color --stat -p` of plasmux, from its first commit to 4af95c5 | 553,560 | 10,045 |
| `agent.gz` | A full-screen session of OpenCode 1.19.6: it reads files, searches, runs commands, edits a file and writes a long answer | 1,769,410 | 9 |

The agent session is staged. A small local program stood in for the model with fixed answers, so no person's work, account or model output is in it. The answer it writes is plasmux's own user guide.

To see one, open a window of that size and run `gzip -dc bench/samples/agent.gz`.

## Rules

- No real sessions, names, tokens or paths from someone's computer. Read a recording before you add it.
- Only output that may be shared under MIT. plasmux and OpenCode are MIT, and ripgrep is MIT or Unlicense.
- To record another: `script -qfec 'stty cols 160 rows 50; COMMAND' out.txt` on Linux, in a new home folder, then remove the first and last line that `script` adds and pack it with `gzip -9n`.
