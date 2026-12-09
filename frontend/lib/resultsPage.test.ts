import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");
const extract = source("../app/extract/page.tsx");
const history = source("../app/history/page.tsx");

test("both pages use the same left column and leave download actions out of their headers", () => {
  const shared = source("../components/extract/JobResultsLayout.tsx");
  const sidebar = shared.slice(shared.indexOf("<aside"), shared.indexOf("</aside>"));
  const labels = ["Template used", "Status", "Download Organized", "Download Excel", "<NewExtractionButton", "Download with audit columns", "Download ZIP"];
  let last = -1;
  for (const label of labels) {
    const next = sidebar.indexOf(label);
    assert.ok(next > last, label);
    last = next;
  }
  for (const page of [extract, history]) {
    assert.match(page, /<JobResultsLayout\b/);
    assert.doesNotMatch(page, /Download Excel|Download Organized|Download with audit columns/);
  }
});

test("regular stays the primary clean download and audit is a separate action", () => {
  const shared = source("../components/extract/JobResultsLayout.tsx");
  assert.match(shared, /kind === "regular" \? "btn-primary" : "btn-secondary"/);
  // RUN T19: every download carries the one-sheet / own-sheet switch
  assert.match(shared, /templateExport\(job\.id, kind === "audit", sheetsParam\)/);
  assert.match(shared, /organizedExport\(job\.id, pageLayout, sheetsParam\)/);
  assert.match(shared, /<option value="as_printed">As Printed<\/option>/);
  assert.match(shared, /role="alert"/);
  // the audit columns are a separate download, never a tick box; the only
  // tick box is the sheets switch
  assert.equal(shared.match(/type="checkbox"/g)?.length, 1);
  assert.match(shared, /role="switch"/);
});

test("RUN T19: the sheets switch is shown for several documents only, off by default, remembered for the browser", () => {
  const shared = source("../components/extract/JobResultsLayout.tsx");
  assert.match(shared, /showSheetsSwitch\(job, documentCount\)/);
  assert.match(shared, /const sheetsParam = several \? sheets : undefined/);
  assert.match(shared, /loadSheets\(/);
  assert.match(shared, /saveSheets\(/);
  assert.match(shared, /register_template === true/);
  // the job list says which pages were read
  assert.match(shared, /page_choice_text/);
  assert.match(history, /page_choice_text/);
});

test("RUN T19: the page picker is one component on both paths and the old modal is gone", () => {
  assert.match(extract, /<PagePicker\b/);
  assert.doesNotMatch(extract, /pageSelectModal/);
  assert.match(extract, /startExtract\(selectedTemplate\.id, pageChoice\(\)\)/);
  assert.match(extract, /startExtract\(undefined, pageChoice\(\)\)/);
});

test("the model name remains available in the results header", () => {
  assert.match(extract, /Extracted by \{jobModels\(results\)\}/);
});

test("failure reasons remain available in Extract and History", () => {
  assert.match(extract, /jobErrorText\(jobStatus\.error_message/);
  assert.match(history, /failureLine\(job\)/);
});

test("the status box retains the branch's plain status meanings", () => {
  assert.match(source("../components/extract/JobResultsLayout.tsx"), /plainStatus\(job\)/);
});

test("ZIP follows the job's documents even after reopening from History", () => {
  const shared = source("../components/extract/JobResultsLayout.tsx");
  assert.match(shared, /Math\.max\(job\.total_docs, documentCount\) > 1/);
});

test("the preview follows the active job instead of the template selector", () => {
  assert.match(extract, /const previewTemplate = activeJobId \? jobTemplate : selectedTemplate/);
  assert.match(extract, /<TemplatePreview template=\{previewTemplate\} \/>/);
});

test("fresh Extract orders the four cards in reading order", () => {
  const start = extract.indexOf('className="extract-workspace"');
  assert.ok(start >= 0);
  const layout = extract.slice(start);
  let last = 0;
  for (const label of ["Documents uploader", "Additional options", "Template picker", "Template layout preview"]) {
    const next = layout.indexOf(label, last);
    assert.ok(next > last, label);
    last = next;
  }
});
