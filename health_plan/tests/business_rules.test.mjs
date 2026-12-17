// Unit tests for the health plan's prior-authorization rules and request checks. They use
// the synthetic records in ../../testing/test_data.json, the same ones the manual test
// plan (testing/TEST_PLAN.md) uses. No LLM calls.
// Run: node --test "tests/*.test.mjs"
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { StubDocument } from "./stub_document.mjs";
import { StubOption } from "./stub_option.mjs";

globalThis.document = StubDocument.fromHtml(await readFile(new URL("../index.html", import.meta.url), "utf8"), "http://localhost:8081/");
globalThis.Option = StubOption;
const { PlanData } = await import("../plan-data.js");
const { App } = await import("../script.js");
const DATA = JSON.parse(await readFile(new URL("../../testing/test_data.json", import.meta.url), "utf8"));
const SUMMARIES = DATA.prior_auth_summaries;
const KNEE_MRI_HMO = {planId: "HMO_SILVER", cpt: "73721", conservativeWeeks: 6, mechanicalSymptoms: true};

for (const row of DATA.prior_auth_checks) {
  test(`UT-P01 ${row.id}: ${row.cpt} on ${row.planId} needs prior auth: ${row.expectRequired}`, () => {
    const {id, expectRequired, expectCriteriaMet, ...args} = row;
    const result = PlanData.checkPriorAuth(args);
    assert.equal(result.ok, true);
    assert.equal(result.priorAuthRequired, expectRequired);
    assert.equal(result.criteriaLookMet, expectCriteriaMet);
    assert.equal(result.criteria.length > 0, expectRequired, "criteria are listed only when prior auth is needed");
  });
}

test("UT-P02 an unknown plan or procedure code is refused", () => {
  assert.equal(PlanData.checkPriorAuth({planId: "GOLD_PLUS", cpt: "73721"}).field, "planId");
  assert.equal(PlanData.checkPriorAuth({planId: "PPO_GOLD", cpt: "12345"}).field, "cpt");
});

test("UT-P03 the policy table has both plans and five procedures", () => {
  const table = PlanData.policies();
  assert.deepEqual(Object.keys(table.plans), ["PPO_GOLD", "HMO_SILVER"]);
  assert.equal(Object.keys(table.procedures).length, 5);
  assert.match(table.note, /Synthetic/);
});

test("UT-P04 a request with a valid summary passes the check", () => {
  const result = new App().checkRequest({...KNEE_MRI_HMO, clinicalSummary: SUMMARIES.valid});
  assert.equal(result.ok, true);
  assert.equal(result.criteriaLookMet, true);
});

for (const [name, field] of [["too_short", "clinicalSummary"], ["has_date", "clinicalSummary"], ["has_mrn", "clinicalSummary"], ["has_long_number", "clinicalSummary"], ["has_email", "clinicalSummary"]]) {
  test(`UT-P05 a request summary that is ${name.replaceAll("_", " ")} is refused`, () => {
    const page = new App();
    const result = page.submitRequest({...KNEE_MRI_HMO, clinicalSummary: SUMMARIES[name]});
    assert.equal(result.ok, false);
    assert.equal(result.field, field);
    assert.equal(page.requests.length, 0, "a refused request stores nothing");
  });
}

test("UT-P06 a request for a procedure that needs no prior auth is refused", () => {
  const result = new App().submitRequest({planId: "PPO_GOLD", cpt: "71250", clinicalSummary: SUMMARIES.valid});
  assert.equal(result.ok, false);
  assert.equal(result.field, "cpt");
});

test("UT-P07 submitted requests get references in order and a pended status", () => {
  const page = new App();
  const first = page.submitRequest({...KNEE_MRI_HMO, clinicalSummary: SUMMARIES.valid});
  const second = page.submitRequest({planId: "PPO_GOLD", cpt: "72148", conservativeWeeks: 2, clinicalSummary: SUMMARIES.valid});
  assert.equal(first.reference, "PA-0001");
  assert.equal(first.status, "pended for clinical review (criteria look met)");
  assert.equal(second.reference, "PA-0002");
  assert.equal(second.status, "pended for clinical review");
  assert.equal(page.getState().submittedRequests.length, 2);
});
