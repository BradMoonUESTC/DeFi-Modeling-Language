# Pelagia 类型推导与类型检查规则（Draft v0.1）

本文档定义 Pelagia 的类型系统与推导规则，目标是把以下约束前置到编译期：

1. 量纲正确（Amount/Price/Rate/Duration 等）  
2. 链域正确（Address/Contract/Source 的 chain 一致）  
3. 乐高组合正确（interface/capability/adapter/composition 兼容）  
4. 风险与外部依赖边界可检查（trust/freshness/finality）

> **实现提示（MVP）**：当前仓库里的 Python 原型 typechecker（`/pelagia`）覆盖了其中一部分规则：
>
> - **已覆盖**：基本表达式推导、`require/ensure` 为 Bool、`flow` 变量存在性与 `Amount<asset>` 一致性、`Address<chain,tag>` 形状与 `chain` 存在性、`adapter implements interface` 的 capability 参数类型/数量匹配（严格相等）
> - **未覆盖（后续）**：SMT 证明、完整 `protocol implements model` 语义一致性、跨链 proof 验证、子类型/逆变协变、完整 flow 守恒求解

---

## 0. 记号与判定形式

我们使用以下判定：

- `Gamma |- e : tau`  
  在值环境 `Gamma` 下，表达式 `e` 的类型为 `tau`。

- `Gamma ; Sigma |- stmt => Sigma'`  
  在值环境 `Gamma` 与状态类型环境 `Sigma` 下，语句 `stmt` 将状态类型从 `Sigma` 变换到 `Sigma'`。

- `Gamma |- op ok`  
  操作 `op` 类型正确且满足语义检查前提。

- `M |- P implements Model`  
  协议 `P` 对模型 `Model` 的实现一致性成立。

额外环境：

- `Delta`：量纲环境（dimension algebra）
- `Chi`：链域环境（chain/address/contract binding）
- `Kappa`：能力环境（interface capability / adapter mapping）

---

## 1. 类型宇宙

## 1.1 基本种类（Kinds）

- `Asset`
- `Entity`
- `Chain`
- `ContractTag`
- `TimeBase`
- `RiskFactor`

## 1.2 基础类型

- `Bool`, `Int`, `Decimal`, `String`, `Unit`
- `Timestamp`, `Duration`, `Ratio`, `BasisPoint`
- `Amount<A: Asset>`
- `Price<A: Asset, B: Asset>`
- `Rate<TB: TimeBase>`
- `Address<C: Chain, Tag: ContractTag>`
- `OnchainData<T>`
- `Map<K,V>`, `List<T>`, `Set<T>`, `(T1,...,Tn)`

---

## 2. 良构性规则（Well-Formedness）

## 2.1 类型参数良构

`Amount<A>` 良构要求 `A : Asset`；  
`Address<C,Tag>` 良构要求 `C : Chain` 且 `Tag : ContractTag`。

记作：

```text
(WF-Amount)
Gamma |- A : Asset
--------------------------
Gamma |- Amount<A> type

(WF-Address)
Gamma |- C : Chain   Gamma |- Tag : ContractTag
-----------------------------------------------
Gamma |- Address<C,Tag> type
```

## 2.2 声明良构

- `chain x {...}` 后，`x` 必须唯一。
- `address n : Address<C,T> = "0x..."` 中 `0x...` 仅做字面格式检查；长度/校验和可由语义阶段补充检查。
- `onchain contract K on C at A` 必须满足 `A : Address<C, _>`。

---

## 3. 量纲代数（Dimensional Algebra）

定义 `Dim(tau)`：

- `Dim(Amount<A>) = A`
- `Dim(Price<A,B>) = B / A`
- `Dim(Rate<TB>) = 1 / TB`
- `Dim(Ratio) = 1`
- `Dim(Duration) = Time`（`Time` 是时间维度符号；若未来引入 `Duration<TB>`，则 `Dim(Duration<TB>)=TB`）

编译器维护维度约束集合 `Phi`，并在表达式检查后求解。

## 3.1 算术规则

