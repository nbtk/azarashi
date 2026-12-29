"""The report objects that decode() and decode_stream() return."""
from typing import TypeAlias

from . import base
from . import camf
from . import dcr
from . import dcx
from . import ewss

Report: TypeAlias = dcr.Base | dcx.Base | ewss.EmergencyWarning  # what decode() and decode_stream() return

__all__ = ['Report', 'base', 'camf', 'dcr', 'dcx', 'ewss']
