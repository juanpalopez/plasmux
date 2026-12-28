# Results

[README.md](README.md) says how each number is measured, and every round is in [results/](results/).

## Eight agents at work

The test closest to real use, and the one on the homepage. Measured on 2026-12-28, on a virtual machine with 4 cores of an Intel Xeon at 2.30 GHz and 16 GB of memory, Linux 6.18.44 x86-64, glibc 2.39.

| Program | Version |
| --- | --- |
| plasmux | 0.1.0, the released Linux x64 build |
| tmux | 3.4, from Ubuntu 24.04 |
| GNU screen | 4.9.1, from Ubuntu 24.04 |
| Herdr | 0.9.5, the official Linux build |
| Zellij | 0.46.2, the official Linux build |

```sh
python3 bench/run.py plasmux=out/plasmux tmux=tmux screen=screen herdr=PATH zellij=PATH --only agents --rounds 5
```

Each cell is the median of 5 rounds, with the lowest and highest round in brackets where they differ.

| | plasmux | tmux | screen | herdr | zellij |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eight agents at work, CPU % of one core | 1.5 (1.4 to 1.6) | 3.6 (3.2 to 3.7) | 2.0 (1.6 to 2.1) | 6.3 (5.9 to 7.0) | 11.1 (11.0 to 12.8) |
| Eight agents at work, server and client memory, MB | 5.3 | 6.0 (6.0 to 6.1) | 3.4 | 27.8 (27.5 to 27.8) | 52.9 (52.1 to 52.9) |
| Eight agents at work, wakeups per second | 196 (195 to 197) | 317 (279 to 360) | 161 (153 to 162) | 648 (633 to 654) | 2,392 (2,237 to 2,519) |
| Eight agents at work, KB per second sent to the terminal | 12 | 27 | 104 | 46 | 68 |
| Key to screen beside them, median ms | 0.58 (0.43 to 0.62) | 0.43 (0.34 to 0.45) | 0.37 (0.27 to 0.44) | 1.13 (0.97 to 1.14) | 1.30 (1.18 to 1.43) |
| Key to screen beside them, 95th percentile ms | 0.87 (0.62 to 0.96) | 0.69 (0.59 to 0.84) | 0.56 (0.45 to 0.70) | 1.71 (1.36 to 1.75) | 2.12 (1.74 to 2.13) |
| Key to screen beside them, 99th percentile ms | 1.71 (0.80 to 2.33) | 1.13 (0.71 to 2.19) | 0.77 (0.58 to 1.03) | 5.25 (5.02 to 7.04) | 2.70 (2.15 to 2.75) |
| Command that reads a pane, ms | 1.7 (1.6 to 1.9) | 2.5 (2.4 to 2.9) | 2.1 (1.9 to 2.7) | 2.3 (2.2 to 2.6) | 16.5 (16.1 to 17.3) |
| Command that types into a pane, until drawn, ms | 8.0 (8.0 to 8.1) | 3.1 (2.9 to 3.3) | 2.5 (2.1 to 2.8) | 16.8 (16.6 to 17.0) | 23.2 (20.1 to 25.3) |

plasmux uses the least processor time and is the quickest to read a pane. It loses these:

- **Memory:** GNU screen uses 3.4 MB and plasmux 5.3. GNU screen keeps 100 lines of history per window here, its default.
- **Typing beside the agents:** GNU screen and tmux are ahead at the median and at the 95th and 99th percentiles. All medians are under 1.5 ms.
- **A command that types into a pane:** plasmux takes 8.0 ms until the character is drawn, tmux 3.1 and GNU screen 2.5.

This is one recording at an assumed pace, on one virtual machine. The memory of the agents themselves is not counted.

## Single tests

Measured earlier on 2026-12-28, on a similar machine with an Intel Xeon at 2.10 GHz, so do not compare a time here with one above. GNU screen has not been through these yet. No plasmux code changed between the commit measured here and 0.1.0, apart from the version number.

| Program | Version |
| --- | --- |
| plasmux | 0.0.1, commit 1631d16, built with `--release --opt z` |
| tmux | 3.4, from Ubuntu 24.04 |
| Herdr | 0.9.5, the official Linux build |
| Zellij | 0.46.2, the official Linux build |

```sh
python3 bench/run.py plasmux=out/plasmux tmux=tmux herdr=PATH zellij=PATH --rounds 5
```

This ran twice, one after the other. Each cell is the median of all 10 rounds, with the lowest and highest round in brackets where they differ. "direct" is the shell with no multiplexer.

