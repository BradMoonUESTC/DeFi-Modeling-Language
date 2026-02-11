# Pelagia Typechecker Implementation Algorithm (Draft v0.1, English)

This document bridges `pelagia_grammar.ebnf` and `pelagia_type_rules.md`.  
Goal: provide an implementable, engineer-friendly typechecker algorithm (not just formal rules).

---

## 0. Inputs and outputs

### 0.1 Inputs

- a set of Pelagia source files (e.g. `.pel`)
- optional project config (RPC endpoints, feature flags, error policies)
- standard library signatures (built-in types/functions/interfaces)

### 0.2 Outputs

1. pass/fail result
2. structured diagnostics (errors/warnings/notes)
3. typed AST (or AST annotated with inferred types)
4. constraint artifacts:
   - dimension constraints `Φ_dim`
   - type constraints `Φ_ty`
   - chain-domain constraints `Φ_chain`
   - composition constraints `Φ_comp`
5. optional: IR pre-metadata for `PIR/PER`

---

## 1. Overall multi-pass pipeline

Recommended passes (avoid a monolithic pass):

1. **Pass-0 Parse**: lexer/parser → AST
2. **Pass-1 Collect symbols**: collect top-level names (`model/protocol/interface/chain/address/...`)
3. **Pass-2 Kind check**: validate generic parameter kinds (`Asset/Chain/Entity/...`)
4. **Pass-3 Build signatures**: build function/capability/struct/state signatures
5. **Pass-4 Infer & generate constraints**: expression typing + constraint generation
6. **Pass-5 Domain checks**: chain-domain / onchain `source` / proof context / freshness checks
7. **Pass-6 Composition checks**: adapter/capability/composition-mode checks
8. **Pass-7 Implements checks**: `protocol implements model` consistency checks
9. **Pass-8 Solve & report**: solve constraints, produce typed AST and diagnostics

Ordering matters: you cannot typecheck bodies reliably before signatures exist; `implements` checks depend on earlier typing and composition results.

---

## 2. Core data structures

### 2.1 Global environment

```text
GlobalEnv
  types: Map<Name, TypeDef>
  models: Map<Name, ModelSig>
  protocols: Map<Name, ProtocolSig>
  interfaces: Map<Name, InterfaceSig>
  adapters: Map<Name, AdapterSig>
  chains: Map<Name, ChainInfo>
  addresses: Map<Name, AddressInfo>
  contracts: Map<Name, OnchainContractSig>
```

Local scope:

```text
Scope
  parent: Scope?
  values: Map<Name, Type>
  mutability: Map<Name, MutFlag>
```

### 2.2 Type representation (suggested)

```text
Type =
  | Bool | Int | Decimal | String | Unit
  | Timestamp | Duration | Ratio | BasisPoint
  | Amount(AssetSym)
  | Price(AssetSym, AssetSym)
  | Rate(TimeBaseSym)
  | Address(ChainSym, TagSym)
  | OnchainData(Type)
  | Map(Type, Type) | List(Type) | Set(Type) | Tuple(List<Type>)
  | Fn(List<Type>, Type)
  | TVar(TypeVarId)      // inference-time type variable
```

### 2.3 Constraint representation

```text
TypeConstraint   = Eq(Type, Type) | Subtype(Type, Type)
DimConstraint    = DimEq(DimExpr, DimExpr)
ChainConstraint  = SameChain(ChainSym, ChainSym) | InFinalityWindow(...)
CompConstraint   = CapabilityMatch(...) | FlowConservation(...)
```

All constraints should carry source spans:

```text
ConstraintWithSpan { constraint, span, context }
```

### 2.4 Diagnostic structure

```text
Diagnostic {
  code: "E2001"
  level: Error | Warning | Note
  message: String
  primary_span: SourceSpan
  secondary_spans: List<(SourceSpan, String)>
  hint: String?
}
```

---

## 3. Pass details

### 3.1 Pass-0 Parse

- parse into AST
- implement error recovery (missing semicolons, unclosed blocks, etc.)

