#!/usr/bin/env python3
"""Generate the command reference pages under src/content/docs/reference/.

Inputs:
  4D-for-OCI/manifest.json       command order, themes and 4D type tokens — via
                                 the repo checkout
  site/reference/commands.json   parameter names, directions and descriptions
                                 extracted once from the 2004 *4D for OCI*
                                 reference guide and its addendum
                                 (references/4D_for_OCI8_2004*.pdf, not
                                 committed; regenerate with
                                 scripts/extract-commands.py)

Output: site/src/content/docs/reference/<group>.mdx — committed documentation,
regenerate after manifest.json changes:

    python3 site/scripts/gen-reference.py
    OCI_REPO=/path/to/checkout python3 site/scripts/gen-reference.py
"""

import json
import os
import re
import sys
from pathlib import Path

site = Path(__file__).resolve().parent.parent
repo = Path(os.environ.get("OCI_REPO") or site.parent)

# Manifest tokens (&L etc.) -> 4D v21 types shown on the site.
MANIFEST_TYPES = {"T": "Text", "L": "Longint", "R": "Real", "I": "Integer",
                  "D": "Date", "H": "Time", "P": "Picture", "O": "Blob",
                  "Z": "Pointer"}
# PDF types -> 4D v21 types.
PDF_TYPES = {"String": "Text", "Text": "Text", "Integer": "Integer",
             "Longint": "Longint", "Real": "Real", "Date": "Date",
             "Time": "Time", "Blob": "Blob", "Picture": "Picture",
             "Array": "Array", "Boolean": "Boolean", "Pointer": "Pointer"}
# The 2004 guide calls the function result "status"; the plugin returns a
# Longint OCI status code.
PDF_RET = {"status": "Longint", "String": "Text", "Text": "Text",
           "Longint": "Longint", "Real": "Real"}

# (slug, title, blurb, predicate(name, theme))
GROUPS = [
    ("connection", "Connection", "environment, handles, logon and session control",
     lambda n, t: t.endswith("Connection")),
    ("datatype", "Statements and attributes", "prepare, bind, define, fetch, errors and describes",
     lambda n, t: t.endswith("Datatype")),
    ("transaction", "Transactions", "start, commit, rollback and two-phase control",
     lambda n, t: t.endswith("Transaction")),
    ("extras", "Environment extras", "termination, error callback and TNS/env helpers",
     lambda n, t: t.endswith("Extras")),
    ("types", "Type cache", "object-cache pin, mark, refresh and flush",
     lambda n, t: t.endswith("Types")),
    ("math", "NUMBER math", "OCINumber arithmetic, logarithms and conversions",
     lambda n, t: t.endswith("Math")),
    ("lob", "Large objects", "LOB read/write, files, temporary LOBs and durations",
     lambda n, t: t.endswith("LOB")),
    ("date", "Dates", "OCIDate arithmetic, text conversion and date bind/define",
     lambda n, t: t.endswith("Relational")
     and (n.startswith("OCIDate") or "BindDate" in n or "DefineDate" in n)),
    ("ref", "References", "OCIRef assign, hex conversion and comparison",
     lambda n, t: n.startswith("OCIRef")),
    ("raw", "RAW", "OCIRaw allocation, assignment and pointer access",
     lambda n, t: n.startswith("OCIRaw")),
    ("collection", "Collections", "OCIColl append, assign, element access and trim",
     lambda n, t: n.startswith("OCIColl")),
    ("iterator", "Iterators", "OCIIter traversal over collections and tables",
     lambda n, t: n.startswith("OCIIter")),
    ("table", "Nested tables", "OCITable first/last/next/prev navigation",
     lambda n, t: n.startswith("OCITable")),
    ("object", "Objects", "type lookup and object instantiation",
     lambda n, t: t.endswith("Object")),
]

