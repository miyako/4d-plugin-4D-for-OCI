#!/usr/bin/env python3
"""Extract the command reference from the 2004 *4D for OCI* guide.

Run once (the PDFs themselves are not committed):

    pdftotext -layout references/4D_for_OCI8_2004.pdf /tmp/oci-guide.txt
    pdftotext -layout references/4D_for_OCI8_2004_Addendum.pdf /tmp/oci-addendum.txt
    python3 site/scripts/extract-commands.py /tmp/oci-guide.txt /tmp/oci-addendum.txt

Writes site/reference/commands.json — parameter names, types, directions and
descriptions in the same shape the OCI site's gen-reference.py uses.
"""

import json
import re
import sys
from pathlib import Path

site = Path(__file__).resolve().parent.parent
text = Path(sys.argv[1]).read_text()
addendum = Path(sys.argv[2]).read_text() if len(sys.argv) > 2 else ""

TYPES = ("Longint", "String", "Text", "Real", "Date", "Time", "Blob",
         "Picture", "Array", "Boolean", "Integer", "Pointer")
TYPE_RE = "|".join(TYPES)

# Page furniture to drop: running heads, rules, page numbers, theme heads.
NOISE = re.compile(
    r"^(?:\s*4D for OCI(?: Language Reference| Addendum)?\s*\d*\s*$"
    r"|\s*version 6\.7\.1\s*$|\s*_{10,}\s*$|\s*\d+\s+4D for OCI.*$"
    r"|\s*\d+\s*$)")

# Command header: "OCILogon (envhp; errhp; ...) → status" — the parameter
# list may wrap onto the next line. Parameterless forms exist too:
# "OCIGetTnsnamesPath → String", "OCICleanUp → status". The addendum prints
# the name twice ("OCIGetEnv   OCIGetEnv (envVar;value) → Longint").
HEAD_START = re.compile(r"^(?:OCI[A-Za-z0-9]+\s+)?OCI[A-Za-z0-9]+\s*\(")
NAME_ONLY = re.compile(r"^(OCI[A-Za-z0-9]+)\s*→\s*(\w+)\s*$")
ROW = re.compile(rf"^(\S+)\s{{2,}}({TYPE_RE})\s+([→←↔])\s*(.*?)\s*$")
RESULT = re.compile(rf"^(?:status|Function result)\s+({TYPE_RE})\s+([→←↔])\s*(.*?)\s*$")


def clean(lines):
    return [NOISE.sub("", l).rstrip() for l in lines]


def find_headers(lines):
    """Return [(line_index, name, signature_text)] for every command."""
    heads = []
    i = 0
    while i < len(lines):
        l = lines[i]
        m = NAME_ONLY.match(l)
        if m:
            heads.append((i, m.group(1), l.strip()))
            i += 1
            continue
        if HEAD_START.match(l):
            # Accumulate until the '→' return marker (signatures wrap).
            sig = l.strip()
            j = i
            while "→" not in sig and j + 1 < len(lines) and j - i < 4:
                j += 1
                sig += " " + lines[j].strip()
            name = re.match(r"^(?:OCI[A-Za-z0-9]+\s+)?(OCI[A-Za-z0-9]+)", sig).group(1)
            heads.append((i, name, re.sub(r"\s+", " ", sig).strip()))
            i = j + 1
            continue
        i += 1
    return heads


def parse_block(lines, start, end):
    """Parse the parameter table and description out of one command block."""
    block = lines[start:end]
    signature = block[0].strip()
    ret = None
    m = re.search(r"→\s*(\w+)\s*$", signature)
    if m:
        ret = m.group(1)

    params, result = [], None
    in_params = False
    desc_start = None
    for j, l in enumerate(block[1:], start=1):
        s = l.strip()
        if s == "Parameter" or s.startswith("Parameter "):
            in_params = True
            continue
        if in_params:
            rm = RESULT.match(s)
            if rm:
                result = {"type": rm.group(1), "dir": rm.group(2),
                          "desc": rm.group(3)}
                in_params = False
                continue
            pm = ROW.match(s)
            if pm:
                params.append({"name": pm.group(1), "type": pm.group(2),
                               "dir": pm.group(3), "desc": pm.group(4)})
                continue
            if s == "":
                continue
            in_params = False
        if s == "Description":
            desc_start = j + 1
            break

    description = ""
    if desc_start is not None:
        buf = []
        for l in block[desc_start:]:
            s = l.strip()
            if not s:
                if buf:
                    break
                continue
            if (s.startswith(("Example", "Note:", "Syntax", "OCI"))
                    or HEAD_START.match(s) or NAME_ONLY.match(s)):
                break
            buf.append(s)
        description = " ".join(buf)

    return {"name": None, "signature": signature, "return": ret,
            "params": params, "result": result, "description": description}


