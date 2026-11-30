"""Validate budget codes against a pinned ISO 4217 List One snapshot."""

from alembic import op

revision = "0008_currency_codes"
down_revision = "0007_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_budgets_currency_format", "budgets", type_="check")
    op.create_check_constraint(
        "ck_budgets_currency_iso4217",
        "budgets",
        # ISO 4217 List One snapshot published 2026-01-01.
        "currency COLLATE \"C\" IN ("
        "'AED', 'AFN', 'ALL', 'AMD', 'AOA', 'ARS', 'AUD', 'AWG', 'AZN', "
        "'BAM', 'BBD', 'BDT', 'BHD', 'BIF', 'BMD', 'BND', 'BOB', 'BOV', "
        "'BRL', 'BSD', 'BTN', 'BWP', 'BYN', 'BZD', 'CAD', 'CDF', 'CHE', "
        "'CHF', 'CHW', 'CLF', 'CLP', 'CNY', 'COP', 'COU', 'CRC', 'CUP', "
        "'CVE', 'CZK', 'DJF', 'DKK', 'DOP', 'DZD', 'EGP', 'ERN', 'ETB', "
        "'EUR', 'FJD', 'FKP', 'GBP', 'GEL', 'GHS', 'GIP', 'GMD', 'GNF', "
        "'GTQ', 'GYD', 'HKD', 'HNL', 'HTG', 'HUF', 'IDR', 'ILS', 'INR', "
        "'IQD', 'IRR', 'ISK', 'JMD', 'JOD', 'JPY', 'KES', 'KGS', 'KHR', "
        "'KMF', 'KPW', 'KRW', 'KWD', 'KYD', 'KZT', 'LAK', 'LBP', 'LKR', "
        "'LRD', 'LSL', 'LYD', 'MAD', 'MDL', 'MGA', 'MKD', 'MMK', 'MNT', "
        "'MOP', 'MRU', 'MUR', 'MVR', 'MWK', 'MXN', 'MXV', 'MYR', 'MZN', "
        "'NAD', 'NGN', 'NIO', 'NOK', 'NPR', 'NZD', 'OMR', 'PAB', 'PEN', "
        "'PGK', 'PHP', 'PKR', 'PLN', 'PYG', 'QAR', 'RON', 'RSD', 'RUB', "
        "'RWF', 'SAR', 'SBD', 'SCR', 'SDG', 'SEK', 'SGD', 'SHP', 'SLE', "
        "'SOS', 'SRD', 'SSP', 'STN', 'SVC', 'SYP', 'SZL', 'THB', 'TJS', "
        "'TMT', 'TND', 'TOP', 'TRY', 'TTD', 'TWD', 'TZS', 'UAH', 'UGX', "
        "'USD', 'USN', 'UYI', 'UYU', 'UYW', 'UZS', 'VED', 'VES', 'VND', "
        "'VUV', 'WST', 'XAD', 'XAF', 'XAG', 'XAU', 'XBA', 'XBB', 'XBC', "
        "'XBD', 'XCD', 'XCG', 'XDR', 'XOF', 'XPD', 'XPF', 'XPT', 'XSU', "
        "'XTS', 'XUA', 'XXX', 'YER', 'ZAR', 'ZMW', 'ZWG')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_budgets_currency_iso4217", "budgets", type_="check")
    op.create_check_constraint(
        "ck_budgets_currency_format",
        "budgets",
        'currency COLLATE "C" ~ \'^[A-Z]{3}$\'',
    )
