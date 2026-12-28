# Contributing

Bug reports and pull requests are welcome.

## Reporting a bug

Open an issue with the output of `plasmux --version`, your operating system and terminal, what you did, what you expected and what happened.

## Pull requests

- `main` is protected. Work on a branch and open a pull request; CI must pass before it merges.
- Start the title with a type, such as `fix: keep the cursor after a resize`. The types are listed in [AGENTS.md](AGENTS.md).
- Keep a pull request to one change, with a test when you can.
- Run `blood check`, `blood test` and `blood lint` first.
- For a claim about speed, memory or size, say what you measured, how, on which machine, and against which version of the other program.
- Don't commit build output.

By contributing you agree that your work is released under the [MIT license](LICENSE).
