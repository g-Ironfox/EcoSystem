"""Compare AgLang tokens outside the optimizer's editable regions."""
from npc.vendor.aglang.lexer import lex

SCOPE = ('Only the decide function body and fields of the preceding struct Memory may change. '
         'Keep the decide signature, action numbers, host types, and all other declarations and functions unchanged.')


def _end(tokens, start, opening, closing):
    depth = 0
    for i in range(start, len(tokens)):
        kind = tokens[i][0]
        depth += (kind == opening) - (kind == closing)
        if depth == 0:
            return i
    raise ValueError(f'Unclosed {opening} in policy')


def _protected(tokens):
    protected = []
    i = 0
    decide = memory = False
    while i < len(tokens):
        token = tokens[i]
        if not decide and not memory and tokens[i:i+3] == [
            ('struct', 'struct'), ('id', 'Memory'), ('{', '{')
        ]:
            memory = True
            start = i + 2
        elif not decide and token == ('id', 'decide') and tokens[i+1][0] == '(':
            params = _end(tokens, i+1, '(', ')')
            if tokens[params+1][0] != '{':
                protected.append(token)
                i += 1
                continue
            decide = True
            start = params + 1
        elif token[0] == '{':
            end = _end(tokens, i, '{', '}')
            protected.extend(tokens[i:end+1])
            i = end + 1
            continue
        else:
            protected.append(token)
            i += 1
            continue
        end = _end(tokens, start, '{', '}')
        if any(kind in ('#include', '#library') for kind, _ in tokens[start+1:end]):
            raise ValueError('Includes are not permitted inside editable policy regions')
        protected.extend(tokens[i:start+1])
        protected.append(tokens[end])
        i = end + 1
    if not decide:
        raise ValueError('Missing decide function definition')
    return protected


def check_scope(original, candidate):
    before, after = ([(t.kind, t.value) for t in lex(source)] for source in (original, candidate))
    if _protected(before) != _protected(after):
        raise ValueError(SCOPE)
    if before == after:
        raise ValueError('No policy change. Comments and formatting alone do not count.')
