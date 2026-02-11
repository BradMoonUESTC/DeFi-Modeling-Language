# Pelagia：统一 DeFi 语言详细设计（Final Spec v0.2）

> 本文档以 `coral` 与 `natalius` 为基线融合升级，重点补齐：  
> 1) DeFi 乐高（Lego）原生可组合语义；  
> 2) 链上地址/数据原生接入能力；  
> 3) 从语义到执行到验证的可实现规范。

---

## 0. 设计定位

Pelagia 是一门面向 DeFi 的领域语言（DSL），追求三件事同时成立：

1. **可建模（Formal）**：金融结构可被精确声明和推理。  
2. **可执行（Executable）**：协议行为可直接定义并编译到目标链。  
3. **可验证（Verifiable）**：关键不变量可静态证明、动态监控、场景回放。

它不是“写完智能合约再补风控”，而是“先定义金融真理，再约束实现，再生成部署”。

---

## 1. 融合矩阵（`coral` + `natalius`）

### 1.1 来自 `coral` 的核心能力

- 数学语义优先：`model` 层纯声明式，不混入命令式状态更新。
- 关系与流一等公民：`relation/flow/exposure` 有独立语义地位。
- 强验证闭环：`invariant/verify/scenario` 与编译流程深度耦合。
- 系统性风险：支持风险拓扑与级联传播分析。

### 1.2 来自 `natalius` 的核心能力

- 双层认知清晰：语义层（抽象）与执行层（落地）边界明显。
- 工程路径明确：从 DSL 到 IR 到后端（Solidity/Move）可落地。
- 开发友好：表达既对金融人员可读，也对工程人员可实现。
- 工具链完整：`check/verify/simulate/export/visualize` 工作流闭环。

### 1.3 Pelagia 的融合升级

- 保留双层思想，但扩展为三层：`Semantic -> Protocol -> Target`。
- 引入“链上原生层面”的类型与查询能力（地址、存储、事件、证明）。
- 把“DeFi 乐高组合”变成语言内置机制，而非仅靠外部集成脚本。

---

## 2. 不可妥协的语言公理

1. **语义优先**：实现必须服从模型。  
2. **量纲即类型**：金额、价格、时间、链上下文均进类型系统。  
3. **流守恒默认启用**：资产不能凭空出现/消失。  
4. **风险内建**：风险与业务逻辑同级，不是外挂。  
5. **链上原生**：地址、事件、存储、证明是语言一等对象。  
6. **组合可证**：乐高组合必须具备可验证的边界与失败语义。

---

## 3. 总体架构

### 3.1 三层架构

1. **Semantic Layer（语义层）**  
   定义金融对象和约束：`model`, `relation`, `derive`, `constraint`, `exposure`。

2. **Protocol Layer（协议层）**  
   定义状态和操作：`protocol`, `state`, `operation`, `process`, `governance`。

3. **Target Layer（目标层）**  
   产出可执行/可验证目标：`solidity`, `move`, `cosmwasm`, `smt`, `coq`。

### 3.2 横向能力层（贯穿三层）

- **Onchain Data Plane**：链上地址、合约接口、事件、存储证明。
- **Lego Composition Plane**：协议接口、适配器、组合原子性与补偿策略。
- **Verification Plane**：静态证明、符号验证、仿真与回放。

---

## 4. 类型系统（Dimensional + Relational + Onchain）

## 4.1 量纲类型

```pelagia
type Amount<A: Asset>
type Price<A: Asset, B: Asset>
type Rate<T: TimeBase>
type Ratio
type Timestamp
type Duration
type BasisPoint
```

规则示例：

- `Amount<ETH> + Amount<USDC>` -> 编译错误（不同资产维度）
- `Amount<ETH> * Price<ETH, USD>` -> `Amount<USD>`
- `Amount<X> / Amount<X>` -> `Ratio`

## 4.2 关系类型