```text
(T-Add-Amount)
Gamma |- e1 : Amount<A>   Gamma |- e2 : Amount<A>
-----------------------------------------------
Gamma |- e1 + e2 : Amount<A>

(T-Sub-Amount)
Gamma |- e1 : Amount<A>   Gamma |- e2 : Amount<A>
-----------------------------------------------
Gamma |- e1 - e2 : Amount<A>

(T-Mul-AmountPrice)
Gamma |- e1 : Amount<A>   Gamma |- e2 : Price<A,B>
-----------------------------------------------
Gamma |- e1 * e2 : Amount<B>

(T-Div-SameAmount)
Gamma |- e1 : Amount<A>   Gamma |- e2 : Amount<A>
-----------------------------------------------
Gamma |- e1 / e2 : Ratio
```

对任意 `+/-`，两侧维度必须等价；否则报 `E2001`。

## 3.2 比较与逻辑

```text
(T-Cmp)
Gamma |- e1 : tau   Gamma |- e2 : tau   comparable(tau)
-------------------------------------------------------
Gamma |- e1 < e2 : Bool

(T-And)
Gamma |- b1 : Bool   Gamma |- b2 : Bool
---------------------------------------
Gamma |- b1 and b2 : Bool
```

---

## 4. 表达式与函数推导

## 4.1 变量、字面量、调用

```text
(T-Var)
x : tau in Gamma
--------------
Gamma |- x : tau

(T-Call)
Gamma |- f : fn(t1,...,tn) -> tr
Gamma |- a1 : t1 ... Gamma |- an : tn
--------------------------------------
Gamma |- f(a1,...,an) : tr
```

## 4.2 条件表达式

```text
(T-If)
Gamma |- c : Bool
Gamma |- e1 : tau   Gamma |- e2 : tau
--------------------------------------
Gamma |- if c then e1 else e2 : tau
```

---

## 5. 状态与操作类型规则

## 5.1 状态环境

`state` 块定义 `Sigma = { field_i : tau_i }`，要求初始化表达式类型匹配字段类型。

## 5.2 赋值规则

```text
(T-Assign)
Gamma ; Sigma |- l : tau
Gamma |- e : tau
----------------------------
Gamma ; Sigma |- l = e => Sigma
```

对 `+=/-=/*=/=` 使用对应算术规则，并检查维度闭包。

## 5.3 operation 结构检查

每个 `operation` 检查顺序：

1. `require` 内表达式必须是 `Bool`
2. `transition` 内语句类型正确
3. `flow` 内资产量类型正确且可映射到关系图
4. `ensure` 内表达式必须是 `Bool`

记作：

```text
(T-Operation)
Gamma |- require : Bool
Gamma ; Sigma |- transition => Sigma'
Gamma ; Sigma' |- flow ok
Gamma |- ensure : Bool
--------------------------------
Gamma |- operation op ok
```

---

## 6. flow 与守恒检查

`flow` 同时做类型检查和守恒检查。

## 6.1 单条 flow 类型

```text
(T-Flow-Line)
Gamma |- amt : Amount<A>
Gamma |- from : Address<C,_> or Entity
Gamma |- to   : Address<C,_> or Entity
--------------------------------------
Gamma |- amt : A from from to to  ok
```

## 6.2 操作级守恒约束

对每个操作 `op` 和资产 `A`：

`inflow(op,A) + minted(op,A) = outflow(op,A) + burned(op,A) + delta_internal(op,A)`

该式由编译器自动生成并进入约束系统。  
无法证明时报 `E5004`（组合/流不一致）。

---

## 7. 模型与协议一致性（implements）

协议 `P implements M` 需要满足：

1. **关系覆盖**：`M` 中声明的关键 `relation` 在 `P` 的 `flow` 中可被实例化。  
2. **约束保持**：对每个操作 `op`，`pre(M) /\ trans(op) => post(M)` 可证明。  
3. **派生一致**：`derive` 的参数与返回类型在协议引用处匹配。  
4. **安全下界**：协议前置条件不能弱于模型安全边界。

形式化：

```text
(Impl-Check)
rel_cover(P,M)   constraint_preserve(P,M)
derive_consistent(P,M)   precondition_safe(P,M)
-----------------------------------------------
M |- P implements M
```

失败报 `E400x` 或 `E500x`。

---

