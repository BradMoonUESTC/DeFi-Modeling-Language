<!-- source: https://aave.com/docs/aave-v3/smart-contracts/oracles -->
<!-- fetched_at_utc: 2026-02-09T17:22:27.277322+00:00 -->

# AaveOracle

Contract to get asset prices and manage price sources.

The source code is available on [GitHub](https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/misc/AaveOracle.sol).

This contract is owned by the Aave Governance.

## Write Methods

### setAssetSources

```
function setAssetSources(address[] calldata assets, address[] calldata sources) external override onlyAssetListingOrPoolAdmins
```

Sets the price sources for given list of assets.

This method can only be called by a POOL\_ADMIN or ASSET\_LISTING\_ADMIN.
Please look at the [ACLManager](/docs/aave-v3/smart-contracts/acl-manager) contract for further details
on system roles.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| assets | address[] | The addresses of the assets for which source is being set |  |
| sources | address[] | The address of the source of each asset. Length of assets and sources array should be same |  |

### setFallbackOracle

```
function setFallbackOracle(address fallbackOracle) external override onlyAssetListingOrPoolAdmins
```

Sets/updates the fallbackOracle.

This method can only be called by a POOL\_ADMIN or ASSET\_LISTING\_ADMIN.
Please look at the [ACLManager](/docs/aave-v3/smart-contracts/acl-manager) contract for further details
on system roles.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| fallbackOracle | address | The address of the fallback oracle |  |

## View Methods

### getAssetPrice

```
function getAssetPrice(address asset) public view override returns (uint256)
```

Returns the price of the supported asset in [BASE\_CURRENCY](https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/interfaces/IPriceOracleGetter.sol) of the Aave Market in wei.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| asset | address | The address of the asset |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| uint256 | The price of the asset in BASE\_CURRENCY of the Aave market in wei |  |

### getAssetsPrices

```
function getAssetsPrices(address[] calldata assets) external view override returns (uint256[] memory)
```

Returns a list of prices from a list of the supported assets addresses in [BASE\_CURRENCY](https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/interfaces/IPriceOracleGetter.sol) of the Aave Market. All prices are in wei.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| assets | address[] | The list of assets addresses for which price is being queried |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| uint256[] | The prices of the given assets in BASE\_CURRENCY of the Aave market in wei |  |

### getSourceOfAsset

```
function getSourceOfAsset(address asset) external view override returns (address)
```

Returns the address of the price source for an asset address.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| asset | address | The address of the asset |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| address | The address of the source |  |

### getFallbackOracle

```
function getFallbackOracle() external view returns (address)
```

Returns the address of the fallback oracle.

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| address | The address of the fallback oracle |  |

# PriceOracleSentinel

The PriceOracleSentinel contract validates if the operations are allowed depending on the PriceOracle health.

This feature introduces a grace period for liquidations and disables borrowing under specific circumstances.

This feature has been specifically designed for L2s to handle eventual downtime of the sequencer (but can be extended to handle other cases, even on L1s, in the future).

Once the PriceOracle gets up after an outage or downtime, users can make their positions healthy during a grace period. The PriceOracle is considered healthy once its completely up and the grace period has passed.

The source code is available on [GitHub](https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/misc/PriceOracleSentinel.sol).

## Write Methods

### setSequencerOracle

```
function setSequencerOracle(address newSequencerOracle) external onlyPoolAdmin
```

Updates the address of the sequencer oracle.

This method can only be called by PoolAdmin.

This method can only be called by the *Role Admin*, specified by *Aave Governance*, responsible for managing the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/aclmanager#pool_admin) role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| newSequencerOracle | address | The address of the new Sequencer Oracle to be set |  |

### setGracePeriod

```
function setGracePeriod(uint256 newGracePeriod) public onlyRiskOrPoolAdmins
```

Updates the duration of the grace period.

Can only be called by PoolAdmin or RiskAdmin.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| newGracePeriod | uint256 | The duration of new grace period in seconds |  |

## View Methods

### isBorrowAllowed

```
function isBorrowAllowed() external view override returns (bool)
```

Returns true if the borrow operation is allowed. The operation is not allowed when PriceOracle is down or the grace period has not passed.

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | Returns true if the borrow operation is allowed (the PriceOracle is up and grace period has passed), false otherwise |  |

### isLiquidationAllowed

```
function isLiquidationAllowed() external view override returns (bool)
```

Returns true if the liquidation operation is allowed. The operation is not allowed when PriceOracle is down or the grace period has not passed.

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | Returns true if the liquidation operation is allowed (the PriceOracle is up and grace period has passed), false otherwise |  |

### getSequencerOracle

```
function getSequencerOracle() external view returns (address)
```

Returns the SequencerOracle.

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| address | The address of the sequencer oracle contract |  |

### getGracePeriod

```
function getGracePeriod() external view returns (uint256)
```

Returns the grace period.

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| uint256 | The duration of the grace period in seconds |  |

[Previous

**Access Control Manager**](/docs/aave-v3/smart-contracts/acl-manager)[Next

**Pool Addresses Provider**](/docs/aave-v3/smart-contracts/pool-addresses-provider)