```pelagia
type Flow<From: Entity, To: Entity, A: Asset>
type Claim<Creditor: Entity, Debtor: Entity, V: Amount>
type Collateral<C: Asset, D: Asset, Haircut: Ratio>
type Exposure<E: Entity, F: RiskFactor>
type Dependency<P1: Protocol, P2: Protocol, Kind: DepKind>
```

## 4.3 时间类型

```pelagia
type BlockNumber<C: Chain>
type Slot<C: Chain>
type Epoch<C: Chain>
type FinalityDepth<C: Chain>
```

## 4.4 链上原生类型（新增）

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

## 4.5 信任与新鲜度类型（新增）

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

约束示例：

```pelagia
constraint oracle_fresh:
  price_feed.freshness <= 30.seconds

constraint proof_required:
  collateral_balance.trust in [Trusted, VerifiedByProof]
```

---

## 5. 核心语法

## 5.1 语义层（纯声明）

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

  derive borrow_rate(a: Asset): Rate<Annual> =
    base_rate + slope * utilization(a)

  constraint solvency:
    forall t: Timestamp => total_assets(t) >= total_liabilities(t)

  constraint collateral_adequacy:
    forall b: Borrower => collateral_value(b) >= debt_value(b) * liq_threshold

  exposure liquidation_spiral {
    trigger: price_drop(ETH, 30%)
    propagation: liquidation -> sell_pressure -> extra_price_drop
    severity: critical
  }
}
```

## 5.2 协议层（可执行）

```pelagia
protocol AquaLend implements LendingCore {
  state {
    pools: Map<Asset, Pool>
    positions: Map<(Address<any, User>, Asset), Position>
    paused: Bool = false
  }

  operation deposit(asset: Asset, amount: Amount<asset>) {
    require {
      amount > 0
      not paused
    }
    transition {
      pools[asset].total_deposits += amount
      positions[(caller, asset)].deposited += amount
    }
    flow { amount: asset from caller to self }
    ensure { satisfies LendingCore.solvency }
  }

  operation borrow(asset: Asset, amount: Amount<asset>) {
    require {
      amount > 0
      amount <= available_liquidity(asset)
      satisfies LendingCore.collateral_adequacy after {
        positions[(caller, asset)].borrowed += amount
      }
    }
    transition {
      pools[asset].total_borrows += amount
      positions[(caller, asset)].borrowed += amount
    }
    flow { amount: asset from self to caller }
    ensure { health_factor(caller) >= 1.0 }
  }
}
```

`implements` 的编译器检查至少包括：

1. `flow` 是否满足模型声明的关系结构；  
2. `transition` 后是否仍满足模型 `constraint`；  
3. `derive` 引用是否类型一致；  
4. 操作前置条件是否覆盖最小安全边界。

---

## 6. DeFi 乐高原生组合模型（重点）

Pelagia 把“乐高组合”抽象为四个层级：

1. **Primitive**：单协议原语（AMM、Lending、Vault）  
2. **Interface**：可组合契约接口（统一输入输出与能力声明）  
3. **Adapter**：异构协议适配器（语义对齐 + 单位对齐）  
4. **Composition**：组合流程（原子、分步、可补偿）

## 6.1 Primitive 与 Interface

```pelagia
interface ILending {
  capability borrow(asset: Asset, amount: Amount<asset>) -> Amount<asset>
  capability repay(asset: Asset, amount: Amount<asset>) -> Unit
}

