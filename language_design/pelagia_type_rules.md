# Pelagia Type Inference & Typechecking Rules (Draft v0.1, English)

This document defines Pelagia’s type system and inference/checking rules. The goal is to push the following classes of mistakes into compile-time:

1. **Dimensional correctness** (Amount/Price/Rate/Duration, etc.)  
2. **Chain-domain correctness** (Address/Contract/Source chain consistency)  
3. **Lego composability correctness** (interface/capability/adapter/composition compatibility)  
4. **External dependency boundaries** (trust/freshness/finality / proof contexts)

> **MVP implementation note**: the Python prototype in `/pelagia` currently covers only a subset:
>
> - **Covered**: basic expression typing, `require/ensure` must be `Bool`, `flow` variable existence + `Amount<asset>` alignment, `Address<chain,tag>` shape + chain existence, `adapter implements interface` capability matching (strict equality), typed `source` and trust/freshness gating.
> - **Not covered yet**: full SMT proving, full `protocol implements model` semantic equivalence, cross-chain proof verification, subtyping/variance, complete flow conservation solving.

---

## 0. Notation

Judgements:

- `Γ ⊢ e : τ`  
  Under value environment `Γ`, expression `e` has type `τ`.

- `Γ ; Σ ⊢ stmt ⇒ Σ'`  
  Under value env `Γ` and state-type env `Σ`, statement `stmt` transforms state types from `Σ` to `Σ'`.

- `Γ ⊢ op ok`  
  Operation `op` is well-typed and satisfies structural checks.

- `M ⊢ P implements Model`  
  Protocol `P` is consistent with semantic model `Model`.

Auxiliary environments:

- `Δ`: dimension algebra environment
- `Χ`: chain-domain environment (chains/addresses/contracts)
- `Κ`: capability environment (interfaces/adapters/compositions)

---

## 1. Type universe

### 1.1 Kinds

- `Asset`
- `Entity`
- `Chain`
- `ContractTag`
- `TimeBase`
- `RiskFactor`

### 1.2 Core types

- `Bool`, `Int`, `Decimal`, `String`, `Unit`
- `Timestamp`, `Duration`, `Ratio`, `BasisPoint`
- `Amount<A: Asset>`
- `Price<A: Asset, B: Asset>`
- `Rate<TB: TimeBase>`
- `Address<C: Chain, Tag: ContractTag>`
- `OnchainData<T>`
- `Map<K,V>`, `List<T>`, `Set<T>`, `(T1,...,Tn)`

---

## 2. Well-formedness

### 2.1 Type parameter well-formedness

```text
(WF-Amount)
Γ ⊢ A : Asset
----------------
Γ ⊢ Amount<A> type

(WF-Address)
Γ ⊢ C : Chain   Γ ⊢ Tag : ContractTag
-------------------------------
Γ ⊢ Address<C,Tag> type
```

### 2.2 Declaration well-formedness (examples)

- `chain x { ... }`: `x` must be unique
- `address n : Address<C,T> = "0x..."`: basic literal format check; checksum/length can be a later semantic check
- `onchain contract K on C at A`: requires `A : Address<C,_>`

---

## 3. Dimensional algebra

Define `Dim(τ)`:

- `Dim(Amount<A>) = A`
- `Dim(Price<A,B>) = B / A`
- `Dim(Rate<TB>) = 1 / TB`
- `Dim(Ratio) = 1`
- `Dim(Duration) = Time` (a symbolic time dimension)

The compiler maintains a constraint set `Φ` and solves it after typing expressions.

### 3.1 Arithmetic rules (core)

```text
(T-Add-Amount)
Γ ⊢ e1 : Amount<A>   Γ ⊢ e2 : Amount<A>
-------------------------------
Γ ⊢ e1 + e2 : Amount<A>

(T-Mul-AmountPrice)
Γ ⊢ e1 : Amount<A>   Γ ⊢ e2 : Price<A,B>
-------------------------------
Γ ⊢ e1 * e2 : Amount<B>

(T-Div-SameAmount)
Γ ⊢ e1 : Amount<A>   Γ ⊢ e2 : Amount<A>
-------------------------------
Γ ⊢ e1 / e2 : Ratio
```

For `+/-`, the two sides must have identical dimensions; otherwise report `E2001`.

### 3.2 Comparisons and logic

