<!-- source: https://aave.com/docs/aave-v3/smart-contracts/acl-manager -->
<!-- fetched_at_utc: 2026-02-09T17:22:25.382784+00:00 -->

# ACLManager

The Access Control List Manager (ACLManager) is the main registry of system roles and permissions.

The Aave Protocol implements an access control list to segregate powers and/or benefits that can be allocated to different entities on the protocol. The ACL\_MANAGER contract is managed by the [PoolAddressesProvider](/docs/aave-v3/smart-contracts/pool-addresses-provider) contract.

ACLManager keeps track of the individual roles and its holders, and allows a *Role Admin* to manage roles. *Role Admin* is itself a role that is managed by the DEFAULT\_ADMIN\_ROLE.

The DEFAULT\_ADMIN\_ROLE is held by the [ACL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-acl-admin), and should be initialized in the [PoolAddressesProvider](/docs/aave-v3/smart-contracts/pool-addresses-provider) beforehand.

The source code is available on [GitHub](https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/protocol/configuration/ACLManager.sol).

## Roles

Below we outline the responsibilities/powers of the roles and the specific methods that are only accessible to the holders of these roles.

The [FLASH\_BORROWER](/docs/aave-v3/smart-contracts/acl-manager#roles-flash-borrower) and [BRIDGE](/docs/aave-v3/smart-contracts/acl-manager#roles-bridge) roles have few direct responsibilities and can primarily access specific features of the protocol, while ADMIN roles have the power and responsibility to handle risk or configuration parameters.

### FLASH\_BORROWER

Holders of this role will have the premium on flash loans waived (this does not include the simple flash loan).

#### Methods Accessible:

**[Pool](/docs/aave-v3/smart-contracts/pool)**:

* [flashLoan()](/docs/aave-v3/smart-contracts/pool#write-methods-flashloan)

### ASSET\_LISTING\_ADMIN

Holders of this role can:

* Update asset oracle sources and the fallback oracle.
* Add new assets to the Aave market.

#### Methods Accessible:

**[AaveOracle](/docs/aave-v3/smart-contracts/oracles)**:

* [setAssetSources()](/docs/aave-v3/smart-contracts/oracles#write-methods-setassetsources)
* [setFallbackOracle()](/docs/aave-v3/smart-contracts/oracles#write-methods-setfallbackoracle)

**[PoolConfigurator](/docs/aave-v3/smart-contracts/pool-configurator)**:

* [initReserves()](/docs/aave-v3/smart-contracts/pool-configurator#only-asset-listing-or-pool-admins-methods-initreserves)

### RISK\_ADMIN

Holders of this role can:

* Update the grace period of Oracle Sentinels.
* Update reserve parameters such as reserve factor, caps, E-Mode category, borrowing enabled, freeze/unfreeze, LTV, liquidation threshold, liquidation bonus (cannot pause/unpause or activate/deactivate a reserve).
* Create new and update existing E-Mode categories (not category 0).
* Update unbacked mint cap and liquidation protocol fee.

#### Methods Accessible:

**[PoolConfigurator](/docs/aave-v3/smart-contracts/pool-configurator)**:

* [setReserveBorrowing()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreserveborrowing)
* [configureReserveAsCollateral()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-configurereserveascollateral)
* [setReserveFreeze()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreservefreeze)
* [setBorrowableInIsolation()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setborrowableinisolation)
* [setReserveFactor()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreservefactor)
* [setDebtCeiling()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setdebtceiling)
* [setSiloedBorrowing()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setsiloedborrowing)
* [setBorrowCap()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setborrowcap)
* [setSupplyCap()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setsupplycap)
* [setLiquidationProtocolFee()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setliquidationprotocolfee)
* [setEModeCategory()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setemodecategory)
* [setAssetCollateralInEMode()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setassetcollateralinemode)
* [setUnbackedMintCap()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setunbackedmintcap)
* [setReserveInterestRateStrategyAddress()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreserveinterestratestrategyaddress)
* [setReserveInterestRateData()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreserveinterestratedata)
* [disableLiquidationGracePeriod()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-disableliquidationgraceperiod)
* [setReserveFlashLoaning()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreserveflashloaning)

**[PriceOracleSentinel](/docs/aave-v3/smart-contracts/oracles)**:

* setGracePeriod()

### ACL\_ADMIN

Holders of this role manage the role admins in the ACLManager. The DEFAULT\_ADMIN\_ROLE is held by the ACL\_ADMIN, and should be initialized in the PoolAddressesProvider beforehand.

#### Methods Accessible:

**[ACLManager](/docs/aave-v3/smart-contracts/acl-manager)**:

* [setRoleAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-setroleadmin)
* [addPoolAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-addpooladmin)
* [removePoolAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-removepooladmin)
* [addEmergencyAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-addemergencyadmin)
* [removeEmergencyAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-removeemergencyadmin)
* [addRiskAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-addriskadmin)
* [removeRiskAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-removeriskadmin)
* [addFlashBorrower()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-addflashborrower)
* [removeFlashBorrower()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-removeflashborrower)
* [addBridge()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-addbridge)
* [removeBridge()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-removebridge)
* [addAssetListingAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-addassetlistingadmin)
* [removeAssetListingAdmin()](/docs/aave-v3/smart-contracts/acl-manager#write-methods-removeassetlistingadmin)

### EMERGENCY\_ADMIN

Holders of this role can pause and unpause the pool or an individual reserve.

#### Methods Accessible:

**[PoolConfigurator](/docs/aave-v3/smart-contracts/pool-configurator)**:

* [setReservePause()](/docs/aave-v3/smart-contracts/pool-configurator#only-emergency-or-pool-admin-methods-setreservepause)
* [setPoolPause()](/docs/aave-v3/smart-contracts/pool-configurator#only-emergency-admin-methods-setpoolpause)
* [setReserveActive()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-setreserveactive)
* [setReserveFreeze()](/docs/aave-v3/smart-contracts/pool-configurator#only-emergency-or-pool-admin-methods-setreservefreeze)

### POOL\_ADMIN

Holders of this role can update token implementations, drop, (un)pause and (de)activate reserves, update premiums along with everything the [ASSET\_LISTING\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#asset_listing_admin) and [RISK\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#risk_admin) can do.

All deployers have resigned their [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin) roles. All instances of the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin) role, across all v3 networks, are now governed by the [Guardians multisig] or by the [Governance Bridge executors](https://github.com/aave/governance-crosschain-bridges).

#### Methods Accessible:

All methods accessible to ASSET\_LISTING\_ADMIN.

All methods accessible to RISK\_ADMIN.

**[AToken](/docs/aave-v3/smart-contracts/tokenization)**:

* [rescueTokens()](/docs/aave-v3/smart-contracts/tokenization)

**[Pool](/docs/aave-v3/smart-contracts/pool)**:

* [rescueTokens()](/docs/aave-v3/smart-contracts/pool#rescuetokens)

**[IncentivizedERC20](/docs/aave-v3/smart-contracts/tokenization)**:

* [setIncentivesController()](/docs/aave-v3/smart-contracts/tokenization)

**[PoolConfigurator](/docs/aave-v3/smart-contracts/pool-configurator)**:

* [dropReserve()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-dropreserve)
* [updateAToken()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-updateatoken)
* [updateVariableDebtToken()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-updatevariabledebttoken)
* [setReserveActive()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-setreserveactive)
* [updateBridgeProtocolFee()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-updatebridgeprotocolfee)
* [updateFlashloanPremiumTotal()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-updateflashloanpremiumtotal)
* [updateFlashloanPremiumToProtocol()](/docs/aave-v3/smart-contracts/pool-configurator#only-pool-admin-methods-updateflashloanpremiumtoprotocol)
* [setAssetBorrowableInEMode()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setassetborrowableinemode)
* [setReserveInterestRateData()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreserveinterestratedata)
* [setReserveInterestRateStrategyAddress()](/docs/aave-v3/smart-contracts/pool-configurator#only-risk-or-pool-admins-methods-setreserveinterestratestrategyaddress)

**[PriceOracleSentinel](/docs/aave-v3/smart-contracts/oracles)**:

* [setSequencerOracle()](/docs/aave-v3/smart-contracts/oracles#write-methods-setsequenceroracle)

## Write Methods

### setRoleAdmin

```
function setRoleAdmin(bytes32 role, bytes32 adminRole) external override onlyRole(DEFAULT_ADMIN_ROLE)
```

Sets the role as admin of a specific role. By default, the adminRole for all roles is [DEFAULT\_ADMIN\_ROLE](/docs/aave-v3/smart-contracts/acl-manager#roles-acl-admin).

This method can only be called by an address with
[DEFAULT\_ADMIN\_ROLE](/docs/aave-v3/smart-contracts/acl-manager#roles-acl-admin).

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| role | bytes32 | The role to be managed by the admin role - keccak256 hash of one of the following: POOL\_ADMIN, EMERGENCY\_ADMIN, RISK\_ADMIN, FLASH\_BORROWER, BRIDGE, ASSET\_LISTING\_ADMIN |  |
| adminRole | bytes32 | The admin role. 0x00 is reserved for the DEFAULT\_ADMIN\_ROLE |  |

### addPoolAdmin

```
function addPoolAdmin(address admin) external override
```

Adds a new admin as *Pool Admin*. The address is added to the list of members with the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin) role. Holders of this role can update token implementations, drop, (un)pause and (de)activate reserves, update premiums and do everything the [ASSET\_LISTING\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-asset-listing-admin) and [RISK\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-risk-admin) can do.

This method can only be called by the *Role Admin*, specified by *Aave
Governance*, responsible for managing the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin)
role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address which will be granted the POOL\_ADMIN role |  |

### removePoolAdmin

```
function removePoolAdmin(address admin) external override
```

Removes an admin as *Pool Admin*. The given address is removed from the list of members with the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin) role.

This method can only be called by the *Role Admin*, specified by *Aave
Governance*, responsible for managing the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin)
role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address for which the POOL\_ADMIN role permissions will be removed |  |

### addEmergencyAdmin

```
function addEmergencyAdmin(address admin) external override
```

Adds a new admin as an *Emergency Admin*. The address is added to the list of members with the [EMERGENCY\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-emergency-admin) role. Holders of this role can pause and unpause the pool or an individual reserve.

This method can only be called by the *Role Admin*, specified by *Aave
Governance*, responsible for managing the
[EMERGENCY\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-emergency-admin) role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address which will be granted the EMERGENCY\_ADMIN role |  |

### removeEmergencyAdmin

```
function removeEmergencyAdmin(address admin) external override
```

Removes an admin as *Emergency Admin*. The given address is removed from the list of members with the [EMERGENCY\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-emergency-admin) role.

This method can only be called by the *Role Admin*, specified by *Aave
Governance*, responsible for managing the
[EMERGENCY\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-emergency-admin) role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address for which the EMERGENCY\_ADMIN role permissions will be removed |  |

### addRiskAdmin

```
function addRiskAdmin(address admin) external override
```

Adds a new admin as a *Risk Admin*. The address is added to the list of members with the [RISK\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-risk-admin) role. Holders of this role can update grace period of Oracle Sentinels, reserve params, unbacked mint cap, liquidation fee and eMode categories.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address which will be granted the RISK\_ADMIN role |  |

### removeRiskAdmin

```
function removeRiskAdmin(address admin) external override
```

Removes an admin as *Risk Admin*. The given address is removed from the list of members with the [RISK\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-risk-admin) role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address for which the RISK\_ADMIN role permissions will be removed |  |

### addFlashBorrower

```
function addFlashBorrower(address borrower) external override
```

Adds a new borrower address as *Flash Borrower*. The address is added to the list of members with the [FLASH\_BORROWER](/docs/aave-v3/smart-contracts/acl-manager#roles-flash-borrower) role. Holders of this role do not pay premium for flash loan (does not apply to flashLoanSimple).

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| borrower | address | The address which will be granted the FLASH\_BORROWER role |  |

### removeFlashBorrower

```
function removeFlashBorrower(address borrower) external override
```

Removes an admin as *Flash Borrower*. The given borrower address is removed from the list of members with the [FLASH\_BORROWER](/docs/aave-v3/smart-contracts/acl-manager#roles-flash-borrower) role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| borrower | address | The address for which the FLASH\_BORROWER role permissions will be removed |  |

### addAssetListingAdmin

```
function addAssetListingAdmin(address admin) external override
```

Adds a new admin as *Asset Listing Admin*. The address is added to the list of members with the [ASSET\_LISTING\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-asset-listing-admin) role. Holder of this role can update oracles and add new assets to the Aave market.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address which will be granted ASSET\_LISTING\_ADMIN role |  |

### removeAssetListingAdmin

```
function removeAssetListingAdmin(address admin) external override
```

Removes an admin as *Asset Listing Admin*. The given address is removed from the list of members with the [ASSET\_LISTING\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-asset-listing-admin) role.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address for which ASSET\_LISTING\_ADMIN role permissions will be removed |  |

## View Methods

### isPoolAdmin

```
function isPoolAdmin(address admin) external view override returns (bool)
```

Returns true if the address has the [POOL\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-pool-admin) role, false otherwise.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address to check |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | true if the given address is POOL\_ADMIN, false otherwise |  |

### isEmergencyAdmin

```
function isEmergencyAdmin(address admin) external view override returns (bool)
```

Returns true if the address has the [EMERGENCY\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-emergency-admin) role, false otherwise.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address to check |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | true if the given address is EMERGENCY\_ADMIN, false otherwise |  |

### isRiskAdmin

```
function isRiskAdmin(address admin) external view override returns (bool)
```

Returns true if the address has the [RISK\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-risk-admin) role, false otherwise.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address to check |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | true if the given address is RISK\_ADMIN, false otherwise |  |

### isFlashBorrower

```
function isFlashBorrower(address borrower) external view override returns (bool)
```

Returns true if the address has the [FLASH\_BORROWER](/docs/aave-v3/smart-contracts/acl-manager#roles-flash-borrower) role, false otherwise.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| borrower | address | The address to check |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | true if the given address is FLASH\_BORROWER, false otherwise |  |

### isBridge

```
function isBridge(address bridge) external view override returns (bool)
```

Returns true if the address has [BRIDGE](/docs/aave-v3/smart-contracts/acl-manager#roles-bridge) role, false otherwise.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| bridge | address | The address to check |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | true if the given address is BRIDGE, false otherwise |  |

### isAssetListingAdmin

```
function isAssetListingAdmin(address admin) external view override returns (bool)
```

Returns true if the address has the [ASSET\_LISTING\_ADMIN](/docs/aave-v3/smart-contracts/acl-manager#roles-asset-listing-admin) role, false otherwise.

#### Input Parameters:

| Name | Type | Description |  |
| --- | --- | --- | --- |
| admin | address | The address to check |  |

#### Return Values:

| Type | Description |  |
| --- | --- | --- |
| bool | true if the given address is ASSET\_LISTING\_ADMIN, false otherwise |  |

[Previous

**Interest Rate Strategy**](/docs/aave-v3/smart-contracts/interest-rate-strategy)[Next

**Oracles**](/docs/aave-v3/smart-contracts/oracles)
