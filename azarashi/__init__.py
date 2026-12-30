from typing import TYPE_CHECKING

from . import reports
from ._legacy import *  # compatibility aliases for earlier public names
from .api import decode
from .api import decode_stream
from .api import reset_reading_state
from .exceptions import AzarashiArgumentTypeError
from .exceptions import AzarashiDecodeError
from .exceptions import AzarashiDisconnectedError
from .exceptions import AzarashiException
from .exceptions import AzarashiFixTheCall
from .exceptions import AzarashiInvalidMessageError
from .exceptions import AzarashiNoMoreData
from .exceptions import AzarashiNotImplementedError
from .exceptions import AzarashiReadOn
from .exceptions import AzarashiReopenStream
from .exceptions import AzarashiStopReading
from .exceptions import AzarashiStreamClosedError
from .exceptions import AzarashiTimeoutError
from .exceptions import AzarashiUnsupportedFormatError
from .reports import Report
from .json import JsonValue, json_code_tables, json_schema

if not TYPE_CHECKING:  # a type checker would take a package with __getattr__ to have every name
    from ._legacy.functions import earlier_function as __getattr__  # noqa: F401  Python calls it
del TYPE_CHECKING

__all__ = [
    # the decoding and reading-state entry points
    'decode',
    'decode_stream',
    'reset_reading_state',

    # JSON output, its schema and the code tables its records name
    'json_schema',
    'json_code_tables',
    'JsonValue',

    # the report classes, and the type of what the entry points return
    'reports',
    'Report',

    # every exception azarashi defines, in the order of the hierarchy: the four that say what
    # to do next, and under each the ones that say what happened
    'AzarashiException',
    'AzarashiReadOn',
    'AzarashiDecodeError',
    'AzarashiInvalidMessageError',
    'AzarashiNotImplementedError',
    'AzarashiTimeoutError',
    'AzarashiReopenStream',
    'AzarashiDisconnectedError',
    'AzarashiStreamClosedError',
    'AzarashiStopReading',
    'AzarashiNoMoreData',
    'AzarashiFixTheCall',
    'AzarashiUnsupportedFormatError',
    'AzarashiArgumentTypeError',

    # the names of earlier versions, defined in _legacy/
    'qzss_dc_report',
    'QzssDcrDecoderException',
    'QzssDcrDecoderNotImplementedError',
    'QzssDcReportBase',
    'QzssDcReportJmaAshFall',
    'QzssDcReportJmaBase',
    'QzssDcReportJmaEarthquakeEarlyWarning',
    'QzssDcReportJmaFlood',
    'QzssDcReportJmaHypocenter',
    'QzssDcReportJmaMarine',
    'QzssDcReportJmaNankaiTroughEarthquake',
    'QzssDcReportJmaNorthwestPacificTsunami',
    'QzssDcReportJmaSeismicIntensity',
    'QzssDcReportJmaTsunami',
    'QzssDcReportJmaTyphoon',
    'QzssDcReportJmaVolcano',
    'QzssDcReportJmaWeather',
    'QzssDcReportMessageBase',
    'QzssDcReportMessagePartial',
    'QzssDcXtendedMessageBase',
    'QzssDcxJAlert',
    'QzssDcxLAlert',
    'QzssDcxMTInfo',
    'QzssDcxNullMsg',
    'QzssDcxOutsideJapan',
    'QzssDcxUnknown',
]
