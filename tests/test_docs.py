"""The examples in the documents: what they say they print has to be what they print.

The type tables in docs/reports.md are held to the annotations by test_declared_types.py; these are
the worked examples, which drift the same way. Each document runs its own examples in order, since
a later one uses what an earlier one defined. An example without output runs with what it takes
as given, and the help of a command is held to what the command prints.

Three things in a documented run cannot be had again, and only those are ignored: a report is stamped
with the time it was decoded and takes the year, and for DCX the week, of its times from it; an object
without a __repr__ prints its address; and pprint wraps a long list where it likes, which is not
something the library promises.
"""
import doctest
import gzip
import inspect
import io
import pathlib
import re
import sys
import types

import pytest

import azarashi
from azarashi.__main__ import main
from azarashi.network.receiver import Receiver
from azarashi.network.transmitter import Transmitter, packet_of
from samples import EEW, L_ALERT

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCUMENTS = ['README.md', 'README.ja.md', 'docs/api.md', 'docs/dcr.md', 'docs/dcx.md', 'docs/ewss.md']
UNREPEATABLE = [(re.compile(r'datetime\.datetime\([^)]*\)'), 'a decoded time'),  # and the times taken from it
                (re.compile(r'object at 0x[0-9a-f]+'), 'an object address'),
                (re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z'), 'a decoded time')]  # written out by a report
#: examples that open a device, which a test has nothing to open
NEEDS_A_DEVICE = 'serial.Serial'


class _IgnoringWhatCannotBeRepeated(doctest.OutputChecker):
    def check_output(self, want: str, got: str, optionflags: int) -> bool:
        for pattern, instead in UNREPEATABLE:
            want, got = pattern.sub(instead, want), pattern.sub(instead, got)
        return super().check_output(want, got, optionflags)


def _blocks(document):
    return re.findall(r'```(\w*)\n(.*?)```', (ROOT / document).read_text(encoding='utf-8'), re.S)


def _examples(document):
    """Every >>> block, with the fenced block that follows it when that holds the output."""
    blocks = _blocks(document)
    for i, (language, body) in enumerate(blocks):
        if language != 'python' or '>>>' not in body or NEEDS_A_DEVICE in body:
            continue
        if all(line.startswith(('>>>', '...')) or not line.strip() for line in body.splitlines()):
            output = blocks[i + 1][1] if i + 1 < len(blocks) else ''
            output = '\n'.join(line or '<BLANKLINE>' for line in output.splitlines())  # doctest stops at a blank line
            body = body.rstrip('\n') + '\n' + output + '\n'
        yield i, body


@pytest.mark.parametrize('document', DOCUMENTS)
def test_the_examples_print_what_they_say(document):
    parser = doctest.DocTestParser()
    globs: dict[str, object] = {}
    failures: list[str] = []
    for number, body in _examples(document):
        # pprint decides for itself where to wrap a long list, so only there is the layout not checked
        flags = doctest.NORMALIZE_WHITESPACE if 'pprint(' in body else 0
        runner = doctest.DocTestRunner(checker=_IgnoringWhatCannotBeRepeated(), optionflags=flags)
        test = parser.get_doctest(body, globs, f'{document} block {number}', document, 0)
        assert test.examples, f'{document} block {number} has nothing to run'
        runner.run(test, out=failures.append, clear_globs=False)
        globs = test.globs
    assert failures == []


def test_every_example_is_covered_or_known_not_to_be():
    counted = {document: len(list(_examples(document))) for document in DOCUMENTS}
    assert counted == {'README.md': 1, 'README.ja.md': 1, 'docs/api.md': 1, 'docs/dcr.md': 3, 'docs/dcx.md': 5, 'docs/ewss.md': 3}
    skipped = [(document, i) for document in DOCUMENTS
               for i, (language, body) in enumerate(_blocks(document))
               if language == 'python' and '>>>' in body and NEEDS_A_DEVICE in body]
    assert skipped == [('docs/api.md', 3)]  # the pySerial example, which needs a device to open


def test_the_two_readmes_name_the_same_documents():
    # the English and the Japanese README are changed together; a document added to one is noticed here
    listed = [re.findall(r'^ *- \[([^]]+)\]\((\S+)\)', _in_english_names((ROOT / name).read_text(encoding='utf-8')), re.M)
              for name in ('README.md', 'README.ja.md')]
    assert listed[0] and listed[0] == listed[1]


def test_the_two_readmes_have_the_same_outline():
    # their examples show each language's own text, so the documents' test, which compares the lines, is not for them
    assert _outline('README.md') == _outline('README.ja.md')


@pytest.mark.parametrize('document', ['README.md', 'README.ja.md'])
def test_the_commands_of_the_readmes_print_what_they_say(document, monkeypatch, capsys):
    blocks = [body for _, body in _blocks(document)]
    shown = [(body, blocks[i + 1]) for i, body in enumerate(blocks) if body.startswith("$ echo '")]
    for command, output in shown:
        sentence, options = re.fullmatch(r"\$ echo '(\S+)' \| azarashi (.*)\n", command).groups()
        monkeypatch.setattr(sys, 'argv', ['azarashi', *options.split(), '--time', output.split(' ', 1)[0]])
        monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(sentence.encode() + b'\n')))
        assert main() == 0
        assert capsys.readouterr().out == f'{output}\n'
    assert [azarashi.decode(re.search(r"'(\S+)'", command)[1]).message_type for command, _ in shown] == ['DCR', 'DCX', 'EWSS']


