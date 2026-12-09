import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from .session import Session

MAX_LINE = 131072
VERSION = '1.0'


class DuplicatedField(ValueError):
    pass


def unique_object(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise DuplicatedField(f'duplicate field: {key}')
        fields[key] = value
    return fields


def forbid_constant(value):
    raise ValueError(f'unsupported JSON number: {value}')


def reply(raw, session):
    try:
        request = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object, parse_constant=forbid_constant)
    except UnicodeDecodeError:
        return session.error('invalid_encoding', 'a request must be encoded in UTF-8')
    except (ValueError, RecursionError) as error:
        return session.error('invalid_json', str(error))
    return session.handle(request)


def serve(source, sink, session):
    while True:
        line = source.readline(MAX_LINE + 1)
        if not line:
            return 0
        if len(line) > MAX_LINE:
            while line and not line.endswith(b'\n'):
                line = source.readline(MAX_LINE + 1)
            response = session.error('line_limit', 'request exceeds the JSON line size limit')
        else:
            response = reply(line, session)
        sink.write(json.dumps(response, sort_keys=True, separators=(',', ':')) + '\n')
        sink.flush()


def play(paths, sink):
    session = Session()
    with ExitStack() as stack:
        sources = [stack.enter_context(path.open('rb')) for path in paths]
        for source in sources:
            serve(source, sink, session)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description='Process a scientific calibration session as JSON Lines.')
    parser.add_argument('--version', action='version', version=VERSION)
    parser.add_argument('--input', type=Path, action='append', metavar='PATH',
                        help='Read a request log. Repeat to replay several logs in the same session.')
    options = parser.parse_args(argv)
    if options.input:
        try:
            return play(options.input, sys.stdout)
        except OSError as error:
            parser.error(f'cannot read request log: {error}')
    return serve(sys.stdin.buffer, sys.stdout, Session())
