# Benchmark

One command measures plasmux and other terminal multiplexers the same way and prints one table. The latest results are in [RESULTS.md](RESULTS.md), and every single round behind them is in [results/](results/).

```sh
mkdir -p out && blood build -o out/plasmux --release --opt z
python3 bench/run.py plasmux=out/plasmux tmux=tmux --rounds 5 --json results.json
```

It needs Linux and Python 3.9 or later, and nothing else. Each program is given as `KIND=PATH`, where the kind is `plasmux`, `tmux`, `herdr` or `zellij`. Leave out what you do not have. `KIND@LABEL=PATH` compares two builds of the same program:

```sh
python3 bench/run.py plasmux@before=/tmp/old plasmux@after=out/plasmux --only bulk_output --rounds 8
```

`--only` runs one test, `--tabs` sets how many tabs the memory test opens, and `--json` writes every round. `--limit NAME=MOST` fails the run when a median is above a limit. CI uses it on Linux to stop a pull request that makes plasmux larger, hungrier or restless when idle, and does not time anything, because its machines are too noisy. Leave the machine alone while it runs: a busy core changes every timing.

## How it stays fair

- Every test starts the program afresh in a new, empty home folder, so no setting or plugin of yours counts, and no session of yours is touched.
- Every program gets the same terminal of 160 by 45 cells, the same shell (`/bin/sh` with a plain prompt) and the same text.
- The rounds take turns, one of each program at a time, so that a slow spell of the machine does not land on one program. The table shows medians.
- Programs run with their defaults, with these exceptions. The history test needs 10,000 lines. tmux keeps 2,000 by default and drops a tenth when it is full, so its limit is set to 11,000. Herdr limits history by bytes, so its limit is raised to 100 MB. The runner checks that every program still has the lines, and the table shows how many. Welcome screens, tips, release notes and update checks are off in Herdr and Zellij, because they cover the shell or use the network.

## What each number means

**Program file** is the size of the main executable. tmux also needs shared libraries from the system, which are not counted.

**Start to first prompt** runs from the start of the program, with no server there yet, until the shell's prompt is on the screen.

**Key to screen** presses 200 keys, one at a time with a short random pause, and measures the time from writing the key to reading it back from the program's own output, through a real pseudo-terminal. It is measured on a quiet screen, and again while the pane next to it prints the large file without pause. The column "direct" is the shell with no multiplexer. The keys are characters that are nowhere else on the screen, and the line is rubbed out before one is used again, so old text cannot pass for a new key. In the busy test the runner also checks that the other pane really prints. Your terminal's own drawing time comes on top.

**Large output** prints 64 MB of made-up coloured log lines with some Unicode, and stops when a mark after the last line is drawn. The runner reads as fast as it can and does nothing with the bytes. A multiplexer may skip frames that nobody could have seen. One that does so sends the runner far less than the bare shell, which is how it can come out ahead of it. "CPU" is the processor time of the server and the client together per megabyte.

**Recorded agent session** does the same with a real recording, `agent.gz` in [samples/](samples/README.md), played 20 times. The terminal's echo is off, as it is for a full-screen program. The session was recorded at 160 by 50 cells and has less room in the 45 rows here, which is the same for all.

**Memory** is the proportional set size from `/proc/PID/smaps_rollup`: memory shared between processes is divided among them. It counts every process a program starts, but not the shells. For plasmux that includes the second process that keeps programs alive when the server crashes. One MB of memory is 1,048,576 bytes here, and one MB of a file is 1,000,000. "Extra tab" is the difference between many tabs and one, divided by the extra tabs. History is measured right after printing 10,000 made-up lines, or the 10,046 lines of the recorded diff `diff.gz`, and again after 8 quiet seconds, because some programs tidy up when a pane goes quiet.

**Idle** counts processor time and voluntary context switches of the server and the client, over all their threads, in 5 seconds in which nothing happens, 8 seconds after the last change. A program with no wakeups lets the processor sleep.

## What is not compared

- **Rex** is left out. Its [terms](https://www.superlogical.com/terms) restrict using it for work on a competing product. It also has no Linux client, so typing and output could not be measured on Linux.
- **Orca** is a desktop app for coding agents, not a terminal program, so it cannot be driven through a pseudo-terminal. RESULTS.md gives its size on disk and its memory at the first screen only.
- **Features.** Zellij and Herdr, for example, do things that plasmux does not. The numbers say nothing about that.
- **macOS.** The runner reads `/proc`, so it works on Linux only.

## Tried and not kept

- Letting the plasmux server write straight to the terminal, as tmux does, in place of passing each frame through the client. It saves about 0.04 ms per key, which is not worth two programs writing to one terminal.
- Making the server stop reading a busy pane for up to 2 ms after a key, so that the answer comes first. Keys beside a busy pane got slower: 1.25 ms in place of 1.05 at the median, and 5.7 ms in place of 4.1 at the 99th percentile (three rounds of 400 keys).
