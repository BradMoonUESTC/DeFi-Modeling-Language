# defi_bis 仓库说明

本仓库主要包含两类内容：

1. **Aave V3 Origin 相关源码/文档/镜像仓库**（用于理解和对照真实协议实现）
2. **Pelagia（DeFi DSL）语言设计 + Python 原型实现**（用于把 DeFi 协议抽象成可检查、可组合的语言形态）

---

## 目录结构速览

### Aave 相关

- `aave_v3_core/`
  - `aave-dao__aave-v3-origin/`：Aave V3 Origin（Solidity）核心代码库（包含 `Pool.sol`、`BorrowLogic.sol`、`ValidationLogic.sol` 等）
- `aave_v3_docs/`：抓取/整理的 Aave V3 文档（Markdown）
- `aave_v3_repos/`：一组关联仓库镜像（例如地址簿 `bgd-labs__aave-address-book`、前端、扩展等）
  - `bgd-labs__aave-address-book/`：Aave 各市场（含 Ethereum V3）权威地址与资产信息来源

### Pelagia（DSL）设计与原型

- `language_design/`
  - `final_language_design.cn.md`：Pelagia 最终语言设计文档（中文，详细版）
  - `final_language_design.md`：Pelagia 最终语言设计文档（英文）
  - `pelagia_grammar.ebnf`：EBNF 语法草案
  - `pelagia_type_rules.cn.md`：类型推导/检查规则草案（中文）
  - `pelagia_type_rules.md`：类型推导/检查规则草案（英文）
  - `pelagia_typechecker_algorithm.cn.md`：typechecker 实现算法说明（中文）
  - `pelagia_typechecker_algorithm.md`：typechecker 实现算法说明（英文）
  - `aave_v3_origin_borrow_mapping.md`：Aave V3 Origin borrow 模块 -> Pelagia 结构对照

- `pelagia/`
  - Python 原型实现（纯标准库）：lexer/parser/typechecker + CLI
  - 见 `pelagia/README.md`（更偏实现侧的说明）

- `examples/`
  - `pelagia_mvp.pel`：最小示例
  - `aave_v3_ethereum.pel`：Aave V3 Ethereum（主网地址簿）风格的 Pelagia 示例（含 onchain contract/source/state/flow/verify）
  - `aave_v3_origin_borrow_module.pel`：Aave V3 Origin 的 borrow 模块 Pelagia 形态（`require/transition/flow/ensure`）
  - `verify_only.pel`：仅验证导出 SMT 的示例

- `tests/`
  - `test_typechecker_mvp.py`：MVP 单测集合（锁住关键行为，避免回归）

### 其他

- `requirements.txt`：仓库里部分脚本的 Python 依赖（与 Pelagia 原型无强依赖关系）
- `scripts/`：抓取/处理文档等脚本

---

## Pelagia 原型如何运行（推荐从根目录）

本仓库包含 `venv/`。在根目录执行：

```bash
source venv/bin/activate
python -m pelagia check examples/pelagia_mvp.pel
python -m pelagia check examples/aave_v3_ethereum.pel
python -m pelagia check examples/aave_v3_origin_borrow_module.pel
```

常用命令：

```bash
# 解析 + 类型检查
python -m pelagia check examples/aave_v3_ethereum.pel

# 输出诊断 JSON（方便后续接 IDE/LSP）
python -m pelagia check --json examples/aave_v3_ethereum.pel

# flow 约束摘要
python -m pelagia flow examples/aave_v3_origin_borrow_module.pel

# 导出最小 DOT 图（基于 flow 摘要）
python -m pelagia graph examples/aave_v3_origin_borrow_module.pel

# 导出 verify property 为 SMT-LIB2
python -m pelagia smt examples/verify_only.pel
```

运行单测：

```bash
python -m unittest discover -s tests -p "test_*.py" -q
```

---

## Aave V3 Origin borrow 模块对照入口

真实 Solidity 路径（入口）：

- `aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/pool/Pool.sol`
  - `borrow(...)` -> `BorrowLogic.executeBorrow(...)`

关键实现（借款逻辑）：

- `aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/libraries/logic/BorrowLogic.sol`

关键校验（借款/健康度）：

- `aave_v3_core/aave-dao__aave-v3-origin/src/contracts/protocol/libraries/logic/ValidationLogic.sol`

Pelagia 形态产物：

- `examples/aave_v3_origin_borrow_module.pel`
- `language_design/aave_v3_origin_borrow_mapping.md`

---

## 目前原型的“真实边界”（重要）

Pelagia Python 实现是 **MVP 原型**，目前重点在：

- 语法解析（`chain/address/onchain contract/source/protocol(state/struct)/composition/verify`）
- 类型检查（量纲/链域/source 安全门/flow-做账一致性）
- 导出（flow 摘要、DOT、SMT-LIB2）

它**不会**真正发链上交易或执行 Solidity；“执行”在此仓库语境下指：

- 对 Pelagia 程序执行 **解析/类型检查/约束摘要/导出**