#: the documents in English that have a Japanese one beside them
TRANSLATED = sorted(path.name[:-len('.ja.md')] for path in (ROOT / 'docs').glob('*.ja.md'))
JAPANESE = re.compile(r'(?:\d+|%d)?[\u3040-\u30ff\u4e00-\u9fff]')


def _in_english_names(text):
    """The text with its links to Japanese documents turned to the English ones."""
    return re.sub(r'(?<=[\w])\.ja\.md(?=[)#])', '.md', text)


def _outline(name):
    """What the two languages have in common outside the examples: the kind of each line, and the links."""
    text = re.sub(r'^( *)```.*?^\1```$', '```', _in_english_names((ROOT / name).read_text(encoding='utf-8')), flags=re.S | re.M)
    kinds = [('heading', r'#+ .*'), ('row', r'\|.*'), ('item', r' *- '), ('step', r'\d+\. '), ('example', '```')]
    lines = []
    for line in filter(str.strip, text.splitlines()):
        kind, begins = next(((kind, found[0]) for kind, start in kinds if (found := re.match(start, line))), ('paragraph', ''))
        lines.append((kind, line.count('|') - line.count('\\|') if kind == 'row' else begins))
    return {'lines': lines, 'links': sorted(set(re.findall(r'\]\(([^)\s]+)\)', text.split('\n# ', 1)[1])))}


def _anchors(path):
    headings = re.findall(r'^#+ (.*)$', re.sub(r'```.*?```', '', path.read_text(encoding='utf-8'), flags=re.S), re.M)
    return {re.sub(r'[^\w -]', '', heading.lower()).replace(' ', '-') for heading in headings}  # as GitHub makes them


@pytest.mark.parametrize('document', [*sorted(ROOT.glob('README*.md')), *sorted((ROOT / 'docs').glob('*.md'))],
                         ids=lambda path: path.name)
def test_the_links_between_the_documents_lead_somewhere(document):
    here = 'https://github.com/nbtk/azarashi/blob/main/'  # the READMEs give whole addresses, for PyPI
    links = re.findall(r'\]\(([^)\s]+)\)', document.read_text(encoding='utf-8'))
    broken = []
    for link in links:
        base, target = (ROOT, link[len(here):]) if link.startswith(here) else (document.parent, link)
        name, _, anchor = target.partition('#')
        path = base / name if name else document
        if not target.startswith('http') and not (path.exists() and (not anchor or anchor in _anchors(path))):
            broken.append(link)
    assert links and broken == []


