# Pelagia Typechecker 实现算法规范（Draft v0.1）

本文档是 `pelagia_grammar.ebnf` 与 `pelagia_type_rules.md` 的实现桥接层。  
目标：给出可直接编码的类型检查器算法，而不仅是形式规则。

---

## 0. 输入与输出

## 0.1 输入

- 源文件集合（`.pel`，或你后续约定的扩展名）
- 可选项目配置（链 RPC、feature flags、error level policy）
- 标准库签名（内建类型、内建函数、标准 interface）

## 0.2 输出

1. 类型检查结果（pass/fail）  
2. 结构化诊断（errors/warnings）  
3. 已求解类型注解 AST（Typed AST）  
4. 约束产物：
   - 量纲约束集 `Phi_dim`
   - 类型等式约束集 `Phi_ty`
   - 链域约束集 `Phi_chain`
   - 组合兼容约束集 `Phi_comp`
5. 可选：IR 前置元数据（供 `PIR/PER` 生成）

---

## 1. 总体流程（多 pass）

建议使用 9 个 pass，避免单 pass 过度耦合：

1. **Pass-0 Parse**：词法/语法解析，生成 AST  
2. **Pass-1 Collect Symbols**：收集顶层符号（model/protocol/interface/chain/address/...）  
3. **Pass-2 Kind Check**：检查泛型参数 kind（`Asset/Chain/Entity/...`）  
4. **Pass-3 Build Signatures**：建立函数、capability、struct、state 字段签名  
5. **Pass-4 Infer & Generate Constraints**：表达式推导 + 生成 `Phi_*`  
6. **Pass-5 Domain Checks**：链域、onchain source、proof、freshness 检查  
7. **Pass-6 Composition Checks**：adapter/capability/composition 模式约束  
8. **Pass-7 Implements Checks**：`protocol implements model` 一致性  
9. **Pass-8 Solve & Report**：求解约束、映射诊断、输出 Typed AST

顺序不能随意调换：`Pass-3` 之前无法稳定推导表达式，`Pass-7` 依赖 `Pass-4/6` 结果。

---

## 2. 核心数据结构

以下结构可按语言实现（Rust/Go/TS/Python）映射。

## 2.1 符号表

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

局部作用域：

```text
Scope
  parent: Scope?
  values: Map<Name, Type>
  mutability: Map<Name, MutFlag>
```

## 2.2 类型表示（建议）

```text
Type =
  | TBool | TInt | TDecimal | TString | TUnit
  | TTimestamp | TDuration | TRatio | TBasisPoint
  | TAmount(AssetSym)
  | TPrice(AssetSym, AssetSym)
  | TRate(TimeBaseSym)
  | TAddress(ChainSym, TagSym)
  | TOnchainData(Type)
  | TMap(Type, Type) | TList(Type) | TSet(Type) | TTuple(List<Type>)
  | TFn(List<Type>, Type)
  | TVar(TypeVarId)             // 推导时临时类型变量
```

## 2.3 约束表示

```text
TypeConstraint   = Eq(Type, Type) | Subtype(Type, Type)
DimConstraint    = DimEq(DimExpr, DimExpr)
ChainConstraint  = SameChain(ChainSym, ChainSym) | InFinalityWindow(...)
CompConstraint   = CapabilityMatch(...) | FlowConservation(...)
```

`ConstraintSet` 需携带来源 span，便于报错定位：

```text
ConstraintWithSpan {
  constraint: ...
  span: SourceSpan
  context: String
}
```

## 2.4 诊断结构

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

## 3. Pass 细节

## 3.1 Pass-0 Parse

- 按 `pelagia_grammar.ebnf` 生成 AST。
- 恢复错误（error recovery）建议至少支持：
  - 缺分号自动同步到下一个 block 边界
  - block 未闭合时同步到顶层关键字

输出：`AstProgram` + `parse diagnostics`。

## 3.2 Pass-1 Collect Symbols

任务：

- 收集顶层名称并检测重复定义（`E1008 duplicate symbol`）
- 建立空壳签名（forward declaration），支持交叉引用

注意：

- `address` 必须引用已声明 `chain`（可先记录待决引用，在 Pass-5 统一验证）
- `protocol implements model` 仅记录关联，不在本 pass 深查

## 3.3 Pass-2 Kind Check

检查泛型参数约束：

- `Amount<A>` 中 `A` 必须 kind=`Asset`
- `Address<C,Tag>` 中 `C` kind=`Chain`
- `Map<K,V>` 的参数必须都是 type-kind

失败示例：

- `Amount<ethereum>` -> `E2101`（kind mismatch）

## 3.4 Pass-3 Build Signatures

把声明转换为可查询签名：

- `interface` -> `capability` 签名表
- `struct/state` -> 字段类型表
- `fn/derive/view fn` -> 函数签名
- `onchain contract` -> ABI 形状签名

对表达式体暂不深入，只抽头部签名。

## 3.5 Pass-4 Infer & Constraint Generation

这是核心 pass。  
策略：**局部推导 + 全局约束**。

### 3.5.1 表达式推导入口

