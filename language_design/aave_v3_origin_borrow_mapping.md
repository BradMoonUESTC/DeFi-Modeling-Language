## Aave V3 Origin borrow 模块 -> Pelagia 形态对照

目标：把 Aave V3 Origin 的借款路径（Solidity）抽象成 Pelagia 的 `require/transition/flow/ensure`。

产出示例文件：`examples/aave_v3_origin_borrow_module.pel`

---

## 1) 入口路径（Solidity）

- `Pool.borrow(asset, amount, interestRateMode, referralCode, onBehalfOf)`
  - 文件：`aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/pool/Pool.sol`
  - 行为：组装 `ExecuteBorrowParams` 并调用 `BorrowLogic.executeBorrow(...)`

对应 Pelagia：

- `operation borrow_weth(amount, interestRateMode, onBehalfOf)`  
  （MVP 中固定为 WETH 借款，结构上等价于通用 `borrow(asset, ...)`）

---

## 2) BorrowLogic.executeBorrow 的关键步骤映射

Solidity（`BorrowLogic.sol`）核心流程：

1. `reserve.updateState(reserveCache)`
2. `amountScaled = ...`
3. `ValidationLogic.validateBorrow(...)`
4. `VariableDebtToken.mint(...)`
5. `userConfig.setBorrowing(...)`
6. `IsolationModeLogic.increaseIsolatedDebtIfIsolated(...)`
7. `reserve.updateInterestRatesAndVirtualBalance(...)`
8. `aToken.transferUnderlyingTo(user, amount)`（当 `releaseUnderlying`）
9. `ValidationLogic.validateHFAndLtv(...)`
10. `emit Borrow(...)`

Pelagia 映射原则：

- **validateBorrow** / **validateHFAndLtv** 这类 *校验* -> `require` / `ensure`
- **mint debt token** / **更新利率与虚拟余额** -> `transition`（做账）
- **transferUnderlyingTo** -> `flow`
- **emit** ->（MVP 暂不实现 `emit`，用 `verify`/审计报告替代）

在 `examples/aave_v3_origin_borrow_module.pel` 中：

- `require`：
  - 对应 `validateBorrow` 的 flags 检查（active/paused/frozen/borrowingEnabled）
  - `interestRateMode == 2` 对应 `InterestRateMode.VARIABLE` 限制
  - `availableLiquidity >= amount` 对应 aToken totalSupply 足够的简化表达
  - `healthFactor > 1.0` / `currentLtv != 0` 对应 `validateHFAndLtv`
  - 同时要求 `source` 必须 `trust Trusted` 且 `freshness <= ...`（Pelagia 的链上依赖安全门）

- `transition`：
  - `state.user_weth_variable_debt += amount`：对应 `VariableDebtToken.mint(...)` 的净效应
  - `state.pool_weth_cash -= amount`：对应释放底层资产（并作为利率/虚拟余额更新的简化结果）

- `flow`：
  - `amount: WETH from self to caller`：对应 `transferUnderlyingTo(user, amount)`

- `ensure`：
  - 再次检查 `currentLtv != 0` 与 `healthFactor > 1.0`（对应 borrow 后的 HF/LTV 复核）

---

## 3) 本对照的刻意简化（MVP 范围）

为了让当前 Pelagia 原型（parser/typechecker）可运行，本对照做了“模块级”简化：

- 未建模：
  - `amountScaled`/指数相关精确数学
  - 真实 `ReserveConfigurationMap` 位图解析（borrowCap、siloedBorrowing 等细项）
  - `userConfig` 位图状态机
  - `IsolationModeLogic` 的债务上限/隔离资产约束
  - 事件 `emit Borrow(...)`

- 已保留：
  - borrow 的“验证—做账—转账—后置验证”的语义骨架
  - 关键安全门：`trust/freshness`
  - 关键金融门：`HF > 1`、`LTV != 0`、`VARIABLE rate mode`

---

## 4) 下一步如何接近“真实 Aave”

如果要把这份模块进一步逼近真实实现，建议按顺序增强：

1. **Reserve 配置位图**：引入 `ReserveConfigurationMap` 的字段解码（或由链上 helper contract 直接返回结构化 flags/caps）
2. **指数/缩放数学**：引入 `Ray/Wad` 类型并实现 `scaledAmount`、`index` 推导
3. **userConfig**：把“是否借过/是否有抵押/是否借任何资产”的位图转成 Pelagia `state` 的可验证不变量
4. **HF 重算**：在 `ensure` 中用更新后的债务重算 `healthFactor`（而不是复用 snapshot）

