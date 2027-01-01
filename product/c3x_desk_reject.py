"""Offline, conservative submission preflight; never prints matched private data.

Run with a caller-supplied file and --ai-assisted true/false. PASS is a
heuristic screen, not proof of anonymity. SKIPPED is not a passing gate.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

PDF_CHECKS = ("PDF_AUTHOR", "PDF_CREATOR", "PDF_PRODUCER", "PDF_XMP", "PDF_PAGES")
TEXT_CHECKS = ("GITHUB_OWNER", "LOCAL_PATH", "SELF_CITATION", "BORDERLINE_P",
               "AI_DISCLOSURE", "AI_CONTRADICTION", "AUTHOR_IDENTITY")
ANON = re.compile(r"^(?:anonymous(?:\s+(?:author\(s\)|authors?|institution|affiliation|submission))?|withheld|redacted|n/?a)$", re.I)
GENERIC_TOOL = re.compile(r"^(?:pdfTeX|LuaTeX|XeTeX|TeX|LaTeX(?: with hyperref)?|xdvipdfmx|"
                          r"GPL Ghostscript|Ghostscript|Microsoft Word|LibreOffice|"
                          r"Adobe Acrobat|ReportLab)(?:\s+\(?\d[\d.()-]*\)?)?$", re.I)
AI = r"(?:generative\s+AI|AI(?:[- ](?:assisted|based))?|artificial intelligence|(?:large )?language models?|LLMs?|ChatGPT)"
AI_TOOL = r"(?:\s+(?:assistants?|tools?))?"
NEGATIVE = re.compile(rf"\b(?:no\s+{AI}{AI_TOOL}\b|{AI}{AI_TOOL}\s+(?:was|were|is)\s+not\s+used|"
                      rf"did not use\s+{AI}{AI_TOOL}|without (?:the use of )?{AI}{AI_TOOL})", re.I)
POSITIVE = re.compile(rf"(?:{AI}{AI_TOOL}\s+(?:was|were)\s+(?:used|employed)|"
                      rf"(?:used|employed|assisted by|assistance from)\s+(?:an?\s+)?{AI}{AI_TOOL}|"
                      rf"{AI}{AI_TOOL}\s+assistance\s+(?:was|were)\s+(?:used|provided))", re.I)
P_VALUE = re.compile(r"(?<![\w])p\s*=\s*(0?\.\d+)(?!\d|\.\d)", re.I)
OVERCLAIM = re.compile(r"\b(?:prov(?:e[sd]?|ing)|confirm(?:s|ed|ing)?|demonstrat(?:e[sd]?|ing)|conclusive(?:ly)?)\b", re.I)
_NEGATION = re.compile(r"(?:\b(?:not|no|never|neither|nor|cannot|without|fail(?:s|ed)?\s+to|unable\s+to)\b|n't\b)", re.I)
_COUNT_CONFIRM = re.compile(r"^\s*(?:in\s+)?\d+(?:\s+of\s+\d+)?\b", re.I)
_AFTER_NEGATION = re.compile(r"\s*(?:is|was|are|were)?\s*(?:not|never)\b", re.I)


def _decimal_dot(text, i):
    return 0 < i < len(text) - 1 and text[i - 1].isdigit() and text[i + 1].isdigit()


def _clause_bounds(text, pos):
    """Clause around pos: splits at . ; : ! ? and newlines, never at decimals."""
    start = pos
    while start > 0:
        ch = text[start - 1]
        if ch in "\n;:!?" or (ch == "." and not _decimal_dot(text, start - 1)):
            break
        start -= 1
    end = pos
    while end < len(text):
        ch = text[end]
        if ch in "\n;:!?" or (ch == "." and not _decimal_dot(text, end)):
            break
        end += 1
    return start, end


def _effective_overclaim(text, match):
    """A verb in a negated clause or a count verdict ("confirmed 27 of 56") is no overclaim."""
    cs, ce = _clause_bounds(text, match.start())
    before = text[cs:match.start()]
    after = text[match.end():ce]
    if _NEGATION.search(before[-80:]) or _AFTER_NEGATION.match(after):
        return False
    if re.fullmatch(r"confirm(?:s|ed)?", match.group(0), re.I) and _COUNT_CONFIRM.match(after):
        return False
    return True


def _borderline(text):
    for m in P_VALUE.finditer(text):
        if not 0.03 <= float(m[1]) <= 0.049:
            continue
        for o in OVERCLAIM.finditer(text, max(0, m.start() - 200), m.end() + 200):
            if _effective_overclaim(text, o):
                return True
    return False

def _state(bad):
    return "FAIL" if bad else "PASS"

def _anonymous(value, tool=False):
    value = value.strip()
    return not value or bool(ANON.fullmatch(value)) or (tool and bool(GENERIC_TOOL.fullmatch(value)))

def _braced_values(text, pattern):
    for match in re.finditer(pattern, text):
        start = match.end()
        depth = 1
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    yield text[start:i]
                    break
        else:
            yield "UNBALANCED_FIELD"


def text_checks(text, ai_assisted, allowed_owners=()):
    owners = {owner.casefold() for owner in allowed_owners} | {"anonymous", "anonymous-author"}
    github = re.findall(r"(?<![\w.-])(?:www\.)?github\.com/([\w-]+)(?=/|\b)", text, re.I)
    # Recognize common TeX escapes without altering the source or echoing matches.
    plain = text.replace(r"\_", "_").replace(r"\textbackslash{}", "\\")
    paths = re.search(r"(?i)(?:/(?:home|Users)/|(?<![\w])[a-z]:[\\/]|file://)", plain)
    selfcite = re.search(r"\b(?:our\s+previous\s+work|we\s+previously|our\s+prior)\b", text, re.I)
    borderline = _borderline(text)
    disclosure = re.sub(r"(?m)(?<!\\)%[^\n]*", "", text)
    negative = bool(NEGATIVE.search(disclosure))
    positive = bool(POSITIVE.search(disclosure))
    values = list(_braced_values(text, r"\\(?:author|authorrunning|institute|affiliation|OWNER)\s*(?:\[[^\]]*\])?\s*\{"))
    values += list(_braced_values(text, r"\\(?:newcommand|renewcommand|def)\s*(?:\{\\OWNER\}|\\OWNER)\s*\{"))
    values += re.findall(r"(?im)^\s*(?:authors?|affiliation|owner)\s*:\s*(.+)$", text)
    identity = any(not _anonymous(v) for v in values)
    return dict(zip(TEXT_CHECKS, map(_state, (
        any(o.casefold() not in owners for o in github), bool(paths), bool(selfcite),
        borderline, not (positive if ai_assisted else negative or positive),
        (ai_assisted and negative) or (not ai_assisted and positive), identity))))

def _field(info, name):
    match = re.search(rf"^{name}:[ \t]*([^\r\n]*)", info, re.M)
    return match[1].strip() if match else ""

def _xmp_bad(meta, raw):
    # pdfinfo decodes embedded metadata streams; strings adds a raw fall-back
    # for visible extra packets. Malformed packets fail closed.
    for is_meta, source in ((True, meta), (False, raw)):
        if not source.strip():
            continue
        packets = [m[0] for m in re.finditer(r"<((?:[\w.-]+:)?(?:xmpmeta|RDF))\b[\s\S]*?</\1>", source, re.I)]
        if is_meta and not packets:
            return True
        for packet in packets:
            try:
                root = ET.fromstring(packet)
            except ET.ParseError:
                return True
            for node in root.iter():
                name = node.tag.rsplit("}", 1)[-1].lower()
                values = [(name, " ".join(node.itertext()).strip())]
                values += [(k.rsplit("}", 1)[-1].lower(), v) for k, v in node.attrib.items()]
                for key, value in values:
                    if key in {"creator", "author", "creatortool", "producer"} and not _anonymous(
                            value, tool=key in {"creatortool", "producer"}):
                        return True
    return False

def pdf_checks(info, meta, raw, max_pages=20):
    """None denotes a failed or unavailable command, never absence of data."""
    out = dict.fromkeys(PDF_CHECKS, "SKIPPED")
    if info is not None:
        for name in ("Author", "Creator", "Producer"):
            out["PDF_" + name.upper()] = _state(not _anonymous(_field(info, name), tool=name != "Author"))
        pages = _field(info, "Pages")
        if pages.isdigit() and int(pages) > 0:
            out["PDF_PAGES"] = _state(int(pages) > max_pages)
    if meta is not None and raw is not None:
        out["PDF_XMP"] = _state(_xmp_bad(meta, raw))
    return out

def _command(tool, *args):
    executable = shutil.which(tool)
    if not executable:
        return None
    try:
        proc = subprocess.run([executable, *args], capture_output=True, text=True,
                              errors="replace", timeout=30, check=False)
        return proc.stdout if proc.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None

def inspect(path, ai_assisted, allowed_owners=()):
    path = Path(path)
    if not path.is_file():
        raise ValueError("INPUT_NOT_FILE")
    if path.suffix.lower() == ".pdf":
        return pdf_checks(_command("pdfinfo", str(path.resolve())),
                          _command("pdfinfo", "-meta", str(path.resolve())),
                          _command("strings", str(path.resolve())))
    if path.suffix.lower() not in {".txt", ".tex", ".md", ".markdown"}:
        raise ValueError("UNSUPPORTED_INPUT")
    return text_checks(path.read_text(encoding="utf-8-sig"), ai_assisted, allowed_owners)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--ai-assisted", choices=("true", "false"), required=True)
    parser.add_argument("--allow-github-owner", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        checks = inspect(args.file, args.ai_assisted == "true", args.allow_github_owner)
    except (OSError, UnicodeError, ValueError):
        print(json.dumps({"status": "ERROR", "reason": "UNREADABLE_OR_UNSUPPORTED_INPUT"}))
        return 2
    status = "FAIL" if "FAIL" in checks.values() else "SKIPPED" if "SKIPPED" in checks.values() else "PASS"
    print(json.dumps({"status": status, "checks": checks}, sort_keys=True))
    return {"PASS": 0, "FAIL": 1, "SKIPPED": 2}[status]

if __name__ == "__main__":
    sys.exit(main())