```text
infer_expr(expr, scope, env) -> (Type, NewConstraints, TypedExpr)
```

关键处理：

- 算术：同时生成 `TypeConstraint + DimConstraint`
- 调用：校验参数个数，生成参数类型等式
- `if`：两分支类型统一（必要时引入 `TVar`）
- 量词 `forall/exists`：推入新作用域绑定变量
- `satisfies X`：解析为布尔类型，并注册后续语义检查 hook

### 3.5.2 语句检查入口

```text
check_stmt(stmt, scope, sigma, env) -> (sigma', constraints, typed_stmt)
```

对 `operation`：

1. `require` 推导为 `Bool`
2. `transition` 逐句更新状态可写性与类型
3. `flow` 生成 `CompConstraint::FlowConservation`
4. `ensure` 推导为 `Bool`

## 3.6 Pass-5 Domain Checks（链上原生）

处理 `Phi_chain` 与 onchain 特有规则：

- `onchain contract K on C at A` -> `A.chain == C`
- `source ... at block latest - n`：`n >= 0`
- `freshness <= Duration`：右侧必须是 duration 类型
- `with proof StorageProof<C>`：proof chain 与 source chain 一致
- `verify ... against ...`：验证上下文必须同链或桥接可验证域

常见错误：

- `E3002` chain mismatch
- `E6001` freshness 超限
- `E6002` proof context 非法

## 3.7 Pass-6 Composition Checks（乐高）

### 3.7.1 adapter capability 匹配

对每个 `adapter implements I`：

- 遍历 `I` 的 capability 清单
- 校验 `map` 是否存在且签名兼容
- 简化版先用“严格相等”，后续再升级“逆变/协变”

### 3.7.2 composition mode 检查

- `atomic`：检测跨链外部副作用，如果存在则必须显式允许或报错
- `saga`：每个有副作用 `step` 必须有 `compensate`
- `best_effort`：必须存在风险预算声明（可先 warning）

## 3.8 Pass-7 Implements Checks

`protocol P implements M` 的四项检查：

1. **relation cover**：`P.flow` 能映射 `M.relation`
2. **constraint preservation**：每个 op 对 `M.constraint` 不破坏
3. **derive consistency**：公式引用与签名一致
4. **precondition safety**：协议前置条件不弱于模型边界

工程实现建议：

- v1 先做“语法级 + 类型级 + 基础符号级”检查
- v1.5 再接 SMT 形成可证明检查

## 3.9 Pass-8 Solve & Report

约束求解顺序建议：

1. `Phi_ty`（统一类型变量）  
2. `Phi_dim`（维度等式）  
3. `Phi_chain`（链域等式）  
4. `Phi_comp`（组合约束）

理由：后者依赖前者的具体化结果。

---

## 4. 关键算法伪代码

## 4.1 主流程

```text
function typecheck_program(files, config):
  ast = parse_all(files)
  if ast.has_fatal_parse_error: return report(ast.diagnostics)

  env = collect_symbols(ast)
  kind_check(ast, env)
  build_signatures(ast, env)

  constraints = new ConstraintStore()
  typed_ast = infer_program(ast, env, constraints)

  domain_check(typed_ast, env, constraints)
  composition_check(typed_ast, env, constraints)
  implements_check(typed_ast, env, constraints)

  solution = solve_constraints(constraints)
  diagnostics = materialize_diagnostics(solution, constraints)

  return TypecheckResult(typed_ast, solution, diagnostics)
```

## 4.2 表达式推导

```text
function infer_expr(e, scope, env, cs):
  match e:
    case LiteralInt: return TInt
    case LiteralDuration: return TDuration
    case Var(x): return lookup(scope, x)
    case Binary(op, a, b):
      ta = infer_expr(a, scope, env, cs)
      tb = infer_expr(b, scope, env, cs)
      return infer_binary(op, ta, tb, cs, e.span)
    case Call(fn, args):
      tf = infer_expr(fn, scope, env, cs)
      (param_tys, ret_ty) = expect_function(tf, e.span)
      for i in [0..len(args)-1]:
        targ = infer_expr(args[i], scope, env, cs)
        cs.add(TypeEq(targ, param_tys[i]), args[i].span)
      return ret_ty
    case If(c, t, f):
      tc = infer_expr(c, scope, env, cs)
      cs.add(TypeEq(tc, TBool), c.span)
      tt = infer_expr(t, scope, env, cs)
      tf = infer_expr(f, scope, env, cs)
      tv = fresh_tvar()
      cs.add(TypeEq(tt, tv), t.span)
      cs.add(TypeEq(tf, tv), f.span)
      return tv
```

## 4.3 二元运算推导（含量纲）

```text
function infer_binary(op, ta, tb, cs, span):
  if op in {"+", "-"}:
    cs.add(TypeEq(ta, tb), span)
    cs.add(DimEq(dim(ta), dim(tb)), span)
    return ta
  if op == "*":
    // pattern: Amount<A> * Price<A,B> => Amount<B>
    tv = fresh_tvar()
    add_mul_rules(ta, tb, tv, cs, span)
    return tv
  if op == "/":
    tv = fresh_tvar()
    add_div_rules(ta, tb, tv, cs, span)
    return tv
  if op in {"<", "<=", ">", ">=", "==", "!="}:
    cs.add(TypeEq(ta, tb), span)
    return TBool
  if op in {"and", "or"}:
    cs.add(TypeEq(ta, TBool), span)
    cs.add(TypeEq(tb, TBool), span)
    return TBool
```

