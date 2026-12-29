#!/usr/bin/env python3
"""REeX compiler, trial version: REeX -> C -> native code (via gcc).

Usage: reexc.py program.rx [-I name=folder]... [-o program] [-c]   (-c: write the C file only)

import "more" is the file more.rx in the same folder. After -I lib=folder, import "lib/more"
is more.rx in that folder. A file uses only what it declares or imports itself.

SPDX-License-Identifier: GPL-2.0-or-later
"""
import os
import re
import subprocess
import sys

PRIMS = {"int": "int32_t", "float": "double", "bool": "bool", "string": "const char *", "void": "void"}
KEYWORDS = {"class", "interface", "extends", "implements", "factory", "function", "let", "if",
            "else", "while", "return", "this", "super", "true", "false", "private", "import"}

# The byte buffer: the one built-in class. Name -> (parameters, return type).
BYTES_FACTORIES = {"create": [("size", "int")], "of": [("text", "string")]}
BYTES_METHODS = {"length": ([], "int"), "get": ([("at", "int")], "int"),
                 "set": ([("at", "int"), ("value", "int")], "void")}


class CompileError(Exception):
    pass


# ---------------------------------------------------------------- lexer

TOKEN = re.compile(r"""
    (?P<ws>[ \t\r]+) | (?P<nl>\n) | (?P<lc>//[^\n]*) | (?P<bc>/\*.*?\*/)
  | (?P<float>\d+\.\d+) | (?P<int>\d+) | (?P<str>"(?:[^"\\\n]|\\.)*")
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>==|!=|<=|>=|&&|\|\||[-+*/%<>=!(){}.,;:])
""", re.S | re.X)


class Line(int):
    """A line number that knows its file."""
    file = None


class Tok:
    def __init__(self, kind, text, line, fname):
        self.kind, self.text, self.line = kind, text, Line(line)
        self.line.file = fname

    def __repr__(self):
        return self.text


def lex(src, fname):
    toks, pos, line = [], 0, 1
    while pos < len(src):
        m = TOKEN.match(src, pos)
        if not m:
            raise CompileError(f"{fname}:{line}: unexpected character {src[pos]!r}")
        kind, text = m.lastgroup, m.group()
        if kind == "id" and text in KEYWORDS:
            kind = "kw"
        if kind in ("int", "float", "str", "id", "kw", "op"):
            toks.append(Tok(kind, text, line, fname))
        line += text.count("\n")
        pos = m.end()
    toks.append(Tok("eof", "end of file", line, fname))
    return toks


# ---------------------------------------------------------------- parser (to plain dicts/tuples)

