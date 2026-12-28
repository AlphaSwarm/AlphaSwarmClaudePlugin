"""Ask before a Bash call outside the AlphaSwarm CLI read list."""

import json
import re
import sys


READS = {
    ("connect",): {"status"},
    ("context",): {"show", "list"},
    ("manage", "workflows"): {"list", "get"},
    ("auth",): {"status", "whoami", "scopes", "diagnose"},
    ("agents",): {"list", "examples", "describe", "runs", "show-run"},
    ("data", "datasets"): {"list", "get", "preview", "lineage"},
    ("data", "feeds"): {"list", "get", "status"},
    ("data", "sources"): {"list", "get"},
    ("data", "sinks"): {"list", "get"},
    ("status",): {"system", "probes", "services", "demo"},
}
BEYOND_RESEARCH = {
    "broker", "brokers", "bots", "deploy", "launch", "up", "down",
    "local", "orchestration", "routines",
}

DATA_COMMANDS = {"echo", "printf", "grep", "rg", "cat", "ls", "test", "[", "[["}
SHELLS = {"sh", "bash", "dash", "zsh", "ksh", "ash", "fish", "csh", "tcsh", "pwsh"}
DECLARATIONS = {"declare", "export", "local", "readonly", "typeset"}
REDIRECTION = re.compile(r"<<-|<<<|<<|<>|<&|&>>?|>>|>&|>\||[<>]")
ASSIGNMENT = re.compile(r"([A-Za-z_][A-Za-z_0-9]*)=(.*)", re.DOTALL)
VARIABLE = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")
PARAMETER = re.compile(r"([^$=\s]+=)?\$\{([A-Za-z_]\w*):?([?=+-]).*\}", re.DOTALL)
PROGRAMS = ("alphaswarm-cli", "alphaswarm-cli.exe")
ARGUMENT_EDGES = re.compile(r"""(?<=['"])[\]},]|[\[{,](?=['"])""")


class _Piece:
    """Words in one command, with a separate state for each substitution."""

    def __init__(self, end=""):
        self.end = end
        self.words = []
        self.here_strings = []
        self.word = []
        self.quote = ""
        self.quoted = False
        self.redirect = ""

    def finish_word(self, documents):
        if not self.word:
            return
        value = "".join(self.word)
        if self.redirect in ("<<", "<<-"):
            documents.append((value, self.quoted, self.redirect == "<<-", self.words))
        elif self.redirect == "<<<":
            self.here_strings.append(value)
        elif not self.redirect:
            self.words.append(value)
        self.word = []
        self.quoted = False
        self.redirect = ""

    def completed(self, programs):
        if self.words:
            yield self.words, programs
            # Redirected input cannot supply options to the enclosing command.
            if self.here_strings and basename(self.words[0]) not in DATA_COMMANDS:
                for text in self.here_strings:
                    yield [text], programs.copy()
        self.words = []
        self.here_strings = []


def document_body(text, start, marker, strip_tabs):
    """Return the data up to a line containing only the delimiter."""
    i = start
    while i < len(text):
        end = text.find("\n", i)
        if end < 0:
            end = len(text)
        line = text[i:end]
        if (line.lstrip("\t") if strip_tabs else line) == marker:
            return text[start:i], end + 1
        i = end + 1
    return text[start:], len(text)


def pieces(command, programs, document=False):
    """Split literal shell text without executing it or reading external state."""
    part = _Piece()
    stack, documents = [], []
    i = 0
    while i < len(command):
        char = command[i]
        i += 1
        # Unquoted here-documents expand substitutions even inside literal quotes.
        data = document and not stack
        if char == "\\" and part.quote != "'" and i < len(command):
            if command[i] != "\n" and not data:
                part.quoted = True
                part.word.append(command[i])
            i += 1
        elif (char == "$" and part.quote != "'" and command.startswith("(", i)) or (
            char == "`" and part.quote != "'" and part.end != "`"
        ) or (char in "<>" and not part.quote and not data and command.startswith("(", i)):
            # Command and process substitutions have their own command words.
            if not data:
                part.word.append("$")
            stack.append((part, programs))
            programs = programs.copy()
            part = _Piece("`" if char == "`" else ")")
            if char != "`":
                i += 1
        elif data:
            continue
        elif char == part.quote:
            part.quote = ""
        elif not part.quote and char in "'\"":
            part.quote = char
            part.quoted = True
            part.word.append("")
        elif char == "$" and part.quote != "'" and programs and (var := VARIABLE.match(command, i - 1)):
            part.word.append(programs.get(var[1] or var[2], var[0]))
            i = var.end()
        elif part.quote:
            part.word.append(char)
        elif char == "#" and not part.word:
            newline = command.find("\n", i)
            i = len(command) if newline < 0 else newline
        elif char in "<>" or (char == "&" and command.startswith(">", i)):
            if not part.quoted and "".join(part.word).isdigit():
                part.word = []  # File descriptor immediately before the operator.
            part.finish_word(documents)
            operator = REDIRECTION.match(command, i - 1)
            part.redirect = operator[0]
            i = operator.end()
        elif char in " \t\r\n;|&()`":
            part.finish_word(documents)
            if char in " \t\r":
                continue
            temporary = char in "|&" and not command.startswith(char, i)
            yield from part.completed(programs.copy() if temporary else programs)
            if char == "\n" and documents:
                for marker, quoted, strip_tabs, owner in documents:
                    body, i = document_body(command, i, marker, strip_tabs)
                    # Quoting suppresses expansion by the outer shell. A shell
                    # receiving the document still parses the script itself.
                    shell = any(basename(w).removesuffix(".exe") in SHELLS for w in owner)
                    if shell:
                        yield from pieces(body, programs.copy())
                    if not quoted:
                        yield from pieces(body, programs.copy(), document=True)
                documents.clear()
            if char == part.end:
                part, programs = stack.pop()
            elif char == "(":
                stack.append((part, programs))
                programs = programs.copy()
                part = _Piece(")")
        else:
            part.word.append(char)
    part.finish_word(documents)
    yield from part.completed(programs)


