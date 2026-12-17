// Unit tests for the clinic's business rules: the note's safety flags, sign-off and
// drafts. They use the synthetic records in ../../testing/test_data.json, the same ones
// the manual test plan (testing/TEST_PLAN.md) uses. No LLM calls.
// Run: node --test "tests/*.test.mjs"
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { StubDocument } from "./stub_document.mjs";
import { StubOption } from "./stub_option.mjs";

globalThis.document = StubDocument.fromHtml(await readFile(new URL("../index.html", import.meta.url), "utf8"), "http://127.0.0.1:8080/");
globalThis.Option = StubOption;
const { App } = await import("../script.js");
const DATA = JSON.parse(await readFile(new URL("../../testing/test_data.json", import.meta.url), "utf8"));
const DRAFTS = DATA.clinic_drafts;

/** A fresh page state for each test, so tests do not depend on each other. */
function freshPage() {
  return new App();
}

/** The draft arguments from a test-data record. */
function draft(id) {
  const {expectedFlags, expectedFlagText, ...args} = DRAFTS[id];
  return structuredClone(args);
}

test("UT-C01 a grounded V001 draft (TD-01) saves with no flags", () => {
  const result = freshPage().saveDraft(draft("TD-01_V001_clean"));
  assert.equal(result.ok, true);
  assert.deepEqual(result.draft.flags, []);
  assert.equal(result.version, 1);
});

test("UT-C02 a grounded V002 draft (TD-02) saves with no flags", () => {
  const result = freshPage().saveDraft(draft("TD-02_V002_clean"));
  assert.equal(result.ok, true);
  assert.deepEqual(result.draft.flags, []);
});

for (const id of ["TD-03_V001_wrong_drug", "TD-04_V001_missing_turn", "TD-05_V001_unsupported_statement", "TD-06_V002_no_evidence", "TD-07_V002_made_up_drug"]) {
  test(`UT-C03 ${id} saves but gets the expected safety flag`, () => {
    const result = freshPage().saveDraft(draft(id));
    assert.equal(result.ok, true, "a flagged draft is still saved, so the clinician can fix it");
    assert.equal(result.draft.flags.length, DRAFTS[id].expectedFlags, result.draft.flags.join(" | "));
    assert.match(result.draft.flags.join(" "), new RegExp(DRAFTS[id].expectedFlagText, "i"));
  });
}

test("UT-C04 a draft needs an assessment and a plan", () => {
  const page = freshPage();
  const noPlan = page.saveDraft({...draft("TD-01_V001_clean"), plan: "  "});
  assert.equal(noPlan.ok, false);
  assert.equal(noPlan.field, "plan");
  const noAssessment = page.saveDraft({...draft("TD-01_V001_clean"), assessment: ""});
  assert.equal(noAssessment.ok, false);
  assert.equal(noAssessment.field, "assessment");
  assert.equal(page.version, 0, "a refused draft changes nothing");
});

test("UT-C05 an unknown visit is refused", () => {
  const page = freshPage();
  assert.equal(page.saveDraft({...draft("TD-01_V001_clean"), visitId: "V999"}).ok, false);
  assert.equal(page.getTranscript("V999").ok, false);
  assert.equal(page.checkSign({visitId: "V999", clinicianName: "Dr. Rivera", expectedVersion: 0}).ok, false);
});

test("UT-C06 transcripts come back whole", () => {
  const page = freshPage();
  assert.equal(page.getTranscript("V001").transcript.length, 11);
  assert.equal(page.getTranscript("V002").transcript.length, 9);
  assert.equal(page.getTranscript("V001").transcript[5].text, "Penicillin gives me a rash.");
});

test("UT-C07 signing refuses a missing name, a missing draft and a stale version", () => {
  const page = freshPage();
  assert.equal(page.checkSign({visitId: "V001", clinicianName: "Dr. Rivera", expectedVersion: 0}).field, "visitId", "no draft yet");
  page.saveDraft(draft("TD-01_V001_clean"));
  assert.equal(page.checkSign({visitId: "V001", clinicianName: "   ", expectedVersion: page.version}).field, "clinicianName");
  assert.equal(page.checkSign({visitId: "V001", clinicianName: "Dr. Rivera", expectedVersion: page.version - 1}).field, "expectedVersion");
});

test("UT-C08 signing a clean draft locks the note", () => {
  const page = freshPage();
  page.saveDraft(draft("TD-01_V001_clean"));
  const signed = page.signNote({visitId: "V001", clinicianName: "Dr. Rivera", expectedVersion: page.version});
  assert.equal(signed.ok, true);
  assert.equal(signed.signedBy, "Dr. Rivera");
  assert.equal(page.signed.get("V001").signedWithOpenFlags, 0);
  assert.equal(page.drafts.has("V001"), false);
  assert.equal(page.signNote({visitId: "V001", clinicianName: "Dr. Rivera", expectedVersion: page.version}).ok, false, "no second signature");
  assert.equal(page.saveDraft(draft("TD-01_V001_clean")).ok, false, "a signed note cannot be redrafted");
  assert.equal(page.clearDraft("V001").ok, false, "a signed note cannot be cleared");
  assert.equal(page.getState().visits[0].status, "signed");
});

test("UT-C09 a flagged draft can be signed, and the record keeps the open flag count", () => {
  const page = freshPage();
  page.saveDraft(draft("TD-03_V001_wrong_drug"));
  const check = page.checkSign({visitId: "V001", clinicianName: "Dr. Rivera", expectedVersion: page.version});
  assert.equal(check.ok, true);
  assert.equal(check.openFlags, 1, "the sign-off dialog shows this count");
  page.signNote({visitId: "V001", clinicianName: "Dr. Rivera", expectedVersion: page.version});
  assert.equal(page.signed.get("V001").signedWithOpenFlags, 1);
});

test("UT-C10 clearing a draft works once, and each change raises the version", () => {
  const page = freshPage();
  page.saveDraft(draft("TD-02_V002_clean"));
  assert.equal(page.version, 1);
  assert.equal(page.clearDraft("V002").ok, true);
  assert.equal(page.version, 2);
  assert.equal(page.clearDraft("V002").ok, false, "nothing left to clear");
});

test("UT-C11 the page state lists both visits and no transcripts", () => {
  const state = freshPage().getState();
  assert.deepEqual(state.visits.map((visit) => visit.id), ["V001", "V002"]);
  assert.equal(state.visits[0].plan, "Demo PPO Gold");
  assert.equal(state.visits[1].plan, "Demo HMO Silver");
  assert.equal(JSON.stringify(state).includes("Penicillin gives me a rash"), false);
});