class Parser:
    def __init__(self, toks, fname):
        self.t, self.i, self.fname = toks, 0, fname

    def err(self, msg, tok=None):
        tok = tok or self.peek()
        raise CompileError(f"{self.fname}:{tok.line}: {msg}")

    def peek(self, k=0):
        return self.t[self.i + k]

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def at(self, text):
        return self.peek().text == text and self.peek().kind in ("op", "kw")

    def accept(self, text):
        if self.at(text):
            return self.next()
        return None

    def expect(self, text):
        if not self.at(text):
            self.err(f"expected '{text}' but found '{self.peek().text}'")
        return self.next()

    def ident(self):
        tok = self.next()
        if tok.kind != "id":
            self.err(f"expected a name but found '{tok.text}'", tok)
        return tok.text

    def type(self):
        tok = self.next()
        if tok.kind != "id":
            self.err(f"expected a type but found '{tok.text}'", tok)
        return tok.text

    def imports(self):
        found = []
        while self.accept("import"):
            tok = self.next()
            if tok.kind != "str":
                self.err(f"expected a file in quotes but found '{tok.text}'", tok)
            found.append((tok.line, tok.text[1:-1]))
        return found

    def program(self):
        decls = []
        while self.peek().kind != "eof":
            if self.at("class"):
                decls.append(self.class_decl())
            elif self.at("interface"):
                decls.append(self.interface_decl())
            elif self.at("function"):
                decls.append(self.function_decl())
            else:
                self.err(f"expected class, interface or function but found '{self.peek().text}'")
        return decls

    def params(self):
        self.expect("(")
        ps = []
        if not self.at(")"):
            while True:
                name = self.ident()
                self.expect(":")
                ps.append((name, self.type()))
                if not self.accept(","):
                    break
        self.expect(")")
        return ps

    def interface_decl(self):
        line = self.expect("interface").line
        name = self.ident()
        self.expect("{")
        methods = []
        while not self.accept("}"):
            mline = self.peek().line
            mname = self.ident()
            ps = self.params()
            self.expect(":")
            methods.append({"name": mname, "params": ps, "ret": self.type(), "line": mline})
            self.expect(";")
        return {"kind": "interface", "name": name, "methods": methods, "line": line}

    def class_decl(self):
        line = self.expect("class").line
        name = self.ident()
        parent = self.ident() if self.accept("extends") else None
        impls = []
        if self.accept("implements"):
            impls.append(self.ident())
            while self.accept(","):
                impls.append(self.ident())
        self.expect("{")
        fields, methods, factories = [], [], []
        while not self.accept("}"):
            mline = self.peek().line
            if self.accept("factory"):
                fname = self.ident()
                factories.append({"name": fname, "params": self.params(), "body": self.block(), "line": mline})
                continue
            self.accept("private")  # fields are always private; the word is allowed
            mname = self.ident()
            if self.at("("):
                ps = self.params()
                self.expect(":")
                ret = self.type()
                methods.append({"name": mname, "params": ps, "ret": ret, "body": self.block(), "line": mline})
            else:
                self.expect(":")
                fields.append({"name": mname, "type": self.type(), "line": mline})
                self.expect(";")
        return {"kind": "class", "name": name, "parent": parent, "impls": impls, "fields": fields,
                "methods": methods, "factories": factories, "line": line}

    def function_decl(self):
        line = self.expect("function").line
        name = self.ident()
        ps = self.params()
        self.expect(":")
        ret = self.type()
        return {"kind": "function", "name": name, "params": ps, "ret": ret, "body": self.block(), "line": line}

    def block(self):
        self.expect("{")
        stmts = []
        while not self.accept("}"):
            stmts.append(self.stmt())
        return stmts

    def stmt(self):
        line = self.peek().line
        if self.accept("let"):
            name = self.ident()
            typ = self.type() if self.accept(":") else None
            self.expect("=")
            e = self.expr()
            self.expect(";")
            return ("let", line, name, typ, e)
        if self.accept("if"):
            self.expect("(")
            cond = self.expr()
            self.expect(")")
            then = self.block()
            other = None
            if self.accept("else"):
                other = [self.stmt()] if self.at("if") else self.block()
            return ("if", line, cond, then, other)
        if self.accept("while"):
            self.expect("(")
            cond = self.expr()
            self.expect(")")
            return ("while", line, cond, self.block())
        if self.accept("return"):
            e = None if self.at(";") else self.expr()
            self.expect(";")
            return ("return", line, e)
        e = self.expr()
        if self.accept("="):
            value = self.expr()
            self.expect(";")
            return ("assign", line, e, value)
        self.expect(";")
        return ("expr", line, e)

    BINARY = [["||"], ["&&"], ["==", "!="], ["<", "<=", ">", ">="], ["+", "-"], ["*", "/", "%"]]

    def expr(self, level=0):
        if level == len(self.BINARY):
            return self.unary()
        left = self.expr(level + 1)
        while self.peek().kind == "op" and self.peek().text in self.BINARY[level]:
            op = self.next()
            left = ("bin", op.line, op.text, left, self.expr(level + 1))
        return left

    def unary(self):
        if self.peek().kind == "op" and self.peek().text in ("-", "!"):
            op = self.next()
            return ("un", op.line, op.text, self.unary())
        return self.postfix()

    def args(self):
        self.expect("(")
        args = []
        if not self.at(")"):
            args.append(self.expr())
            while self.accept(","):
                args.append(self.expr())
        self.expect(")")
        return args

    def postfix(self):
        tok = self.next()
        line = tok.line
        if tok.kind == "int":
            e = ("int", line, tok.text)
        elif tok.kind == "float":
            e = ("float", line, tok.text)
        elif tok.kind == "str":
            e = ("str", line, tok.text)
        elif tok.text in ("true", "false"):
            e = ("bool", line, tok.text)
        elif tok.text == "this":
            e = ("this", line)
        elif tok.text == "super":
            self.expect(".")
            name = self.ident()
            return ("super", line, name, self.args())
        elif tok.kind == "id":
            e = ("call", line, tok.text, self.args()) if self.at("(") else ("name", line, tok.text)
        elif tok.text == "(":
            e = self.expr()
            self.expect(")")
        else:
            self.err(f"unexpected '{tok.text}'", tok)
        while self.accept("."):
            name = self.ident()
            if self.at("("):
                e = ("mcall", self.peek().line, e, name, self.args())
            else:
                e = ("field", line, e, name)
        return e


# ---------------------------------------------------------------- imports

