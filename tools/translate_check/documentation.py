import re

doc_page = re.compile(r"/(?:doc|documentation)(?:/[a-z]{2,3}(?:-[a-z0-9]+)*)?$", re.I)
technical = re.compile(r"^(?:extension|manual|api|skin|package):|^(?:resourceloader|wikibase/api|wikidata query service/user manual)(?:/|$)", re.I)
query_template = re.compile(r"(?:sparql\d*|query code)", re.I)
inputbox = re.compile(r"<inputbox\b[^<>]*>(.*?)</inputbox\s*>", re.I | re.S)
setting = re.compile(r"^[ \t]*([a-z][a-z0-9_-]*)[ \t]*=[ \t]*(.*)$", re.I | re.M)
controls = set("type width break default preload editintro prefix page section namespaces searchfilter fulltext useve bgcolor dir inline hidden id class minor nosummary searchengine searchtype fulltextbutton usedt".split())
identifier = re.compile(r"[a-z_][a-z0-9_-]*")
symbol = re.compile(r"(?:[a-zA-Z_]\w*[.:])+[a-zA-Z_]\w*(?:\([^()]*\))?|\$wg[A-Z]\w*|__\w+|#[a-z][a-z0-9_-]*|[a-z]\w*[A-Z]\w*|[a-zA-Z_]\w*\(\)")
api_heading = re.compile(r"(?:list|action|prop|meta|generator|module|format|type)\s*=\s*[a-z0-9_+-]+(?:\s*\([a-z0-9_-]+\))?", re.I)
option_list = re.compile(r"\(?!?[a-z][\w-]*(?:\s*[,|]\s*!?[a-z][\w-]*)+\)?")
right_message = re.compile(r"\{\{\s*int\s*[:|]\s*right-([\w-]+)", re.I)
permission = re.compile(r"""\$wgGroupPermissions\s*\[\s*['"]([\w*-]+)['"]\s*\]\s*\[\s*['"]([\w-]+)['"]""")
group_names = set("sysop bureaucrat steward suppress suppressor bot checkuser autoconfirmed interface-admin rollbacker user".split())
definition = re.compile(r"^=+[ \t]*([a-zA-Z_]\w*)[ \t]*=+[ \t]*\n\s*<code\b[^<>]*>\s*\1\s*\(", re.M)
example_block = re.compile(r"""<syntaxhighlight\b[^<>]*\blang\s*=\s*["']?(?:wikitext|mediawiki|html|xml)\b[^<>]*>(.*?)</syntaxhighlight\s*>""", re.I | re.S)
input_types = {"create", "comment", "commenttitle", "fulltext", "move", "search", "search2"}
json_field = re.compile(r'^[ \t]+"[\w.:-]+"\s*:\s*(?:"(?:[^"\\]|\\.)*"|true|false|null|[0-9.eE+-]+|[\[{])?[ \t]*,?[ \t]*$')
function_name = re.compile(r"[A-Z][A-Z0-9_.]*s?(?:,\s*[A-Z][A-Z0-9_.]*s?)*")
markup = re.compile(r"<!--.*?-->|<[^<>]+>|\{\{[^{}]*\}\}")
timestamp = re.compile(r"\d{1,2}:\d\d, \d{1,2} [A-Za-z]+ \d{4} \(UTC\)")
participant = re.compile(r"^={2,}[^\n]*(?:user:|\{\{u\|)", re.M | re.I)
score = re.compile(r"\d[ \t]*(?:bytes?|points?|images?|pts?|p)\b", re.I)


def kind(title, site, namespace):
    title = title.replace("_", " ")
    if doc_page.search(title):
        return {10: "Template documentation", 828: "Module documentation"}.get(namespace, "Documentation page")
    if namespace == 12 or title.lower().startswith("help:"):
        return "Help page"
    if site in ("", "https://www.mediawiki.org") and technical.match(title):
        prefix = title.partition(":")[0].lower()
        return {"extension": "Extension documentation", "manual": "Manual page", "api": "API documentation",
                "skin": "Skin documentation"}.get(prefix, "Technical documentation")
    return ""


def examples(text):
    # a rendered example often follows the same markup in a code block
    for block in example_block.finditer(text):
        markup_lines = {s.strip() for s in block[1].splitlines() if s.strip().lower().startswith(("[[", "file:", "image:", "<li "))}
        if not markup_lines:
            continue
        end = min(len(text), block.end() + 12000)
        for line in re.compile(r"^[^\n]+", re.M).finditer(text, block.end(), end):
            if line[0].startswith(("==", "<syntaxhighlight")):
                break
            if "<translate" not in line[0] and line[0].strip() in markup_lines:
                yield line.span()


def input_settings(text):
    # keep labels and placeholders visible
    for box in inputbox.finditer(text):
        for m in setting.finditer(text, *box.span(1)):
            yield m.start(), m.end() if m[1].lower() in controls else m.start(2)


