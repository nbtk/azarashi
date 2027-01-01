"""What the package exports and ships."""
import functools
import inspect
import os
import pathlib
import re
import subprocess
import sys

import pytest

import azarashi
from azarashi import exceptions
from azarashi.json import tables

ROOT = pathlib.Path(os.path.dirname(os.path.realpath(__file__))).parent
LEGACY = ROOT / 'azarashi' / '_legacy'  # what is deprecated, and nothing else


def _outside_legacy():
    """The package's modules but _legacy/ and the package __init__.py, which hands out the earlier names."""
    return [path for path in (ROOT / 'azarashi').rglob('*.py')
            if LEGACY not in path.parents and path != ROOT / 'azarashi' / '__init__.py']


def test_every_public_name_is_declared():
    # with py.typed, mypy takes a name imported into __init__.py as private unless __all__ lists it
    modules = {'reports'}  # the report module the package hands out
    public = {name for name in dir(azarashi)
              if not name.startswith('_') and not (inspect.ismodule(getattr(azarashi, name)) and name not in modules)}
    assert public - set(azarashi.__all__) == set()
    assert modules <= public  # a module dropped from __init__.py would otherwise go unnoticed


def test_every_declared_name_exists():
    assert all(hasattr(azarashi, name) for name in azarashi.__all__)


def test_every_exception_is_exported():
    defined = {name for name, cls in vars(exceptions).items()
               if isinstance(cls, type) and issubclass(cls, BaseException) and cls.__module__ == exceptions.__name__}
    assert defined and defined <= set(azarashi.__all__)


def test_the_typing_marker_is_there_and_ships():
    assert (ROOT / 'azarashi' / 'py.typed').is_file()
    setup = (ROOT / 'setup.py').read_text(encoding='utf-8')
    assert "package_data={'azarashi': ['py.typed'], 'azarashi.json': ['schemas/*.json']}" in setup
    assert "'Typing :: Typed'" in setup


def test_the_package_does_not_use_what_is_deprecated():
    # the functions that take msg_format take its earlier name through takes_msg_type(), and import nothing else
    for path in _outside_legacy():
        text = re.sub(r'^from \.+_legacy\.arguments import takes_msg_type$', '', path.read_text(encoding='utf-8'),
                      flags=re.MULTILINE)
        assert '_legacy' not in text, f'{path} would keep the earlier names alive'


#: every report class of azarashi.qzss_dc_report in v0.16.4, and the class it is now
EARLIER_REPORT_CLASSES = {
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


@pytest.mark.parametrize('earlier, current', [
    *((name, f'azarashi.reports.{place}') for name, place in EARLIER_REPORT_CLASSES.items()),
    ('QzssDcrDecoderException', 'azarashi.AzarashiInvalidMessageError'),
    ('QzssDcrDecoderNotImplementedError', 'azarashi.AzarashiNotImplementedError'),
])
def test_an_earlier_class_name_gives_the_class_with_a_warning(earlier, current):
    cls = functools.reduce(getattr, current.split('.')[1:], azarashi)
    with pytest.warns(DeprecationWarning) as warned:
        assert getattr(azarashi, earlier) is cls
    assert [str(w.message) for w in warned] == [
        f'azarashi.{earlier} is deprecated and will be removed in 2.0.0; use {current}']
    assert warned[0].filename == __file__  # it points to the use


@pytest.mark.parametrize('name, current', [
    *EARLIER_REPORT_CLASSES.items(), ('Report', 'Report'), ('base', 'base'), ('dcr', 'dcr'), ('dcx', 'dcx')])
def test_the_earlier_report_module_gives_each_name_with_a_warning(name, current):
    with pytest.warns(DeprecationWarning) as warned:
        assert getattr(azarashi.qzss_dc_report, name) is functools.reduce(getattr, current.split('.'), azarashi.reports)
    assert [str(w.message) for w in warned] == [
        f'azarashi.qzss_dc_report.{name} is deprecated and will be removed in 2.0.0; use azarashi.reports.{current}']
    assert warned[0].filename == __file__


def test_a_name_that_never_was_is_not_there():
    for module, name in ((azarashi, 'QzssDcxNothing'), (azarashi.qzss_dc_report, 'QzssDcxNothing')):
        with pytest.raises(AttributeError, match="has no attribute 'QzssDcxNothing'$"):
            getattr(module, name)


def test_importing_the_package_gives_no_warning():
    code = 'import azarashi, azarashi.network.receiver, azarashi.network.transmitter\nfrom azarashi import *'
    subprocess.run([sys.executable, '-W', 'error', '-c', code], cwd=ROOT, check=True)


def test_the_editions_of_the_specifications_are_in_one_place():
    """They are in the README and in the source of the code tables; a comment does not have to follow a new edition."""
    edition = re.compile(r'(?i:(DCR|DCX|L1S|PNT)[-_ ]0\d\d|(Issue|ICD|CAMF)\W{0,2}v?\d+\.\d)'
                         r'|\b[Tt]ables? \d|\b([Ff]igures?|[Ss]ections?) \d+\.\d|\bAnnex [A-Z]\b')
    places = ['*', '.github/**/*', 'azarashi/**/*', 'docs/*', 'tests/**/*']
    paths = {path for place in places for path in ROOT.glob(place)
             if path.suffix in {'.md', '.py', '.toml', '.yml', '.yaml', '.sh', '.cfg', '.in'}}
    named = {path.relative_to(ROOT).as_posix() for path in paths if edition.search(path.read_text(encoding='utf-8'))}
    assert named == {'README.md', 'README.ja.md', 'azarashi/json/tables.py'}
    for name in ('README.md', 'README.ja.md'):
        text = (ROOT / name).read_text(encoding='utf-8')
        assert all(specification in text for specification in (tables.DCR, tables.DCX, tables.CAMF)), name