def extract(lines):
    heads = find_headers(lines)
    commands = []
    seen = set()
    for idx, (i, name, sig) in enumerate(heads):
        if name in seen:
            continue
        seen.add(name)
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        c = parse_block(lines, i, end)
        c["name"] = name
        commands.append(c)
    return commands


commands = extract(clean(text.split("\n")))
# The 2004 guide spells it OCILobEnabledBuffering; the clone renamed it.
for c in commands:
    if c["name"] == "OCILobEnabledBuffering":
        c["name"] = "OCILobEnableBuffering"
        c["signature"] = c["signature"].replace("OCILobEnabledBuffering", "OCILobEnableBuffering")
        c["description"] = c["description"].replace("OCILobEnabledBuffering", "OCILobEnableBuffering")
print(f"main guide: {len(commands)} commands")

if addendum:
    add = extract(clean(addendum.split("\n")))
    have = {c["name"] for c in commands}
    for c in add:
        if c["name"] not in have:
            commands.append(c)
            print(f"addendum adds: {c['name']}")

# Drop non-plugin entries the guide documents but the clone does not ship
# (e.g. OCICleanUp, superseded by OCITerminate).
SKIP = {"OCICleanUp"}
commands = [c for c in commands if c["name"] not in SKIP]

# Commands the clone added after the 2004 guide (Phase 2/3 work): the PDFs
# do not document them, so their reference entries are derived from the
# implementations in 4D-for-OCI-4dplugin.cpp. Signatures follow the
# manifest's &L/&T/&Z types and the OCIBindByPos/OCIDefineByPos layout,
# with the OCI date split into separate date and time pointers.
SUPPLEMENT = [
    {"name": "OCIBindDateByPos",
     "signature": "OCIBindDateByPos (stmtp; errhp; bindp_out; position; "
                  "date_ptr; time_ptr; dty; ind_ptr; rlen_ptr; rcode_ptr; "
                  "maxarr_len; mode) → status",
     "return": "status",
     "params": [
         {"name": "stmtp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "errhp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "bindp_out", "type": "Longint", "dir": "←", "desc": ""},
         {"name": "position", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "date_ptr", "type": "Pointer", "dir": "→", "desc": ""},
         {"name": "time_ptr", "type": "Pointer", "dir": "→", "desc": ""},
         {"name": "dty", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "ind_ptr", "type": "Pointer", "dir": "↔", "desc": ""},
         {"name": "rlen_ptr", "type": "Pointer", "dir": "↔", "desc": ""},
         {"name": "rcode_ptr", "type": "Pointer", "dir": "←", "desc": ""},
         {"name": "maxarr_len", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "mode", "type": "Longint", "dir": "→", "desc": ""},
     ],
     "result": {"type": "Longint", "dir": "←", "desc": "Error code"},
     "description": "Binds an Oracle DATE column by position. The 4D date "
                    "and time are passed as separate pointer parameters and "
                    "combined into an OCIDate buffer (SQLT_ODT). Added by the "
                    "clone; not in the 2004 guide."},
    {"name": "OCIBindDateByName",
     "signature": "OCIBindDateByName (stmtp; errhp; bindp_out; placeholder; "
                  "date_ptr; time_ptr; dty; ind_ptr; rlen_ptr; rcode_ptr; "
                  "maxarr_len; curelep) → status",
     "return": "status",
     "params": [
         {"name": "stmtp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "errhp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "bindp_out", "type": "Longint", "dir": "←", "desc": ""},
         {"name": "placeholder", "type": "Text", "dir": "→", "desc": ""},
         {"name": "date_ptr", "type": "Pointer", "dir": "→", "desc": ""},
         {"name": "time_ptr", "type": "Pointer", "dir": "→", "desc": ""},
         {"name": "dty", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "ind_ptr", "type": "Pointer", "dir": "↔", "desc": ""},
         {"name": "rlen_ptr", "type": "Pointer", "dir": "↔", "desc": ""},
         {"name": "rcode_ptr", "type": "Pointer", "dir": "←", "desc": ""},
         {"name": "maxarr_len", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "curelep", "type": "Longint", "dir": "→", "desc": ""},
     ],
     "result": {"type": "Longint", "dir": "←", "desc": "Error code"},
     "description": "Binds an Oracle DATE column by placeholder name. Like "
                    "OCIBindDateByPos but addressed by name. Added by the "
                    "clone; not in the 2004 guide."},
    {"name": "OCIDefineDateByPos",
     "signature": "OCIDefineDateByPos (stmtp; defnpp; errhp; position; "
                  "date_ptr; time_ptr; dty; ind_ptr; rlen_ptr; rcode_ptr; "
                  "mode) → status",
     "return": "status",
     "params": [
         {"name": "stmtp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "defnpp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "errhp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "position", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "date_ptr", "type": "Pointer", "dir": "←", "desc": ""},
         {"name": "time_ptr", "type": "Pointer", "dir": "←", "desc": ""},
         {"name": "dty", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "ind_ptr", "type": "Pointer", "dir": "→", "desc": ""},
         {"name": "rlen_ptr", "type": "Pointer", "dir": "↔", "desc": ""},
         {"name": "rcode_ptr", "type": "Pointer", "dir": "←", "desc": ""},
         {"name": "mode", "type": "Longint", "dir": "→", "desc": ""},
     ],
     "result": {"type": "Longint", "dir": "←", "desc": "Error code"},
     "description": "Defines an Oracle DATE result column by position; the "
                    "OCIDate is split back into separate 4D date and time "
                    "pointer outputs on fetch. Added by the clone; not in "
                    "the 2004 guide."},
    {"name": "OCITypeByName",
     "signature": "OCITypeByName (envhp; errhp; svchp; schema; type_name; "
                  "tdo_out) → status",
     "return": "status",
     "params": [
         {"name": "envhp", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "errhp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "svchp", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "schema", "type": "Text", "dir": "→", "desc": ""},
         {"name": "type_name", "type": "Text", "dir": "→", "desc": ""},
         {"name": "tdo_out", "type": "Longint", "dir": "←", "desc": ""},
     ],
     "result": {"type": "Longint", "dir": "←", "desc": "Error code"},
     "description": "Resolves an Oracle object/collection type name to a TDO "
                    "handle (pinned for the session). Requires an environment "
                    "created with OCI_OBJECT mode. Added by the clone; not "
                    "in the 2004 guide."},
    {"name": "OCIObjectNew",
     "signature": "OCIObjectNew (envhp; errhp; svchp; typecode; tdo; "
                  "instance_out) → status",
     "return": "status",
     "params": [
         {"name": "envhp", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "errhp", "type": "Longint", "dir": "↔", "desc": ""},
         {"name": "svchp", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "typecode", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "tdo", "type": "Longint", "dir": "→", "desc": ""},
         {"name": "instance_out", "type": "Longint", "dir": "←", "desc": ""},
     ],
     "result": {"type": "Longint", "dir": "←", "desc": "Error code"},
     "description": "Creates a new Oracle object or collection instance for "
                    "the session. Collection typecodes yield handles usable "
                    "by the OCIColl*/OCIIter*/OCITable* commands. Added by "
                    "the clone; not in the 2004 guide."},
]
have = {c["name"] for c in commands}
for c in SUPPLEMENT:
    if c["name"] not in have:
        commands.append(c)
        print(f"supplement adds: {c['name']}")

out = site / "reference/commands.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(commands, indent=1, ensure_ascii=False) + "\n")
for c in commands:
    print(f"{c['name']}: {len(c['params'])} params, ret={c['return']}, "
          f"desc={len(c['description'])} chars")
