# OCI Collection, Iterator and Nested-Table Commands — Implementation Notes

Audit and implementation notes for selectors 126–147
(`OCIColl*`, `OCIIter*`, `OCITable*` plus the `OCITypeByName`/
`OCIObjectNew` acquisition commands), per the collection
implementation spec. The commands are thin wrappers over the OCI
functions declared in `oracle/include/orl.h`, `ort.h` and `ori.h`.

## 1. OCI SDK audit

- **Headers:** `oracle/include/` — Instant Client SDK headers
  (`oci.h` pulls in `orl.h` at line ~4640, which declares all
  collection/iterator/table prototypes used here).
- **Libraries:** `oracle/macos-aarm64/libclntsh.dylib` (23.1, arm64)
  and `oracle/windows-x64` DLLs; both built from the same Instant
  Client 23.1 SDK, so prototypes and calling conventions are identical
  on both platforms. All 20 functions used are present in `orl.h` on
  both distributions.
- **Prototypes used** (verified against `orl.h`, not handwritten):

  ```c
  sword OCICollSize(OCIEnv*, OCIError*, const OCIColl*, sb4*);
  sb4   OCICollMax(OCIEnv*, const OCIColl*);
  sword OCICollGetElem(OCIEnv*, OCIError*, const OCIColl*, sb4,
                       boolean*, void**, void**);
  sword OCICollAssignElem(OCIEnv*, OCIError*, sb4,
                          const void*, const void*, OCIColl*);
  sword OCICollAssign(OCIEnv*, OCIError*, const OCIColl*, OCIColl*);
  sword OCICollAppend(OCIEnv*, OCIError*, const void*,
                      const void*, OCIColl*);
  sword OCICollTrim(OCIEnv*, OCIError*, sb4, OCIColl*);
  sword OCIIterCreate(OCIEnv*, OCIError*, const OCIColl*, OCIIter**);
  sword OCIIterDelete(OCIEnv*, OCIError*, OCIIter**);
  sword OCIIterInit(OCIEnv*, OCIError*, const OCIColl*, OCIIter*);
  sword OCIIterGetCurrent(OCIEnv*, OCIError*, const OCIIter*,
                          void**, void**);
  sword OCIIterNext(OCIEnv*, OCIError*, OCIIter*,
                    void**, void**, boolean*);
  sword OCIIterPrev(OCIEnv*, OCIError*, OCIIter*,
                    void**, void**, boolean*);
  sword OCITableSize(OCIEnv*, OCIError*, const OCITable*, sb4*);
  sword OCITableExists(OCIEnv*, OCIError*, const OCITable*,
                       sb4, boolean*);
  sword OCITableDelete(OCIEnv*, OCIError*, sb4, OCITable*);
  sword OCITableFirst(OCIEnv*, OCIError*, const OCITable*, sb4*);
  sword OCITableLast(OCIEnv*, OCIError*, const OCITable*, sb4*);
  sword OCITableNext(OCIEnv*, OCIError*, sb4,
                     const OCITable*, sb4*, boolean*);
  sword OCITablePrev(OCIEnv*, OCIError*, sb4,
                     const OCITable*, sb4*, boolean*);
  ```

  `OCITable` is `typedef OCIColl OCITable` (`orl.h:2900`), so a
  collection handle serves both families; OCI itself rejects table
  operations on VARRAYs.

## 2. Object mode

Every `OCIColl*`/`OCIIter*`/`OCITable*` function documents
"OCI environment handle **initialized in object mode**". `OCI_OBJECT`
(`0x00000002`, `oci.h:1662`) is OR-able into the `OCIEnvCreate` mode
argument, which the existing `OCIEnvCreate` command already passes
through unchanged:

```4d
OCIEnvCreate($envhp; OCI_OBJECT)   // or OCI_DEFAULT | OCI_OBJECT
```

The plugin does **not** force the flag — that would change the
semantics of an existing public command. Callers using collection
commands must create the environment with `OCI_OBJECT`; `test_collection`
demonstrates this. Calling collection commands on a non-object
environment surfaces whatever status OCI returns (typically
`OCI_ERROR` recorded on the error handle).

## 3. Collection acquisition

**Resolved** by two commands appended at selectors 146–147
(theme `4D for OCI : Object`), the minimal OCI-faithful pair needed
to obtain a standalone collection:

```c
sword OCITypeByName(OCIEnv*, OCIError*, const OCISvcCtx*,
                    const oratext *schema_name, ub4,
                    const oratext *type_name, ub4,
                    const oratext *version_name, ub4,
                    OCIDuration, OCITypeGetOpt, OCIType **tdo);
sword OCIObjectNew(OCIEnv*, OCIError*, const OCISvcCtx*,
                   OCITypeCode, OCIType*, void *table,
                   OCIDuration, boolean, void **instance);
```

