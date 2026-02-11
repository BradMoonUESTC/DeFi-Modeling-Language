from __future__ import annotations

import unittest

from pelagia.driver import check_text


class TestPelagiaMVP(unittest.TestCase):
    def test_ok_minimal(self) -> None:
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
address USDC: Address<ethereum, ERC20> = "0x0000000000000000000000000000000000000001";

interface IDEX { capability swap(x: Int) -> Int; }
adapter A implements IDEX { map swap(x: Int) { let y: Int = x; return; } }

composition C mode atomic {
  use adapter A;
  atomic operation run(a: Int) {
    require { true }
    transition { let x: Int = a; }
    flow { }
    ensure { true }
  }
}
"""
        res = check_text(src, "<ok>")
        self.assertEqual(res.exit_code(), 0, msg=res.parse_diags.format_all() + "\n" + res.check_diags.format_all())

    def test_dimension_mismatch_add(self) -> None:
        src = r"""
composition C {
  atomic operation run(asset: Asset, a: Amount<ETH>, b: Amount<USDC>) {
    require { true }
    transition { let c = a + b; }
    flow { }
    ensure { true }
  }
}
"""
        res = check_text(src, "<dim>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E2001", out)

    def test_unknown_chain_in_address(self) -> None:
        src = r"""
address X: Address<ethereum, ERC20> = "0x0000000000000000000000000000000000000001";
"""
        res = check_text(src, "<chain>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E3001", out)

    def test_adapter_missing_capability(self) -> None:
        src = r"""
interface IDEX { capability swap(x: Int) -> Int; capability foo() -> Int; }
adapter A implements IDEX { map swap(x: Int) { return; } }
"""
        res = check_text(src, "<cap>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E5003", out)

    def test_onchain_contract_chain_mismatch(self) -> None:
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
chain arbitrum { chain_id: 42161; finality: 20; }
address USDC: Address<ethereum, ERC20> = "0x0000000000000000000000000000000000000001";
onchain contract ERC20_USDC on arbitrum at USDC {
  abi: "erc20.json";
  view fn balanceOf(owner: Address<arbitrum, any>) -> Int;
}
"""
        res = check_text(src, "<mismatch>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E3002", out)

    def test_source_from_contract_sig(self) -> None:
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
address TREASURY: Address<ethereum, any> = "0x0000000000000000000000000000000000000002";
address USDC: Address<ethereum, ERC20> = "0x0000000000000000000000000000000000000001";

onchain contract ERC20_USDC on ethereum at USDC {
  abi: "erc20.json";
  view fn balanceOf(owner: Address<ethereum, any>) -> Int;
}

protocol P {
  source bal: OnchainData<Int> {
    from ethereum.ERC20_USDC.balanceOf(TREASURY);
    trust Trusted;
    freshness <= 20s;
    decode as Int;
  }
}
"""
        res = check_text(src, "<source>")
        self.assertEqual(res.exit_code(), 0, msg=res.check_diags.format_all())

    def test_verify_property_bool(self) -> None:
        src = r"""
verify X { property p1: true; property p2: 1 == 1; }
"""
        res = check_text(src, "<verify>")
        self.assertEqual(res.exit_code(), 0, msg=res.check_diags.format_all())

    def test_protocol_state_init_type_mismatch(self) -> None:
        src = r"""
protocol P {
  state { x: Int = true; }
}
"""
        res = check_text(src, "<state>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E2000", out)

    def test_flow_summary_command_parses(self) -> None:
        # Ensure flow summarizer works on a minimal program with one flow line.
        src = r"""
composition C {
  atomic operation run(asset: Asset, amount: Amount<asset>) {
    require { true }
    transition { let x: Amount<asset> = amount; let bal: Amount<asset> = amount; bal += x; }
    flow { x: asset from caller to self; }
    ensure { true }
  }
}
"""
        res = check_text(src, "<flow>")
        self.assertEqual(res.exit_code(), 0, msg=res.check_diags.format_all())

    def test_flow_requires_ledger_update(self) -> None:
        # If flow moves funds into self, transition must reflect it via += (MVP rule).
        src = r"""