GROUP_NOTES = {
    "connection": """
## Handles, not pointers

Every OCI handle (environment, error, server, service context, session,
statement, descriptor, LOB locator, …) is stored in the plugin's internal
handle table and exposed to 4D as a **Longint ID**. Pass that ID wherever a
`Longint` handle parameter is expected; `0` means "no handle". Handles are
released with `OCIHandleFree` (or implicitly for children when their parent
is freed) — always free what you allocate.

`OCILogon` returns a *service context* handle; `OCISessionBegin`/`OCISessionEnd`
manage the session on it. `OCIEnvCreate` must run before any other command;
`OCITerminate` ends the environment. `OCIOnErrCall` installs a 4D method that
receives OCI errors (`$1` = error code, `$2` = handle ID).
""",
    "datatype": """
## Statements, binds and defines

The flow mirrors OCI: allocate a statement handle (`OCIHandleAlloc` with
`OCI_HTYPE_STMT`), `OCIStmtPrepare` the SQL, `OCIBindByPos`/`OCIBindByName`
(or the `*Date*` variants for DATE columns) input values, `OCIStmtExecute`,
then `OCIStmtFetch` — each fetched row writes back into the variables
registered with `OCIDefineByPos`/`OCIDefineDateByPos`.

`OCIErrorGet` reads the Oracle error number/message off an error handle;
`OCIStmtGetBindInfo`, `OCIDescribeAnyText`/`OCIDescribeAnyVal` and the
`OCIAttrGet*`/`OCIAttrSet*` commands expose metadata and attributes.
`OCIServerVersion` returns the connected database version.
""",
    "extras": """
## Environment helpers

`OCIGetEnv`/`OCISetEnv` read and write the `ORACLE_HOME`, `ORA_NLS33` and
`TNS_ADMIN` variables the plugin uses to locate the Instant Client; see the
2004 addendum for the platform defaults. `OCIGetTnsnamesPath` returns the
resolved TNS names directory. `OCITerminate` shuts the environment down and
`OCIOnErrCall("")` restores default error handling.
""",
    "types": """
## Object-cache control

`OCICache*` commands manage the OCI object cache for a service context:
`OCICacheRefresh`/`OCICacheFlush`/`OCICacheFree` refresh or release cached
objects, `OCICacheUnmark`/`OCICacheUnpin` drop pin/mark state. They matter
once you work with object and collection types — see
[Collections, iterators and tables](../../docs/collections/) for the full
object-model workflow.
""",
    "math": """
## OCINumber values

The `OCINumber*` commands are **not** handle-based: they convert 4D `Real`
values to Oracle `NUMBER`, apply the OCI math function, and write the
`Real` result back into the trailing parameter — e.g.
`OCINumberAdd(errhp; number1; number2; result)`. `OCINumberFromText` /
`OCINumberToText` convert between text and `Real` with a format string.
""",
    "lob": """
## LOB locators and files

A LOB column value is a *locator* handle: read/write/append/trim/erase it
with the `OCILob*` data commands — `OCILobRead`/`OCILobWrite` transfer whole
4D `Blob`s at a byte offset — or stream it through the `OCILobFile*`
file API (`OCILobFileSetName` + `OCILobFileOpen`, then `OCILobLoadFromFile` /
`OCILobFileClose`). `OCILobCreateTemporary`/`OCILobFreeTemporary` manage
session-temporary LOBs; `OCILobEnableBuffering`/`DisableBuffering` and
`OCILobFlushBuffer` control client-side buffering. `OCIDuration*` brackets
operations whose duration must be timed.
""",
    "date": """
## Oracle DATE vs 4D Date/Time

Oracle `DATE` carries date *and* time; 4D splits them. The `OCIDate*`
commands convert and do arithmetic (`OCIDateAddDays`, `OCIDateAddMonths`,
`OCIDateFromText`, `OCIDateToText`, `OCIDateSysDate`, `OCIDateLastDay`,
`OCIDateNextDay`, `OCIDateZoneToZone`). For bind/define, use
`OCIBindDateByPos`/`OCIBindDateByName`/`OCIDefineDateByPos`, which take
separate 4D date and time pointer parameters.
""",
    "ref": """
## References (REF)

`OCIRef*` commands manipulate Oracle `REF` values — assign, clear, compare,
and convert to/from hex. `OCIRefFromHex`/`OCIRefToHex`/`OCIRefHexSize` are
useful for storing references as text.
""",
    "raw": """
## RAW values

`OCIRaw*` commands wrap Oracle `RAW`/`LONG RAW` values: allocate a sized
buffer (`OCIRawAllocSize`), assign bytes or another RAW, resize, and read
the raw pointer (`OCIRawPtr`) for byte-level access.
""",
    "collection": """
## VARRAYs and nested tables

A collection instance (from `OCIObjectNew` with a collection typecode, or
defined/fetched from a column) supports `OCICollAppend`,
`OCICollAssignElem`, `OCICollGetElem`, `OCICollAssign`, `OCICollSize`,
`OCICollMax` and `OCICollTrim`. Elements are themselves handles — for
scalar collections they are `OCINumber`/RAW/DATE handles.
""",
    "iterator": """
## Iterating collections and tables

`OCIIterCreate` builds an iterator over a collection or nested table;
`OCIIterInit` positions it, then `OCIIterNext`/`OCIIterPrev` walk elements
and `OCIIterGetCurrent` reads the current one. `OCIIterDelete` releases it —
it is a child of its collection handle.
""",
    "table": """
## Nested-table access

`OCITable*` commands index into a nested table directly without an
iterator: `OCITableFirst`/`OCITableLast`/`OCITableNext`/`OCITablePrev`
return element handles, `OCITableExists`/`OCITableDelete`/`OCITableSize`
manage membership.
""",
    "object": """
## Object types and instances

`OCITypeByName` resolves a schema.type name to a TDO handle (requires an
`OCI_OBJECT`-mode environment); `OCIObjectNew` instantiates it for the
session. For collection typecodes the result is usable by every
`OCIColl*`/`OCIIter*`/`OCITable*` command.
""",
}

