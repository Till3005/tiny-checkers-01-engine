# Tiny Checkers Engine

A high-performance competitive checkers (draughts) engine written for the `make.fun` tiny-checkers competition, packed strictly under 4096 bytes.

## Features

- **Alpha-Beta Search**: Optimized negamax implementation with move ordering.
- **Fixed Node Budget**: Deterministic search bounds to guarantee time/resource limits.
- **Transposition Table**: Zobrist hashing for state caching and collision avoidance.
- **Quiescence Search**: Extends search on capture sequences to avoid the horizon effect.
- **Tuned King Evaluation**: Dynamically weighted material and positional evaluation for kings.
- **Draw-Aware**: Repetition and material-balance detection for optimal endgame play.

## Usage

The engine expects to communicate with the competition harness via HTTP. It reads the current game state from the environment variable `MAKEFUN_ENV_URL`.

```bash
export MAKEFUN_ENV_URL="http://localhost:8080/game"
./engine
```
