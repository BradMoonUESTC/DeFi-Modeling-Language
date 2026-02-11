# defi_bis Repository Overview

This repository currently contains two main tracks:

1. **Aave V3 Origin source code / docs / mirrored repos** (for reading and mapping the real protocol implementation)
2. **Pelagia (a DeFi DSL) language design + a Python MVP implementation** (to express DeFi protocols in a checkable, composable spec form)

---

## Directory layout (quick map)

### Aave-related

- `aave_v3_core/`
  - `aave-dao__aave-v3-origin/`: Aave V3 Origin (Solidity) core codebase (e.g. `Pool.sol`, `BorrowLogic.sol`, `ValidationLogic.sol`)
- `aave_v3_docs/`: collected/processed Aave V3 documentation (Markdown)
- `aave_v3_repos/`: mirrored related repositories (address-book, frontend, extensions, etc.)
  - `bgd-labs__aave-address-book/`: authoritative market addresses and asset metadata (including Aave V3 Ethereum)

### Pelagia (DSL) design & prototype

- `language_design/`
  - `final_language_design.md`: Pelagia final design spec (English)
  - `final_language_design.cn.md`: Pelagia final design spec (Chinese)
  - `pelagia_grammar.ebnf`: EBNF grammar draft
  - `pelagia_type_rules.md`: type inference/checking rules (English)
  - `pelagia_type_rules.cn.md`: type inference/checking rules (Chinese)
  - `pelagia_typechecker_algorithm.md`: typechecker implementation algorithm (English)
  - `pelagia_typechecker_algorithm.cn.md`: typechecker implementation algorithm (Chinese)
  - `aave_v3_origin_borrow_mapping.md`: Aave V3 Origin borrow module → Pelagia mapping notes

- `pelagia/`
  - Python MVP implementation (stdlib-only): lexer/parser/typechecker + CLI
  - see `pelagia/README.md` for implementation details

- `examples/`
  - `pelagia_mvp.pel`: minimal Pelagia example
  - `aave_v3_ethereum.pel`: Pelagia example using Aave V3 Ethereum mainnet addresses + onchain bindings
  - `aave_v3_origin_borrow_module.pel`: Pelagia “module-shaped” borrow spec mapped from Aave V3 Origin
  - `verify_only.pel`: verify-only SMT export example

- `tests/`
  - `test_typechecker_mvp.py`: MVP test suite for the prototype (locks key behaviors)

### Other

- `requirements.txt`: Python deps for some scripts (Pelagia MVP does not require extra deps)
- `scripts/`: utilities for fetching/processing docs

---

## Running the Pelagia MVP (from repo root)

This repo includes `venv/`. From the root directory:

```bash
source venv/bin/activate
python -m pelagia check examples/pelagia_mvp.pel
python -m pelagia check examples/aave_v3_ethereum.pel
python -m pelagia check examples/aave_v3_origin_borrow_module.pel
```

Common commands:

```bash
# parse + typecheck
python -m pelagia check examples/aave_v3_ethereum.pel

# JSON diagnostics (IDE/LSP friendly)
python -m pelagia check --json examples/aave_v3_ethereum.pel

# flow constraint summary
python -m pelagia flow examples/aave_v3_origin_borrow_module.pel

# export a minimal DOT graph (based on flow summary)
python -m pelagia graph examples/aave_v3_origin_borrow_module.pel

# export verify properties to SMT-LIB2
python -m pelagia smt examples/verify_only.pel
```

Run tests:

```bash
python -m unittest discover -s tests -p "test_*.py" -q
```

---

## Aave V3 Origin borrow module (source ↔ Pelagia mapping)

Solidity entrypoint:

- `aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/pool/Pool.sol`
  - `borrow(...)` → `BorrowLogic.executeBorrow(...)`

Core implementation:

- `aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/libraries/logic/BorrowLogic.sol`

Core validation (borrow / HF):

- `aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/libraries/logic/ValidationLogic.sol`

Pelagia artifacts:

- `examples/aave_v3_origin_borrow_module.pel`
- `language_design/aave_v3_origin_borrow_mapping.md`

---

## Current MVP boundaries (important)

The Pelagia Python implementation is an **MVP** focused on:

- parsing (`chain/address/onchain contract/source/protocol(state/struct)/composition/verify`)
- static checks (dimensions, chain domains, source trust/freshness gating, flow-vs-accounting consistency)
- exports (flow summary, DOT graph, SMT-LIB2 for verify properties)

It does **not** execute Solidity or send onchain transactions. In this repository, “execute” means:

- run Pelagia **parse/typecheck/summary/export** on `.pel` programs.

