# Pelagia: Unified DeFi Language — Detailed Design (Final Spec v0.2, English)

> This document is a fused upgrade of `coral` and `natalius`, with explicit focus on:  
> (1) native DeFi “Lego” composability semantics,  
> (2) first-class onchain addresses/data/proofs,  
> (3) an implementable spec from semantics → execution → verification.

---

## 0. Positioning

Pelagia is a domain-specific language (DSL) for DeFi. It aims to make three properties true at the same time:

1. **Formal modeling**: financial structure can be declared precisely and reasoned about.
2. **Executable semantics**: protocol behavior can be defined and compiled to target runtimes.
3. **Verifiable by default**: invariants/properties can be statically checked, monitored at runtime, and replayed in scenarios.

Pelagia is not “write contracts first, bolt on risk later”. It is “state the financial truth first, constrain implementations, then emit deployable artifacts”.

---

## 1. Fusion matrix (`coral` + `natalius`)

### 1.1 Inherited from `coral`

- **Math-first semantics**: the `model` layer is purely declarative.
- **Relations & flows as first-class**: `relation/flow/exposure` carry semantics.
- **Tight verification loop**: `invariant/verify/scenario` are compiler-facing constructs.
- **Systemic risk**: risk topology and cascade propagation are native.

### 1.2 Inherited from `natalius`

- **Clear mental model**: semantic vs execution responsibilities are explicit.
- **Engineering path**: DSL → IR → backend mapping is a first-class goal.
- **Human-legible**: friendly to both finance and engineering audiences.
- **Toolchain workflow**: `check/verify/simulate/export/visualize` as an end-to-end loop.

### 1.3 Pelagia upgrades

- Keep “dual-layer” thinking but expand to **three layers**: `Semantic → Protocol → Target`.
- Add a **native onchain plane**: address/contract/events/storage/proofs.
- Make **DeFi Lego composition** a language feature (not an external glue script).

---

## 2. Non-negotiable axioms

1. **Semantics first**: implementations must obey models.
2. **Dimensions are types**: amount/price/time/chain context are typed.
3. **Flow conservation on by default**: assets do not appear/disappear.
4. **Risk is built-in**: risk definitions are peers of business logic.
5. **Onchain-native**: addresses/events/storage/proofs are first-class.
6. **Composable and provable**: compositions have explicit boundaries and failure semantics.

---

## 3. Overall architecture

### 3.1 Three-layer structure

1. **Semantic Layer**  
   Defines financial objects/relations/constraints: `model`, `relation`, `derive`, `constraint`, `exposure`.

2. **Protocol Layer**  
   Defines state machines and operations: `protocol`, `state`, `operation`, `process`, `governance`.

3. **Target Layer**  
   Emits artifacts: `solidity`, `move`, `cosmwasm`, `smt`, `coq` (and others).

### 3.2 Cross-cutting planes

- **Onchain Data Plane**: chain/address/contract bindings, events, storage proofs.
- **Lego Composition Plane**: interfaces, adapters, atomicity, compensation.
- **Verification Plane**: static proofs, symbolic checks, simulation and replay.

---

## 4. Type system (Dimensional + Relational + Onchain)

### 4.1 Dimensional types

```pelagia
type Amount<A: Asset>
type Price<A: Asset, B: Asset>
type Rate<T: TimeBase>
type Ratio
type Timestamp
type Duration
type BasisPoint
```

Examples:

- `Amount<ETH> + Amount<USDC>` → compile error
- `Amount<ETH> * Price<ETH, USD>` → `Amount<USD>`
- `Amount<X> / Amount<X>` → `Ratio`

### 4.2 Relational types

```pelagia
type Flow<From: Entity, To: Entity, A: Asset>
type Claim<Creditor: Entity, Debtor: Entity, V: Amount>
type Collateral<C: Asset, D: Asset, Haircut: Ratio>
type Exposure<E: Entity, F: RiskFactor>
type Dependency<P1: Protocol, P2: Protocol, Kind: DepKind>
```

### 4.3 Time types

```pelagia
type BlockNumber<C: Chain>
type Slot<C: Chain>
type Epoch<C: Chain>
type FinalityDepth<C: Chain>
```

### 4.4 Onchain-native types

```pelagia
type Chain
type Address<C: Chain, Tag: ContractTag>
type TxHash<C: Chain>
type LogIndex
type StorageKey
type StorageProof<C: Chain>
type ReceiptProof<C: Chain>
type MerkleRoot<C: Chain>
```

### 4.5 Trust & freshness

```pelagia
enum TrustLevel { Trusted, VerifiedByProof, Optimistic }
type Freshness = Duration

type OnchainData<T> {
  value: T
  trust: TrustLevel
  fetched_at: Timestamp
  block_ref: BlockNumber<any>
}
```

---

## 5. Core syntax

### 5.1 Semantic layer (declarative only)

```pelagia
model LendingCore {
  asset ETH { decimals: 18 }
  asset USDC { decimals: 6 }

  entity Lender
  entity Borrower
  entity Protocol

  relation deposit: Flow<Lender, Protocol, asset>
  relation borrow:  Flow<Protocol, Borrower, asset>
  relation repay:   Flow<Borrower, Protocol, asset>

  derive utilization(a: Asset): Ratio =
    total_borrowed(a) / total_deposited(a)

  constraint solvency:
    forall t: Timestamp => total_assets(t) >= total_liabilities(t)

  exposure liquidation_spiral {
    trigger: price_drop(ETH, 30%)
    propagation: liquidation -> sell_pressure -> extra_price_drop
    severity: critical
  }
}
```