def test_only_the_documents_for_users_are_in_two_languages():
    english = {path.stem for path in (ROOT / 'docs').glob('*.md') if not path.name.endswith('.ja.md')}
    assert english - set(TRANSLATED) == {'development', 'english-translation-policy'} and set(TRANSLATED) <= english


@pytest.mark.parametrize('name', TRANSLATED)
def test_a_document_is_the_same_in_both_languages(name):
    # what a test can see of it: the outline, and the examples but for what is in Japanese on a line
    english, japanese = f'docs/{name}.md', f'docs/{name}.ja.md'
    assert _outline(english) == _outline(japanese)
    assert f'\nEnglish | [日本語]({name}.ja.md)\n' in (ROOT / english).read_text(encoding='utf-8')
    assert f'\n[English]({name}.md) | 日本語\n' in (ROOT / japanese).read_text(encoding='utf-8')
    for (_, shown), (_, there) in zip(_blocks(english), _blocks(japanese), strict=True):
        for line, other in zip(shown.splitlines(), there.splitlines(), strict=True):
            assert line == other or JAPANESE.search(other) and line.startswith(JAPANESE.split(other)[0]), other


def test_a_changed_example_is_noticed(tmp_path, monkeypatch):
    document = tmp_path / 'drifted.md'
    document.write_text('```python\n>>> 1 + 1\n3\n```\n', encoding='utf-8')
    monkeypatch.setattr('test_docs.ROOT', tmp_path)
    monkeypatch.setattr('test_docs.DOCUMENTS', ['drifted.md'])
    with pytest.raises(AssertionError):
        test_the_examples_print_what_they_say('drifted.md')


#: the Japanese documents show the same examples as the English ones
EVERY_DOCUMENT = ['README.md', 'README.ja.md', *sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / 'docs').glob('*.md')
                                                       if not path.name.endswith('.ja.md'))]
#: the blocks that show how a function is called; test_the_signatures_shown_are_the_functions_own holds them
SIGNATURES = {('docs/api.md', 'azarashi.decode(msg,'): {'azarashi.decode': azarashi.decode},
              ('docs/api.md', 'azarashi.decode_stream(stream,'): {'azarashi.decode_stream': azarashi.decode_stream},
              ('docs/api.md', 'azarashi.iter_stream(stream,'): {'azarashi.iter_stream': azarashi.iter_stream},
              ('docs/api.md', 'azarashi.reset_reading_state(stream,'):
                  {'azarashi.reset_reading_state': azarashi.reset_reading_state},
              ('docs/network.md', 'Receiver(bind_addr='): {'Receiver': Receiver, 'Receiver.start': Receiver.start},
              ('docs/network.md', 'Transmitter(dst_host='):
                  {'Transmitter': Transmitter, 'Transmitter.start': Transmitter.start}}
#: the examples without output, each run by a test below
RUN = [('docs/api.md', 'def handler(report: azarashi.Report)'),
       ('docs/api.md', "open('qzss.ubx', mode='rb')"),
       ('docs/api.md', "serial.serial_for_url('socket://"),
       ('docs/reports.md', 'report.get_texts()'),
       ('docs/json.md', 'report.to_json_dict()'),
       ('docs/dcr.md', 'for forecast in report.forecasts:'),
       ('docs/network.md', 'Receiver().start('),
       ('docs/development.md', 'from qzqsm import jma, sfrbx'),
       ('docs/development.md', 'from ewss import ITALY, warning')]


def _block(document, marker):
    """The one Python block of a document that holds marker."""
    found = [body for language, body in _blocks(document) if language == 'python' and marker in body]
    assert len(found) == 1, f'{document}: {len(found)} Python blocks hold {marker!r}'
    return found[0]


def _run(document, marker, given=None):
    """Run an example with the names it takes as given, and return the names it defined."""
    names = {'__name__': '__example__', **(given or {})}
    exec(compile(_block(document, marker), f'{document}: {marker}', 'exec'), names)
    return names


