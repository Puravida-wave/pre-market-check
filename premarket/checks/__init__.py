"""The registry. To add a check, copy a check_*.py file, edit it and list it here."""
from __future__ import annotations

from premarket.checks import (
    check_00_trading_hours,
    check_01_close_prices,
    check_02_positions,
    check_02b_manual_trades,
    check_03_borrow,
    check_04_order_books,
    check_05_alerts,
    check_06_risk_settings,
    check_06b_risk_instructions,
    check_07_tyburn_health,
    check_08_tyburn_features,
    check_09_alpha_strength,
    check_10_iota_market_access,
    check_11_feed_health,
    check_12_forecasts_desires,
    check_13_alpha_status,
    check_14_post_open_optimiser,
    check_16_t0_desired_trades,
)

# Run in this order. Each module has CHECK_ID, NAME, SOP_STEP, STREAM, FILES and run(ctx).
# A module may also have summary_note(ctx) to add a sentence to the check summary.
CHECKS = [
    check_00_trading_hours,
    check_01_close_prices,
    check_02_positions,
    check_02b_manual_trades,
    check_03_borrow,
    check_04_order_books,
    check_05_alerts,
    check_06_risk_settings,
    check_06b_risk_instructions,
    check_07_tyburn_health,
    check_08_tyburn_features,
    check_09_alpha_strength,
    check_10_iota_market_access,
    check_11_feed_health,
    check_12_forecasts_desires,
    check_13_alpha_status,
    check_14_post_open_optimiser,
    check_16_t0_desired_trades,
]
