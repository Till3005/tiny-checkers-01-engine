# AlphaDraughts

AlphaDraughts is a high-performance English draughts (checkers) engine built for the `make.fun` tiny-checkers-01-run-20261201 bounty.

## Features
- **Alpha-Beta Search**: Optimized minimax search with move ordering.
- **Deterministic Node Budget**: Strictly capped at 60,000 nodes for predictable timing and resource usage.
- **Transposition Table**: Caches evaluated positions to avoid redundant computations.
- **Quiescent Captures**: Extends search during capture sequences to mitigate the horizon effect.
- **Ultra-Compact Packaging**: Fully packed via LZMA into `main.py` under the 4096-byte limit.

## Usage
Run the engine via python3:
```bash
python3 main.py
```
