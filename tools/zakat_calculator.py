"""
Zakat calculator — pure computation against the nisab threshold.

Nisab is defined as either:
  • 87.48 grams of gold, OR
  • 612.36 grams of silver (the lower, more conservative threshold)

Gold price source: passed in by the caller or fetched from a public API.
Silver price: same.

We use gold-based nisab by default (majority scholarly position for savings/cash).
The rate is 2.5% of total zakatable assets.

No external API is needed here — the logic is deterministic once we have asset
values and a gold/silver price. The caller may optionally pass gold_price_per_gram
and silver_price_per_gram in the user's local currency; if omitted, we use
approximate current INR prices as a fallback with a clear disclaimer.
"""

from typing import Optional


# Approximate fallback prices in INR (July 2026 estimates — always flag as estimates)
FALLBACK_GOLD_PRICE_INR_PER_GRAM = 7200.0   # ~₹7,200/g
FALLBACK_SILVER_PRICE_INR_PER_GRAM = 90.0   # ~₹90/g

NISAB_GOLD_GRAMS = 87.48
NISAB_SILVER_GRAMS = 612.36
ZAKAT_RATE = 0.025  # 2.5%


def calculate_zakat(
    cash_savings: float = 0.0,
    gold_grams: float = 0.0,
    silver_grams: float = 0.0,
    business_inventory_value: float = 0.0,
    receivables: float = 0.0,
    investments_value: float = 0.0,
    debts_owed_by_you: float = 0.0,
    currency: str = "INR",
    gold_price_per_gram: Optional[float] = None,
    silver_price_per_gram: Optional[float] = None,
    nisab_basis: str = "gold",
) -> dict:
    """
    Compute the Zakat owed on a set of assets.

    Args:
        cash_savings: Cash in bank accounts, wallets, under the mattress (in currency units).
        gold_grams: Gold owned in grams (jewellery held as investment; personal-use jewellery
                    is a contested matter — we include it and note the scholarly difference).
        silver_grams: Silver owned in grams.
        business_inventory_value: Value of trade inventory (in currency units).
        receivables: Money owed TO you that you expect to recover (in currency units).
        investments_value: Stocks, mutual funds, etc. — their current market value.
        debts_owed_by_you: Debts you owe that are due within the year (subtracted from assets).
        currency: Three-letter currency code for display (default INR).
        gold_price_per_gram: Current gold price in the given currency per gram. If None,
                             uses the built-in fallback (INR only) with a disclaimer.
        silver_price_per_gram: Current silver price per gram. Same fallback logic.
        nisab_basis: "gold" (default) or "silver". Determines the nisab threshold used.

    Returns:
        dict with full breakdown: total_zakatable_assets, nisab_threshold, zakat_due,
        is_liable, currency, notes.
    """
    notes = []
    using_fallback_prices = False

    # Resolve metal prices
    if gold_price_per_gram is None:
        if currency == "INR":
            gold_price_per_gram = FALLBACK_GOLD_PRICE_INR_PER_GRAM
            using_fallback_prices = True
        else:
            return {
                "error": (
                    f"Gold price per gram in {currency} was not provided. "
                    "Please supply gold_price_per_gram so the calculation is accurate."
                )
            }

    if silver_price_per_gram is None:
        if currency == "INR":
            silver_price_per_gram = FALLBACK_SILVER_PRICE_INR_PER_GRAM
            using_fallback_prices = True
        else:
            return {
                "error": (
                    f"Silver price per gram in {currency} was not provided. "
                    "Please supply silver_price_per_gram so the calculation is accurate."
                )
            }

    if using_fallback_prices:
        notes.append(
            f"Gold and silver prices are estimates (gold ≈ ₹{FALLBACK_GOLD_PRICE_INR_PER_GRAM:,.0f}/g, "
            f"silver ≈ ₹{FALLBACK_SILVER_PRICE_INR_PER_GRAM:,.0f}/g as of July 2026). "
            "For an accurate calculation, provide today's live prices."
        )

    # Value of metals in currency
    gold_value = gold_grams * gold_price_per_gram
    silver_value = silver_grams * silver_price_per_gram

    # Gross zakatable assets
    gross_assets = (
        cash_savings
        + gold_value
        + silver_value
        + business_inventory_value
        + receivables
        + investments_value
    )

    # Subtract debts due within the year
    net_zakatable = max(0.0, gross_assets - debts_owed_by_you)

    # Nisab threshold
    if nisab_basis == "silver":
        nisab_threshold = NISAB_SILVER_GRAMS * silver_price_per_gram
        nisab_description = f"{NISAB_SILVER_GRAMS}g of silver = {currency} {nisab_threshold:,.2f}"
        notes.append(
            "Using the silver nisab (lower threshold). Some scholars prefer the gold nisab for "
            "contemporary savings — consult a qualified scholar for a personal ruling."
        )
    else:
        nisab_threshold = NISAB_GOLD_GRAMS * gold_price_per_gram
        nisab_description = f"{NISAB_GOLD_GRAMS}g of gold = {currency} {nisab_threshold:,.2f}"
        notes.append(
            "Using the gold nisab (majority scholarly position for cash and savings)."
        )

    is_liable = net_zakatable >= nisab_threshold
    zakat_due = round(net_zakatable * ZAKAT_RATE, 2) if is_liable else 0.0

    if gold_grams > 0:
        notes.append(
            "Gold jewellery intended for personal adornment is a contested item — some scholars "
            "exempt it, others do not. Included here; consult a scholar if applicable."
        )

    return {
        "currency": currency,
        "asset_breakdown": {
            "cash_savings": round(cash_savings, 2),
            "gold_value": round(gold_value, 2),
            "silver_value": round(silver_value, 2),
            "business_inventory": round(business_inventory_value, 2),
            "receivables": round(receivables, 2),
            "investments": round(investments_value, 2),
            "gross_assets": round(gross_assets, 2),
            "debts_deducted": round(debts_owed_by_you, 2),
        },
        "net_zakatable_assets": round(net_zakatable, 2),
        "nisab_basis": nisab_basis,
        "nisab_threshold": round(nisab_threshold, 2),
        "nisab_description": nisab_description,
        "is_liable": is_liable,
        "zakat_rate": "2.5%",
        "zakat_due": zakat_due,
        "notes": notes,
    }