## Pelagia（Python 原型）

这是 Pelagia DSL 的 **MVP parser + typechecker** 原型实现（纯标准库），用于验证语法与类型规则是否可落地。

### 命令

在项目根目录：

```bash
source venv/bin/activate
python -m pelagia check examples/pelagia_mvp.pel
python -m pelagia flow examples/pelagia_mvp.pel
python -m pelagia graph examples/pelagia_mvp.pel > /tmp/pelagia.dot
python -m pelagia smt examples/verify_only.pel
```

### 当前覆盖范围（MVP）

- **语法**：`chain/address/onchain contract/interface/adapter/protocol(state/struct/source)/composition/verify`
- **类型检查**：
  - `require/ensure` 必须是 `Bool`
  - `Amount<A> +/- Amount<A>`，`Amount<A> * Price<A,B> -> Amount<B>`，`Amount<A>/Amount<A> -> Ratio`（MVP 子集）
  - `flow` 中变量存在性 + `Amount<asset>` 一致性
  - `Address<chain,tag>` 链域一致性（onchain contract / source from）
  - `adapter implements interface` capability 映射（严格相等）
- **导出**：
  - `verify property` -> SMT-LIB2（最小导出）
  - `flow` -> 约束摘要输出（按 asset 聚合）

### 后续演进建议

见：

- 英文：`language_design/pelagia_typechecker_algorithm.md`
- 中文：`language_design/pelagia_typechecker_algorithm.cn.md`

