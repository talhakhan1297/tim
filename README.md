# tim

A very minimal terminal text editor written in Python. Built for learning purposes.

## Requirements

- Python 3
- Bash (Linux or macOS)

## Setup

Make the script executable (one time only), from the project root:

```bash
chmod +x tim
```

## Usage

Run from the project root:

```bash
./tim filename.py
```

This opens `filename.py` and prints its contents.

If the file doesn't exist, tim shows an error and exits.

## Architecture

The code in `src/` is split into three layers:

- `data/`: everything that touches the outside world. The opened file (load, save) and the terminal (raw mode, reading key bytes, writing frames, its size).
- `domain/`: what tim is. The Editor (Text, Command field, modes, Commands), decoding bytes into Keys, and the rule for which characters a Line may hold. Pure Python, no I/O.
- `presentation/`: how the domain looks on screen. It wraps Lines into Rows, keeps the Cursor in view (the Scroll) and builds each frame as a string of escape codes.

`src/main.py` is the only module that imports all three. It loads the file, builds the Editor and the Screen, and runs the loop inside the Terminal.

The dependency rule: domain imports nothing from data or presentation and no I/O modules; presentation imports only domain; data imports neither. That keeps every domain rule testable without a terminal.

Tests mirror the layers: `tests/test_data/`, `tests/test_domain/` and `tests/test_presentation/`. `tests/test_cli.py` runs tim end to end in a pseudo-terminal. Run them all with `./tests.sh`.
