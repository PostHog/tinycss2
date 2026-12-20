import re


def serialize(nodes):
    """Serialize nodes to CSS syntax.

    This should be used for :term:`component values`
    instead of just :meth:`tinycss2.ast.Node.serialize` on each node
    as it takes care of corner cases such as ``;`` between declarations,
    and consecutive identifiers
    that would otherwise parse back as the same token.

    :type nodes: :term:`iterable`
    :param nodes: An iterable of :class:`tinycss2.ast.Node` objects.
    :returns: A :obj:`string <str>` representing the nodes.

    """
    chunks = []
    _serialize_to(nodes, chunks.append)
    return ''.join(chunks)


def serialize_identifier(value):
    """Serialize any string as a CSS identifier

    :type value: :obj:`str`
    :param value: A string representing a CSS value.
    :returns:
        A :obj:`string <str>` that would parse as an
        :class:`tinycss2.ast.IdentToken` whose
        :attr:`tinycss2.ast.IdentToken.value` attribute equals the passed
        ``value`` argument.

    """
    if value == '-':
        return r'\-'

    if value[:2] == '--':
        return '--' + serialize_name(value[2:])

    if value[0] == '-':
        result = '-'
        value = value[1:]
    else:
        result = ''
    c = value[0]
    result += (
        c if c in ('abcdefghijklmnopqrstuvwxyz_'
                   'ABCDEFGHIJKLMNOPQRSTUVWXYZ') or ord(c) > 0x7F else
        r'\A ' if c == '\n' else
        r'\D ' if c == '\r' else
        r'\C ' if c == '\f' else
        '\\%X ' % ord(c) if c in '0123456789' else
        '\\' + c
    )
    result += serialize_name(value[1:])
    return result


def serialize_name(value):
    return ''.join(
        c if c in ('abcdefghijklmnopqrstuvwxyz-_0123456789'
                   'ABCDEFGHIJKLMNOPQRSTUVWXYZ') or ord(c) > 0x7F else
        r'\A ' if c == '\n' else
        r'\D ' if c == '\r' else
        r'\C ' if c == '\f' else
        '\\' + c
        for c in value
    )


_replacement_string_value = {
    '"': r'\"',
    '\\': r'\\',
    '\n': r'\A ',
    '\r': r'\D ',
    '\f': r'\C ',
}
_re_string_value = ''.join(re.escape(char) for char in _replacement_string_value)
_re_string_value = re.compile(f'[{_re_string_value}]', re.MULTILINE)
def _serialize_string_value_match(match):
    return _replacement_string_value[match.group(0)]
def serialize_string_value(value):
    return _re_string_value.sub(_serialize_string_value_match, value)


def serialize_url(value):
    return ''.join(
        r"\'" if c == "'" else
        r'\"' if c == '"' else
        r'\\' if c == '\\' else
        r'\ ' if c == ' ' else
        r'\9 ' if c == '\t' else
        r'\A ' if c == '\n' else
        r'\D ' if c == '\r' else
        r'\C ' if c == '\f' else
        r'\(' if c == '(' else
        r'\)' if c == ')' else
        '\\%X ' % ord(c) if c in _NON_PRINTABLE else
        c
        for c in value
    )


# https://drafts.csswg.org/css-syntax/#non-printable-code-point
_NON_PRINTABLE = frozenset(
    '\x00\x01\x02\x03\x04\x05\x06\x07\x08\x0b\x0e\x0f\x10\x11\x12\x13'
    '\x14\x15\x16\x17\x18\x19\x1a\x1b\x1c\x1d\x1e\x1f\x7f')


# https://drafts.csswg.org/css-syntax/#serialization-tables
def _serialize_to(nodes, write):
    """Serialize an iterable of nodes to CSS syntax.

    White chunks as a string by calling the provided :obj:`write` callback.

    """
    bad_pairs = BAD_PAIRS
    previous_type = previous_value = before_previous_type = None
    for node in nodes:
        serialized = None
        if node.type == 'literal':
            serialization_type = node.value
        elif node.type == 'error' and node.kind == 'bad-url':
            serialization_type = 'bad-url'
        else:
            serialization_type = node.type
        if _sign_keeps_apart(previous_type, node):
            pass
        elif (previous_type, serialization_type) in bad_pairs or (
                previous_type == 'ident' and
                (previous_value, serialization_type) in _BAD_IDENT_PAIRS):
            write('/**/')
        elif (before_previous_type, previous_type) == ('<', '!'):
            # "<!" followed by anything starting with "-" could make a CDO.
            # The node is written from this string: serializing it a second
            # time would double the work at each level of nested "<!(".
            serialized = node.serialize()
            if serialized.startswith('-'):
                write('/**/')
        elif previous_type == '\\' and not (
                serialization_type == 'whitespace' and
                node.value.startswith('\n')):
            write('\n')
        if serialized is None:
            node._serialize_to(write)
        else:
            write(serialized)
        if serialization_type == 'declaration' and not _ends_at_eof((node,)):
            write(';')
        before_previous_type = previous_type
        previous_type = serialization_type
        previous_value = getattr(node, 'value', None)


def _sign_keeps_apart(previous_type, node):
    """Return whether the sign of a number keeps it apart from the last token.

    An identifier ends before a ``+`` and a number ends before any sign.
    Without a comment there, ``U+0020-007F`` keeps its text, and a browser
    only reads a ``unicode-range`` descriptor from text with no comments.

    """
    if node.type not in ('number', 'percentage', 'dimension'):
        return False
    sign = node.representation[0]
    return (previous_type == 'ident' and sign == '+') or (
        previous_type == 'number' and sign in '+-')


def _ends_at_eof(nodes):
    """Return whether nodes end with a string or URL cut short by EOF.

    Such a token is always the last one of the parsed input, so every block
    around it was also still open at EOF. Callers leave out the closing
    characters of these blocks: parsing the result gives the same tree,
    including the EOF parse error.

    """
    while nodes:
        node = nodes[-1]
        if node.type == 'error':
            return node.kind in ('eof-in-string', 'eof-in-url')
        elif node.type in ('() block', '[] block', '{} block', 'qualified-rule'):
            nodes = node.content
        elif node.type == 'function':
            nodes = node.arguments
        elif node.type == 'declaration' and not node.important:
            nodes = node.value
        elif node.type == 'at-rule':
            nodes = node.prelude if node.content is None else node.content
        else:
            return False
    return False


BAD_PAIRS = set(
    [(a, b)
        for a in ('ident', 'at-keyword', 'hash', 'dimension', '#', '-', 'number')
        for b in ('ident', 'function', 'url', 'bad-url', 'number', 'percentage',
                  'dimension', '-->', 'unicode-range')] +
    [(a, '-')
        for a in ('ident', 'at-keyword', 'hash', 'dimension', '#', '-')] +
    [(a, b)
        for a in ('unicode-range', '.', '+')
        for b in ('number', 'percentage', 'dimension')] +
    [('@', b) for b in (
        'ident', 'function', 'url', 'bad-url', 'unicode-range', '-', '-->')] +
    [('unicode-range', b) for b in ('ident', 'function', '?')] +
    [(a, '=') for a in '$*^~|'] +
    [('ident', '() block'), ('number', '%'), ('|', '|'), ('/', '*')]
)


# An identifier that would merge with the next token: "-->" is a CDC, even
# when the identifier was written with escapes.
_BAD_IDENT_PAIRS = {('--', '>')}