interface IDEX {
  capability swap(in_asset: Asset, out_asset: Asset, amount_in: Amount<in_asset>)
    -> Amount<out_asset>
}
```

## 6.2 Adapter（异构统一）

```pelagia
adapter UniV3SwapAdapter implements IDEX {
  bind protocol: UniswapV3

  map swap(in_asset, out_asset, amount_in) {
    // 将 IDEX 语义映射到 UniV3 exactInputSingle
    call protocol.exact_input_single(...)
  }
}
```

适配器职责：

- 单位对齐（`wei`, `wad`, `ray`）  
- 费用语义对齐（包含手续费、滑点）  
- 失败语义对齐（revert vs partial result）  
- 事件语义归一（不同协议日志映射统一事件）

## 6.3 组合操作

```pelagia
composition FlashArb {
  use AquaLend as L
  use UniV3SwapAdapter as D1
  use CurveSwapAdapter as D2

  atomic operation run(asset: Asset, amount: Amount<asset>) {
    let x = L.flash_borrow(asset, amount)
    let y = D1.swap(asset, WETH, x)
    let z = D2.swap(WETH, asset, y)
    L.flash_repay(asset, amount + L.flash_fee(asset, amount))
    ensure { z > amount }
  }
}
```

## 6.4 原子性与失败策略

Pelagia 原生支持三种组合一致性策略：

1. `atomic`：全部成功，否则全部回滚（单链优先）  
2. `saga`：分步提交，失败触发补偿逻辑（跨链常见）  
3. `best_effort`：允许部分成功，但需声明风险暴露边界

```pelagia
composition CrossChainYield mode saga {
  step lock_on_l1
  step mint_on_l2
  compensate mint_on_l2 { burn_wrapped_asset }
  compensate lock_on_l1 { unlock_original_asset }
}
```

## 6.5 乐高依赖图与防火墙

```pelagia
dependency_graph {
  AquaLend -> ChainlinkFeed kind oracle
  AquaLend -> UniswapV3 kind liquidation_liquidity
  StableX  -> CurvePool kind peg_liquidity
}

risk_firewall {
  if StableX.depeg > 8% then
    disable collateral_type(StableX)
}
```

---

## 7. 链上信息原生支持（重点）

用户提出的核心诉求是：写语言时直接带入链上地址/数据。  
Pelagia 将其设计为第一类语法，而不是编译器插件。

## 7.1 链与地址声明

```pelagia
chain ethereum {
  chain_id: 1
  finality: 12.blocks
}

chain arbitrum {
  chain_id: 42161
  finality: 20.blocks
}

