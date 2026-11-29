import { test } from "node:test";
import assert from "node:assert/strict";
import { authReasonMessage, reasonLoginUrl } from "./authReason.ts";

test("each 401 reason has its own one-line message", () => {
  assert.match(authReasonMessage("expired") ?? "", /session expired/i);
  assert.match(authReasonMessage("signed_out") ?? "", /signed out/i);
  assert.match(authReasonMessage("user_inactive") ?? "", /disabled/i);
  assert.match(authReasonMessage("invalid") ?? "", /could not be checked/i);
  assert.equal(authReasonMessage("something else"), null);
  assert.equal(authReasonMessage(""), null);
});

test("the login link carries the reason and the page to come back to", () => {
  assert.equal(reasonLoginUrl("expired", "/extract", "?job=12"),
    "/login?reason=expired&next=%2Fextract%3Fjob%3D12");
  assert.equal(reasonLoginUrl("", "/history", ""), "/login?next=%2Fhistory");
  assert.equal(reasonLoginUrl("expired", "/login", ""), "/login?reason=expired");
  assert.equal(reasonLoginUrl("bogus", "/", ""), "/login");
});
