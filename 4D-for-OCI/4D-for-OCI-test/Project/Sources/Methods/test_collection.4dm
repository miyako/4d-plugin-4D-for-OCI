//%attributes = {"invisible":true,"preemptive":"capable"}
// Collection, Iterator and Table commands — validation smoke tests.
// These tests require no Oracle database connection: they verify that
// all 20 commands (selectors 126-145) perform handle/type validation
// and return OCI_ERROR for invalid inputs instead of the old
// unconditional stub error.
//
// The acquisition commands (OCITypeByName / OCIObjectNew, selectors
// 146-147) are covered here for validation only. Obtaining a real
// OCIColl* end-to-end requires an Oracle object-mode environment and
// a logged-on session; the DB-backed cases are documented in
// docs/oci-collections.md.

var $status : Integer
var $envhp : Integer
var $errhp : Integer
var $dummy : Integer

// ---- Setup: object-mode environment + error handle ----
// Collection commands require OCI_OBJECT in the env mode.
$status:=OCIEnvCreate($envhp; OCI_OBJECT)
ASSERT($status=OCI_SUCCESS; "OCIEnvCreate(OCI_OBJECT) failed: "+String($status))
ASSERT($envhp#0; "OCIEnvCreate returned null handle")

$status:=OCIHandleAlloc($envhp; $errhp; OCI_HTYPE_ERROR)
ASSERT($status=OCI_SUCCESS; "OCIHandleAlloc error failed: "+String($status))

// A non-collection handle (env itself) must be rejected as 'coll'
$dummy:=$envhp

// ============================
// Collection commands (126-132)
// ============================

// OCICollAppend(env; err; elem; elemind; coll)
$status:=OCICollAppend($envhp; $errhp; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCICollAppend with null coll should fail")
$status:=OCICollAppend($envhp; $errhp; 0; 0; $dummy)
ASSERT($status=OCI_ERROR; "OCICollAppend with non-coll handle should fail")
$status:=OCICollAppend(0; $errhp; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCICollAppend with null env should fail")

// OCICollAssign(env; err; rhs; lhs)
$status:=OCICollAssign($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCICollAssign with null colls should fail")
$status:=OCICollAssign($envhp; $errhp; $dummy; $dummy)
ASSERT($status=OCI_ERROR; "OCICollAssign with non-coll handles should fail")

// OCICollAssignElem(env; err; index; elem; elemind; coll)
$status:=OCICollAssignElem($envhp; $errhp; 0; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCICollAssignElem with null coll should fail")
$status:=OCICollAssignElem($envhp; $errhp; 1; 0; 0; $dummy)
ASSERT($status=OCI_ERROR; "OCICollAssignElem with non-coll handle should fail")

// OCICollGetElem(env; err; coll; index; exists; elem; elemind)
$status:=OCICollGetElem($envhp; $errhp; 0; 0; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCICollGetElem with null coll should fail")
var $exists : Integer
var $elem : Integer
var $elemind : Integer
$status:=OCICollGetElem($envhp; $errhp; $dummy; 0; $exists; $elem; $elemind)
ASSERT($status=OCI_ERROR; "OCICollGetElem with non-coll handle should fail")
ASSERT($exists=0; "OCICollGetElem should reset exists on failure")
ASSERT($elem=0; "OCICollGetElem should reset elem on failure")
ASSERT($elemind=0; "OCICollGetElem should reset elemind on failure")

// OCICollMax(env; coll) — returns bound directly, OCI_ERROR (-1) on bad input
$status:=OCICollMax(0; 0)
ASSERT($status=OCI_ERROR; "OCICollMax with null handles should fail")
$status:=OCICollMax($envhp; $dummy)
ASSERT($status=OCI_ERROR; "OCICollMax with non-coll handle should fail")

// OCICollSize(env; err; coll; size)
$status:=OCICollSize($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCICollSize with null coll should fail")
$status:=OCICollSize($envhp; $errhp; $dummy; 0)
ASSERT($status=OCI_ERROR; "OCICollSize with non-coll handle should fail")

// OCICollTrim(env; err; trim_num; coll)
$status:=OCICollTrim($envhp; $errhp; 1; 0)
ASSERT($status=OCI_ERROR; "OCICollTrim with null coll should fail")
$status:=OCICollTrim($envhp; $errhp; 1; $dummy)
ASSERT($status=OCI_ERROR; "OCICollTrim with non-coll handle should fail")

// ============================
// Iterator commands (133-138)
// ============================

// OCIIterCreate(env; err; coll; itr_out)
var $itr : Integer
$status:=OCIIterCreate($envhp; $errhp; 0; $itr)
ASSERT($status=OCI_ERROR; "OCIIterCreate with null coll should fail")
ASSERT($itr=0; "OCIIterCreate should return 0 handle on failure")
$status:=OCIIterCreate($envhp; $errhp; $dummy; $itr)
ASSERT($status=OCI_ERROR; "OCIIterCreate with non-coll handle should fail")
ASSERT($itr=0; "OCIIterCreate should return 0 handle on failure")

// OCIIterDelete(env; err; itr)
$status:=OCIIterDelete($envhp; $errhp; 0)
ASSERT($status=OCI_ERROR; "OCIIterDelete with null itr should fail")
$status:=OCIIterDelete($envhp; $errhp; $dummy)
ASSERT($status=OCI_ERROR; "OCIIterDelete with non-iter handle should fail")
$status:=OCIIterDelete(0; $errhp; 0)
ASSERT($status=OCI_ERROR; "OCIIterDelete with null env should fail")

// OCIIterInit(env; err; coll; itr)
$status:=OCIIterInit($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterInit with null handles should fail")
$status:=OCIIterInit($envhp; $errhp; $dummy; $dummy)
ASSERT($status=OCI_ERROR; "OCIIterInit with non-coll/non-iter handles should fail")

// OCIIterGetCurrent(env; err; itr; elem; elemind)
$status:=OCIIterGetCurrent($envhp; $errhp; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterGetCurrent with null itr should fail")
$status:=OCIIterGetCurrent($envhp; $errhp; $dummy; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterGetCurrent with non-iter handle should fail")

// OCIIterNext(env; err; itr; elem; elemind; eoc)
$status:=OCIIterNext($envhp; $errhp; 0; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterNext with null itr should fail")
$status:=OCIIterNext($envhp; $errhp; $dummy; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterNext with non-iter handle should fail")

// OCIIterPrev(env; err; itr; elem; elemind; boc)
$status:=OCIIterPrev($envhp; $errhp; 0; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterPrev with null itr should fail")
$status:=OCIIterPrev($envhp; $errhp; $dummy; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCIIterPrev with non-iter handle should fail")

// ============================
// Table commands (139-145)
// ============================

// OCITableDelete(env; err; index; tbl)
$status:=OCITableDelete($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableDelete with null tbl should fail")
$status:=OCITableDelete($envhp; $errhp; 1; $dummy)
ASSERT($status=OCI_ERROR; "OCITableDelete with non-coll handle should fail")

// OCITableExists(env; err; tbl; index; exists)
$status:=OCITableExists($envhp; $errhp; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableExists with null tbl should fail")
$status:=OCITableExists($envhp; $errhp; $dummy; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableExists with non-coll handle should fail")

// OCITableFirst(env; err; tbl; index)
$status:=OCITableFirst($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableFirst with null tbl should fail")
$status:=OCITableFirst($envhp; $errhp; $dummy; 0)
ASSERT($status=OCI_ERROR; "OCITableFirst with non-coll handle should fail")

// OCITableLast(env; err; tbl; index)
$status:=OCITableLast($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableLast with null tbl should fail")
$status:=OCITableLast($envhp; $errhp; $dummy; 0)
ASSERT($status=OCI_ERROR; "OCITableLast with non-coll handle should fail")

// OCITableNext(env; err; index; tbl; next_index; exists)
$status:=OCITableNext($envhp; $errhp; 0; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableNext with null tbl should fail")
$status:=OCITableNext($envhp; $errhp; 0; $dummy; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableNext with non-coll handle should fail")

// OCITablePrev(env; err; index; tbl; prev_index; exists)
$status:=OCITablePrev($envhp; $errhp; 0; 0; 0; 0)
ASSERT($status=OCI_ERROR; "OCITablePrev with null tbl should fail")
$status:=OCITablePrev($envhp; $errhp; 0; $dummy; 0; 0)
ASSERT($status=OCI_ERROR; "OCITablePrev with non-coll handle should fail")

// OCITableSize(env; err; tbl; size)
$status:=OCITableSize($envhp; $errhp; 0; 0)
ASSERT($status=OCI_ERROR; "OCITableSize with null tbl should fail")
$status:=OCITableSize($envhp; $errhp; $dummy; 0)
ASSERT($status=OCI_ERROR; "OCITableSize with non-coll handle should fail")

// ============================
// Object commands (146-147)
// ============================

// OCITypeByName(env; err; svc; schema; type; tdo)
var $svchp : Integer
var $tdo : Integer
$status:=OCIHandleAlloc($envhp; $svchp; OCI_HTYPE_SVCCTX)
ASSERT($status=OCI_SUCCESS; "OCIHandleAlloc svcctx failed: "+String($status))

$status:=OCITypeByName($envhp; $errhp; 0; ""; ""; $tdo)
ASSERT($status=OCI_ERROR; "OCITypeByName with null svc should fail")
ASSERT($tdo=0; "OCITypeByName should return 0 handle on failure")
$status:=OCITypeByName($envhp; $errhp; $dummy; ""; ""; $tdo)
ASSERT($status=OCI_ERROR; "OCITypeByName with non-svc handle should fail")
ASSERT($tdo=0; "OCITypeByName should return 0 handle on failure")
// Valid handles but no session/type -> OCI returns OCI_ERROR
$status:=OCITypeByName($envhp; $errhp; $svchp; ""; "OCI_TEST_NUMBER_VARRAY"; $tdo)
ASSERT($status=OCI_ERROR; "OCITypeByName without session should fail")
ASSERT($tdo=0; "OCITypeByName should return 0 handle on failure")

// OCIObjectNew(env; err; svc; typecode; tdo; instance)
var $inst : Integer
$status:=OCIObjectNew($envhp; $errhp; 0; SQLT_NCO; 0; $inst)
ASSERT($status=OCI_ERROR; "OCIObjectNew with null handles should fail")
ASSERT($inst=0; "OCIObjectNew should return 0 handle on failure")
$status:=OCIObjectNew($envhp; $errhp; $svchp; SQLT_NCO; 0; $inst)
ASSERT($status=OCI_ERROR; "OCIObjectNew with null tdo should fail")
ASSERT($inst=0; "OCIObjectNew should return 0 handle on failure")
$status:=OCIObjectNew($envhp; $errhp; $svchp; SQLT_NCO; $dummy; $inst)
ASSERT($status=OCI_ERROR; "OCIObjectNew with non-tdo handle should fail")
ASSERT($inst=0; "OCIObjectNew should return 0 handle on failure")

// ============================
// Cleanup
// ============================
$status:=OCIHandleFree($svchp)
$status:=OCIHandleFree($errhp)
ASSERT($status=OCI_SUCCESS; "OCIHandleFree error failed")
$status:=OCITerminate
ASSERT($status=OCI_SUCCESS; "OCITerminate failed")

LOG EVENT(Into system standard outputs; "test_collection: PASS"; Information message)