def test_every_python_example_is_run_or_known_not_to_be():
    # a new example is noticed here until a test runs it
    accounted = set()
    for document in EVERY_DOCUMENT:
        blocks = _blocks(document)
        for i, (language, body) in enumerate(blocks):
            if language == 'python' and '>>>' in body:
                accounted |= {(document, i), (document, i + 1)}  # a doctest, and the output that follows it
            elif language == 'python' and 'serial.Serial' in body and 'import serial' in body:
                accounted.add((document, i))  # run by test_disconnect.py against a device that is pulled out
    for document, marker in [*SIGNATURES, *RUN]:
        body = _block(document, marker)
        accounted.add((document, [b for _, b in _blocks(document)].index(body)))
    missing = [f'{document} block {i}: {body.splitlines()[0]}' for document in EVERY_DOCUMENT
               for i, (language, body) in enumerate(_blocks(document))
               if language == 'python' and (document, i) not in accounted]
    assert missing == []


def _shown(called, function):
    """A signature the way the documents show it: the names and defaults, without the annotations."""
    parameters = [p.replace(annotation=inspect.Parameter.empty)
                  for name, p in inspect.signature(function).parameters.items() if name != 'self']
    shown = str(inspect.Signature(parameters))
    return called + re.sub(r'<AddressFamily\.(\w+): \d+>', r'socket.\1', shown)


@pytest.mark.parametrize('document,marker', list(SIGNATURES))
def test_the_signatures_shown_are_the_functions_own(document, marker):
    shown = [_shown(called, function) for called, function in SIGNATURES[document, marker].items()]
    assert _block(document, marker).splitlines() == shown


def _reports():
    from test_declared_types import REPORTS
    return REPORTS


def test_the_type_hints_example_handles_every_report(capsys):
    handler = _run('docs/api.md', 'def handler(report: azarashi.Report)')['handler']
    for report in _reports():
        handler(report)
    assert capsys.readouterr().out  # it printed arrival and onset times, so its branches were taken


def test_the_io_stream_example_reads_a_recording_to_the_end(tmp_path, monkeypatch, capsys):
    frames = gzip.decompress((ROOT / 'tests/ublox_260924.ubx.gz').read_bytes())[:200_000]
    (tmp_path / 'qzss.ubx').write_bytes(frames)
    monkeypatch.chdir(tmp_path)
    _run('docs/api.md', "open('qzss.ubx', mode='rb')")
    assert '防災気象情報' in capsys.readouterr().out


class _Socket:
    """What serial_for_url('socket://...', timeout=1) gives: a time without bytes, the bytes, and at last the end."""
    timeout = 1

    def __init__(self, data):
        self._data = io.BytesIO(data)
        self._has_timed_out = False

    def read(self, size):
        if not self._has_timed_out:
            self._has_timed_out = True
            return b''
        if data := self._data.read(size):
            return data
        raise OSError('the connection was closed')


def test_the_socket_example_goes_on_after_a_timeout(capsys):
    opened = []
    fake = types.ModuleType('serial')
    fake.serial_for_url = lambda url, timeout: opened.append((url, timeout)) or _Socket(sfrbx(EEW))
    with pytest.raises(azarashi.AzarashiReopenStream):
        _run('docs/api.md', "serial.serial_for_url('socket://", {'azarashi': azarashi, 'serial': fake})
    assert opened == [('socket://192.168.1.10:2000', 1)]
    assert '緊急地震速報' in capsys.readouterr().out


def test_the_text_example_calls_what_reports_have():
    _run('docs/reports.md', 'report.get_texts()', {'report': azarashi.decode(EEW)})


def test_the_json_example_gives_a_record_the_schema_and_the_tables(capsys):
    names = _run('docs/json.md', 'report.to_json_dict()', {'sentence': EEW})
    assert names['record']['type'] == 'qzss.dcr.earthquake_early_warning'
    assert capsys.readouterr().out == names['report'].to_ndjson()
    assert names['schema']['$id'] == 'urn:azarashi:report:3' and names['tables']['tables']


