"""Shell-command parsing shared by this plugin's hooks (dev_flow_gate.py, commit_gate.py).

commands() finds the calls to given executables in a Bash command, looking through heredocs, wrappers
(env, command, timeout, ...), `cd`, `export` and `sh -c '...'`. It runs nothing from the command; the one thing it
runs itself is `git rev-parse --show-toplevel`, to follow `cd "$(git rev-parse --show-toplevel)"`.
"""
import os
import re
import shlex
import subprocess

# Heredoc: the rest of the <<[-]['"]DELIM['"] line (group 4), the body (group 5), the closing DELIM line
HEREDOC_RE = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*(['\"]?)(\w+)\2([^\n]*)\n(.*?)\n[ \t]*\3[ \t]*(?=\n|$)", re.S)
HEREDOC_MARK_RE = re.compile(r"<<__HEREDOC_(\d+)__")
SHELL_C_RE = re.compile(r"-[A-Za-z]*c[A-Za-z]*")  # sh -c, bash -lc, zsh -ic, ...
ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", re.S)
# "The branch checked out", read from git in the command itself
BRANCH_SUBST_RE = re.compile(r"\$\(\s*git\s+(?:branch\s+--show-current|rev-parse\s+--abbrev-ref\s+HEAD)\s*\)")
# Spellings of "the current directory" (and its repo's top level, and its branch) that can be followed statically
_SUBST_RE = re.compile(r"\$\(\s*pwd\s*\)|`\s*pwd\s*`|\$\(\s*git\s+rev-parse\s+--show-toplevel\s*\)|"
                       + BRANCH_SUBST_RE.pattern)
_PH_RE = re.compile(r"__SHELL_SUBST_(\d+)__")
_PWD_RE = re.compile(r"\$\{PWD\}|\$PWD(?!\w)|\$\(\s*pwd\s*\)|`\s*pwd\s*`")
_TOP_RE = re.compile(r"\$\(\s*git\s+rev-parse\s+--show-toplevel\s*\)")
_UNKNOWN_DIR = "$unknown"  # resolve_dir() reads any $ as unknown
# Wrappers that can precede a command, and their options that take a value (skipped so we can see the command inside)
_WRAPPERS = {
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
    "command": set(), "builtin": set(), "exec": {"-a"}, "nohup": set(), "time": set(),
    "nice": {"-n", "--adjustment"}, "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "sudo": {"-u", "--user", "-g", "--group", "-h", "--host", "-p", "--prompt", "-C", "-D", "--chdir"},
    "stdbuf": {"-i", "-o", "-e"},
}
# Builtins that set the variables named in their arguments, to a value that is not followed
_SETTERS = {"read", "unset", "mapfile", "readarray", "getopts"}
_DECLARERS = {"export", "declare", "typeset", "local", "readonly"}  # NAME=value sets it; a bare NAME keeps its value
_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_APPEND_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\]\+?|\+)=")  # N+=x, N[0]=x
_ARITH_SET_RE = re.compile(r"([A-Za-z_]\w*)\s*(?:\+\+|--|(?:<<|>>|[-+*/%&|^])?=(?!=))|(?:\+\+|--)\s*([A-Za-z_]\w*)")
_PIPE_RE = re.compile(r"(?<!\|)\|(?!\|)")
_SHELLS = ("sh", "bash", "zsh", "dash")
_LITERAL_DOLLAR = "\ue000"  # stands for a $ inside single quotes, which the shell does not expand
_KEYWORDS = {"!", "{", "}", "if", "then", "else", "elif", "do", "while", "until", "time"}


def split_heredocs(command):
    """Pull heredoc bodies out and leave only a `<<__HEREDOC_i__` marker in the command."""
    docs = []

    def repl(m):
        docs.append(m.group(5) + "\n")
        return f"<<__HEREDOC_{len(docs) - 1}__{m.group(4)}"
    return HEREDOC_RE.sub(repl, command), docs


_ENV_LONG_VALUE = ("--unset", "--chdir", "--split-string")
_ENV_LONG_FLAG = ("--ignore-environment", "--null", "--debug", "--help", "--version", "--list-signal-handling",
                  "--block-signal", "--default-signal", "--ignore-signal")  # the signal ones take only =SIG