- `OCITypeByName(envhp; errhp; svchp; schema; type; tdo)` pins the
  named type in the object cache and returns a handle to the `OCIType*`
  TDO. `schema` may be empty (caller's default schema); `type` is
  case-sensitive (uppercase for SQL-created types). Internally fixed:
  `version_name=NULL`, `pin_duration=OCI_DURATION_SESSION`,
  `get_option=OCI_TYPEGET_ALL`.
- `OCIObjectNew(envhp; errhp; svchp; typecode; tdo; instance)` creates
  a standalone object-cache instance. Internally fixed: `table=NULL`,
  `duration=OCI_DURATION_SESSION`, `value=TRUE`. For collection
  typecodes (`OCI_TYPECODE_NAMEDCOLLECTION` = `SQLT_NCO` = 122, or the
  builtin `OCI_TYPECODE_VARRAY`/`OCI_TYPECODE_TABLE`) the instance **is
  an `OCIColl*`** registered as `OCI_PT_COLL`, directly usable by all
  20 collection/iterator/table commands.

Typical 4D flow:

```4d
$st:=OCIEnvCreate($envhp; OCI_OBJECT)
$st:=OCILogon($svchp; $errhp; $envhp; $user; $pass; $db)
$st:=OCITypeByName($envhp; $errhp; $svchp; ""; "OCI_TEST_NUMBER_VARRAY"; $tdo)
$st:=OCIObjectNew($envhp; $errhp; $svchp; SQLT_NCO; $tdo; $coll)
// $coll is now an OCIColl* handle: OCICollAppend/OCICollSize/...
```

**Why this pair and not `OCIDefineObject`:** the fetch path
(`OCIDefineByPos` with `SQLT_NTY` + `OCIDefineObject` + `OCIStmtFetch`)
fills `pgvpp` at fetch time, so exposing it faithfully would require a
persistent per-define slot registry *and* a post-fetch retrieval
command — more surface than the create path. `OCIObjectNew` gives a
fully functional `OCIColl*` with two commands and no deferred state.
Fetching collections stored in table rows remains a documented
follow-up (see §8).

This matches the **original** "4D for OCI" plugin's limitation: its
documented command surface is the same 145 commands (verified against
the 4D v15/v20 online docs), it passed raw pointers as Longints, and
its own "Examples of use" section contains no collection example. The
original had no acquisition path either; the two commands added here
close that gap.

## 4. Parameter mapping (4D param → OCI argument)

All parameters are Longints; handle parameters are IDs into
`OCIHandleTable`, never raw pointers.

| Command | Params (in order) |
|---|---|
| `OCICollAppend` | env, err, elem, elemind, coll |
| `OCICollAssign` | env, err, rhs, lhs |
| `OCICollAssignElem` | env, err, index, elem, elemind, coll |
| `OCICollGetElem` | env, err, coll, index, exists, elem, elemind |
| `OCICollMax` | env, coll → returns `sb4` bound as the function result |
| `OCICollSize` | env, err, coll, size |
| `OCICollTrim` | env, err, trim_num, coll |
| `OCIIterCreate` | env, err, coll, itr (out) |
| `OCIIterDelete` | env, err, itr |
| `OCIIterInit` | env, err, coll, itr |
| `OCIIterGetCurrent` | env, err, itr, elem, elemind |
| `OCIIterNext` | env, err, itr, elem, elemind, eoc |
| `OCIIterPrev` | env, err, itr, elem, elemind, boc |
| `OCITableDelete` | env, err, index, tbl |
| `OCITableExists` | env, err, tbl, index, exists |
| `OCITableFirst` | env, err, tbl, index (out) |
| `OCITableLast` | env, err, tbl, index (out) |
| `OCITableNext` | env, err, index, tbl, next_index, exists |
| `OCITablePrev` | env, err, index, tbl, prev_index, exists |
| `OCITableSize` | env, err, tbl, size |

Notes:

- Parameter order follows the OCI C prototype for every command —
  e.g. `OCITableDelete(env, err, index, tbl)` takes the index before
  the table, while `OCITableExists(env, err, tbl, index, exists)`
  takes the table first. This matches the original plugin's
  documented signatures.
- `OCICollMax` is the only command whose OCI prototype has no error
  handle and returns `sb4` rather than `sword`. It returns the upper
  bound directly (0 = unbounded); invalid handles return `OCI_ERROR`
  (-1), which cannot collide with a valid bound.
- `index`/`trim_num` are `PA_long32` → `sb4` (both signed 32-bit, no
  truncation). The OCI index base is preserved — the wrapper does not
  assume 0- or 1-based indexing.
- `exists`/`eoc`/`boc` are OCI `boolean` (typedef `int`) written as
  0/1 Longints.

## 5. Handle representation and ownership

New handle-table type tags (`oci_bridge.h`), all outside the
`OCI_HTYPE_*` (1–40) and `OCI_DTYPE_*` (50+) ranges:

| Tag | Points to | Ownership |
|---|---|---|
| `OCI_PT_COLL` | `OCIColl*` descriptor | **Borrowed** — owned by the OCI object cache or the define/bind buffer it came from. Never freed by the plugin; dropping the table entry only drops the reference. |
| `OCI_PT_ITER` | `OCIIter*` | Owned by the OCI object cache; released **only** by `OCIIterDelete`. `OCIHandleFree`/`OCIDescriptorFree` refuse it. |
| `OCI_PT_ELEM` | element or null-indicator pointer | **Borrowed** from the collection — valid until the collection is mutated/freed or the object cache is flushed. Registered with `parent` = owning collection handle ID. |
| `OCI_PT_TDO` | `OCIType*` type descriptor | **Borrowed** — pinned in the OCI object cache by `OCITypeByName` (`OCI_DURATION_SESSION`); released at session end or cache flush. |
| `OCI_PT_OBJECT` | object-cache instance from `OCIObjectNew` (non-collection typecode) | **Borrowed** — session-duration value; no operations exposed yet. |

`OCIHandleTable` entries now carry an optional `parent` ID.
`remove()` cascade-erases children, so releasing a collection handle
invalidates its iterators and element refs; `OCIIterInit` re-points an
iterator's recorded parent when OCI reuses it for another collection.

Element/indicator **inputs** (`elem`, `elemind` on Append/AssignElem)
resolve any registered pointer that is not itself an `OCI_HTYPE_*`
handle — element representation is collection-type-dependent
(`OCINumber*`, `OCIString**`, `OCIRef**`, object pointers, nested
collections). ID 0 maps to `NULL`; for `elemind`, NULL means "element
is not NULL" per the OCI docs, so appending a NULL element requires an
indicator pointer obtained e.g. from `OCICollGetElem` on an existing
NULL element.

## 6. Error handling and outputs

- All commands return the real OCI status through `oci_check()`
  (`OCI_SUCCESS`, `OCI_SUCCESS_WITH_INFO`, `OCI_ERROR`,
  `OCI_INVALID_HANDLE`, …); no unconditional `OCI_ERROR` remains.
- Output parameters are initialized to 0 before the OCI call and only
  overwritten on `OCI_SUCCESS`.
- `OCIIterCreate` writes handle ID 0 on failure; `OCIIterDelete`
  removes the table entry after the call because OCI sets the iterator
  pointer to NULL before returning (documented contract).
- `OCIHandleFree`/`OCIDescriptorFree` were tightened: they no longer
  pass plugin-tagged pointers to `OCIHandleFree`/`OCIDescriptorFree`
  (which would be invalid — these are not OCI handles/descriptors).

## 7. Thread safety

The handle table is mutex-protected and the mutex is never held across
an OCI call. However, `threadSafe:true` in the manifest is a promise:
concurrent commands on the **same** collection or iterator are only as
safe as OCI itself — OCI object-cache objects are not generally safe
for unsynchronized concurrent mutation. Safe usage is: distinct
collections/iterators per thread, or external serialization per
collection. This limitation is inherent to OCI and identical to the
original plugin; the manifest flag is unchanged.

## 8. Tests

`test_collection.4dm` (replaces `test_stubs.4dm`, wired into
`test_all`) runs without a database and asserts that all 22 commands
(126–147) reject null/wrong-type handles with `OCI_ERROR` and reset
outputs — proving the wrappers are live code paths, not stubs. It also
exercises `OCITypeByName` against a session-less service handle to
confirm OCI itself returns `OCI_ERROR`.

DB-backed behavioral tests (append/assign/elem/iter/table semantics,
NULL elements, sparse nested tables, lifecycle, and the §3 acquisition
flow) require an Oracle object-mode environment and a logged-on
session. Suggested schema:

```sql
CREATE TYPE OCI_TEST_NUMBER_VARRAY AS VARRAY(5) OF NUMBER;
CREATE TYPE OCI_TEST_NUMBER_NT AS TABLE OF NUMBER;
CREATE TABLE OCI_TEST_COLLECTIONS (
    ID NUMBER PRIMARY KEY,
    VARRAY_VALUE OCI_TEST_NUMBER_VARRAY,
    NESTED_VALUE   OCI_TEST_NUMBER_NT
);
```

## 9. Compatibility statement

- Selectors 126–145 and all pre-existing manifest signatures
  unchanged; `OCITypeByName`/`OCIObjectNew` were **appended** at
  selectors 146–147 (new theme `4D for OCI : Object`), so every prior
  command keeps its selector number.
- The other 125 commands are untouched except two defensive guards in
  `OCIHandleFree`/`OCIDescriptorFree` that only affect the new
  plugin-tagged handle types (which could not exist before).
- `constants.xlf` unchanged — `OCI_OBJECT` and `SQLT_NCO` (= 122 =
  `OCI_TYPECODE_NAMEDCOLLECTION`) were already defined.
- Known follow-ups: row-fetch of stored collections (`OCIDefineObject`
  path), object bind (`OCIBindObject`), `OCIObjectGetAttr`/
  `OCIObjectSetAttr`, `OCIObjectPin`/`Unpin`, `OCIObjectFree`, and
  element value conversion helpers for common element types.
