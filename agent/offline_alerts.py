"""What the robot says by itself when MaiPai Home is away: a low battery. The rule is shared by every bot:
maipai_bot_host.presence.battery_lines. This file gives it the Reachy motor-voltage thresholds."""
import home_report
from maipai_bot_host.presence.battery_lines import GAP_S, LOW, LOW_HOLD_S, URGENT, URGENT_HOLD_S  # noqa: F401
from maipai_bot_host.presence.battery_lines import Battery as _Battery


class Battery(_Battery):
    def __init__(self):
        super().__init__(warn_volts=home_report.WARN_VOLTS, urgent_volts=home_report.URGENT_VOLTS)
