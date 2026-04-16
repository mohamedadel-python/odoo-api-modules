"""Time off utility helpers.

This file contains reusable helpers shared across the time off module.
"""

class TimeOffUtils:
    """Provide reusable utility functions for time off workflows."""

    COLOR_MAP = {
        0: '#875A7B',
        1: '#F06050',
        2: '#F4A460',
        3: '#F7CD1F',
        4: '#6CC1ED',
        5: '#814968',
        6: '#EB7E7F',
        7: '#2C8397',
        8: '#475577',
        9: '#D6145F',
        10: '#30C381',
        11: '#9365B8',
    }

    @staticmethod
    def get_color_hex(color_value):
        """Return a hex color for an Odoo color index."""
        try:
            color_value = int(color_value or 0)
        except Exception:
            color_value = 0
        return TimeOffUtils.COLOR_MAP.get(color_value, TimeOffUtils.COLOR_MAP[0])