### 3.2 Pass-1 Collect symbols

- collect top-level names
- detect duplicates (`E1008 duplicate symbol`)
- allow forward references via stubs

### 3.3 Pass-2 Kind check

- `Amount<A>` requires `A : Asset`
- `Address<C,Tag>` requires `C : Chain`
- `Map<K,V>` requires `K,V : type`

### 3.4 Pass-3 Build signatures

- `interface` → capability signatures
- `struct/state` → field type maps
- `fn/derive/view fn` → function signatures
- `onchain contract` → callable view/event shapes

### 3.5 Pass-4 Inference + constraint generation

Entry points:

```text
infer_expr(expr, scope, env) -> (Type, Constraints, TypedExpr)
check_stmt(stmt, scope, sigma, env) -> (sigma', Constraints, TypedStmt)
```

Operation check order:

1. `require : Bool`
2. `transition` statements
3. `flow` typing + generate conservation constraints
4. `ensure : Bool`

### 3.6 Pass-5 Domain checks (onchain)

- chain matching for addresses/contracts/sources
- `freshness <= Duration`
- proof-context checks (future)
- map errors to `E300x/E600x`

### 3.7 Pass-6 Composition checks (Lego)

- adapter capability mapping completeness and compatibility
- composition mode constraints (`atomic/saga/best_effort`)

### 3.8 Pass-7 Implements checks

- relation coverage
- constraint preservation
- derivation consistency
- precondition safety

### 3.9 Pass-8 Solve & report

Recommended solve order:

1. type constraints `Φ_ty`
2. dimension constraints `Φ_dim`
3. chain constraints `Φ_chain`
4. composition constraints `Φ_comp`

Then materialize human-friendly diagnostics and typed AST.

---

## 4. Key pseudo-code

### 4.1 Main driver

```text
typecheck_program(files):
  ast = parse_all(files)
  env = collect_symbols(ast)
  kind_check(ast, env)
  build_signatures(ast, env)

  cs = new ConstraintStore()
  typed_ast = infer_program(ast, env, cs)

  domain_check(typed_ast, env, cs)
  composition_check(typed_ast, env, cs)
  implements_check(typed_ast, env, cs)

  solution = solve(cs)
  diags = diagnostics(solution, cs)
  return (typed_ast, diags)
```

### 4.2 Expression typing (sketch)

```text
infer_expr(e):
  case Var(x): lookup scope
  case Call(f,args): unify with fn signature
  case If(c,t,f): c:Bool, unify branches
  case Binary("+"): unify lhs/rhs type and dimension
  ...
```

---

## 5. Solver strategy

### 5.1 Type unification

Use Union-Find for `Eq(TVar, T)` and structural unification for compound types.

### 5.2 Dimension solving

Normalize dimension expressions; enforce equality for `+/-` and derive results for `Amount*Price`, etc.

### 5.3 Chain-domain solving

Use equality graph / Union-Find for `SameChain`.

### 5.4 Composition constraints

Mostly decision constraints: capability coverage, mode-specific restrictions, flow conservation (future solver).

---

## 6. Diagnostics quality guidelines

- primary span: where the error manifests
- secondary spans: where the relevant declaration originates (interface capability, onchain signature, etc.)
- include actionable hints (how to fix)

---

## 7. Incremental checking (IDE)

- cache AST per file
- cache signatures per declaration
- invalidate on signature changes
- parallelize per protocol/model during inference; solve constraints in a stable order

---

## 8. Verifier (SMT) interface (future)

Start by exporting `verify property` to SMT-LIB2, then gradually include:

- flow conservation equations
- model invariants
- operation summaries

---

## 9. Minimal acceptance test suite (recommended)

At minimum cover:

1. dimension mismatch (`Amount<ETH> + Amount<USDC>`)
2. chain mismatch (`Address<ethereum,...>` used in another chain context)
3. source freshness/trust policy violations
4. adapter capability mismatch
5. flow vs accounting inconsistency
6. valid happy-path example(s)