address USDC_ETH: Address<ethereum, ERC20> = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
address AAVE_POOL: Address<ethereum, LendingPool> = "0x7BeA39867e4169DBe237d55C8242a8f2fcDcc387"
```

支持两种绑定模式：

1. **静态绑定**：源码写死地址（审计友好）。  
2. **动态绑定**：从 `registry` 拉取并验证版本/签名（升级友好）。

## 7.2 合约接口绑定

```pelagia
onchain contract ERC20_USDC on ethereum at USDC_ETH {
  abi: "erc20.json"

  view fn balanceOf(owner: Address<ethereum, any>) -> Uint256
  view fn totalSupply() -> Uint256

  event Transfer(from: Address<ethereum, any>,
                 to: Address<ethereum, any>,
                 value: Uint256)
}
```

## 7.3 原生链上查询

```pelagia
source usdc_treasury_balance: OnchainData<Amount<USDC>> {
  from ethereum.ERC20_USDC.balanceOf(TREASURY)
  at block latest - 2
  decode as Amount<USDC>
  trust VerifiedByProof
  freshness <= 20.seconds
}
```

## 7.4 事件流接入

```pelagia
stream usdc_transfers from ethereum.ERC20_USDC.Transfer {
  filter to == TREASURY
  window 1.hour
  derive inflow_1h = sum(value)
}
```

## 7.5 存储证明与可验证导入

```pelagia
source pool_cash_proved: OnchainData<Amount<USDC>> {
  from storage ethereum at AAVE_POOL slot "0x..."
  with proof StorageProof<ethereum>
  verify merkle_root against beacon_header
  decode as Amount<USDC>
  trust VerifiedByProof
}
```

## 7.6 链上数据失败语义

链上数据接入必须声明故障策略：

```pelagia
on_data_failure oracle_price {
  if stale > 60.seconds then pause(borrow, liquidate)
  fallback use twap(30.minutes)
  alert severity high
}
```

---

## 8. 风控与验证系统

## 8.1 验证层级

1. **Type/Dim Verification**：类型、量纲、地址链域匹配  
2. **Constraint Verification**：模型约束 SMT 验证  
3. **Composition Verification**：跨协议净流与边界一致性验证  
4. **Runtime Watch**：运行时不变量监控 + 告警 + 熔断

## 8.2 verify 语法

```pelagia
verify AquaLend {
  property no_unbacked_borrow {
    forall u => debt_value(u) <= collateral_value(u) * max_ltv
  }

  property no_fund_loss {
    forall op in operations =>
      total_assets(after(op)) + distributed_fees(op) >= total_assets(before(op))
  }

  property onchain_dependency_safety {
    forall data in external_sources =>
      data.freshness <= data.max_freshness
  }
}
```

## 8.3 场景与回放

```pelagia
scenario black_thursday_replay for AquaLend {
  replay chain ethereum blocks [9_480_000 .. 9_490_000]
  inject price_shock(ETH, -50% over 1.hour)
  assert {
    satisfies LendingCore.solvency
    bad_debt <= reserve * 0.6
  }
}
```

## 8.4 系统性风险拓扑

```pelagia
risk_topology MainnetDefi {
  protocols: [AquaLend, UniV3, StableX]
  edge AquaLend -> UniV3 label liquidation_path
  edge AquaLend -> StableX label collateral_dependency

  cascade trigger: StableX.depeg(10%)
  output: [amplification_factor, time_to_insolvency, intervention_points]
}
```

---

## 9. 治理与升级语义

```pelagia
governance AquaGov {
  mechanism: TokenVote(quorum: 10%, threshold: 50%) then Timelock(48.hours)

  adjustable {
    max_ltv: Range(0.1, 0.95)
    liquidation_penalty: Range(0, 0.25)
  }

  precheck {
    any change must satisfy LendingCore.solvency
    any change must satisfy dependency_risk_budget <= configured_limit
  }

  upgrade_policy {
    address_change requires multisig(3/5) + 24.hours cooldown
    adapter_change requires compatibility_test(pass)
  }
}
```

治理同时约束“参数变更”和“外部地址变更”（防止后门式替换依赖）。

---

## 10. 编译器与执行模型

## 10.1 编译流水线

1. `parse`：语法树生成  
2. `type`：量纲、链域、地址标签、信任级别检查  
3. `lower to PIR`：语义中间表示（关系图 + 约束图）  
4. `verify`：SMT/定理证明/模型检查  
5. `lower to PER`：执行中间表示（状态机 + effect set）  
6. `emit`：目标代码、证明工件、审计报告、风险图谱

## 10.2 关键 IR

- `PIR`（Pelagia IR）  
  - 资产关系图（flows/claims/collateral）  
  - 约束系统（invariants/properties）  
  - 外部依赖图（oracle/DEX/bridge）

- `PER`（Pelagia Execution Representation）  
  - 操作状态机  
  - 失败路径/补偿路径  
  - 事件与调用序列

## 10.3 执行语义（精简定义）

- `operation` 是确定性状态转移：`(state, input, env) -> (state', effects)`  
- `effects` 包括：token transfer, external call, event emit, assertion check  
- `atomic` 模式下任一 effect 失败，整体 `state'` 回滚  
- `saga` 模式下记录补偿点，按逆序执行补偿操作

---

## 11. 标准库（建议）

### 11.1 金融原语库

- `stdlib::model::AMM.ConstantProduct`
- `stdlib::model::LendingPool`
- `stdlib::model::CDP`
- `stdlib::model::VaultStrategy`

### 11.2 链上连接库

- `stdlib::onchain::ERC20`
- `stdlib::onchain::UniswapV2Pair`
- `stdlib::onchain::UniswapV3Pool`
- `stdlib::onchain::ChainlinkFeed`

### 11.3 风控库

- `stdlib::risk::OracleStaleness`
- `stdlib::risk::LiquidityCrunch`
- `stdlib::risk::BridgeFailure`
- `stdlib::risk::CascadeAnalyzer`

---

## 12. 综合示例：链上原生 + 乐高组合

```pelagia
model LiquidationModel {
  asset ETH
  asset USDC
  entity Protocol
  entity Liquidator

  constraint profitable_liquidation:
    liquidation_out_value >= liquidation_in_value * 1.005
}

chain ethereum { chain_id: 1, finality: 12.blocks }

address AAVE_POOL: Address<ethereum, LendingPool> = "0x7BeA39867e4169DBe237d55C8242a8f2fcDcc387"
address UNI_ROUTER: Address<ethereum, DEXRouter> = "0xE592427A0AEce92De3Edee1F18E0157C05861564"

onchain contract AavePool on ethereum at AAVE_POOL {
  abi: "aave_pool.json"
  view fn getUserAccountData(user: Address<ethereum, any>) -> UserData
}

protocol LiquidationBot implements LiquidationModel {
  use adapter AaveAdapter
  use adapter UniV3SwapAdapter

  source target_user_data: OnchainData<UserData> {
    from ethereum.AavePool.getUserAccountData(target_user)
    at block latest - 1
    trust Trusted
    freshness <= 15.seconds
  }

  operation execute(target_user: Address<ethereum, any>) {
    require {
      target_user_data.value.health_factor < 1.0
    }

    transition {
      let debt = AaveAdapter.flash_borrow(USDC, 1_000_000 USDC)
      let seized = AaveAdapter.liquidate(target_user, USDC, ETH, debt)
      let usdc_out = UniV3SwapAdapter.swap(ETH, USDC, seized)
      AaveAdapter.flash_repay(USDC, debt + fee(USDC, debt))
    }

    flow {
      debt: USDC from AaveAdapter to self
      seized: ETH from AaveAdapter to self
      usdc_out: USDC from UniV3SwapAdapter to self
    }

    ensure {
      satisfies LiquidationModel.profitable_liquidation
    }
  }
}
```

这个示例体现了三点：

1. 组合（Aave + UniV3）是语言内置结构，不是外部 glue code。  
2. 链上地址和数据直接进入语法，且可配置 trust/freshness。  
3. 盈利与安全约束可以被编译器和验证器共同处理。

---

## 13. 错误模型（编译期）

建议定义标准错误码：

- `E100x` 语法错误（Parser）
- `E200x` 类型/量纲错误（Type）
- `E300x` 链域错误（Address chain mismatch）
- `E400x` 约束不可证明（SMT unknown/failed）
- `E500x` 组合不一致（flow mismatch, capability mismatch）
- `E600x` 外部依赖风险超预算（freshness/finality/trust violation）

示例：

- `E3002`: `Address<ethereum, ERC20>` 误用于 `arbitrum` 上下文  
- `E5003`: `composition` 中 adapter 未实现必需 capability  
- `E6001`: `onchain source` 新鲜度超过允许阈值

---

## 14. MVP 与演进路线

## 14.1 v1（6-8 周）

- 语义层：`model/relation/derive/constraint`
- 协议层：`protocol/state/operation/flow/ensure`
- 链上原生：`chain/address/onchain contract/source`
- 乐高基础：`interface/adapter/composition atomic`
- 后端：`solidity`
- 验证：基础 SMT 属性验证

## 14.2 v1.5（8-12 周）

- `saga` 组合模式与补偿逻辑
- `risk_topology` 和级联分析
- 历史区块回放仿真
- 审计报告生成器

## 14.3 v2

- 多后端（Move/CosmWasm）
- 更强证明后端（Coq/TLA+）
- 链上证明导入优化（轻客户端/zk 证明接口）

---

## 15. 成功标准（可验收）

1. 能用 Pelagia 描述并编译借贷、AMM、稳定币三类协议。  
2. 至少 5 条关键金融不变量自动验证通过。  
3. 至少 2 个跨协议乐高场景通过组合一致性检查。  
4. 链上地址/数据原生接入在主网回放中可稳定运行。  
5. 编译产物与模型约束语义一致，无关键偏差。

---

## 16. 最终定义

**Pelagia 是一门“模型即约束、约束即实现”的 DeFi 统一语言。**  
它在继承 `coral` 的形式化深度与 `natalius` 的工程可执行性的同时，原生支持 DeFi 乐高组合与链上数据接入，从而把 DeFi 开发从“手工拼合约”升级为“可验证的系统工程”。