## 4.4 operation 检查

```text
function check_operation(op, scope, sigma, env, cs):
  if op.require:
    t = infer_expr(op.require, scope, env, cs)
    cs.add(TypeEq(t, TBool), op.require.span)

  sigma2 = check_transition(op.transition, scope, sigma, env, cs)
  check_flow(op.flow, scope, sigma2, env, cs)

  if op.ensure:
    t2 = infer_expr(op.ensure, scope, env, cs)
    cs.add(TypeEq(t2, TBool), op.ensure.span)

  register_operation_summary(op, sigma, sigma2, cs)
```

---

## 5. 求解器策略

## 5.1 类型约束求解（Union-Find）

- `TypeEq(TVar_i, T)`：将变量合并到具体类型
- `TypeEq(T1, T2)`：结构递归统一
- 不可统一时报 `E2xxx`（类型类）

## 5.2 量纲求解

把维度表达式归一化为线性形式：

`Amount<ETH> * Price<ETH,USD>` -> `USD`  
`Amount<A> + Amount<B>` 需 `A=B`

失败映射 `E2001/E2002`。

## 5.3 链域求解

- `SameChain(C1,C2)` 用并查集或等式图求解
- 与字面链冲突时报 `E3002`

## 5.4 组合约束求解

`CapabilityMatch` 和 `FlowConservation` 通常是判定型约束，不需要数值求解器。  
可在求解阶段做规则匹配并给出结构化反例。

---

## 6. 错误定位与信息质量

## 6.1 最小可用诊断格式（CLI/IDE）

```text
E2001: 量纲不一致
  --> file.pel:42:18
   |
42 |   let z = amount_eth + amount_usdc
   |                  ^^^^^^^^^^^^^^^^^ expected Amount<ETH>, found Amount<USDC>
  hint: 使用 price 转换到同一计价资产后再相加
```

## 6.2 二级定位（secondary spans）

对于跨定义问题（如 adapter capability 不匹配）：

- 主定位：adapter `map` 声明
- 次定位：interface capability 声明

能显著提升可修复性。

## 6.3 反例输出（针对验证失败）

当 `implements` 约束无法证明时，输出最小反例草图：

- 涉及操作序列
- 触发条件
- 违反的不变量

---

## 7. 增量检查（IDE 体验）

## 7.1 缓存粒度

- 文件级 AST 缓存
- 顶层签名缓存（model/protocol/interface）
- 约束片段缓存（按 operation/source/composition 粒度）

## 7.2 失效策略

- 修改函数体：只失效本定义 + 依赖它的约束
- 修改签名：失效所有引用点
- 修改 chain/address：失效所有 onchain/source/composition 相关检查

## 7.3 并行化建议

- 各 `model/protocol` 的表达式推导可并行
- 求解前合并约束并串行求解（保证稳定错误顺序）

---

## 8. 与验证器（SMT）接口

v1 可先把 `constraint/property` 保留为语义节点，  
v1.5 开始导出 SMT：

1. 类型已具体化的表达式 -> SMT sort  
2. `forall/exists` -> 量词公式  
3. `flow conservation` -> 等式约束  
4. 结果回映射到源 span

接口建议：

```text
VerifierInput {
  typed_constraints
  operation_summaries
  model_invariants
}
VerifierOutput {
  status: proved | failed | unknown
  counterexample?
}
```

---

## 9. 实现落地建议（从零到可用）

## 9.1 第一阶段（可运行原型）

- 完成 Parse + Symbol + Type Inference + 基础约束求解
- 支持 `model/protocol/operation/flow/address/source/interface/adapter`
- 输出 CLI 诊断

## 9.2 第二阶段（工程化）

- 增量检查
- 结构化诊断（JSON + LSP）
- `implements` 的基础语义检查

## 9.3 第三阶段（验证增强）

- SMT 导出
- 反例映射
- composition 风险策略检查增强

---

## 10. 最小验收用例集（建议）

至少覆盖以下 10 类测试：

1. `Amount<ETH> + Amount<USDC>` -> `E2001`
2. `Address<ethereum,...>` 用于 `arbitrum` 上下文 -> `E3002`
3. `source freshness` 超限 -> `E6001`
4. adapter 缺 capability -> `E5003`
5. `flow` 守恒失败 -> `E5004`
6. `require` 非 Bool
7. `ensure` 非 Bool
8. `if` 分支类型不一致
9. `protocol implements model` relation 缺失
10. 正常项目通过且无 error

---

## 11. 与现有文档映射

- 语法来源：`language_design/pelagia_grammar.ebnf`
- 规则来源：`language_design/pelagia_type_rules.md`
- 设计背景：`language_design/final_language_design.md`

本算法文档是“怎么实现”的工程补全层，可直接转成任务拆分与代码结构。