# ---------------------------------------------------------------------------
# 4D-for-OCI/manifest.json: name -> (group slug, type tokens, return token)

manifest = json.loads((repo / "4D-for-OCI/manifest.json").read_text())
commands = []
for c in manifest["commands"]:
    m = re.match(r"(OCI\w+)\(([^)]*)\)(?::([A-Za-z0-9]+))?", c["syntax"])
    if not m:  # "OCITerminate:L" / "OCIGetTnsnamesPath:T"
        m2 = re.match(r"(OCI\w+):([A-Za-z0-9]+)", c["syntax"])
        name, args, ret = m2.group(1), "", m2.group(2)
    else:
        name, args, ret = m.group(1), m.group(2), m.group(3)
    tokens = [MANIFEST_TYPES.get(t.lstrip("&"), t) for t in args.split(";") if t]
    theme = c.get("theme", "")
    slug = next((g for g, _, _, pred in GROUPS if pred(name, theme)), "query")
    commands.append({"name": name, "theme": slug,
                     "types": tokens, "ret": MANIFEST_TYPES.get(ret, ret or "")})

order = [c["name"] for c in commands]
by_name = {c["name"]: c for c in commands}

# PDF extract: name -> params (name, dir, desc), description, return
pdf = {e["name"]: e for e in
       json.loads((site / "reference/commands.json").read_text())}


