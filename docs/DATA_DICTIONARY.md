# SQL Shed Banking Transactions data dictionary

## Scope and provenance

This initial contract describes the five complete Parquet files downloaded from the [SQL Shed Banking Transactions dataset](https://sqlshed.com/practice-datasets/banking-transactions/) on 2026-11-24 (Asia/Jakarta). SQL Shed describes the data as synthetic and CC0. The raw files are stored locally under `data/raw/sqlshed/` and excluded from Git. Actual machine-readable evidence, including SHA-256 hashes, is in `checkpoints/evidence/C01-profile.json`.

This is a source contract, not a Silver model. Parquet marks every field nullable at the physical-schema level; the rules below distinguish observed nulls and proposed logical requirements. No field is renamed, cast, deduplicated, or discarded in C01.

## Relationships and grains

| Dataset | Grain | Primary key | Foreign keys |
| --- | --- | --- | --- |
| `branches` | One physical branch | `branch_id` | None |
| `merchants` | One merchant/counterparty | `merchant_id` | None |
| `customers` | One banking customer | `customer_id` | `home_branch_id -> branches.branch_id` |
| `accounts` | One account | `account_id` | `customer_id -> customers.customer_id` |
| `transactions` | One posted transaction record | `transaction_id` | `account_id -> accounts.account_id`; nullable `merchant_id -> merchants.merchant_id` |

## `branches`

Observed: 40 rows; no nulls; `branch_id` is unique and non-null.

| Column | Actual Arrow type | Logical nullability | Meaning / observed range |
| --- | --- | --- | --- |
| `branch_id` | `int32` | Required | Source branch identifier; PK |
| `branch_name` | `string` | Required | Display name |
| `city` | `string` | Required | City |
| `country` | `string` | Required | Two-letter country code; 17 observed values |
| `opened_on` | `date32[day]` | Required | Branch opening date; 1990-01-01 to 2019-06-03 |

## `merchants`

Observed: 800 rows; no nulls; `merchant_id` is unique and non-null.

| Column | Actual Arrow type | Logical nullability | Meaning / observed domain |
| --- | --- | --- | --- |
| `merchant_id` | `int32` | Required | Source merchant identifier; PK |
| `merchant_name` | `string` | Required | Merchant name |
| `category` | `string` | Required | `clothing`, `electronics`, `entertainment`, `groceries`, `health`, `home`, `restaurants`, `transport`, `travel`, `utilities` |
| `country` | `string` | Required | Two-letter country code; 17 observed values |

## `customers`

Observed: 9,000 rows; `customer_id` is unique/non-null; no orphan branch references. Only `risk_band` contains nulls (6,479).

| Column | Actual Arrow type | Logical nullability | Meaning / observed domain |
| --- | --- | --- | --- |
| `customer_id` | `int32` | Required | Source customer identifier; PK |
| `first_name` | `string` | Required | Synthetic first name |
| `last_name` | `string` | Required | Synthetic last name |
| `email` | `string` | Required | Synthetic email address; format/uniqueness not contracted yet |
| `city` | `string` | Required | Customer city |
| `country` | `string` | Required | Two-letter country code |
| `home_branch_id` | `int32` | Required | FK to `branches.branch_id` |
| `joined_on` | `date32[day]` | Required | Join date; 2008-01-01 to 2025-12-28 |
| `risk_band` | `string` | Optional | `low`, `medium`, `high`; null means not assessed according to source description |

## `accounts`

Observed: 14,000 rows; `account_id` is unique/non-null; no orphan customer references. There is no physical account-status column.

| Column | Actual Arrow type | Logical nullability | Meaning / observed domain |
| --- | --- | --- | --- |
| `account_id` | `int32` | Required | Source account identifier; PK |
| `customer_id` | `int32` | Required | FK to `customers.customer_id` |
| `account_type` | `string` | Required | `credit_card`, `current`, `loan`, `savings` |
| `currency` | `string` | Required | `EUR`, `GBP`, `USD`; transaction currency is inherited through `account_id` |
| `opened_on` | `date32[day]` | Required | Account opening date; 2024-01-01 to 2025-12-31 |
| `closed_on` | `date32[day]` | Optional | Account closing date; 2024-02-12 to 2027-05-10 when present; null denotes no close date |
| `overdraft_limit` | `decimal128(12, 2)` | Required | Account overdraft limit |

Account status is derived, not asserted by the source schema. Source-null logic yields 12,773 rows without a close date and 1,227 with one. As of the maximum transaction date (2025-12-31), date logic yields 13,214 open and 786 closed accounts because some close dates are later than that cutoff. No account has `closed_on < opened_on`.

## `transactions`

Observed: 320,000 rows; `transaction_id` is unique/non-null; no orphan account or non-null merchant references. Timestamps are timezone-naive `timestamp[us]`, so timezone must remain unspecified until source semantics are confirmed.

| Column | Actual Arrow type | Logical nullability | Meaning / observed domain |
| --- | --- | --- | --- |
| `transaction_id` | `int32` | Required | Source event/record identifier; PK |
| `account_id` | `int32` | Required | FK to `accounts.account_id` |
| `merchant_id` | `int32` | Conditional | Nullable FK to `merchants.merchant_id`; 124,545 nulls are expected for non-merchant transaction types |
| `posted_at` | `timestamp[us]` | Required | Posted timestamp; 2024-01-01 00:13:21 to 2025-12-31 23:46:50, timezone unspecified |
| `transaction_type` | `string` | Required | `atm_withdrawal`, `card_payment`, `direct_debit`, `fee`, `interest`, `refund`, `salary`, `transfer_in`, `transfer_out` |
| `direction` | `string` | Required | `credit` or `debit` |
| `amount` | `decimal128(12, 2)` | Required | Unsigned magnitude; no zero, negative, or non-finite values observed; use `direction` for sign |
| `channel` | `string` | Required | `atm`, `branch`, `card`, `mobile`, `online` |
| `description` | `string` | Required | Source transaction description |

Observed transaction-type counts: card payment 147,959; direct debit 38,139; transfer out 28,897; transfer in 25,464; ATM withdrawal 22,330; salary 19,124; fee 19,036; interest 9,694; refund 9,357. Direction counts are 256,361 debit and 63,639 credit. Inherited account-currency counts are GBP 203,899, USD 74,744, and EUR 41,357.

`merchant_id` is always null in the observed snapshot for ATM withdrawal, fee, interest, salary, transfer in, and transfer out; it is always populated for card payment, direct debit, and refund. This is an observed conditional contract and should be reviewed if the source snapshot changes.

## Initial validation contract

The C01 loader enforces or audits the following:

| Rule | Severity | C01 actual result |
| --- | --- | --- |
| Exact complete-snapshot row counts | Error | 40 / 800 / 9,000 / 14,000 / 320,000; pass |
| Parquet magic and readable metadata | Error | All five pass |
| PK non-null and unique | Error | All five pass; zero technical duplicate ID groups |
| Non-null FK values resolve | Error | All four relationships pass; zero orphan rows |
| `accounts.closed_on >= opened_on` when present | Error | Pass; zero violations |
| Actual schemas and null counts | Audit | Captured per field in JSON evidence |
| Domain values for type, direction, currency, status derivation | Audit | Captured above; freeze as provisional contract for the next snapshot |
| Transaction occurs within account lifecycle | Warning pending semantics | 158,889 rows before account open date; 5,011 after close date |

The lifecycle warning is material and unresolved. The records are preserved exactly. C01 does not infer whether account dates, transaction dates, or their relationship should be corrected.

## Duplicate semantics

A **technical duplicate** means the same `transaction_id` appears more than once. Actual result: zero duplicate ID groups and zero excess rows.

A **suspected double-posted card payment** is a review-only heuristic: distinct, unique transaction IDs; `card_payment`; non-null merchant; same account, merchant, exact decimal amount, and direction; adjacent records within that partition; elapsed time from 0 through 900 seconds. Actual result: 535 adjacent pairs covering 1,070 unique transaction IDs. These are not technical duplicates, are not proven fraud/errors, and no row is removed. The full pair evidence is stored in `C01-profile.json`.

## Baseline measurement protocol

The baseline is a single local, single-threaded PyArrow full read of each file. It includes file read and Parquet decode but excludes hashing, Python conversion, and quality audits. OS cache state is uncontrolled; freshly downloaded files may be warm. The first file also includes first-read library overhead. These values are reproducibility evidence, not an optimization claim.
