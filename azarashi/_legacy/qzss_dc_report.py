"""azarashi.qzss_dc_report, the report module of earlier versions."""
import warnings as _warnings
from typing import Any

from .. import reports as _reports

_PLACES = {
    'QzssDcReportBase': 'base.Base',
    'QzssDcReportMessageBase': 'base.MessageBase',
    'QzssDcReportMessagePartial': 'base.MessagePartial',
    'QzssDcReportJmaBase': 'dcr.Base',
    'QzssDcReportJmaAshFall': 'dcr.AshFall',
    'QzssDcReportJmaEarthquakeEarlyWarning': 'dcr.EarthquakeEarlyWarning',
    'QzssDcReportJmaFlood': 'dcr.Flood',
    'QzssDcReportJmaHypocenter': 'dcr.Hypocenter',
    'QzssDcReportJmaMarine': 'dcr.Marine',
    'QzssDcReportJmaNankaiTroughEarthquake': 'dcr.NankaiTroughEarthquake',
    'QzssDcReportJmaNorthwestPacificTsunami': 'dcr.NorthwestPacificTsunami',
    'QzssDcReportJmaSeismicIntensity': 'dcr.SeismicIntensity',
    'QzssDcReportJmaTsunami': 'dcr.Tsunami',
    'QzssDcReportJmaTyphoon': 'dcr.Typhoon',
    'QzssDcReportJmaVolcano': 'dcr.Volcano',
    'QzssDcReportJmaWeather': 'dcr.Weather',
    'QzssDcXtendedMessageBase': 'dcx.Base',
    'QzssDcxJAlert': 'dcx.JAlert',
    'QzssDcxLAlert': 'dcx.LAlert',
    'QzssDcxMTInfo': 'dcx.MTInfo',
    'QzssDcxNullMsg': 'dcx.NullMsg',
    'QzssDcxOutsideJapan': 'dcx.OutsideJapan',
    'QzssDcxUnknown': 'dcx.Unknown',
}


def _class(place: str) -> Any:
    module, name = place.split('.')
    return getattr(getattr(_reports, module), name)


#: the class of each earlier name, and where it is now
CLASSES: dict[str, tuple[Any, str]] = {
    name: (_class(place), f'azarashi.reports.{place}') for name, place in _PLACES.items()}


def __getattr__(name: str) -> Any:
    if name in CLASSES:
        value, replacement = CLASSES[name]
    elif name in ('Report', 'base', 'dcr', 'dcx'):
        value, replacement = getattr(_reports, name), f'azarashi.reports.{name}'
    else:
        raise AttributeError(f"module 'azarashi.qzss_dc_report' has no attribute {name!r}")
    _warnings.warn(f'azarashi.qzss_dc_report.{name} is deprecated and will be removed in 2.0.0; use {replacement}',
                   DeprecationWarning, stacklevel=2)
    return value