def _env_option(c, i):
    """One option of `env` at c[i] (it starts with -). (directory for -C or None, words used). A spelling that cannot
    be read for sure gives the directory _UNKNOWN_DIR (the caller then finds the command by name)."""
    o, nxt = c[i], (c[i + 1] if i + 1 < len(c) else "")
    if o.startswith("--"):
        key, eq, val = o.partition("=")
        value_opts = [x for x in _ENV_LONG_VALUE if x.startswith(key)]
        flag_opts = [x for x in _ENV_LONG_FLAG if x.startswith(key)]
        if len(value_opts) == 1 and not flag_opts:  # git-style unambiguous prefix (--chd, --un)
            d = (val if eq else nxt) if value_opts[0] == "--chdir" else None
            return d, 1 if eq else 2
        if flag_opts and not value_opts:
            return None, 1
        return _UNKNOWN_DIR, 1
    for j in range(1, len(o)):  # a short cluster, read like getopt: -i0v take nothing, -u -S -C take a value
        ch = o[j]
        if ch in "i0v":
            continue
        if ch in "uSC":
            val, used = (o[j + 1:], 1) if o[j + 1:] else (nxt, 2)
            return (val if ch == "C" else None), used
        return _UNKNOWN_DIR, 1
    return None, 1


def unwrap(c):
    """Strip leading assignments, keywords and wrappers from the tokens of one simple command.
    Returns (env, rest, chdir): chdir is the directory `env -C` / `env --chdir` runs the command in (None if none)."""
    env, i, chdir = {}, 0, None
    while i < len(c):
        t = c[i]
        m = ASSIGN_RE.match(t)
        if m:
            env[m.group(1)] = m.group(2)
            i += 1
        elif t in _KEYWORDS:
            i += 1
        elif os.path.basename(t) in _WRAPPERS:
            name, vopts = os.path.basename(t), _WRAPPERS[os.path.basename(t)]
            if name == "command" and i + 1 < len(c) and c[i + 1] in ("-v", "-V"):
                return env, [], None  # command -v X only looks X up, it does not run it
            i += 1
            while i < len(c) and c[i].startswith("-") and c[i] != "-":
                if c[i] == "--":
                    i += 1
                    break
                o = c[i]
                if name == "env":
                    d, used = _env_option(c, i)
                    if d is not None:
                        chdir = d if chdir is None else _UNKNOWN_DIR  # a second -C: not followed
                    i += used
                    continue
                i += 2 if (o in vopts and "=" not in o) else 1
            if name == "timeout" and i < len(c) and re.fullmatch(r"[\d.]+[smhd]?", c[i]):
                i += 1  # the timeout duration
            if name == "nice" and i < len(c) and re.fullmatch(r"-?\d+", c[i]):
                i += 1
        else:
            break
    return env, c[i:], chdir


