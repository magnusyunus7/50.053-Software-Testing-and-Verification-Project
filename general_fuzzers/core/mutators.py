import sys, re, tempfile, importlib.util, subprocess, atexit, shutil, os
from pathlib import Path
import antlr4
from antlr4 import CommonTokenStream, InputStream, Token
from antlr4.tree.Tree import TerminalNodeImpl
import random, copy, json
import pyradamsa


# ==============================================================================
# SmartMutator
# Type-aware, flag-driven mutator for IPv4, IPv6, CIDR, and JSON.
# Used as the default mutator for all four targets.
#
# Flags (passed as integer or "all"):
#   1 -> bit/byte flip        (dumb baseline, works on any input)
#   2 -> boundary/edge case   (out-of-range values, empty, max)
#   3 -> structure break      (malformed format, missing parts)
#   4 -> type confusion       (swap type entirely, e.g. null, wrong format)
#  "all" -> pick one randomly each call (default)
# ==============================================================================

class SmartMutator:

    # --- Boundary constants used across mutators ---
    INT_BOUNDARIES   = [0, 1, -1, 255, 256, -256, 65535, 2**31 - 1, -2**31, 2**63 - 1]
    FLOAT_BOUNDARIES = [0.0, -0.0, 1e308, -1e308, float('inf'), float('-inf')]
    STR_BOUNDARIES   = ["", "A" * 1000, "\x00", "\xff", "\u0000", "null", "true", "false"]

    def __init__(self, flag="all", seed=None):
        """
        flag: int (1-4) or "all" (default). Controls mutation strategy.
        seed: optional int for reproducibility.
        """
        self.flag = flag
        self.rng  = random.Random(seed)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def mutate(self, item: bytes | str) -> bytes:
        """
        Main entry point. Accepts bytes or str, returns bytes (same as
        Radamsa/AntlrMutator so it drops in without changing fuzzer.py).
        """
        if isinstance(item, bytes):
            text = item.decode("utf-8", errors="replace")
        else:
            text = item

        detected = self._detect_type(text)
        # print(f"  [detect] '{text[:30]}' -> {detected}")
        flag     = self._resolve_flag()

        if detected == "ipv4":
            result = self._mutate_ipv4(text, flag)
        elif detected == "ipv6":
            result = self._mutate_ipv6(text, flag)
        elif detected == "cidr":
            result = self._mutate_cidr(text, flag)
        elif detected == "json":
            result = self._mutate_json(text, flag)
        else:
            # Unknown type — fall back to bit/byte flip (flag 1 behaviour)
            result = self._bit_byte_flip(text)

        if isinstance(result, str):
            result = result.encode("utf-8", errors="replace")
        return result

    # ------------------------------------------------------------------
    # Type detector
    # ------------------------------------------------------------------

    def _detect_type(self, text: str) -> str:
        """
        Detect input type via regex pattern matching.
        Order matters: CIDR before IPv4 since CIDR contains an IPv4.
        """
        text = text.strip()

        CIDR_RE = re.compile(r'^(\d{1,3}\.){3}\d{1,3}/\d+$')
        IPV4_RE = re.compile(r'^(\d{1,3}\.){3}\d{1,3}$')
        IPV6_RE = re.compile(
            r'^('
            r'([0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}'
            r'|([0-9a-fA-F]{1,4}:){1,7}:'
            r'|([0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}'
            r'|([0-9a-fA-F]{1,4}:){1,5}(:[0-9a-fA-F]{1,4}){1,2}'
            r'|([0-9a-fA-F]{1,4}:){1,4}(:[0-9a-fA-F]{1,4}){1,3}'
            r'|([0-9a-fA-F]{1,4}:){1,3}(:[0-9a-fA-F]{1,4}){1,4}'
            r'|([0-9a-fA-F]{1,4}:){1,2}(:[0-9a-fA-F]{1,4}){1,5}'
            r'|[0-9a-fA-F]{1,4}:(:[0-9a-fA-F]{1,4}){1,6}'
            r'|::([0-9a-fA-F]{1,4}:){0,6}[0-9a-fA-F]{1,4}'
            r'|::ffff:\d{1,3}(\.\d{1,3}){3}'
            r'|::'
            r')$',
            re.IGNORECASE
        )
        # Matches valid JSON starts — must start with {, [, or "
        # Excludes bare numbers/digits to avoid misidentifying malformed IPs as JSON
        JSON_RE = re.compile(r'^[\{\[\"]|^(true|false|null)$')
        # Malformed IP — dot-separated numbers, possibly with negatives
        MALFORMED_IP_RE = re.compile(r'^-?\d+(\.-?\d+)+$')

        if CIDR_RE.match(text):
            return "cidr"
        if IPV4_RE.match(text):
            return "ipv4"
        if IPV6_RE.match(text):
            return "ipv6"
        if MALFORMED_IP_RE.match(text):
            return "ipv4"
        if JSON_RE.match(text):
            return "json"
        return "unknown"

    # ------------------------------------------------------------------
    # Flag resolver
    # ------------------------------------------------------------------

    def _resolve_flag(self) -> int:
        if self.flag == "all":
            return self.rng.randint(1, 4)
        return int(self.flag)

    # ------------------------------------------------------------------
    # IPv4 mutations
    # ------------------------------------------------------------------

    def _mutate_ipv4(self, text: str, flag: int) -> str:
        octets = text.strip().split(".")

        if flag == 1:
            return self._bit_byte_flip(text)

        elif flag == 2:
            i = self.rng.randint(0, len(octets) - 1)
            octets[i] = str(self.rng.choice([0, 255, 256, -1, 999, 2**31 - 1]))
            return ".".join(str(o) for o in octets)

        elif flag == 3:
            choice = self.rng.randint(0, 3)
            if choice == 0:
                i = self.rng.randint(0, len(octets) - 1)
                octets.pop(i)
                return ".".join(octets)
            elif choice == 1:
                i = self.rng.randint(0, len(octets) - 1)
                octets.insert(i, octets[i])
                return ".".join(octets)
            elif choice == 2:
                i = self.rng.randint(0, len(octets) - 1)
                octets[i] = self.rng.choice(["abc", "xyz", "!@#", ""])
                return ".".join(octets)
            else:
                return text.replace(".", self.rng.choice([",", ":", "/", ""]), 1)

        elif flag == 4:
            return self.rng.choice([
                "::1",
                "0.0.0.0",
                "255.255.255.255",
                "null",
                "",
                "localhost",
                "::ffff:" + text.strip(),
            ])

        return text

    # ------------------------------------------------------------------
    # IPv6 mutations
    # ------------------------------------------------------------------

    def _mutate_ipv6(self, text: str, flag: int) -> str:
        text = text.strip()

        if flag == 1:
            return self._bit_byte_flip(text)

        elif flag == 2:
            groups = text.split(":")
            i = self.rng.randint(0, len(groups) - 1)
            groups[i] = self.rng.choice(["0000", "ffff", "FFFF", "10000", "-1", "gggg"])
            return ":".join(groups)

        elif flag == 3:
            choice = self.rng.randint(0, 3)
            if choice == 0:
                groups = text.split(":")
                groups.append("1234")
                return ":".join(groups)
            elif choice == 1:
                # Only append :: if there isn't already one, to avoid "::X::" double-colon
                if "::" not in text:
                    return text + "::"
                else:
                    # fallback: truncate a group instead
                    groups = [g for g in text.split(":") if g != ""]
                    return ":".join(groups[:-1]) if len(groups) > 1 else text
            elif choice == 2:
                # Only triple-colon if :: exists; otherwise just append :::
                return text.replace("::", ":::", 1) if "::" in text else text + "::extra"
            else:
                groups = text.split(":")
                if len(groups) > 1:
                    groups.pop(self.rng.randint(0, len(groups) - 1))
                return ":".join(groups)

        elif flag == 4:
            return self.rng.choice([
                "192.168.1.1",
                "0.0.0.0",
                "null",
                "",
                "::ffff:192.168.1.1",
                "not_an_ip",
            ])

        return text

    # ------------------------------------------------------------------
    # CIDR mutations
    # ------------------------------------------------------------------

    def _mutate_cidr(self, text: str, flag: int) -> str:
        text = text.strip()

        if "/" in text:
            ip_part, prefix_part = text.rsplit("/", 1)
        else:
            ip_part, prefix_part = text, "24"

        if flag == 1:
            return self._bit_byte_flip(text)

        elif flag == 2:
            bad_prefix = self.rng.choice([-1, 0, 32, 33, 64, 128, 255, 999, -999])
            return f"{ip_part}/{bad_prefix}"

        elif flag == 3:
            choice = self.rng.randint(0, 4)
            if choice == 0:
                return ip_part
            elif choice == 1:
                return f"{ip_part}//{prefix_part}"
            elif choice == 2:
                return f"/{ip_part}/{prefix_part}"
            elif choice == 3:
                octets = ip_part.split(".")
                if len(octets) == 4:
                    octets[3] = str(self.rng.randint(1, 254))
                    return ".".join(octets) + f"/{prefix_part}"
                return text
            else:
                return f"{ip_part}/{self.rng.choice(['abc', '', 'null', '??'])}"

        elif flag == 4:
            confused_ip = self._mutate_ipv4(ip_part, 4)
            return f"{confused_ip}/{prefix_part}"

        return text

    # ------------------------------------------------------------------
    # JSON mutations
    # ------------------------------------------------------------------

    def _mutate_json(self, text: str, flag: int) -> str:
        text = text.strip()

        if flag == 1:
            return self._bit_byte_flip(text)

        elif flag == 2:
            try:
                data = json.loads(text)
                mutated = self._json_boundary_values(data)
                return json.dumps(mutated)
            except Exception:
                return self._json_raw_boundary(text)

        elif flag == 3:
            return self._json_structure_break(text)

        elif flag == 4:
            try:
                data = json.loads(text)
                mutated = self._json_type_confusion(data)
                return json.dumps(mutated)
            except Exception:
                return self._json_raw_type_confusion(text)

        return text

    def _json_boundary_values(self, data):
        if isinstance(data, dict):
            if data:
                key = self.rng.choice(list(data.keys()))
                data[key] = self._json_boundary_values(data[key])
        elif isinstance(data, list):
            if data:
                i = self.rng.randint(0, len(data) - 1)
                data[i] = self._json_boundary_values(data[i])
        elif isinstance(data, (int, float)):
            return self.rng.choice(self.INT_BOUNDARIES + [0.0, 1e308, -1e308])
        elif isinstance(data, str):
            return self.rng.choice(self.STR_BOUNDARIES)
        elif data is None:
            return self.rng.choice([0, "", [], {}, True])
        return data

    def _json_type_confusion(self, data):
        if isinstance(data, dict):
            if data:
                key = self.rng.choice(list(data.keys()))
                data[key] = self._swap_type(data[key])
        elif isinstance(data, list):
            if data:
                i = self.rng.randint(0, len(data) - 1)
                data[i] = self._swap_type(data[i])
        return data

    def _swap_type(self, value):
        options = [None, True, False, 0, -1, 2**31 - 1, "", "null", [], {}]
        options = [o for o in options if type(o) != type(value)]
        return self.rng.choice(options) if options else value

    def _json_structure_break(self, text: str) -> str:
        choice = self.rng.randint(0, 6)
        if choice == 0:
            for ch in reversed(range(len(text))):
                if text[ch] in ('}', ']'):
                    return text[:ch] + text[ch+1:]
            return text[:-1]
        elif choice == 1:
            for ch in reversed(range(len(text))):
                if text[ch] in ('}', ']'):
                    return text[:ch] + "," + text[ch:]
            return text + ","
        elif choice == 2:
            mid = len(text) // 2
            return text[:mid] + text[mid//2:mid] + text[mid:]
        elif choice == 3:
            return '{"x":' + text + '}'
        elif choice == 4:
            depth = self.rng.randint(50, 200)
            return "[" * depth + "1" + "]" * depth
        elif choice == 5:
            idx = text.rfind('"')
            if idx > 0:
                return text[:idx] + text[idx+1:]
            return text
        else:
            mid = len(text) // 2
            return text[:mid] + self.rng.choice(["\x00", "\xff", "\n", "\t"]) + text[mid:]

    def _json_raw_boundary(self, text: str) -> str:
        replacements = {
            "true": "false", "false": "null", "null": "true",
            "0": str(2**31 - 1), "1": "-1",
        }
        for old, new in replacements.items():
            if old in text:
                return text.replace(old, new, 1)
        return text + "\x00"

    def _json_raw_type_confusion(self, text: str) -> str:
        return self.rng.choice([
            "null", "true", "false", "0", '""', "[]", "{}",
            "[" + text + "]",
            '{"value":' + text + "}",
        ])

    # ------------------------------------------------------------------
    # Generic bit/byte flip (flag 1 fallback)
    # ------------------------------------------------------------------

    def _bit_byte_flip(self, text: str) -> str:
        if not text:
            return text
        data = bytearray(text.encode("utf-8", errors="replace"))
        choice = self.rng.randint(0, 2)
        if choice == 0:
            i = self.rng.randint(0, len(data) - 1)
            bit = self.rng.randint(0, 7)
            data[i] ^= (1 << bit)
        elif choice == 1:
            i = self.rng.randint(0, len(data) - 1)
            data[i] = self.rng.choice([0x00, 0xff, 0x7f, 0x80, 0x0a, 0x0d])
        else:
            i = self.rng.randint(0, len(data) - 1)
            del data[i]
        return data.decode("utf-8", errors="replace")


# ==============================================================================
# AntlrMutator
# Grammar-tree-level mutator. Parses input into a CST using the .g4 grammar,
# applies a structural operation (replace, delete, duplicate, hoist, splice),
# then unparses back to a string.
# Best used for JSON due to its rich recursive grammar structure.
# ==============================================================================

class AntlrMutator:
    def __init__(self, g4_file):
        g4_path = Path(g4_file).resolve()
        if not g4_path.exists():
            raise FileNotFoundError(f"Grammar file not found: {g4_path}")

        self.temp_dir = Path(tempfile.mkdtemp(prefix="g4_par_lex_"))
        atexit.register(shutil.rmtree, self.temp_dir, ignore_errors=True)

        print(f"Processing grammar: {g4_path.name} ...", end=" ", flush=True)
        g4_path = self._patch_g4(g4_path)
        antlr4_path = shutil.which("antlr4") or "antlr4"
        result = subprocess.run(
            [antlr4_path, "-o", str(self.temp_dir), "-Dlanguage=Python3", str(g4_path)],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"antlr4 failed:\n{result.stderr}")
        print("Done.")

        parser_files = list(self.temp_dir.glob("*Parser.py"))
        lexer_files  = list(self.temp_dir.glob("*Lexer.py"))
        if not parser_files or not lexer_files:
            raise RuntimeError(
                f"Expected *Parser.py and *Lexer.py in {self.temp_dir}.\n"
                f"antlr4 stdout:\n{result.stdout}"
            )

        self.parser_class = self._load_class(parser_files[0])
        self.lexer_class  = self._load_class(lexer_files[0])
        self.start_rule   = self._resolve_start_rule(g4_path, self.parser_class)

        if g4_path != Path(g4_file).resolve():
            try:
                os.remove(g4_path)
            except Exception:
                pass

        print(f"Start rule: {self.start_rule}")

    def _resolve_start_rule(self, g4_path: Path, parser_class) -> str:
        candidates = [
            ("g4 source",    self._detect_start_rule_from_g4(g4_path)),
            ("parser class", self._detect_start_rule_from_parser(parser_class)),
        ]
        for source, rule in candidates:
            if rule and self._validate_start_rule(parser_class, rule):
                print(f"  (detected from {source})", end=" ")
                return rule
            elif rule:
                print(f"  Warning: '{rule}' from {source} is not callable on parser, skipping.")

        raise RuntimeError(
            f"Could not detect a valid start rule.\n"
            f"Available rules: {getattr(parser_class, 'ruleNames', [])}"
        )

    @staticmethod
    def _detect_start_rule_from_g4(g4_path: Path) -> str | None:
        text = g4_path.read_text(encoding="utf-8")
        text = re.sub(r'//.*?$',    '',  text, flags=re.MULTILINE)
        text = re.sub(r'/\*.*?\*/', '',  text, flags=re.DOTALL)
        text = re.sub(r'^\s*(lexer|parser|tree)?\s*grammar\s+\w+\s*;', '',
                      text, flags=re.MULTILINE)
        text = re.sub(r'(options|tokens|channels)\s*\{[^}]*\}', '', text)
        text = re.sub(r'@\w+\s*\{[^}]*\}', '', text, flags=re.DOTALL)
        match = re.search(r'^\s*([a-z][a-zA-Z0-9_]*)\s*[:(]', text, flags=re.MULTILINE)
        return match.group(1) if match else None

    @staticmethod
    def _detect_start_rule_from_parser(parser_class) -> str | None:
        rule_names = getattr(parser_class, 'ruleNames', None)
        if rule_names:
            return rule_names[0]
        return None

    @staticmethod
    def _validate_start_rule(parser_class, rule_name: str) -> bool:
        return callable(getattr(parser_class, rule_name, None))

    @staticmethod
    def _load_class(filepath: Path):
        module_name = filepath.stem
        spec   = importlib.util.spec_from_file_location(module_name, filepath)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return getattr(module, module_name)

    def _collect_nodes(self, tree, rule_filter=None):
        nodes = []
        queue = [tree]
        while queue:
            node = queue.pop(0)
            if rule_filter is None or type(node).__name__ == rule_filter:
                nodes.append(node)
            if not isinstance(node, TerminalNodeImpl):
                queue.extend(node.getChildren())
        return nodes

    @staticmethod
    def _swap_in_parent(old_node, new_node):
        parent = old_node.parentCtx
        if parent is None:
            raise ValueError("Cannot swap root node")
        for i, child in enumerate(parent.children):
            if child is old_node:
                parent.children[i] = new_node
                new_node.parentCtx = parent
                return
        raise ValueError("Node not found in parent's children")

    def _op_replace(self, nodes):
        print("[ANTLRMutator] Applying mutation: Replace")
        rule_nodes = [n for n in nodes if not isinstance(n, TerminalNodeImpl)]
        if len(rule_nodes) < 2:
            return
        node = random.choice(rule_nodes)
        same_type = [n for n in rule_nodes if type(n) == type(node) and n is not node]
        if not same_type:
            print("[ANTLRMutator] Replace operation abandoned")
            return -1
        replacement = self._clone_tree(random.choice(same_type))
        self._swap_in_parent(node, replacement)

    def _op_delete(self, nodes):
        print("[ANTLRMutator] Applying mutation: Delete")
        candidates = [
            n for n in nodes
            if not isinstance(n, TerminalNodeImpl)
            and n.parentCtx is not None
            and len([c for c in n.parentCtx.children
                    if not isinstance(c, TerminalNodeImpl)]) > 1
        ]
        if not candidates:
            print("[ANTLRMutator] Delete operation abandoned")
            return -1
        node   = random.choice(candidates)
        parent = node.parentCtx
        parent.children = [c for c in parent.children if c is not node]

    def _op_duplicate(self, nodes):
        print("[ANTLRMutator] Applying mutation: Duplicate")
        candidates = [
            n for n in nodes
            if not isinstance(n, TerminalNodeImpl)
            and n.parentCtx is not None
            and sum(1 for c in n.parentCtx.children if type(c) == type(n)) >= 1
        ]
        if not candidates:
            print("[ANTLRMutator] Duplicate operation abandoned")
            return -1
        node   = random.choice(candidates)
        parent = node.parentCtx
        clone  = self._clone_tree(node)
        clone.parentCtx = parent
        idx = parent.children.index(node)
        parent.children.insert(idx + 1, clone)

    def _op_hoist(self, nodes):
        print("[ANTLRMutator] Applying mutation: Hoist")
        rule_nodes = [n for n in nodes if not isinstance(n, TerminalNodeImpl)]
        candidates = [
            n for n in rule_nodes
            if n.parentCtx is not None
            and any(type(c) == type(n) for c in n.children
                    if not isinstance(c, TerminalNodeImpl))
        ]
        if not candidates:
            print("[ANTLRMutator] Hoist operation abandoned")
            return -1
        node = random.choice(candidates)
        same_type_children = [
            c for c in node.children
            if not isinstance(c, TerminalNodeImpl) and type(c) == type(node)
        ]
        chosen = self._clone_tree(random.choice(same_type_children))
        self._swap_in_parent(node, chosen)

    def _op_splice(self, nodes):
        print("[ANTLRMutator] Applying mutation: Splice")
        rule_nodes = [n for n in nodes if not isinstance(n, TerminalNodeImpl)]
        candidates = []
        for n in rule_nodes:
            if n.parentCtx is None or n.parentCtx.parentCtx is None:
                continue
            parent      = n.parentCtx
            grandparent = n.parentCtx.parentCtx
            if type(parent) == type(grandparent):
                candidates.append(n)
        if not candidates:
            print("[ANTLRMutator] Splice operation abandoned")
            return -1
        node    = random.choice(candidates)
        parent  = node.parentCtx
        wrapper = self._clone_tree(parent)
        wrapper.parentCtx = parent.parentCtx
        node_type = type(node)
        for i, child in enumerate(wrapper.children):
            if type(child) == node_type:
                new_inner           = self._clone_tree(node)
                new_inner.parentCtx = wrapper
                wrapper.children[i] = new_inner
                break
        self._swap_in_parent(parent, wrapper)

    def _clone_tree(self, node, new_parent=None):
        if isinstance(node, TerminalNodeImpl):
            old_tok = node.symbol

            class _Token:
                pass

            new_tok             = _Token()
            new_tok.type        = old_tok.type
            new_tok.text        = old_tok.text
            new_tok.line        = getattr(old_tok, 'line',        0)
            new_tok.column      = getattr(old_tok, 'column',      0)
            new_tok.tokenIndex  = getattr(old_tok, 'tokenIndex',  -1)
            new_tok.channel     = getattr(old_tok, 'channel',     0)
            new_tok.start       = getattr(old_tok, 'start',       -1)
            new_tok.stop        = getattr(old_tok, 'stop',        -1)
            clone               = TerminalNodeImpl(new_tok)
            clone.parentCtx     = new_parent
            return clone

        clone               = node.__class__(self.parser_class)
        clone.parentCtx     = new_parent
        clone.invokingState = getattr(node, 'invokingState', -1)
        clone.children      = []
        if node.children:
            for child in node.children:
                clone.children.append(self._clone_tree(child, new_parent=clone))
        return clone

    def _apply(self, op, tree, nodes):
        dispatch = {
            'replace'   : self._op_replace,
            'delete'    : self._op_delete,
            'duplicate' : self._op_duplicate,
            'hoist'     : self._op_hoist,
            'splice'    : self._op_splice,
        }
        dispatch[op](nodes)

    def parse(self, text: str | bytes):
        if isinstance(text, bytes):
            text = text.decode("utf-8", errors="replace")
        stream = CommonTokenStream(self.lexer_class(InputStream(text)))
        parser = self.parser_class(stream)
        return getattr(parser, self.start_rule)()

    def unparse(self, tree):
        if isinstance(tree, TerminalNodeImpl):
            if tree.symbol.type == Token.EOF:
                return ""
            return tree.getText()
        return "".join(self.unparse(child) for child in tree.getChildren())

    def mutate(self, text):
        try:
            possible_operations = ['replace', 'delete', 'duplicate', 'hoist', 'splice']
            tree  = self.parse(text)
            nodes = self._collect_nodes(tree)
            op    = random.choice(possible_operations)
            code = self._apply(op, tree, nodes)
            while code == -1 and len(possible_operations) > 0:
                print("[ANTLRMutator] Remaining ops: {}".format(possible_operations))
                op    = random.choice(possible_operations)
                code = self._apply(op, tree, nodes)
                if code == -1:
                    possible_operations.remove(op)
            result = self.unparse(tree)
            if isinstance(result, str):
                return result.encode("utf-8", errors="replace")
            return result
        except Exception:
            # If ANTLR can't parse the input (e.g. already malformed),
            # return input unchanged rather than crashing
            if isinstance(text, bytes):
                return text
            return text.encode("utf-8", errors="replace")

    @staticmethod
    def _patch_g4(g4_path: Path) -> Path:
        text = g4_path.read_text(encoding="utf-8")

        def expand_set(m):
            content = m.group(1)
            if not re.search(r'.\-.', content) or '\\' in content:
                return m.group(0)
            chars = []
            i = 0
            while i < len(content):
                if i + 2 < len(content) and content[i + 1] == '-':
                    lo, hi = ord(content[i]), ord(content[i + 2])
                    chars.extend(chr(c) for c in range(lo, hi + 1))
                    i += 3
                else:
                    chars.append(content[i])
                    i += 1
            return "(" + "|".join(f"'{c}'" for c in chars) + ")"

        text_2  = re.sub(r'grammar .*;', f"grammar {g4_path.stem}_patched;", text, count=1)
        patched = re.sub(r'\[([^\]]+)\]', expand_set, text_2)

        if patched == text:
            return g4_path

        patched_path = g4_path.parent / (g4_path.stem + "_patched.g4")
        patched_path.write_text(patched, encoding="utf-8")
        print(f"  (patched grammar → {patched_path.name})")
        return patched_path


# ==============================================================================
# CombinedMutator
# Used for JSON only. 50/50 random pick per call between:
#   - SmartMutator: attacks values and structure (break syntax, type swap, boundaries)
#   - AntlrMutator: attacks tree shape (nesting, duplication, hoisting)
#
# We don't chain them because SmartMutator can produce structurally broken
# inputs that ANTLR can't parse, which would cause AntlrMutator to fail.
# ==============================================================================

class CombinedMutator:
    def __init__(self, g4_file, flag="all", seed=None):
        self.smart = SmartMutator(flag=flag, seed=seed)
        self.antlr = AntlrMutator(g4_file)

    def mutate(self, item: bytes | str) -> bytes:
        if random.random() < 0.5:
            result = self.smart.mutate(item)
            # print(f"  [SmartMutator] {item[:30]} -> {result[:30]}")
            return result
        else:
            result = self.antlr.mutate(item)
            # print(f"  [AntlrMutator] {item[:30]} -> {result[:30]}")
            return result


# ==============================================================================
# RadamsaMutator — kept as reference baseline
# ==============================================================================

class RadamsaMutator:
    def __init__(self):
        self.radamsa = pyradamsa.Radamsa()

    def mutate(self, item):
        return self.radamsa.fuzz(item)