<h1 align="center"><img src="docs/brand/readme-banner.svg" alt="plasmux" width="100%"></h1>

<p align="center"><b>A terminal multiplexer written in <a href="https://blood-lang.org">Blood</a>.</b></p>

> [!WARNING]
> plasmux is at the very start. The program only prints its help and version today. Sessions, windows and panes are not implemented yet.

## Goals

plasmux aims to compete with Rex, Orca and Herdr on:

- **Speed:** low latency from keypress to screen, and fast output.
- **Footprint:** less CPU, less memory and a smaller install.
- **Features:** everything people expect from a modern multiplexer.

The approach follows [Blood Browser](https://github.com/context-dot-dev/blood-browser): write it from scratch in Blood, ship one small file, and publish benchmarks that anyone can run again. No numbers are claimed here until they have been measured.

## Build from source

You need Blood 0.0.25 and Clang 16 or newer, on Linux (x86-64 or arm64) or macOS 15+ with Apple silicon. See [Blood's install instructions](https://github.com/anomalyco/blood#get-started).

```sh
mkdir -p out
blood build -o out/plasmux
./out/plasmux --help
```

## Develop

```sh
blood test     # while you work
blood check    # before you commit
blood lint
```

Blood is pre-alpha and changes without backward compatibility, so `package.blood` pins the compiler version.

See [CONTRIBUTING.md](CONTRIBUTING.md) to help out. The logo files and colours are in [docs/brand](docs/brand/BRAND.md).

## License

[MIT](LICENSE)
