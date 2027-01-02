[azarashi](../README.md) / Development

# Development

Get the repository and install the development tools to run the tests and the static analysis. GitHub Actions runs the same checks, but for the coverage, at every pull request and every push to `main`.
```shell
$ pip install -e . pytest pytest-cov 'jsonschema[format]' ruff mypy 'pyright[nodejs]' types-pyserial
$ python -m pytest tests        # CI runs them on Python 3.11 to 3.14 on Linux, and on 3.14 on Windows and macOS
$ python -m pytest --cov=azarashi tests  # with the coverage; settings: [tool.coverage] in pyproject.toml
$ ruff check .                  # rules: [tool.ruff] in pyproject.toml
$ mypy --strict azarashi/       # type check
$ pyright                       # settings: [tool.pyright] in pyproject.toml
```
The typing job of GitHub Actions installs the wheel that was built, and checks types from the position of a user. It makes sure of the following.

- The right uses in `tests/typing/consumer.py` pass without an error.
- The wrong uses in `tests/typing/consumer_mistakes.py` are reported as errors.
- Every wrong use that `tests/typing/generate_mistakes.py` makes is reported. It makes them for every argument and return value of the public functions and methods, and for the return values of properties. It makes none for the constructors of reports.

CI also checks what the internal decoders hand to each other. `tests/typing/decoder_mistakes.py` has
missing required values, wrong types and misspelt argument names for the QZSS L1S decoder, and wrong contexts for the DCR and DCX decoders.
CI makes sure, with both mypy and Pyright, that each line gives the kind of error it is meant to.
`sentence`, `message` and `timestamp` of `decoders.qzss.l1s.Decoder` have no defaults. An input decoder gives all three, with the reception time it has decided on as `timestamp`.