class Files:
    """A program's files: the first one, and all that are imported, each read once."""

    def __init__(self, first, folders):
        self.folders = folders
        self.names = {}    # real path -> the name used in messages
        self.imported = {}  # name -> the names of the files it imports itself
        self.toks = {}
        self.decls = []
        try:
            self.read(first)
        except OSError as e:
            raise CompileError(f"{first}: {e.strerror}")
        self.home = {d["name"]: d["line"].file for d in self.decls}
        functions = {d["name"] for d in self.decls if d["kind"] == "function"}
        for name, toks in self.toks.items():
            for before, tok in zip([None] + toks, toks):
                if tok.kind == "id" and tok.text not in functions and not (before and before.text == "."):
                    self.check(tok.text, tok.line)

    def read(self, name):
        real = os.path.realpath(name)
        if real in self.names:
            return self.names[real]
        self.names[real] = name
        with open(name, encoding="utf-8") as f:
            toks = lex(f.read(), name)
        self.toks[name] = toks
        self.imported[name] = set()
        parser = Parser(toks, name)
        for line, wanted in parser.imports():
            self.imported[name].add(self.read(self.find(name, line, wanted)))
        self.decls += parser.program()
        return name

    def find(self, name, line, wanted):
        if wanted.endswith(".rx"):
            raise CompileError(f"{name}:{line}: an import is written without .rx")
        first, _, rest = wanted.partition("/")
        if rest and first in self.folders:
            path = os.path.join(self.folders[first], rest)
        else:
            path = os.path.join(os.path.dirname(name), wanted)
        path = os.path.normpath(path + ".rx")
        if not os.path.isfile(path):
            raise CompileError(f"{name}:{line}: there is no file {path}")
        return path

    def check(self, name, line):
        home = self.home.get(name)
        if home and home != line.file and home not in self.imported[line.file]:
            raise CompileError(f"{line.file}:{line}: '{name}' is in {home}, which is not imported")


# ---------------------------------------------------------------- checker + C generator