@pytest.mark.parametrize('document', ['docs/network.md', 'docs/network.ja.md'])
def test_the_example_packets_are_what_the_transmitter_sends(document):
    packets = re.findall(r'```json\n(.*)\n```', (ROOT / document).read_text(encoding='utf-8'))
    reports = [azarashi.decode(packet.encode(), 'net') for packet in packets]
    assert [report.message_type for report in reports] == ['DCR', 'EWSS']
    assert [packet_of(report).decode() for report in reports] == packets


def test_the_network_example_prints_what_it_receives(monkeypatch, capsys):
    datagrams = [packet_of(azarashi.decode(sentence)) for sentence in (EEW, L_ALERT)]

    class Socket(io.BytesIO):
        def setsockopt(self, *option):
            pass

        def bind(self, address):
            pass

        def recv(self, size):
            return datagrams.pop(0)  # and nothing after them, which ends the example

    monkeypatch.setattr('azarashi.network.receiver.socket.socket', lambda *args: Socket())
    with pytest.raises(IndexError):
        _run('docs/network.md', 'Receiver().start(')
    printed = capsys.readouterr().out
    assert '緊急地震速報\n' in printed and '### DCX Message - L-Alert ###\n' in printed


def test_the_forecast_example_prints_a_line_a_region(capsys):
    report = next(r for r in _reports() if isinstance(r, azarashi.reports.dcr.Tsunami) and r.forecasts)
    _run('docs/dcr.md', 'for forecast in report.forecasts:', {'azarashi': azarashi, 'report': report})
    assert len(capsys.readouterr().out.splitlines()) == len(report.forecasts)


def test_the_message_builder_example_builds_what_its_comment_says():
    names = _run('docs/development.md', 'from qzqsm import jma, sfrbx')
    report = azarashi.decode(names['sentence'])
    assert isinstance(report, azarashi.reports.dcr.Flood)
    assert '鬼怒川' in str(report) and '氾濫警戒情報' in str(report)
    assert azarashi.decode(names['frame'], 'ublox') == report


def test_the_ewss_builder_example_builds_what_its_comment_says():
    names = _run('docs/development.md', 'from ewss import ITALY, warning')
    report = azarashi.decode(b''.join(names['frames']), 'ublox')
    assert (report.a4_hazard_type, report.satellite_prn, len(names['frames'])) == ('Flood', 5, 8)


def sfrbx(sentence):
    from qzqsm import sfrbx as frame
    return frame(sentence)


#: the commands whose help a document shows, by the name the document shows them under
COMMANDS = {'docs/cli.md': ('azarashi', 'azarashi.__main__'),
            'docs/network.md': ('transmitter.py', 'azarashi.network.transmitter'),
            'docs/network.md#2': ('receiver.py', 'azarashi.network.receiver')}


def _help_shown(document, prog):
    found = [body for _, body in _blocks(document) if body.startswith(f'usage: {prog} ')]
    assert len(found) == 1, f'{document} shows the help of {prog} {len(found)} times'
    return found[0]


def _layout_free(text):
    """Help without what the Python version decides: the wrapping, and whether a short option repeats its metavar."""
    text = re.sub(r'(-\w) (\S+), (--[\w-]+) \2(?=\s)', r'\1, \3 \2', text)  # the layout before Python 3.13
    return ' '.join(text.split())


@pytest.mark.parametrize('where', list(COMMANDS))
def test_the_help_shown_is_what_the_command_prints(where, monkeypatch, capsys):
    prog, module = COMMANDS[where]
    monkeypatch.setattr(sys, 'argv', [prog, '--help'])
    monkeypatch.setenv('NO_COLOR', '1')
    with pytest.raises(SystemExit):
        __import__(module, fromlist=['main']).main()
    printed = capsys.readouterr().out
    assert _layout_free(_help_shown(where.split('#')[0], prog)) == _layout_free(printed)