## 8. 链域类型规则（Onchain Native）

## 8.1 地址链域

```text
(T-Address-Use)
Gamma |- a : Address<C,Tag>
context_chain = C
---------------------------
Gamma |- use(a) ok
```

若 `context_chain != C`，报 `E3002`（chain mismatch）。

## 8.2 合约绑定

`onchain contract K on C at A`：

- 要求 `A : Address<C, _>`
- 绑定后环境加入 `K : Contract<C, ABI>`

## 8.3 source 规则

```text
(T-Source)
Gamma |- q : T
trust in {Trusted, VerifiedByProof, Optimistic}
freshness_bound : Duration
--------------------------------------------
Gamma |- source s : OnchainData<T> ok
```

## 8.4 proof 规则

当 `source ... with proof P`：

- `P` 必须是 `StorageProof<C>` 或 `ReceiptProof<C>`
- `verify ... against ...` 必须在同链 `C` 或可验证桥上下文中

不满足时报 `E6002`。

---

## 9. 乐高组合类型规则

## 9.1 capability 兼容

接口能力：

`capability f : (t1,...,tn) -> tr`

适配器映射 `map f(...)` 必须满足参数逆变、返回协变（简单版本可要求完全相等）。

```text
(T-Adapter-Map)
sig(interface.f) compatible sig(adapter.map f)
----------------------------------------------
Gamma |- adapter implements interface ok
```

不兼容报 `E5003`。

## 9.2 composition use 规则

`composition` 中 `use` 的对象必须提供被调用 capability。

## 9.3 模式规则

- `mode atomic`：禁止未声明补偿的跨链外部副作用。  
- `mode saga`：每个 `step` 若有外部副作用，必须存在对应 `compensate`（可判定为 warning->error 配置化）。  
- `mode best_effort`：必须声明风险预算或失败边界（策略要求）。

---

## 10. verify / scenario 类型规则

## 10.1 verify

`property` 表达式必须是 `Bool`，量词变量必须有显式类型绑定。

```text
(T-Property)
Gamma |- p : Bool
-----------------
Gamma |- property p ok
```

## 10.2 scenario

- `initial_state` 赋值必须与状态字段类型一致。  
  - `events` 中外部注入需满足注入点目标类型。  
  - `assert` 块必须全为 `Bool` 表达式。

---

## 11. 约束生成与求解流程

类型检查器建议按以下顺序：

1. **收集声明**：建立 `Gamma/Delta/Chi/Kappa`  
2. **种类检查**：验证泛型参数 kind  
3. **表达式推导**：生成类型等式与维度约束  
4. **链域检查**：地址、合约、source、proof 一致性  
5. **组合检查**：capability 与 flow 兼容  
6. **约束求解**：输出通过或最小反例  
7. **报错归类**：映射到 `E100x..E600x`

---

## 12. 关键错误码建议

- `E2001`：量纲不一致（如 `Amount<ETH> + Amount<USDC>`）
- `E2002`：非法算术（如 `Price + Duration`）
- `E3002`：链域不匹配
- `E4001`：模型约束不可证明
- `E5003`：adapter capability 映射不兼容
- `E5004`：flow 守恒约束失败
- `E6001`：source freshness 超限
- `E6002`：proof 验证上下文非法

---

## 13. 简化推导示例

示例表达式：

`x * p + y`

已知：

- `x : Amount<ETH>`
- `p : Price<ETH, USDC>`
- `y : Amount<USDC>`

推导：

1. `x * p : Amount<USDC>`（`T-Mul-AmountPrice`）  
2. `(x * p) + y : Amount<USDC>`（`T-Add-Amount`）

若 `y : Amount<DAI>`，则在第 2 步触发 `E2001`。

---

## 14. 版本边界（与 MVP 对齐）

v1 必须实现：

- `T-Add/Sub/Mul/Div` 的量纲推导  
- `operation` 的 `require/transition/flow/ensure` 检查  
- `implements` 基础一致性检查  
- `Address/chain/source` 的链域和 freshness 检查  
- `interface/adapter/composition` 的 capability 检查

v1.5+ 再扩展：

- 更强子类型规则
- 跨链证明上下文自动推理
- 概率场景下的类型化风险约束

