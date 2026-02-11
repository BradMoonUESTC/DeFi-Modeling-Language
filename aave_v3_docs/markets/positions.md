<!-- source: https://aave.com/docs/aave-v3/markets/positions -->
<!-- fetched_at_utc: 2026-02-09T17:22:21.994950+00:00 -->

# User Positions

Monitor user positions and account health across Aave markets.

## User Positions

Track user supplied and borrowed assets across Aave markets.

* React
* TypeScript
* GraphQL

Use the useUserSupplies and useUserBorrows hooks to fetch user supplied and borrowed assets.

```
const { data, loading, error } = useUserSupplies({  markets: MarketInput[],  user: EvmAddress,});
const { data, loading, error } = useUserBorrows({  markets: MarketInput[],  user: EvmAddress,});
```

Fetch user positions across one or more markets.

```
import { useUserSupplies, evmAddress } from "@aave/react";import { markets } from "./markets";
// …
const user = evmAddress("0x742d35cc6e5c4ce3b69a2a8c7c8e5f7e9a0b1234");
const { data, error, loading } = useUserSupplies({  markets,  user,});
if (error) {  return <p>Error: {error.message}</p>;}
if (loading) {  return <p>Loading positions...</p>;}
// data: MarketUserReserveSupplyPosition[]
```

## Account Health

Monitor user account health and risk metrics across Aave positions.

The health factor is calculated only when a user has at least one active
borrow position. If the user has no positions or only supply positions, the
health factor will be null.

* React
* TypeScript
* GraphQL

Use the useUserMarketState hook to fetch user account health and market state.

```
const { data, loading, error } = useUserMarketState({  market: EvmAddress,  user: EvmAddress,  chainId: ChainId,});
```

Monitor account health for a specific market.

```
import { useUserMarketState, evmAddress, chainId } from "@aave/react";
// …
const { data, loading, error } = useUserMarketState({  market: evmAddress("0x87870bca3f3fd6335c3f4ce8392d69350b4fa4e2"),  user: evmAddress("0x742d35cc6e5c4ce3b69a2a8c7c8e5f7e9a0b1234"),  chainId: chainId(1),});
if (loading) {  return <p>Loading account health...</p>;}
if (error) {  return <p>Error: {error.message}</p>;}
return (  <div>    <p>Health Factor: {data.healthFactor}</p>    <p>Net Worth: {data.netWorth}</p>    <p>eMode Enabled: {data.eModeEnabled}</p>  </div>);
```

[Previous

**Markets Data**](/docs/aave-v3/markets/data)[Next

**Market Operations**](/docs/aave-v3/markets/operations)