class Gen:
    def __init__(self, files, fname):
        self.files, decls = files, files.decls
        self.fname = fname
        self.classes, self.ifaces, self.funcs = {}, {}, {}
        for d in decls:
            table = {"class": self.classes, "interface": self.ifaces, "function": self.funcs}[d["kind"]]
            if d["name"] in self.classes or d["name"] in self.ifaces or d["name"] in self.funcs or d["name"] in PRIMS \
                    or d["name"] in ("Bytes", "platform"):
                self.err(d["line"], f"'{d['name']}' is declared twice")
            table[d["name"]] = d
        self.tmp = 0
        self.out = []

    def err(self, line, msg):
        raise CompileError(f"{getattr(line, 'file', self.fname)}:{line}: {msg}")

    def where(self, line, what=""):
        return f'"{os.path.basename(getattr(line, 'file', self.fname))}:{line}{" " + what if what else ""}"'

    # -- types

    def is_obj(self, t):
        return t in self.classes or t in self.ifaces or t == "Bytes"

    def ctype(self, t):
        return PRIMS[t] if t in PRIMS else "reex_obj *"

    def check_type(self, t, line, void_ok=False):
        if t == "void" and not void_ok:
            self.err(line, "'void' is only allowed as a return type")
        if t not in PRIMS and not self.is_obj(t):
            self.err(line, f"unknown type '{t}'")

    def ancestors(self, c):
        while c:
            yield c
            c = self.classes[c]["parent"]

    def implements(self, c, i):
        return any(i in self.classes[a]["impls"] for a in self.ancestors(c))

    def assignable(self, src, dst):
        if src == dst or (src == "int" and dst == "float"):
            return True
        if src in self.classes:
            return dst in self.ancestors(src) or (dst in self.ifaces and self.implements(src, dst))
        return False

    def need(self, src, dst, line, what):
        if not self.assignable(src, dst):
            self.err(line, f"{what}: expected {dst} but got {src}")

    # -- methods

    def find_method(self, t, name):
        """Method declaration visible on type t, and the class that implements it."""
        if t in self.ifaces:
            for m in self.ifaces[t]["methods"]:
                if m["name"] == name:
                    return m, None
            return None, None
        for c in self.ancestors(t):
            for m in self.classes[c]["methods"]:
                if m["name"] == name:
                    return m, c
        return None, None

    def find_factory(self, c, name):
        for a in self.ancestors(c):
            for f in self.classes[a]["factories"]:
                if f["name"] == name:
                    return f, a
        return None, None

    def has_factories(self, c):
        return any(self.classes[a]["factories"] for a in self.ancestors(c))

    def check_declarations(self):
        sigs = {}  # one signature per method name in the whole program (trial rule)
        for c in self.classes.values():
            if c["parent"]:
                if c["parent"] not in self.classes:
                    self.err(c["line"], f"unknown class '{c['parent']}'")
                seen, a = set(), c["name"]
                while a:
                    if a in seen:
                        self.err(c["line"], f"class '{c['name']}' builds on itself")
                    seen.add(a)
                    a = self.classes[a]["parent"]
            for i in c["impls"]:
                if i not in self.ifaces:
                    self.err(c["line"], f"unknown interface '{i}'")
            names = set()
            for f in c["fields"]:
                self.check_type(f["type"], f["line"])
                if f["name"] in names:
                    self.err(f["line"], f"field '{f['name']}' is declared twice")
                names.add(f["name"])
            for m in c["methods"] + c["factories"]:
                for _, t in m["params"]:
                    self.check_type(t, m["line"])
        all_methods = [m for c in self.classes.values() for m in c["methods"]] + \
                      [m for i in self.ifaces.values() for m in i["methods"]]
        for m in all_methods:
            self.check_type(m["ret"], m["line"], void_ok=True)
            for _, t in m["params"]:
                self.check_type(t, m["line"])
            sig = ([t for _, t in m["params"]], m["ret"])
            if m["name"] in sigs and sigs[m["name"]] != sig:
                self.err(m["line"], f"method '{m['name']}' must have the same parameters and return type "
                                    f"everywhere in the program (trial rule)")
            sigs[m["name"]] = sig
        self.selectors = {name: i for i, name in enumerate(sorted(sigs))}
        for c in self.classes.values():
            for i in c["impls"]:
                for m in self.ifaces[i]["methods"]:
                    if self.find_method(c["name"], m["name"])[0] is None:
                        self.err(c["line"], f"class '{c['name']}' implements '{i}' but has no method '{m['name']}'")
        for f in self.funcs.values():
            self.check_type(f["ret"], f["line"], void_ok=True)
            for _, t in f["params"]:
                self.check_type(t, f["line"])
        if "main" not in self.funcs or self.funcs["main"]["params"] or self.funcs["main"]["ret"] != "void":
            self.err(1, "the program needs 'function main(): void'")

    # -- expressions: each returns (C code, type, owned)
    # An object expression is "owned" when it holds its own reference (calls and factories),
    # "borrowed" when it reads a variable or field. Owned values must be stored or released.

    def new_tmp(self):
        self.tmp += 1
        return f"_t{self.tmp}"

    def lookup(self, name, line):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        self.err(line, f"unknown name '{name}'")

    def hold(self, code, typ, owned):
        """Code that stores an object value in a fresh owned temporary."""
        t = self.new_tmp()
        return t, f"reex_obj *{t} = {code if owned else f'reex_retain({code})'}; "

    def call_args(self, args, params, line, what):
        if len(args) != len(params):
            self.err(line, f"{what} takes {len(params)} arguments but got {len(args)}")
        pre, names, post = "", [], ""
        for a, (_, pt) in zip(args, params):
            code, t, owned = self.expr(a)
            self.need(t, pt, line, f"argument of {what}")
            if self.is_obj(t):
                tmp, p = self.hold(code, t, owned)
                pre += p
                post += f"reex_release({tmp}); "
                names.append(tmp)
            else:
                names.append(f"({code})")
        return pre, names, post

    def wrap_call(self, pre, call, post, ret):
        if ret == "void":
            return f"({{ {pre}{call}; {post}}})"
        r = self.new_tmp()
        return f"({{ {pre}{self.ctype(ret)} {r} = {call}; {post}{r}; }})"

    def expr(self, e):
        k, line = e[0], e[1]
        if k == "int":
            return e[2], "int", False
        if k == "float":
            return e[2], "float", False
        if k == "str":
            return e[2], "string", False
        if k == "bool":
            return e[2], "bool", False
        if k == "this":
            if not self.cls:
                self.err(line, "'this' is only allowed inside a class")
            return "self", self.cls, False
        if k == "name":
            if e[2] in self.classes:
                self.err(line, f"use a factory to create a {e[2]}, for example {e[2]}.create()")
            cname, t = self.lookup(e[2], line)
            return cname, t, False
        if k == "field":
            obj, name = e[2], e[3]
            if obj[0] == "name" and obj[2] in self.classes:
                self.err(line, f"'{obj[2]}.{name}' needs arguments: factories are called like {obj[2]}.{name}()")
            if obj[0] != "this":
                self.err(line, f"field '{name}' is private: only 'this.{name}' is allowed, inside its own class")
            for f in self.classes[self.cls]["fields"]:
                if f["name"] == name:
                    return f"((reexs_{self.cls} *)self)->f_{name}", f["type"], False
            self.err(line, f"class '{self.cls}' has no field '{name}' (fields of other classes are private)")
        if k == "un":
            code, t, _ = self.expr(e[3])
            if e[2] == "!":
                self.need(t, "bool", line, "'!'")
                return f"(!{code})", "bool", False
            if t not in ("int", "float"):
                self.err(line, f"'-' needs a number but got {t}")
            return f"(-{code})", t, False
        if k == "bin":
            return self.binary(e)
        if k == "call":
            name = e[2]
            if name == "print":
                if len(e[3]) != 1:
                    self.err(line, "print takes 1 argument")
                code, t, owned = self.expr(e[3][0])
                if t == "void":
                    self.err(line, "print needs a value")
                if self.is_obj(t):
                    tmp, p = self.hold(code, t, owned)
                    return f"({{ {p}reex_print_obj({tmp}); reex_release({tmp}); }})", "void", False
                return f"reex_print_{t}({code})", "void", False
            if name == "platform":
                return self.platform_call(line, e[3])
            if name not in self.funcs:
                self.err(line, f"unknown function '{name}'")
            self.files.check(name, line)
            f = self.funcs[name]
            pre, names, post = self.call_args(e[3], f["params"], line, f"function '{name}'")
            call = f"reexf_{name}({', '.join(names)})"
            return self.wrap_call(pre, call, post, f["ret"]), f["ret"], self.is_obj(f["ret"])
        if k == "mcall":
            return self.method_call(e)
        if k == "super":
            return self.super_call(e)
        self.err(line, "unsupported expression")

    def binary(self, e):
        _, line, op, a, b = e
        ca, ta, oa = self.expr(a)
        cb, tb, ob = self.expr(b)
        if op in ("&&", "||"):
            self.need(ta, "bool", line, f"'{op}'")
            self.need(tb, "bool", line, f"'{op}'")
            return f"({ca} {op} {cb})", "bool", False
        if op in ("==", "!="):
            if self.is_obj(ta) or self.is_obj(tb):
                if not (self.is_obj(ta) and self.is_obj(tb)):
                    self.err(line, f"cannot compare {ta} with {tb}")
                x, px = self.hold(ca, ta, oa)
                y, py = self.hold(cb, tb, ob)
                r = self.new_tmp()
                return (f"({{ {px}{py}bool {r} = {x} {op} {y}; reex_release({x}); reex_release({y}); {r}; }})",
                        "bool", False)
            if not (ta == tb or {ta, tb} == {"int", "float"}) or ta == "void":
                self.err(line, f"cannot compare {ta} with {tb}")
            return f"({ca} {op} {cb})", "bool", False
        if ta not in ("int", "float") or tb not in ("int", "float"):
            self.err(line, f"'{op}' needs numbers but got {ta} and {tb}")
        t = "float" if "float" in (ta, tb) else "int"
        if op in ("<", "<=", ">", ">="):
            return f"({ca} {op} {cb})", "bool", False
        if t == "int" and op in ("/", "%"):
            fn = "reex_div" if op == "/" else "reex_mod"
            return f"{fn}({ca}, {cb}, {self.where(line)})", "int", False
        if op == "%":
            self.err(line, "'%' needs whole numbers")
        return f"({ca} {op} {cb})", t, False

    def platform_call(self, line, args):
        """platform("name", ...): calls a platform function with ints and byte buffers; returns an int."""
        if not args or args[0][0] != "str" or not re.fullmatch(r'"[A-Za-z_]\w*"', args[0][2]):
            self.err(line, "platform needs the function's name as its first argument, for example platform(\"close\", file)")
        name = args[0][2][1:-1]
        pre, names, post = "", [], ""
        for a in args[1:]:
            code, t, owned = self.expr(a)
            if t == "Bytes":
                tmp, p = self.hold(code, t, owned)
                pre += p
                post += f"reex_release({tmp}); "
                names.append(f"(void *)reex_bytes_data({tmp}, {self.where(line, name)})")
            elif t == "int":
                names.append(f"({code})")
            else:
                self.err(line, f"platform takes only int and Bytes but got {t}")
        return self.wrap_call(pre, f"(int32_t){name}({', '.join(names)})", post, "int"), "int", False

    def bytes_call(self, line, obj, name, args):
        if obj == ("name", obj[1], "Bytes"):
            if name not in BYTES_FACTORIES:
                self.err(line, f"class 'Bytes' has no factory '{name}'")
            pre, names, post = self.call_args(args, BYTES_FACTORIES[name], line, f"factory 'Bytes.{name}'")
            call = f"reex_bytes_{name}({', '.join(names + [self.where(line, 'Bytes.' + name)])})"
            return self.wrap_call(pre, call, post, "Bytes"), "Bytes", True
        if name not in BYTES_METHODS:
            self.err(line, f"'Bytes' has no method '{name}'")
        params, ret = BYTES_METHODS[name]
        code, t, owned = self.expr(obj)
        recv, p = self.hold(code, t, owned)
        pre, names, post = self.call_args(args, params, line, f"method '{name}'")
        call = f"reex_bytes_{name}({', '.join([recv] + names + [self.where(line, 'Bytes.' + name)])})"
        return self.wrap_call(p + pre, call, post + f"reex_release({recv}); ", ret), ret, False

    def method_call(self, e):
        _, line, obj, name, args = e
        if obj[0] == "name" and obj[2] == "Bytes":
            return self.bytes_call(line, obj, name, args)
        if obj[0] == "name" and obj[2] in self.classes:  # factory: Class.create(...)
            cname = obj[2]
            f, decl = self.find_factory(cname, name)
            if f is None:
                if name == "create" and not self.has_factories(cname) and not args:
                    return f"reexn_{cname}_create()", cname, True
                self.err(line, f"class '{cname}' has no factory '{name}'")
            pre, names, post = self.call_args(args, f["params"], line, f"factory '{cname}.{name}'")
            return self.wrap_call(pre, f"reexn_{cname}_{name}({', '.join(names)})", post, cname), cname, True
        code, t, owned = self.expr(obj)
        if not self.is_obj(t):
            self.err(line, f"'{name}' called on {t}, which is not an object")
        if t == "Bytes":
            return self.bytes_call(line, obj, name, args)
        m, _ = self.find_method(t, name)
        if m is None:
            self.err(line, f"'{t}' has no method '{name}'")
        recv, p = self.hold(code, t, owned)
        pre, names, post = self.call_args(args, m["params"], line, f"method '{name}'")
        ptypes = ", ".join(["reex_obj *"] + [self.ctype(pt) for _, pt in m["params"]])
        fp = f"({self.ctype(m['ret'])} (*)({ptypes}))"
        call = (f"({fp}reex_check({recv}, {self.where(line, t + '.' + name)})->cls->vt[{self.selectors[name]}])"
                f"({', '.join([recv] + names)})")
        return self.wrap_call(p + pre, call, post + f"reex_release({recv}); ", m["ret"]), m["ret"], self.is_obj(m["ret"])

    def super_call(self, e):
        _, line, name, args = e
        if not self.cls:
            self.err(line, "'super' is only allowed inside a class")
        parent = self.classes[self.cls]["parent"]
        if not parent:
            self.err(line, f"class '{self.cls}' builds on no other class")
        if self.in_factory:
            f, decl = self.find_factory(parent, name)
            if f is None:
                self.err(line, f"class '{parent}' has no factory '{name}'")
            pre, names, post = self.call_args(args, f["params"], line, f"factory '{parent}.{name}'")
            return self.wrap_call(pre, f"reexi_{decl}_{name}({', '.join(['self'] + names)})", post, "void"), "void", False
        m, impl = self.find_method(parent, name)
        if m is None:
            self.err(line, f"class '{parent}' has no method '{name}'")
        pre, names, post = self.call_args(args, m["params"], line, f"method '{name}'")
        call = f"reexm_{impl}_{name}({', '.join(['self'] + names)})"
        return self.wrap_call(pre, call, post, m["ret"]), m["ret"], self.is_obj(m["ret"])

    # -- statements

    def emit(self, s):
        self.out.append("    " * self.depth + s)

    def release_scope(self, scope):
        for cname, t in reversed(list(scope.values())):
            if self.is_obj(t):
                self.emit(f"reex_release({cname});")

    def block(self, stmts, new_scope=True):
        if new_scope:
            self.scopes.append({})
        for s in stmts:
            self.stmt(s)
        if new_scope:
            self.release_scope(self.scopes.pop())

    def store(self, target, code, t, owned):
        """Assign an object to a variable or field: keep the new value, release the old one."""
        n = self.new_tmp()
        self.emit(f"{{ reex_obj *{n} = {code if owned else f'reex_retain({code})'}; "
                  f"reex_release({target}); {target} = {n}; }}")

    def stmt(self, s):
        k, line = s[0], s[1]
        if k == "let":
            _, _, name, typ, e = s
            code, t, owned = self.expr(e)
            if t == "void":
                self.err(line, "a let needs a value")
            if typ:
                self.check_type(typ, line)
                self.need(t, typ, line, f"let {name}")
                t = typ
            if any(name in sc for sc in self.scopes):
                self.err(line, f"'{name}' is already declared")
            self.var += 1
            cname = f"v{self.var}_{name}"
            if self.is_obj(t):
                self.emit(f"reex_obj *{cname} = {code if owned else f'reex_retain({code})'};")
            else:
                self.emit(f"{self.ctype(t)} {cname} = {code};")
            self.scopes[-1][name] = (cname, t)
        elif k == "assign":
            _, _, target, e = s
            if target[0] == "name":
                cname, tt = self.lookup(target[2], line)
            elif target[0] == "field":
                cname, tt, _ = self.expr(target)
            else:
                self.err(line, "only a variable or 'this.field' can be assigned to")
            code, t, owned = self.expr(e)
            self.need(t, tt, line, "assignment")
            if self.is_obj(tt):
                self.store(cname, code, t, owned)
            else:
                self.emit(f"{cname} = {code};")
        elif k == "expr":
            code, t, owned = self.expr(s[2])
            self.emit(f"reex_release({code});" if self.is_obj(t) and owned else f"{code};")
        elif k == "if":
            _, _, cond, then, other = s
            code, t, _ = self.expr(cond)
            self.need(t, "bool", line, "if condition")
            self.emit(f"if ({code}) {{")
            self.depth += 1
            self.block(then)
            self.depth -= 1
            if other is not None:
                self.emit("} else {")
                self.depth += 1
                self.block(other)
                self.depth -= 1
            self.emit("}")
        elif k == "while":
            _, _, cond, body = s
            code, t, _ = self.expr(cond)
            self.need(t, "bool", line, "while condition")
            self.emit(f"while ({code}) {{")
            self.depth += 1
            self.block(body)
            self.depth -= 1
            self.emit("}")
        elif k == "return":
            e = s[2]
            if self.in_factory:
                self.err(line, "a factory has no return; it fills in 'this'")
            if e is None:
                if self.ret != "void":
                    self.err(line, f"return needs a {self.ret} value")
                for sc in reversed(self.scopes):
                    self.release_scope(sc)
                self.emit("return;")
                return
            if self.ret == "void":
                self.err(line, "this returns nothing")
            code, t, owned = self.expr(e)
            self.need(t, self.ret, line, "return")
            r = self.new_tmp()
            if self.is_obj(self.ret):
                self.emit(f"reex_obj *{r} = {code if owned else f'reex_retain({code})'};")
            else:
                self.emit(f"{self.ctype(self.ret)} {r} = {code};")
            for sc in reversed(self.scopes):
                self.release_scope(sc)
            self.emit(f"return {r};")

    def body(self, header, params, stmts, ret, cls=None, in_factory=False):
        self.cls, self.ret, self.in_factory, self.var, self.depth = cls, ret, in_factory, 0, 1
        scope = {}
        for name, t in params:
            if name in scope:
                self.err(1, f"parameter '{name}' is declared twice")
            scope[name] = (f"p_{name}", t)
        self.scopes = [scope]
        self.out.append(header + " {")
        for name, t in params:  # a parameter holds its own reference while the call runs
            if self.is_obj(t):
                self.emit(f"reex_retain(p_{name});")
        self.block(stmts, new_scope=False)
        self.release_scope(self.scopes.pop())
        if ret != "void":
            self.emit(f'reex_fatal("missing return", "{cls + "." if cls else ""}{header.split("(")[0].split()[-1]}");')
        self.out.append("}")
        self.out.append("")

    @staticmethod
    def plist(params, ctype, first=None):
        ps = ([first] if first else []) + [f"{ctype(t)}p_{n}" if ctype(t).endswith("*") else f"{ctype(t)} p_{n}"
                                           for n, t in params]
        return ", ".join(ps) or "void"

    def generate(self):
        self.check_declarations()
        ct = self.ctype
        o = self.out
        o.append("/* Generated by reexc from " + os.path.basename(self.fname) + ". Do not edit. */")
        o.append('#include "reex.h"')
        o.append("")
        order = []  # classes, parents first

        def visit(c):
            if c not in order:
                if self.classes[c]["parent"]:
                    visit(self.classes[c]["parent"])
                order.append(c)
        for c in self.classes:
            visit(c)
        for c in order:
            cd = self.classes[c]
            base = f"reexs_{cd['parent']} base;" if cd["parent"] else "reex_obj hdr;"
            fields = " ".join(f"{ct(f['type'])} f_{f['name']};".replace("* f_", "*f_") for f in cd["fields"])
            o.append(f"typedef struct reexs_{c} {{ {base} {fields} }} reexs_{c};")
        o.append("")
        # prototypes
        for f in self.funcs.values():
            o.append(f"static {ct(f['ret'])} reexf_{f['name']}({self.plist(f['params'], ct)});")
        for c in order:
            cd = self.classes[c]
            o.append(f"static const reex_class reexc_{c};")
            for m in cd["methods"]:
                o.append(f"static {ct(m['ret'])} reexm_{c}_{m['name']}({self.plist(m['params'], ct, 'reex_obj *self')});")
            for f in cd["factories"]:
                o.append(f"static void reexi_{c}_{f['name']}({self.plist(f['params'], ct, 'reex_obj *self')});")
        o.append("")
        # classes: drop function, method table, class info, factories
        nsel = len(self.selectors)
        for c in order:
            cd = self.classes[c]
            objfields = [f for f in cd["fields"] if self.is_obj(f["type"])]
            drop = "NULL"
            if objfields:
                drop = f"reexd_{c}"
                o.append(f"static void reexd_{c}(reex_obj *self) {{ " +
                         " ".join(f"reex_release(((reexs_{c} *)self)->f_{f['name']});" for f in objfields) + " }")
            slots = []
            for name, idx in sorted(self.selectors.items(), key=lambda x: x[1]):
                m, impl = self.find_method(c, name)
                if m is not None:
                    slots.append(f"[{idx}] = (reex_fn)reexm_{impl}_{name}")
            o.append(f"static const reex_fn reexv_{c}[{nsel + 1}] = {{ {', '.join(slots)} }};")
            parent = f"&reexc_{cd['parent']}" if cd["parent"] else "NULL"
            o.append(f'static const reex_class reexc_{c} = {{ "{c}", {parent}, sizeof(reexs_{c}), {drop}, reexv_{c} }};')
            facts = {}
            for a in self.ancestors(c):
                for f in self.classes[a]["factories"]:
                    facts.setdefault(f["name"], (f, a))
            if not facts:
                o.append(f"static reex_obj *reexn_{c}_create(void) {{ "
                         f"return reex_new(&reexc_{c}, \"{c}.create\"); }}")
            for name, (f, a) in facts.items():
                args = ", ".join(["o"] + [f"p_{n}" for n, _ in f["params"]])
                o.append(f"static reex_obj *reexn_{c}_{name}({self.plist(f['params'], ct)}) {{ "
                         f"reex_obj *o = reex_new(&reexc_{c}, \"{c}.{name}\"); reexi_{a}_{name}({args}); return o; }}")
            o.append("")
        # bodies
        for c in order:
            cd = self.classes[c]
            for m in cd["methods"]:
                self.body(f"static {ct(m['ret'])} reexm_{c}_{m['name']}({self.plist(m['params'], ct, 'reex_obj *self')})",
                          m["params"], m["body"], m["ret"], cls=c)
            for f in cd["factories"]:
                self.body(f"static void reexi_{c}_{f['name']}({self.plist(f['params'], ct, 'reex_obj *self')})",
                          f["params"], f["body"], "void", cls=c, in_factory=True)
        for f in self.funcs.values():
            self.body(f"static {ct(f['ret'])} reexf_{f['name']}({self.plist(f['params'], ct)})",
                      f["params"], f["body"], f["ret"])
        o.append("int main(void) { reex_init(); reexf_main(); reex_exit(); return 0; }")
        return "\n".join(o) + "\n"


def main(argv):
    args = [a for i, a in enumerate(argv) if i and not a.startswith("-") and argv[i - 1] not in ("-o", "-I")]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    src = args[0]
    out = argv[argv.index("-o") + 1] if "-o" in argv else os.path.splitext(src)[0]
    try:
        folders = {}
        for i, a in enumerate(argv[:-1]):
            if a == "-I":
                name, equal, folder = argv[i + 1].partition("=")
                if not name or not equal:
                    raise CompileError(f"-I needs name=folder but found '{argv[i + 1]}'")
                folders[name] = folder
        c = Gen(Files(src, folders), src).generate()
    except CompileError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    cfile = out + ".c"
    with open(cfile, "w") as f:
        f.write(c)
    if "-c" in argv:
        return 0
    runtime = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runtime")
    return subprocess.call(["gcc", "-std=gnu11", "-O2", "-Wall", "-Wno-unused-function",
                            "-I", runtime, cfile, "-o", out])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