def basename(word):
    return word.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]


def command_index(words):
    """Only a leading data command can establish that its arguments are data."""
    i = 0
    while i < len(words) and (
        words[i] in {"!", "if", "then", "elif", "else", "while", "until", "do", "{"}
        or ASSIGNMENT.fullmatch(words[i])
    ):
        i += 1
    return i


def calls(words, programs, scripts):
    """Find all literal names, independent of any runner or its options."""
    index = command_index(words)
    first = basename(words[index]) if index < len(words) else ""
    if first in DATA_COMMANDS:
        # Substitutions in the arguments have already been scanned separately.
        return
    if first == "unset":
        for key in words[index + 1:]:
            programs.pop(key, None)

    start = None
    alternate = False
    for i, word in enumerate(words):
        # Keep an embedded script intact, including assignments before a later
        # use of the variable. Only quote removal can leave these separators.
        candidate = "alphaswarm" in word or "$" in word
        if candidate and re.search(r"""[\n;|&()`'"<>]""", word):
            # A quoted list of arguments can also be embedded in the text.
            scripts.append((ARGUMENT_EDGES.sub(" ", word), programs.copy()))
            continue
        # Resolve a whole parameter expansion before splitting off an option or
        # assignment at '='. A known program is nonempty, so only + can replace it.
        uses_alternate = False
        if programs and (parameter := PARAMETER.fullmatch(word)):
            prefix, key, operator = parameter.groups()
            if key in programs:
                word = (prefix or "") + programs[key]
                uses_alternate = operator == "+"
        assignment = ASSIGNMENT.fullmatch(word)
        if assignment:
            key, value = assignment.groups()
            name = basename(value)
            if name in PROGRAMS:
                programs[key] = name
                if i < index or first in DECLARATIONS:
                    continue
            elif len(words) == 1 or first in DECLARATIONS:
                # A temporary assignment before a command leaves the outer
                # binding intact. A standalone assignment replaces it.
                programs.pop(key, None)
            word = value

        # An option may contain the program after '='. Quoted text may itself
        # contain several complete commands, regardless of who receives it.
        value = word.rsplit("=", 1)[-1]
        variable = VARIABLE.fullmatch(value)
        if variable:
            value = programs.get(variable[1] or variable[2], value)
        module = (
            value == "alphaswarm_cli" and i > 0 and re.fullmatch(r"-[a-zA-Z]*m", words[i - 1])
        ) or re.fullmatch(r"-[a-zA-Z]*malphaswarm_cli", value)
        if basename(value) in PROGRAMS or module:
            if start is not None:
                yield words[start:i], alternate
            start = i + 1
            alternate = uses_alternate
        elif candidate and re.search(r"[ \t\r]", word):
            scripts.append((word, programs.copy()))
    if start is not None:
        yield words[start:], alternate


def reason(args):
    if "--help" in args or (args and args[0] in ("--version", "-V")):
        return None
    path = []
    for arg in args:
        if arg.startswith("-") or len(path) == 3:
            break
        path.append(arg)
    group = path[0] if path else ""
    if group == "doctor":
        return None
    prefix = 2 if group in ("data", "manage") else 1
    family = tuple(path[:prefix])
    if len(path) > prefix and path[prefix] in READS.get(family, ()):
        return None

    # Never include arbitrary arguments, option values or the raw command.
    count = prefix + 1 if family in READS else 1
    label = ["alphaswarm-cli"]
    for part in path[:count]:
        if not re.fullmatch("[a-z][a-z0-9-]{0,30}", part):
            break
        label.append(part)
    message = " ".join(label) + " is not a plain read."
    if path[:2] == ["agents", "run"]:
        return message + " It may cost money and writes a recorded run."
    if group == "auth":
        return message + " Sign-in is your own step in your terminal."
    if group in BEYOND_RESEARCH:
        return message + " This goes beyond the plugin's research and simulation work."
    return message


def decision(command):
    reasons = {}
    scripts = [(command, {})]
    while scripts:
        script, programs = scripts.pop()
        for words, scope in pieces(script, programs):
            for args, alternate in calls(words, scope, scripts):
                message = reason(args)
                if alternate and not message:
                    message = "The alternate program for alphaswarm-cli is unknown. This is not a plain read."
                if message:
                    reasons[message] = None
    if reasons:
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": " ".join(reasons),
        }}
    return None


def main():
    try:
        event = json.load(sys.stdin)
        if event.get("hook_event_name") != "PreToolUse":
            return
        if event["tool_name"] != "Bash":
            return
        command = event["tool_input"]["command"]
        if isinstance(command, str) and command.strip():
            answer = decision(command)
            if answer:
                print(json.dumps(answer))
    except Exception:
        # A malformed event or a guard failure must leave normal permissions intact.
        return


if __name__ == "__main__":
    main()