The decoder of an input format inherits `InputDecoder`. It takes the message out of the input, and hands it to the QZSS L1S decoder or to the EWSS decoder.
The decoders of QZSS hand on typed information in the order `Frame` → `Message` → `Jma` (DCR), and make only the report at the end. They inherit `ContextDecoder`,
and read the reception time, the report time and the like directly from `self.context`.
The DCX and EWSS decoders keep the values they work out in their own attributes, and turn only the fields that were set into the keyword arguments of the report.
So the dictionary of `get_params()` does not have fields that were not set, and has the others in the order in which the decoder set them.
[Reports](reports.md#construction-mutation-and-subclassing) says what is kept compatible in the public reports.

`tests/test_reports.py` checks how reports are made, changed and inherited from.
The `**kwargs` that the constructors of reports hand on include `Any`, so the generated wrong uses
cannot find every wrong type in a constructor.

`tests/test_declared_types.py` checks that the values of decoded reports fit the declared types.

`tests/test_v0_16_4.py` checks that the reports of today have the attributes and methods that those of v0.16.4 had.
Their list, `tests/v0_16_4_reports.json`, was made once, by decoding the logs with the tag v0.16.4. It need not be made again.

`tests/golden/` holds the result of decoding every message in the sample logs, `tests/*.log`: the text of `str()`, the text in English, the values of all fields and the JSON. A test fails when the output changes. When you change the output on purpose, make them again with `python tests/test_golden.py`, and look through the differences before you commit.

`tests/qzqsm.py` builds messages for the tests from field values. It works out the CRC and the checksum too.
```python
from qzqsm import jma, sfrbx
sentence = jma(11, [(53, 4, 2), (57, 40, 830303020300)])  # flood: a warning for the Kinugawa River
frame = sfrbx(sentence)  # the same message as a UBX-RXM-SFRBX frame
```

`tests/ewss.py` builds Galileo EWSS messages with the layout of the Galileo OS SIS ICD. It works out the LRC and the CRC of the pages too.
```python
from ewss import ITALY, warning
frames = warning(svid=5, **{**ITALY, 'a4': 68})  # the eight pages of satellite E05 that carry a flood warning
```

## Languages of the Documents

The README and the documents in `docs/` are in English and in Japanese. The English is `README.md` and `docs/<name>.md`, the Japanese `README.ja.md` and `docs/<name>.ja.md`. GitHub and PyPI show `README.md` first.
When you change one, change the other in the same way. The tests make sure that both have the same headings, paragraphs, items, rows and links in the same order, and the same examples but for their comments. They cannot see whether the sentences say the same.
In Japanese, every sentence is in です・ます and ends with 「。」, in lists, tables and comments of examples too. An item that is only a name or a label is a noun phrase without 「。」.
This document and the [English Translation Policy](english-translation-policy.md) are in English only.

## Source Layout

`definitions` and `decoders` are both divided by input format, satellite system and the common alert format (CAMF).

| Belongs to | Definitions | Decoding |
|---|---|---|
| Input formats | `definitions/nmea.py`, `ubx.py`, `gps.py` | `decoders/nmea.py`, `ubx.py`, `hex.py`, `net.py`, `l1s.py` |
| QZSS L1S | `definitions/qzss/l1s.py` | `decoders/qzss/l1s.py` |
| DCR of JMA | `definitions/qzss/dcr/` | `decoders/qzss/dcr.py` |
| DCX | `definitions/qzss/dcx/` | `decoders/qzss/dcx.py` |
| What CAMF messages share | `definitions/camf/` | `decoders/camf/` |
| Galileo EWSS | `definitions/galileo/` | `decoders/galileo/` |

The other parts of the package are the following.

| Module | What it does |
|---|---|
| `api.py` | The public functions, and what `unique` remembers |
| `streams/` | Takes the messages out of a stream, one module for each format. `state.py` keeps what was read only in part, and tells how a stream ended |
| `reports/` | The classes of the reports, and their text |
| `json/` | The JSON of a report, its schema and the code tables |
| `__main__.py`, `network/` | The commands. `_options.py` and `input_stream.py` have what they share |
| `exceptions.py` | The exceptions |
| `_legacy/` | The names and arguments that are deprecated |

A code table goes where **the field that looks it up** belongs. A table that a CAMF field looks up goes to
`definitions/camf/`, whoever decides its values. Each country assigns the providers of A3,
and the wording of a national library of A11 is that of its country, but every service that carries CAMF messages reads the same tables,
so they are in `definitions/camf/`. When a service is added, the tables get more entries, not more copies.

The table of a field that a service has added to the CAMF goes under that service. For DCX there are three: those of EX1, EX2 and EX9
in the extended field. The kinds of DCX message are an enum beside them, `MessageType` in `message_type.py`.

The keys of `a3_provider_identifier_map` are the country codes of A2, not the names of the countries. A message carries
the code, and the code stays when a country changes its name.

The code of the JSON output is in `azarashi/json/`.

| Module | Content |
|---|---|
| `__init__.py` | the public functions, and the line that `to_ndjson()` of a report gives |
| `model.py` | the record of a report: the keys that every record has, and the `type` of each class |
| `dcr.py`, `camf.py` | what a record says of a DCR message, and of a warning in the CAMF, which DCX and EWSS carry |
| `tables.py` | the code tables: the names of each code, its `state`, and how the code is spelled |
| `quantities.py`, `hazard_types.py` | the numbers that codes stand for, and the words of `event.type` |
| `values.py` | times, positions and ellipses |
| `fields.py` | all the fields of a report, which `--verbose` writes. It is not part of the record. |
| `schemas/` | the schema that is distributed |

`json_code_tables()` makes the code tables from `tables.py` when it is called, so the package does not have a file of them.
`docs/json/code-tables-v3.json` is made from `tables.py` too. When you change the name of a code or its `state`, make it again with
`PYTHONPATH=.:tests python -m examples.generate`. A test makes sure that the file and `json_code_tables()` agree.
`tests/examples/schema.py` makes the schema from these tables. To change the schema, change
`tests/examples/schema.py` and make it again with the same command. A test makes sure that the schema made and the one distributed agree.
The schema is part of the package, so `package_data` in `setup.py` has it under `azarashi.json`.

`CodeTable` in `definitions/code_table.py` is a dictionary that also deals with undefined codes.
The mapping between the PRN of QZSS and the SVID of UBX is in `definitions/qzss/ubx.py`.
The L1S decoder of an archive (`decoders/l1s.py`) reads a record of the archive, and that of QZSS (`decoders/qzss/l1s.py`) the message in it.
`InputDecoder` is in `decoders/base.py`, and the CRC that QZSS and Galileo both use in `decoders/crc24q.py`.
The context and helpers that only QZSS needs are in `decoders/qzss/`.
The module is named `ubx`, but the format name in the public API is `ublox`.

`definitions/camf/` has the tables of A1 to A6, A8 to A11, A17, C7 to C10 and D1 to D36. A1 to A18 are
read in `decoders/camf/alert.py`, and the fields and the text of the report are in `reports/camf.py`. Both DCX and EWSS use them.
The conversion of the coordinates and semi-axes of A12 to A15 is in `decoders/camf/geometry.py`. The wording for display and the treatment of undefined values are azarashi's own.
Transmission and bit positions are dealt with in each system.

An EWSS message is spread over eight I/NAV pages that one satellite sends one after another. `streams/ewss.py` gathers the frames of the receiver
by satellite, and returns them joined when there are eight. A message that took too long, by the time that the receiver reports, has a page missing and is dropped here. `streams/data_time.py` reads that time. The reception time of a report comes from there too.
`decoders/galileo/inav.py` takes the field of 22 bits out of a page.
The pages have no number, and the LRC is right in any order of the eight parts. With nothing more, a page that was missed could
lead to a warning with another content. So the decoder works out which page of the 30 seconds each one is by the kind and time of the word in it,
and makes sure that the eight pages follow one another. The synchronisation pattern at the end of a page (SSP) is used only when the word leaves more than one place,
because the CRC does not cover it, and some satellites do not send it yet.
The bit layout of a message is in `definitions/galileo/ewss.py`, as the Galileo OS SIS ICD gives it. `decoders/galileo/ewss.py` checks its LRC.
The tests use messages that `tests/ewss.py` builds from the ICD.

`tests/test_definition_values.py` compares the values of the code tables and the wording for undefined values with a reference snapshot.
The snapshot has a SHA-256 digest for each table, and a test that fails shows the digest of the table as it is. When you update a table, look through your change, and put the new digest in `tests/definition_values.json`. Add a line there for a new table.

The English of the DCR tables is in each module, next to the Japanese. When you change the English, correct the expected values in `tests/definition_values.json`, and make the JSON examples again with `PYTHONPATH=.:tests python -m examples.generate`.
The [English Translation Policy](english-translation-policy.md) gives the rules for the English, its sources, and what azarashi has translated.

## Release

A release is made by publishing a release on GitHub. `.github/workflows/release.yml` then builds the wheel and the sdist and publishes them on PyPI.
Nothing asks for approval on the way. A version number that was published on PyPI once cannot be used again, even after the release is withdrawn.

A version number has three parts.

- The first goes up with a change that is not compatible.
- The second goes up with a new feature, or with support for a new edition of a specification.
- The third goes up with a correction.

Something that is to go is deprecated first: it still works, with a warning. It is removed when the first part goes up.

A version of Python that no longer gets security fixes can be dropped when the second part goes up. pip then installs the last azarashi that supports it.

What is kept compatible is what [API](api.md), [CLI](cli.md), [Network](network.md), [Reports](reports.md), [DCR](dcr.md), [DCX](dcx.md), [CAMF](camf.md) and [JSON](json.md) describe. [EWSS](ewss.md) is experimental and can change in any version.
These are not kept: the wording of texts, names and error messages, the lines of a log, and every module and name that those documents do not describe.
A field, a kind of message, an option or a class of exception can be added at any time.
The README has a table of the editions of the specifications that azarashi supports. Give them in the release notes too.
When azarashi supports a new edition, change that table and the names in `azarashi/json/tables.py`, from which `source` of the code tables is made. Then make `docs/json/code-tables-v3.json` again with `PYTHONPATH=.:tests python -m examples.generate`. Comments and the other documents name a specification without its edition, and a test makes sure of it.
In 0.15.1 to 0.17 the second part was the edition of IS-QZSS-DCR.

The name of the tag is the version number with `v` before it, such as `v1.0.0`. The title of the release is the same as the tag.
Put a single tag on the commit that you have checked. Do not move it once it is published.

1. Decide the version number by the rules above, change `VERSION` in `setup.py` and commit it.
2. Push the commit to release, and make sure that every Test of GitHub Actions passes. The Dependency Graph that runs with the same push is not a Test.
3. Install `build` and `twine`. Build the package from the commit to release, and check its content. Compare the files in it with those in the wheel of the version before.
   Install the wheel in a new environment too, and make sure that decoding and the CLI work.
   Unpack into an empty directory and build there. Go back to the repository when you are done.
   ```shell
   $ git archive <commit> | tar -x -C <directory to unpack into>
   $ cd <directory to unpack into>
   $ python -m build
   $ python -m twine check dist/*
   $ pip download --no-deps azarashi==<version before> -d <another directory>
   $ cd -
   ```
4. Write the release notes, in a file outside the repository.
   Follow the version before for the headings: `## Highlights`, `## Upgrade Notes`, `## Added`, `## Fixed` and so on.
   End with `Tested on Python 3.11 to 3.14.` and `**Full Changelog**: https://github.com/nbtk/azarashi/compare/v<version before>...v<this version>`.
5. Make sure that neither GitHub nor PyPI has the tag and the version yet, then make the release and publish it.
   ```shell
   $ gh release create v<this version> --target <full hash of the commit> --title v<this version> --notes-file <file of the release notes>
   ```
6. Make sure that Upload Python Package to PyPI succeeded in Actions, that the latest version on PyPI is the new one, and that `pip install azarashi==<this version>` installs it.