```text
(T-Cmp)
Γ ⊢ e1 : τ   Γ ⊢ e2 : τ   comparable(τ)
-------------------------------
Γ ⊢ e1 < e2 : Bool

(T-And)
Γ ⊢ b1 : Bool   Γ ⊢ b2 : Bool
-------------------------------
Γ ⊢ b1 and b2 : Bool
```

---

## 4. Expressions & functions

### 4.1 Variables, literals, calls

```text
(T-Var)
x : τ ∈ Γ
----------
Γ ⊢ x : τ

(T-Call)
Γ ⊢ f : fn(t1,...,tn) -> tr
Γ ⊢ a1 : t1 ... Γ ⊢ an : tn
----------------------------
Γ ⊢ f(a1,...,an) : tr
```

### 4.2 If-expression

```text
(T-If)
Γ ⊢ c : Bool
Γ ⊢ e1 : τ   Γ ⊢ e2 : τ
------------------------
Γ ⊢ if c then e1 else e2 : τ
```

---

## 5. State and operation typing

### 5.1 State typing

`state` defines `Σ = { field_i : τ_i }`. Initializers must match field types.

### 5.2 Assignment

```text
(T-Assign)
Γ ; Σ ⊢ l : τ
Γ ⊢ e : τ
----------------
Γ ; Σ ⊢ l = e ⇒ Σ
```

For `+=/-=/...`, use the corresponding arithmetic rule and require dimension closure.

### 5.3 Operation structure checks

An `operation` is checked in this order:

1. `require` must type to `Bool`
2. `transition` statements are well-typed
3. `flow` lines are well-typed and align with relations
4. `ensure` must type to `Bool`

---

## 6. Flow typing & conservation constraints

`flow` is checked both for typing and conservation constraints.

### 6.1 Flow line typing (sketch)

```text
(T-Flow-Line)
Γ ⊢ amt : Amount<A>
Γ ⊢ from : Address<C,_> or Entity
Γ ⊢ to   : Address<C,_> or Entity
-------------------------------
Γ ⊢ amt : A from from to to ok
```

### 6.2 Operation-level conservation equation

For each operation `op` and asset `A`:

`inflow(op,A) + minted(op,A) = outflow(op,A) + burned(op,A) + delta_internal(op,A)`

This equation is generated automatically and can be sent to a solver later.

---

## 7. `implements` consistency (semantic → protocol)

For `P implements M`, we check:

1. relation coverage
2. constraint preservation
3. derivation consistency
4. precondition safety (protocol cannot weaken model safety bounds)

---

## 8. Onchain-native rules

### 8.1 Address chain domain

Using an `Address<C,...>` in a `C'` context requires `C = C'` or reports `E3002`.

### 8.2 Contract binding

`onchain contract K on C at A` requires `A : Address<C,_>`.

### 8.3 `source` rules

- `source s : OnchainData<T>` is the standard form
- `trust` must be one of `Trusted | VerifiedByProof | Optimistic`
- `freshness <= <Duration>` must be a duration literal/expression
- `decode as T` must match the `OnchainData<T>` inner type
- `from chain.Contract.fn(...)` must match the onchain contract signature and return type

---

## 9. Lego composition rules

### 9.1 Capability compatibility

For each `adapter implements Interface`, every interface capability must be mapped and compatible.

### 9.2 Composition modes

- `atomic`: forbid cross-chain external effects unless explicitly allowed
- `saga`: enforce compensation for effectful steps
- `best_effort`: require an explicit risk budget/boundary declaration

---

## 10. `verify` and `scenario`

- `property` expressions must type to `Bool`
- scenario initializations/events/assertions must be type-correct

---

## 11. Recommended checking pipeline (implementation)

1. collect declarations → build `Γ/Δ/Χ/Κ`
2. kind check
3. infer expressions and generate constraints
4. chain-domain checks (addresses/contracts/sources/proofs)
5. lego checks (capabilities/composition)
6. solve constraints and materialize diagnostics

---

## 12. Error codes (suggested)

- `E2001`: dimension/type mismatch (e.g. `Amount<ETH> + Amount<USDC>`)
- `E3002`: chain mismatch
- `E5003`: adapter capability mismatch
- `E5004`: flow conservation failure (future)
- `E6001`: source policy violation (trust/freshness/proof context)