### 5.2 Protocol layer (executable)

```pelagia
protocol AquaLend implements LendingCore {
  state {
    pools: Map<Asset, Pool>
    positions: Map<(Address<any, User>, Asset), Position>
    paused: Bool = false
  }

  operation deposit(asset: Asset, amount: Amount<asset>) {
    require { amount > 0 and not paused }
    transition {
      pools[asset].total_deposits += amount
    }
    flow { amount: asset from caller to self }
    ensure { satisfies LendingCore.solvency }
  }
}
```

`implements` is the semantic bridge: the compiler checks flows/constraints/derivations are consistent with the model.

---

## 6. DeFi Lego composability (native)

Pelagia models composability in four layers:

1. **Primitive**: single-protocol primitives (AMM/Lending/Vault)
2. **Interface**: composable capabilities
3. **Adapter**: heterogeneous protocol normalization (units/fees/failure semantics)
4. **Composition**: orchestrated flows with explicit atomicity/compensation

### 6.1 Interface / capability

```pelagia
interface IDEX {
  capability swap(in_asset: Asset, out_asset: Asset, amount_in: Amount<in_asset>)
    -> Amount<out_asset>;
}
```

### 6.2 Adapter

```pelagia
adapter UniV3SwapAdapter implements IDEX {
  bind protocol: UniswapV3;
  map swap(in_asset: Asset, out_asset: Asset, amount_in: Amount<in_asset>) {
    // map IDEX semantics into a concrete protocol call sequence
  }
}
```

### 6.3 Composition modes

- `atomic`: all-or-nothing (single-chain default)
- `saga`: stepwise commit with compensation (cross-chain common)
- `best_effort`: partial success allowed, must declare risk boundary

---

## 7. Onchain-native support

### 7.1 Chain and address declarations

```pelagia
chain ethereum { chain_id: 1; finality: 12.blocks; }
address USDC: Address<ethereum, ERC20> = "0xA0b8...eB48";
```

### 7.2 Contract bindings

```pelagia
onchain contract ERC20_USDC on ethereum at USDC {
  abi: "erc20.json";
  view fn balanceOf(owner: Address<ethereum, any>) -> Int;
  event Transfer(from: Address<ethereum, any>, to: Address<ethereum, any>, value: Int);
}
```

### 7.3 Onchain sources (typed + gated)

```pelagia
source bal: OnchainData<Int> {
  from ethereum.ERC20_USDC.balanceOf(TREASURY);
  trust Trusted;
  freshness <= 20s;
  decode as Int;
}
```

---

## 8. Verification & risk

### 8.1 `verify`

```pelagia
verify AquaLend {
  property no_fund_loss: total_assets(after(op)) >= total_assets(before(op));
}
```

### 8.2 `scenario` and replay

```pelagia
scenario eth_crash for AquaLend { /* ... */ }
```

### 8.3 Risk topology

```pelagia
risk_topology MainnetDefi { /* ... */ }
```

---

## 9. Governance semantics

Governance changes are constrained by model invariants and dependency risk budgets.

---

## 10. Compiler & toolchain

Recommended pipeline:

1. parse
2. type/dimension/chain checks
3. lower to `PIR` (semantic constraint graph)
4. verification (SMT / model checking)
5. lower to `PER` (execution representation)
6. emit target code + proofs + audit reports + graphs

Typical commands:

- `pelagia check`
- `pelagia verify`
- `pelagia simulate`
- `pelagia compile --target solidity|move|cosmwasm`
- `pelagia graph`
- `pelagia audit`

---

## 11. Standard library (suggested)

- financial primitives (AMM/Lending/CDP/Vault)
- onchain connectors (ERC20/Uniswap/Chainlink)
- risk library (oracle staleness, liquidity crunch, bridge failure)

---

## 12. Example: Onchain-native + Lego

See repository examples:

- `examples/aave_v3_ethereum.pel`
- `examples/aave_v3_origin_borrow_module.pel`

---

## 13. Error model (compile time)

Suggested error classes:

- `E100x` parse
- `E200x` type/dimension
- `E300x` chain/address domain
- `E400x` unprovable constraints
- `E500x` composition/flow mismatch
- `E600x` external dependency risk budget (trust/freshness/proof context)

---

## 14. MVP roadmap

v1:

- model/protocol basics
- onchain contract/source
- lego interface/adapter/composition (atomic)
- one backend target (e.g. Solidity)
- baseline SMT export for `verify`

---

## 15. Success criteria

Pelagia is considered successful if:

1. lending + AMM + stablecoin can be expressed and checked
2. key invariants can be proven or counterexample-generated
3. the same spec can emit deployable artifacts and keep semantic consistency
4. risk scenarios can be replayed and reported with explainable metrics

---

## 16. Final definition

**Pelagia is a unified DeFi language where models define constraints, constraints shape implementations, and implementations remain verifiable by construction.**