def records(text):
    # signed replies and contest scores belong to their contributors
    contest = len(participant.findall(text)) >= 5 and len(score.findall(text)) >= 10
    if not contest and "(UTC)" not in text:
        return
    for m in re.finditer(r"^[^\n]+", text, re.M):
        line = m[0]
        if "(UTC)" in line and timestamp.search(line) and re.search(r"\[\[\s*:?(?:user(?:[ _]talk)?:|special:contributions/)", line, re.I):
            yield m.span()
        elif contest and (participant.match(line) or line.startswith(("#", "*", "==")) and score.search(line)):
            yield m.span()


class Literals:
    def __init__(self, source, doc, vocabulary):
        self.doc = doc
        self.rights, self.groups = (set(words) for words in vocabulary)
        self.rights.add("viewsuppressed")
        self.rights.update(right_message.findall(source))
        for group, right in permission.findall(source):
            self.groups.add(group)
            self.rights.add(right)
        self.groups.update(group_names)
        self.calls = set(definition.findall(source)) if doc else set()
        self.inputbox = "<inputbox" in source.lower()
        self.columns = None
        self.column = None
        self.body = False

    def table_cell(self, line):
        if line.startswith("{|"):
            self.columns = []
            self.column = None
            self.body = False
        elif line.startswith("|}"):
            self.columns = None
        elif self.columns is not None:
            if line.startswith("|-"):
                self.column = -1
            elif line.startswith("!") and not self.body and (self.column is None or not self.columns):
                for cell in re.split(r"!!|\|\|", line[1:]):
                    label = markup.sub("", cell).rsplit("|", 1)[-1].strip(" '").lower()
                    self.columns.append(label)
                self.column = None
            elif line.startswith(("!", "|")) and not line.startswith("|+"):
                self.body = True
                if self.column is None:
                    self.column = -1
                self.column += 1
                if "||" in line or "!!" in line:
                    self.column += line.count("||") + line.count("!!")
                    return ""
            if self.column is not None and 0 <= self.column < len(self.columns):
                return self.columns[self.column]
        return ""

    def options(self, raw, token):
        if not re.search(r":\s*</translate>", raw) or not option_list.fullmatch(token.lstrip("-– ")):
            return False
        if len(set(re.split(r",\s*", token)) & self.rights) >= 2:
            return True
        return ("<code" in raw or "|" in token or self.doc == "API documentation" or
                bool(re.search(r"\b(?:options|values):\s*</translate>", raw, re.I)))

    def literal_cell(self, column, value):
        if column == "function name" and function_name.fullmatch(value):
            return True
        if column == "filter property" and value in {"private", "protected", "suppressed"}:
            return True
        if column and re.search(r"\b(?:rights?|groups?)\b", column):
            tokens = re.split(r"[\s,]+", value)
            if all(t == "*" or t in self.groups or t in self.rights for t in tokens):
                return True
            if "right" in column and all(identifier.fullmatch(t) for t in tokens):
                if all("-" in t or t in self.rights for t in tokens):
                    return True
                return len(tokens) > 1 and value.count(",") == len(tokens) - 1 and any(t in self.rights for t in tokens)
        if not self.doc:
            return False
        if (value in self.rights and "-" in value) or value.lower() in ("true", "false", "null"):
            return True
        if not column and value in self.groups and value not in ("user", "bot"):
            return True
        if symbol.fullmatch(value) or re.fullmatch(r"--[\w-]+(?:\s+[A-Z_]+)?", value):
            return True
        if re.fullmatch(r"(?:parameter|option|attribute|variable|property|key|status option|data type)(?: name)?", column):
            return bool(identifier.fullmatch(value.strip("\"* '")))
        return False

    def row(self, raw, view):
        line = raw.lstrip(" \t:")
        column = self.table_cell(line)
        words = view.replace("\0", " ").strip()
        value = words.strip(" \t|!'")
        if not value:
            return True
        if line.startswith("|+") or line.startswith("!") and not column:
            return False
        if self.columns and self.column is not None and line.startswith("|") and "||" in words:
            cells = [s.strip(" \t|!'") for s in words.split("||")]
            start = self.column + 1 - len(cells)
            if start >= 0 and self.column < len(self.columns) and words.count("||") == line.count("||"):
                raw_cells = line.split("||")
                return all(not cell or re.fullmatch(r"[\d.%-]+", cell) or self.literal_cell(self.columns[start + i], cell) or
                           (self.doc and self.options(raw_cells[i], cell)) for i, cell in enumerate(cells))
            return False
        if (column or line.startswith("|")) and self.literal_cell(column, value):
            return True

        if not self.doc:
            return False
        if json_field.fullmatch(raw):
            return True
        if self.inputbox and line.startswith("|") and set(re.split(r"\s*,\s*", value)) <= input_types:
            return True
        token = re.sub(r"^(?:={1,6}|[:;*#]+)", "", value).rstrip("=").strip(" '")
        if symbol.fullmatch(token) or api_heading.fullmatch(token) or re.fullmatch(r"(?:wikibase|wdt|wd|rdf|rdfs|xsd):\w+", token):
            return True
        if line.startswith("=") and token in self.calls:
            return True
        if raw.lstrip().startswith((";", ":;")) and identifier.fullmatch(token):
            return True
        if "<translate" in raw:
            if self.options(raw, token):
                return True
            if re.fullmatch(r"\(\s*\[\[[^\[\]|]*#[^\[\]|]+\]\]\s*\)", token):
                return True
        return False