def _toplevel(cur):
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
    try:
        r = subprocess.run(["git", "-C", cur, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=5, env=env, stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired, OSError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def resolve_dir(d, cur):
    """A directory argument as a path, or None when unknown. `$PWD`, `${PWD}`, `$(pwd)`, `` `pwd` `` and
    `$(git rev-parse --show-toplevel)` are followed from cur; any other variable or substitution is unknown."""
    if cur:
        d = _PWD_RE.sub(lambda m: cur, d)
        if _TOP_RE.search(d):
            top = _toplevel(cur)
            if not top:
                return None
            d = _TOP_RE.sub(lambda m: top, d)
    if "$" in d or "`" in d or re.match(r"~[-+\d]", d):  # ~- / ~+ (OLDPWD, PWD, the dir stack): not followed
        return None
    d = os.path.expanduser(d)
    if os.path.isabs(d):
        return os.path.normpath(d)
    return os.path.normpath(os.path.join(cur, d)) if cur else None


def _no_redirects(args):
    """args without redirections (`>/dev/null`, `2> f`)."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif re.fullmatch(r"\d*(>>?|<|&>)", a):
            skip = True  # the target is the next word
        elif not re.match(r"\d*(>>?|<|&>)", a):
            out.append(a)
    return out


def resolve_cd(args, cur):
    """Where `cd` goes. None when unknown (a variable, `cd -`, or a relative path from an unknown place)."""
    dests = [a for a in args if not (a.startswith("-") and a != "-")]
    if not dests:
        return os.path.expanduser("~")
    if dests[0] == "-":
        return None
    return resolve_dir(dests[0], cur)


REDIR_TAG = "__SHELL_REDIR__"  # put before an unquoted redirection operator by strip_comments()
_REDIR_OP_RE = re.compile(r"\d*(?:>>|>&|>\||<&|<>|>|<)(?![(])")


def strip_redirections(tokens):
    """tokens without the redirections strip_comments() tagged (unquoted, so certainly redirections) and their targets."""
    out, skip = [], False
    for t in tokens:
        if skip:
            skip = False
        elif t.startswith(REDIR_TAG):
            skip = _REDIR_OP_RE.fullmatch(t[len(REDIR_TAG):]) is not None  # `> f`: the target is the next word
        else:
            out.append(t)
    return out


def strip_comments(command):
    """Drop `# ...` to the end of the line where `#` starts a word outside quotes, as the shell does.
    A `#` inside a word (`docs/a#b.md`) or inside quotes stays (shlex would cut the word and the rest of the line).
    Also tags each unquoted redirection operator at the start of a word (`>`, `2>`, `>>`, `<`, ...) with REDIR_TAG, so
    callers can tell it from a quoted '>' once the quotes are gone. `<<` (heredoc markers, here-strings) is left alone.
    A $ inside single quotes becomes _LITERAL_DOLLAR; commands() puts it back."""
    out, i, quote, n = [], 0, None, len(command)
    subst, boundary = 0, True  # open $( ... ) count; whether the next character starts a word
    while i < n:
        ch = command[i]
        was, boundary = boundary, False
        if quote:
            out.append(_LITERAL_DOLLAR if ch == "$" and quote == "'" else ch)
            if ch == "\\" and quote == '"' and i + 1 < n:
                out.append(command[i + 1])
                i += 1
            elif ch == quote:
                quote = None
        elif ch == "\\" and i + 1 < n:
            out.append(ch + command[i + 1])
            i += 1
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        elif not subst and command.startswith("<<", i):
            while i < n and command[i] == "<":  # heredoc marker or here-string: not a redirection to strip
                out.append("<")
                i += 1
            continue
        elif not subst and (ch in "<>" or was) and _REDIR_OP_RE.match(command, i):
            # An unquoted < or > always redirects, also inside a word (m.py>out); digits only at a word start (2>)
            op = _REDIR_OP_RE.match(command, i).group(0)
            out.append(("" if was else " ") + REDIR_TAG + op)
            i += len(op)
            boundary = command[i:i + 1] in (" ", "\t")
            continue
        elif ch == "#" and was:
            while i < n and command[i] != "\n":
                i += 1
            boundary = True
            continue
        elif ch == "$" and command[i + 1:i + 2] == "(":
            subst += 1
            out.append("$(")
            i += 1
        elif ch == "(" and subst:
            subst += 1  # a subshell inside $( ... ): its ) is not the one that ends the substitution
            out.append(ch)
            boundary = True
        elif ch == ")" and subst:
            subst -= 1  # closes a $( ... ): the word goes on, so a # right after it is not a comment
            out.append(ch)
        else:
            out.append(ch)
            # Not after ")": it may close $( ), <( ), >( ) or a case pattern, where # is mid-word or literal.
            # Keeping the rest of the line errs on seeing too much rather than too little
            boundary = ch in " \t\n;&|("
        i += 1
    return "".join(out)


def lex(command):
    """(tokens, heredoc bodies), or None when shlex cannot read the command (an unbalanced quote, say)."""
    command, docs = split_heredocs(command)
    command = command.replace("\\\n", " ")  # a trailing \ continues the line
    # Keep $(pwd) and the like one word (unquoted, shlex would split it at the parentheses); put back after lexing
    subs = []
    command = _SUBST_RE.sub(lambda m: subs.append(m.group(0)) or f"__SHELL_SUBST_{len(subs) - 1}__", command)
    try:
        # A newline also separates commands (newlines inside quotes are kept)
        lx = shlex.shlex(strip_comments(command), posix=True, punctuation_chars=";&|()\n")
        lx.commenters = ""  # comments were removed above, only where they start a word
        lx.whitespace = " \t\r"
        lx.whitespace_split = True
        return [_PH_RE.sub(lambda m: subs[int(m.group(1))], t) for t in lx], docs
    except ValueError:
        return None


def expand(text, env):
    """text with the variables in env (the ones the command assigned itself) filled in. Others, and \\$N, stay as written."""
    return re.sub(r"(?<!\\)\$(?:\{(\w+)\}|(\w+))", lambda m: env.get(m.group(1) or m.group(2), m.group(0)), text)


def _without(variables, names):
    return {k: v for k, v in variables.items() if k not in names}


def _written(c):
    """Names of the variables that one simple command sets, as an assignment or through a builtin."""
    env, rest, _ = unwrap(c)
    if not rest:
        return set(env)
    if rest[0] in ("for", "select"):
        words = rest[1:2]
    elif rest[0] == "printf":
        words = rest[2:3] if rest[1:2] == ["-v"] else []
    elif rest[0] in _SETTERS:
        words = rest[1:]
    elif rest[0] in _DECLARERS:
        words = [w for w in rest[1:] if "=" in w]
    elif rest[0] == "let":
        words = [a or b for a, b in _ARITH_SET_RE.findall(" ".join(rest[1:]))]
    else:
        words = rest[:1] if _APPEND_RE.match(rest[0]) else []
    return {m.group(0) for m in map(_NAME_RE.match, words) if m}


def _loop_writes(cmds):
    """Names set in a loop body; cmds starts at its `do`."""
    names, depth = set(), 0
    for c in cmds:
        if isinstance(c, list):
            depth += (c[:1] == ["do"]) - (c[:1] == ["done"])
            if not depth:
                break
            names |= _written(c)
    return names


def commands(command, exes, cwd=None, _depth=0, _vars=None):
    """Return the calls to the executables in `exes` (basenames) in a Bash command as
    [{"exe", "args", "env", "vars", "stdin", "docs", "cwd"}]. env is what the call runs with; vars is what its arguments
    are expanded with (without the assignments in front of the call itself: the shell expands the words first). Both hold
    each value as it was when it was assigned (`A=$N; N=6` leaves A alone). A variable whose value cannot be told is left
    out, so it stays as written: one set by a builtin such as read, in a pipeline or in arithmetic, or changed by the loop
    around the call. Still read wrongly: an assignment in a branch that does not run (`false && N=6`) is taken as run, and
    `"$((N++))"` in double quotes or >>= |= &= in (( )) leave the old value.

    Heredoc bodies are pulled out before lexing (so a ' or # in the body cannot break it). stdin is the index of the
    heredoc passed to that call with `<<`. cwd is the directory that it runs in (follows earlier `cd`s; None if unknown).
    Also looks through wrappers such as env, command and timeout, and inside `sh -c '...'`.
    A command that shlex cannot read yields nothing (lean towards not stopping, so symbols a PR body may contain don't misfire)."""
    lexed = lex(command)
    if lexed is None:
        return []
    toks, docs = lexed
    cmds, cur, piped = [], [], set()  # piped: indexes in cmds of the commands next to a |
    names = {*exes, *_SHELLS}
    arith, depth = None, 0  # where in cmds an open (( started, and how many of its "(" are open
    for t in toks:
        if t and set(t) <= set(";&|()\n"):
            if _PIPE_RE.search(t):
                piped |= {len(cmds), len(cmds) + 1}
            cmds.append(cur)
            cur = []
            left = depth - t.count(")")
            if arith is not None and left < 2:
                # (( ... )) is arithmetic; ((a); b) is a subshell in a subshell, and a quoted '((' is neither
                if left <= 0 and "))" in t and not any(os.path.basename(w) in names for x in cmds[arith:] for w in x):
                    cmds[arith:] = [["let", *x] if isinstance(x, list) else x for x in cmds[arith:]]
                arith = None
            depth = left + t.count("(")
            if arith is None and "((" in t:
                arith, depth = len(cmds), t.count("(")
            cmds += [p for p in t if p in "()"]  # a subshell opens and closes here
        else:
            cur.append(t)
    cmds.append(cur)
    out, exported = [], dict(_vars or {})  # exported: the variables the command set so far
    passed = set(exported)  # names that a child process gets
    dirs, saved = [], []  # the pushd stack; the state saved at each "(" and restored at its ")"
    loops, cases = [], []  # what each open loop sets; how many "(" were open at each `case`
    for i, c in enumerate(cmds):
        if c == "(":
            saved.append((cwd, list(dirs), dict(exported), set(passed)))
            continue
        if c == ")":
            if saved and cases[-1:] != [len(saved)]:  # the ) of a case pattern changes nothing
                cwd, dirs, exported, passed = saved.pop()
            continue
        raw = strip_redirections(c)
        c = [t.replace(_LITERAL_DOLLAR, "$") for t in raw]
        if c[:1] == ["do"]:  # the body may run again after its last line, or not at all
            loops.append(_loop_writes(cmds[i:]))
            exported = _without(exported, loops[-1])
        elif c[:1] == ["done"] and loops:
            exported = _without(exported, loops.pop())
        if c and c[0] == "cd":
            cwd = resolve_cd(_no_redirects(c[1:]), cwd)
            continue
        if c and c[0] == "pushd":
            a = _no_redirects(c[1:])
            plain = [x for x in a if not x.startswith(("-", "+"))]
            if plain and len(plain) == len(a):
                dirs.append(cwd)
                cwd = resolve_dir(plain[0], cwd)
            else:
                cwd = None  # pushd with no directory swaps the stack; +N rotates it: not followed
            continue
        if c and c[0] == "popd":
            cwd = dirs.pop() if dirs and not _no_redirects(c[1:]) else None
            continue
        if c and c[0] in _DECLARERS and i not in piped:
            for t in c[1:]:
                m = ASSIGN_RE.match(t)
                if m:
                    exported[m.group(1)] = expand(m.group(2), exported)
                elif "=" in t:  # N+=x, N[0]=x
                    exported = _without(exported, _written([c[0], t]))
                if c[0] == "export" or "-x" in c:
                    passed.add(m.group(1) if m else t)
            continue
        env, rest, chdir = unwrap(c)
        if rest[:1] == ["case"]:
            cases.append(len(saved))
        elif rest[:1] == ["esac"] and cases:
            cases.pop()
        elif rest[:1] == ["let"]:  # (( )) is no subshell, so what it sets is also gone from the state to restore
            saved = [(*state[:2], _without(state[2], _written(c)), state[3]) for state in saved]
        if rest or i in piped:
            exported = _without(exported, _written(c))  # not followed: what read, unset, N=6 | ... leave in it
        now = dict(exported)
        for k, v in env.items():
            now[k] = expand(v, now)
        here = cwd if chdir is None else resolve_dir(chdir, cwd)  # env -C <dir> runs it there (unknown: None)
        if chdir == _UNKNOWN_DIR and rest and os.path.basename(rest[0]) not in exes:
            # env options that could not be read for sure: the command is the next word naming a watched executable
            k = next((j for j, t in enumerate(rest) if os.path.basename(t) in exes), None)
            rest = rest[k:] if k is not None else rest
        if not rest:
            if i not in piped:
                exported = now  # a line with only `A=B` sets a shell variable
            continue
        env = now
        exe = os.path.basename(rest[0])
        k = next((j for j, a in enumerate(rest[1:], 1) if SHELL_C_RE.fullmatch(a)), None)
        if exe in _SHELLS and k and _depth < 3:
            k += 1 if rest[k + 1:k + 2] == ["--"] else 0  # sh -c -- '...'
            if k + 1 < len(rest):
                # "..." is expanded by this shell, '...' by the child, which has only the exported variables
                script = expand(raw[len(raw) - len(rest) + k + 1], exported).replace(_LITERAL_DOLLAR, "$")
                child = {n: v for n, v in now.items() if n in passed or n in os.environ}
                child.update({n: now[n] for n in unwrap(c)[0]})
                out += commands(script, exes, here, _depth + 1, child)
            continue
        if exe not in exes:
            continue
        stdin, args = None, []
        for a in rest[1:]:
            m = HEREDOC_MARK_RE.fullmatch(a)
            if m:
                stdin = int(m.group(1))
            else:
                args.append(a)
        out.append({"exe": exe, "args": args, "env": env, "vars": dict(exported), "stdin": stdin,
                    "docs": docs, "cwd": here})
    return out
