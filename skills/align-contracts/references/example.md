## Example
`src/shared/aligns-contracts.yaml`
```yaml
shared:
  # Module variables
  default_currency: "USD"
  default_timeout_ms: 1000..30000

  # Core types (no primitive keywords)
  bool: true | false
  uuid: "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
  iso_timestamp: '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z'
  email: '[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,24}'
  https_url: 'https://[a-z0-9.\-]+(/[A-Za-z0-9._~/\-]+)?'
  slug: "[a-z0-9]+(-[a-z0-9]+)*"
  reserved_slug: "admin|api|internal|webhooks"
  public_slug: shared.slug & !shared.reserved_slug
  currency: "USD|EUR|GBP|JPY"
  country_code: "[A-Z]{2}"
  cents: 0..99999999
  signed_cents: -99999999..99999999
  tax_rate: 0.0..0.35
  ipv4_octets: [0..255, ...4]
  geo_point: [-90.0..90.0, -180.0..180.0]
  short_text: '[^\r\n]{1,200}'

  # Structures
  money:
    amount_cents: shared.cents
    currency: shared.currency

  metadata:
    "[a-z][a-z0-9_]{0,31}": "[ -~]{1,256}"

  audit_fields:
    created_at: shared.iso_timestamp
    updated_at: shared.iso_timestamp
    deleted_at: shared.iso_timestamp | null
    version: 1..999999

  error_base:
    code: "[A-Z][A-Z0-9_]{2,48}"
    message: shared.short_text
    retryable: shared.bool
    context?:
      _: _

  money_error:
    ...shared.error_base:
    code: "CURRENCY_MISMATCH|AMOUNT_OVERFLOW"

  # Functions
  add_money:
    arguments:
      left: shared.money
      right: shared.money
    variables:
      sum_cents: shared.signed_cents
    exceptions: [shared.money_error]
    returns: [shared.money]
```