| | plasmux | tmux | herdr | zellij | direct |
| --- | ---: | ---: | ---: | ---: | ---: |
| Program file, MB | 1.8 | 1.1 | 30.3 | 84.1 |  |
| Start to first prompt, ms | 17 (15 to 21) | 20 (17 to 22) | 354 (347 to 386) | 882 (793 to 986) | 5 (5 to 6) |
| Key to screen, median ms | 0.89 (0.82 to 0.96) | 0.64 (0.60 to 0.69) | 1.63 (1.50 to 1.74) | 1.74 (1.56 to 1.81) | 0.27 (0.25 to 0.29) |
| Key to screen, 95th percentile ms | 1.19 (1.07 to 1.27) | 0.90 (0.85 to 1.01) | 2.08 (1.95 to 2.26) | 2.19 (2.01 to 2.41) | 0.40 (0.37 to 0.45) |
| Key to screen, 99th percentile ms | 1.46 (1.18 to 1.70) | 1.04 (0.97 to 2.30) | 2.45 (2.10 to 3.39) | 2.59 (2.16 to 4.07) | 0.47 (0.42 to 0.99) |
| Same beside a busy pane, median ms | 1.04 (0.97 to 1.14) | 1.93 (1.86 to 1.99) | 3.15 (2.99 to 3.45) | 28.30 (19.91 to 36.72) |  |
| Same beside a busy pane, 95th percentile ms | 2.05 (1.55 to 3.05) | 2.71 (2.55 to 3.12) | 7.00 (6.20 to 7.27) | 44.23 (40.47 to 58.73) |  |
| Same beside a busy pane, 99th percentile ms | 4.55 (3.40 to 5.74) | 3.31 (3.02 to 5.88) | 9.21 (7.87 to 11.47) | 48.47 (45.91 to 71.06) |  |
| Large output, MB/s | 94 (88 to 97) | 8 (7 to 9) | 52 (48 to 53) | 78 (71 to 81) | 84 (75 to 87) |
| Large output, CPU ms per MB | 7.6 (7.4 to 8.4) | 117.9 (113.2 to 142.6) | 21.8 (21.4 to 23.6) | 18.8 (18.2 to 20.8) |  |
| Recorded agent session, MB/s | 99 (90 to 106) | 19 (15 to 19) | 47 (46 to 48) | 3 | 164 (151 to 168) |
| Recorded agent session, CPU ms per MB | 9.7 (9.0 to 10.3) | 53.4 (53.2 to 65.5) | 21.3 (21.0 to 21.6) | 333.8 (322.2 to 345.9) |  |
| Server memory, one pane, MB | 2.1 | 2.2 (2.2 to 2.3) | 14.3 | 33.6 (33.3 to 33.8) |  |
| Client memory, MB | 0.9 | 2.1 | 8.0 | 15.3 |  |
| Server memory, 100 tabs, MB | 4.4 (4.4 to 4.5) | 3.0 (3.0 to 3.3) | 21.3 | 63.1 (62.8 to 63.6) |  |
| Each extra tab, MB | 0.02 | 0.01 | 0.07 | 0.30 (0.29 to 0.30) |  |
| Server memory, 10,000 lines of history, MB | 12.4 | 24.3 (24.2 to 24.3) | 25.2 (16.2 to 25.2) | 44.4 (44.3 to 44.7) |  |
| The same after 8 quiet seconds, MB | 3.1 (3.1 to 3.2) | 24.3 (24.2 to 24.3) | 16.4 (16.4 to 16.5) | 44.4 (44.4 to 44.7) |  |
| Server memory, recorded diff of 10,046 lines, MB | 12.4 | 14.6 (14.5 to 14.6) | 25.2 (25.2 to 25.3) | 38.7 (38.6 to 38.9) |  |
| The same after 8 quiet seconds, MB | 2.9 (2.9 to 3.0) | 14.6 (14.5 to 14.6) | 16.2 (16.2 to 16.3) | 38.7 (38.6 to 38.9) |  |
| Made-up lines kept | 10,049 | 10,049 | 10,057 | 10,043 |  |
| Recorded lines kept | 10,050 | 10,094 | 10,148 | 9,999 |  |
| Idle, CPU ms per second | 0.00 | 0.00 | 3.81 (3.43 to 3.96) | 1.64 (1.45 to 1.74) |  |
| Idle, wakeups per second | 0.0 | 0.0 | 59.6 (59.0 to 60.2) | 23.0 (22.0 to 24.0) |  |
| Idle with 100 tabs, wakeups per second | 0.0 | 0.0 | 393.6 (387.0 to 396.8) | 24.3 (23.4 to 25.2) |  |
| Idle with 100 tabs, CPU ms per second | 0.00 | 0.00 | 21.33 (18.51 to 22.50) | 16.91 (14.51 to 19.92) |  |
| Processes, without the shells | 3 | 2 | 2 | 2 |  |

With 10 tabs in place of 100 (`--tabs 10 --only idle --rounds 3`):

| | plasmux | tmux | herdr | zellij |
| --- | ---: | ---: | ---: | ---: |
| Server memory, 10 tabs, MB | 2.2 | 2.3 | 15.3 | 36.0 |
| Idle with 10 tabs, wakeups per second | 0.0 | 0.0 | 90.4 | 23.2 |
| Idle with 10 tabs, CPU ms per second | 0.00 | 0.00 | 5.49 | 2.50 |

### Where plasmux loses

- **A key on a quiet screen:** tmux takes 0.64 ms and plasmux 0.89. plasmux sends each frame from its server through its client, and tmux's server writes to the terminal itself.
- **The slowest 1% of keys beside a busy pane:** 4.6 ms against tmux's 3.3. plasmux is ahead at the median and at the 95th percentile.
- **Memory with 100 tabs:** 4.4 MB against tmux's 3.0.
- **Typing beside a busy pane** is a lead over tmux only while the other pane prints without pause. Beside agents at a normal pace, tmux is ahead, as shown above.
- **Program file:** 1.8 MB against tmux's 1.1, though tmux needs libraries from the system as well.
- **Processes:** plasmux runs three, the others two. The third keeps programs alive when the server crashes, and is counted in every memory figure.

Start-up and memory with one pane are too close to tmux's to call.

## Orca

Orca 1.4.324 is a desktop app, so none of the tests above apply to it. Its Linux AppImage is a 356 MB download. On a virtual display with no network, 25 seconds after it started and still at its first screen, it and the programs it had started used 445 MB of memory. That was measured once and by hand, outside this runner, so there is no command to repeat it. It is a different kind of program and does more, so read it as a scale and not as a race.

## How far to trust it

For the single tests, the two runs of 5 rounds give 106 pairs of medians that are not zero. All but 4 agree within 8%. The exceptions are start-up times (up to 24%) and 99th percentiles of single keys (up to 19%). Treat a smaller difference than that as no difference.

This is one virtual machine. Times will differ on yours, and laptops and arm64 have not been measured.