composition C {
  atomic operation run(asset: Asset, amount: Amount<asset>) {
    require { true }
    transition { let x: Amount<asset> = amount; }
    flow { x: asset from caller to self; }
    ensure { true }
  }
}
"""
        res = check_text(src, "<ledger>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E5006", out)

    def test_state_field_update_satisfies_ledger_rule(self) -> None:
        src = r"""
protocol P {
  state { cash: Amount<USDC>; }
  operation deposit(amount: Amount<USDC>) {
    require { true }
    transition { state.cash += amount; }
    flow { amount: USDC from caller to self; }
    ensure { true }
  }
}
"""
        res = check_text(src, "<state-ledger>")
        self.assertEqual(res.exit_code(), 0, msg=res.check_diags.format_all())

    def test_require_source_needs_trust_and_freshness(self) -> None:
        # referencing source in require forces trust/freshness to be present and non-Optimistic
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
address A: Address<ethereum, any> = "0x0000000000000000000000000000000000000001";
onchain contract C on ethereum at A { abi: "x"; view fn f(u: Address<ethereum, any>) -> Int; }

protocol P {
  source s: OnchainData<Int> {
    from ethereum.C.f(A);
    // missing trust/freshness on purpose
    decode as Int;
  }
  operation op() {
    require { s.trust == Trusted }
    transition { }
    flow { }
    ensure { true }
  }
}
"""
        res = check_text(src, "<src-policy>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E6001", out)

    def test_source_value_struct_field_access(self) -> None:
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
address A: Address<ethereum, any> = "0x0000000000000000000000000000000000000001";
onchain contract C on ethereum at A { abi: "x"; view fn f(u: Address<ethereum, any>) -> S; }

protocol P {
  struct S { x: Int; }
  source s: OnchainData<S> {
    from ethereum.C.f(A);
    trust Trusted;
    freshness <= 10s;
    decode as S;
  }
  operation op() {
    require { s.value.x == 1 }
    transition { }
    flow { }
    ensure { true }
  }
}
"""
        res = check_text(src, "<struct>")
        self.assertEqual(res.exit_code(), 0, msg=res.check_diags.format_all())

    def test_struct_decimal_field_compare(self) -> None:
        # Ensure comparing a Decimal struct field with a decimal literal works.
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
address A: Address<ethereum, any> = "0x0000000000000000000000000000000000000001";
onchain contract C on ethereum at A { abi: "x"; view fn f(u: Address<ethereum, any>) -> S; }

protocol P {
  struct S { hf: Decimal; }
  source s: OnchainData<S> {
    from ethereum.C.f(A);
    trust Trusted;
    freshness <= 10s;
    decode as S;
  }
  operation op() {
    require { s.value.hf > 1.0 }
    transition { }
    flow { }
    ensure { true }
  }
}
"""
        res = check_text(src, "<decimal-field>")
        self.assertEqual(res.exit_code(), 0, msg=res.check_diags.format_all())

    def test_source_return_type_mismatch(self) -> None:
        src = r"""
chain ethereum { chain_id: 1; finality: 12; }
address A: Address<ethereum, any> = "0x0000000000000000000000000000000000000001";
onchain contract C on ethereum at A { abi: "x"; view fn f(u: Address<ethereum, any>) -> Int; }

protocol P {
  struct S { x: Int; }
  source s: OnchainData<S> {
    from ethereum.C.f(A);
    trust Trusted;
    freshness <= 10s;
    decode as S;
  }
}
"""
        res = check_text(src, "<ret-mismatch>")
        out = res.check_diags.format_all()
        self.assertNotEqual(res.exit_code(), 0)
        self.assertIn("E6010", out)


if __name__ == "__main__":
    unittest.main()