# The 2004 guide and this implementation disagree on the parameter list of
# these commands (the clone simplified several signatures). Render the
# implemented signature — names and directions follow the cmd_* comments in
# 4D-for-OCI-4dplugin.cpp; types follow manifest.json.
P = lambda name, typ, dir, desc="": {"name": name, "type": typ, "dir": dir, "desc": desc}
OVERRIDES = {
    "OCIStmtGetBindInfo": [
        P("stmtp", "Longint", "↔"), P("errhp", "Longint", "↔"),
        P("found_out", "Longint", "←"), P("max_binds", "Longint", "→"),
        P("names_ptr", "Pointer", "←"), P("schemas_ptr", "Pointer", "←"),
        P("ind_names_ptr", "Pointer", "←"), P("dups_ptr", "Pointer", "←")],
    "OCIOnErrCall": [P("methodName", "Text", "→",
        "4D method invoked on OCI errors ($1 = code, $2 = handle); \"\" restores default handling")],
    "OCISetEnv": [P("envVar", "Text", "→"), P("value", "Text", "→")],
    "OCICacheRefresh": [
        P("envhp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("svchp", "Longint", "→"), P("option", "Longint", "→"),
        P("context", "Longint", "→")],
    "OCINumberSub": [
        P("errhp", "Longint", "↔"), P("number1", "Real", "→"),
        P("number2", "Real", "→"), P("result", "Real", "←")],
    "OCILobCreateTemporary": [
        P("svchp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("locp", "Longint", "↔"), P("csid", "Longint", "→"),
        P("csform", "Longint", "→"), P("lobtype", "Longint", "→")],
    "OCILobRead": [
        P("svchp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("locp", "Longint", "↔"), P("offset", "Longint", "→"),
        P("blob_out", "Blob", "←")],
    "OCILobWrite": [
        P("svchp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("locp", "Longint", "↔"), P("offset", "Longint", "→"),
        P("blob_in", "Blob", "→")],
    "OCIDurationBegin": [
        P("envhp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("svchp", "Longint", "→"), P("duration", "Longint", "↔")],
    "OCIRawAllocSize": [
        P("envhp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("raw_handle", "Longint", "↔"), P("alloc_size_out", "Longint", "←")],
    "OCIIterCreate": [
        P("envhp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("coll", "Longint", "→"), P("itr_out", "Longint", "←")],
    "OCIIterGetCurrent": [
        P("envhp", "Longint", "→"), P("errhp", "Longint", "↔"),
        P("itr", "Longint", "→"), P("elem_out", "Longint", "←"),
        P("elemind_out", "Longint", "←")],
}
OVERRIDE_NOTES = {
    "OCIStmtGetBindInfo": "The clone returns the bind count plus four "
        "pointer-receivers for names, schemas, indicator names and duplicates; "
        "the 2004 guide documents a different signature.",
    "OCIOnErrCall": "The clone takes only the method name — $1/$2 are implicit.",
    "OCISetEnv": "The clone takes (name; value); the addendum's longer form "
        "was simplified.",
    "OCINumberSub": "The clone's OCINumber* commands work on 4D Reals, not "
        "OCI NUMBER handles.",
    "OCILobRead": "Reads from `offset` to the end of the LOB into a Blob "
        "(the 2004 guide's amount/offset scheme was simplified).",
    "OCILobWrite": "Writes a whole Blob at `offset` (simplified vs the "
        "2004 guide).",
}


def esc(s):
    return s.replace("|", "\\|")


def render_command(name):
    e = pdf[name]
    info = by_name[name]
    types = info["types"]
    pdf_params = e["params"]
    override = OVERRIDES.get(name)
    if override:
        pdf_params = override
    elif len(types) != len(pdf_params):
        print(f"warning: {name}: {len(types)} manifest types vs "
              f"{len(pdf_params)} pdf params", file=sys.stderr)

    parts = []
    for i, p in enumerate(pdf_params):
        typ = types[i] if i < len(types) else PDF_TYPES.get(p["type"], p["type"])
        direction = p["dir"] or ""
        suffix = {"→": "", "←": "←", "↔": "↔"}.get(direction, "")
        parts.append(f"{p['name']}: {typ}{suffix}")
    sig_params = "; ".join(parts) if parts else ""
    ret = info["ret"] or PDF_RET.get(e["return"] or "", e["return"] or "")
    signature = f"`{name}({sig_params})" + (f" : {ret}" if ret else "") + "`"

    lines = [f"### `{name}`", "", signature, ""]
    if pdf_params:
        lines += ["| Parameter | Type | Description |", "|---|---|---|"]
        for i, p in enumerate(pdf_params):
            typ = types[i] if i < len(types) else PDF_TYPES.get(p["type"], p["type"])
            arrow = {"→": "→", "←": "←", "↔": "↔"}.get(p["dir"], "")
            desc = esc(p["desc"])
            if arrow:
                desc = f"{arrow} {desc}"
            lines.append(f"| `{p['name']}` | {typ} | {desc} |")
        lines.append("")
    if e["result"] and e["result"].get("desc") and name not in OVERRIDES:
        lines.append(f"**Returns:** {esc(e['result']['desc'])}")
        lines.append("")
    if e["description"] and name not in OVERRIDES:
        lines.append(esc(e["description"]))
        lines.append("")
    if name in OVERRIDE_NOTES:
        lines.append(f"> {esc(OVERRIDE_NOTES[name])}")
        lines.append("")
    return "\n".join(lines)


outdir = site / "src/content/docs/reference"
outdir.mkdir(parents=True, exist_ok=True)

for idx, (group, title, blurb, pred) in enumerate(GROUPS):
    names = [c["name"] for c in commands if c["theme"] == group]
    fm = (
        "---\n"
        f'title: "Command reference: {title}"\n'
        f'description: "{blurb} — signatures, parameters and behavior of the OCI* commands in this group."\n'
        "sidebar:\n"
        f"  order: {idx + 1}\n"
        "editUrl: false\n"
        "---\n\n"
    )
    body = (
        f"The {len(names)} command{'s' if len(names) != 1 else ''} of the *{title}* group, in manifest order. "
        "Parameter descriptions come from the 2004 reference guide and its addendum; signatures reflect "
        "this implementation. Commands are thin wrappers over the Oracle Call Interface — see "
        "[the user guide](../../guide/) for the handle model and typical flows.\n\n"
    )
    body += "\n".join(render_command(n) for n in names)
    body += GROUP_NOTES.get(group, "")
    (outdir / f"{group}.mdx").write_text(fm + body)
    print(f"reference/{group}.mdx: {len(names)} commands")
