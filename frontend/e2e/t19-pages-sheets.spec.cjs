// RUN T19 phase 3: the page picker on every upload (with a template and
// without) and the one-sheet / own-sheet switch where the user downloads.
// E2E_PY = a Python with openpyxl (the backend's venv), to read the files.
// E2E_SHOTS = where the screenshots go (docs/t19_screens).
const { test, expect } = require("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const { login, watchConsole, makePdfPages } = require("./helpers.cjs");

const bad = e => e.filter(x => !/favicon|DevTools|Download the React|Failed to fetch RSC payload/.test(x));
const SHOTS = process.env.E2E_SHOTS || path.join(process.env.E2E_OUT || ".", "t19_screens");
fs.mkdirSync(SHOTS, { recursive: true });
const shot = (page, name) => page.screenshot({ path: path.join(SHOTS, name), fullPage: false });

/** The workbook as JSON: sheet names, the text of every sheet, the Layout
 *  check rows. Read with openpyxl so the test sees what Excel would. */
function readXlsx(file) {
  const out = execFileSync(process.env.E2E_PY || "python", ["-c", `
import sys, json, openpyxl
wb = openpyxl.load_workbook(sys.argv[1])
d = {"sheets": wb.sheetnames, "text": {}, "rows": {}}
for ws in wb.worksheets:
    rows = [[("" if c.value is None else str(c.value)) for c in row] for row in ws.iter_rows()]
    d["rows"][ws.title] = rows
    d["text"][ws.title] = " ".join(v for r in rows for v in r if v)
print(json.dumps(d))`, file], { encoding: "utf-8" });
  return JSON.parse(out);
}

async function download(page, button) {
  const [dl] = await Promise.all([
    page.waitForEvent("download", { timeout: 60000 }),
    page.getByRole("button", { name: button }).click(),
  ]);
  const file = path.join(os.tmpdir(), `t19-${Date.now()}-${dl.suggestedFilename()}`);
  await dl.saveAs(file);
  const wb = readXlsx(file);
  fs.unlinkSync(file);
  return wb;
}

/** The three downloads of the job on screen: Excel, Organized, As Printed. */
async function threeDownloads(page) {
  const excel = await download(page, /^Download Excel/);
  await page.getByLabel("Layout").selectOption("organized");
  const organized = await download(page, /Download Organized/);
  await page.getByLabel("Layout").selectOption("as_printed");
  const printed = await download(page, /Download Organized/);
  return { excel, organized, printed };
}

function allText(wb) { return Object.values(wb.text).join(" "); }

/** A six-page statement; page n prints PAGEWORDn and n00.00, nothing else does.
 *  (Every page carries over 50 characters of text: a shorter page is read as a scan.) */
const FILLER = "Prepared for the account holder of record";
const SIX = makePdfPages([1, 2, 3, 4, 5, 6].map(n => [`Statement page ${n}`, FILLER, `Marker: PAGEWORD${n}`, `Amount: ${n}00.00`]));

async function addFiles(page, files) {
  await page.locator('input[type="file"]').first().setInputFiles(files);
}

/** Untick pages 1, 2 and 4 of a six-page file in its picker (3 of 6 stay). */
async function untickThree(page, name) {
  const picker = page.getByRole("group", { name: `Pages of ${name}` });
  await expect(picker).toBeVisible({ timeout: 60000 });
  await expect(picker.getByRole("checkbox")).toHaveCount(6);
  for (const p of [1, 2, 4]) await picker.getByLabel(`Page ${p}`, { exact: true }).uncheck();
  await expect(picker.getByText("3 of 6 pages selected")).toBeVisible();
  return picker;
}

async function startAndWait(page, marker) {
  await page.getByRole("button", { name: /^Extract/ }).click();
  const go = page.getByRole("button", { name: "Continue" });
  if (await go.count()) await go.click();
  await expect(page.getByText(marker).first()).toBeVisible({ timeout: 120000 });
}

function expectOnlyPages(wb, kept, dropped, where) {
  const text = allText(wb);
  for (const n of kept) expect(text, `${where}: page ${n}`).toContain(`PAGEWORD${n}`);
  for (const n of dropped) expect(text, `${where}: page ${n} must be absent`).not.toContain(`PAGEWORD${n}`);
}

test("b. page picker without a template: 3 of 6 pages unticked, every download holds the 3 ticked pages only", async ({ page }) => {
  const errors = watchConsole(page);
  page.on("dialog", d => d.accept());
  await login(page);
  await page.goto("/extract");
  await addFiles(page, { name: "six.pdf", mimeType: "application/pdf", buffer: SIX });
  const picker = await untickThree(page, "six.pdf");
  // the range box: typed pages replace the ticks
  const range = picker.getByRole("textbox");
  await range.fill("1-9");
  await range.press("Enter");
  await expect(picker.getByRole("alert")).toContainText("numbered 1 to 6");
  await range.fill("3,5-6");
  await range.press("Enter");
  await expect(picker.getByText("3 of 6 pages selected")).toBeVisible();
  await expect(picker.getByLabel("Page 1", { exact: true })).not.toBeChecked();
  await expect(picker.getByLabel("Page 5", { exact: true })).toBeChecked();
  // select none: the file cannot start, and the page says so in one sentence
  await picker.getByRole("button", { name: "Select none" }).click();
  await expect(picker.getByRole("alert")).toContainText("Tick at least one page");
  await expect(page.getByRole("button", { name: /^Extract/ })).toBeDisabled();
  await picker.getByRole("button", { name: "Select all" }).click();
  await expect(picker.getByText("All 6 pages selected")).toBeVisible();
  for (const p of [1, 2, 4]) await picker.getByLabel(`Page ${p}`, { exact: true }).uncheck();
  await shot(page, "picker_without_template.png");

  await startAndWait(page, "PAGEWORD3");
  await expect(page.getByTestId("page-choice")).toHaveText("Read pages 3, 5, 6 of 6");
  // d. one document: no switch
  await expect(page.getByTestId("sheets-switch")).toHaveCount(0);
  const { excel, organized, printed } = await threeDownloads(page);
  expectOnlyPages(excel, [3], [1, 2, 4], "Download Excel");
  expectOnlyPages(organized, [3, 5, 6], [1, 2, 4], "Organized");
  expectOnlyPages(printed, [3, 5, 6], [1, 2, 4], "As Printed");
  for (const wb of [organized, printed]) {
    expect(wb.sheets).toContain("Layout check");
    expect(wb.text["Layout check"]).toContain("Pages 1, 2, 4 of 6 were not selected and were not read.");
  }
  // the job list says which pages were read
  await page.goto("/history");
  await expect(page.getByTestId("page-choice").first()).toHaveText("Read pages 3, 5, 6 of 6", { timeout: 60000 });
  expect(bad(errors)).toEqual([]);
});

test("c. the same picker with a template", async ({ page }) => {
  const errors = watchConsole(page);
  page.on("dialog", d => d.accept());
  await login(page);
  await page.goto("/templates/new");
  const grid = page.getByRole("grid", { name: /Template grid/ });
  await expect(grid).toBeVisible({ timeout: 60000 });
  const name = `T19 pages ${Date.now()}`;
  await page.getByLabel("Template name").fill(name);
  await grid.locator("td").nth(1).click();
  for (const label of ["Marker", "Amount"]) { await page.keyboard.type(label); await page.keyboard.press("Enter"); }
  await page.getByRole("button", { name: /Save template/ }).click();
  await page.waitForURL(/\/templates$/, { timeout: 30000 });

  await page.goto("/extract");
  await page.getByText(name).first().click();
  await addFiles(page, { name: "six.pdf", mimeType: "application/pdf", buffer: SIX });
  await untickThree(page, "six.pdf");
  await shot(page, "picker_with_template.png");
  await startAndWait(page, "PAGEWORD3");
  await expect(page.getByTestId("page-choice")).toHaveText("Read pages 3, 5, 6 of 6");
  await expect(page.getByTestId("sheets-switch")).toHaveCount(0);
  const { excel, organized, printed } = await threeDownloads(page);
  expectOnlyPages(excel, [3], [1, 2, 4], "Download Excel");
  expectOnlyPages(organized, [3, 5, 6], [1, 2, 4], "Organized");
  expectOnlyPages(printed, [3, 5, 6], [1, 2, 4], "As Printed");
  expect(printed.text["Layout check"]).toContain("Pages 1, 2, 4 of 6 were not selected and were not read.");
  expect(bad(errors)).toEqual([]);
});

const THREE = {
  "invoice.pdf": ["ACME TRADING LTD", "Invoice No: INV-9001", "Invoice Date: 2024-03-15", "Bill To: Globex Corporation", "Total: $125.00"],
  "receipt.pdf": ["CORNER CAFE", "Receipt No: RC-77", "Paid With: Visa", "Amount Paid: $18.40"],
  "payslip.pdf": ["PAYROLL SERVICES", "Employee Name: Dana Quill", "Pay Period: March 2024", "Gross Pay: $4,200.00", "Net Pay: $3,150.00", "Tax Withheld: $700.00"],
};
const LABELS = {
  "invoice.pdf": ["Invoice No", "Bill To"], "receipt.pdf": ["Receipt No", "Paid With"], "payslip.pdf": ["Employee Name", "Net Pay"],
};

/** The rows of a block, from the Layout check's "Where each document is" table. */
function blocksOf(wb) {
  const rows = wb.rows["Layout check"] || [];
  const out = {};
  for (const r of rows) {
    const m = /^(.+?)(?:\.pdf)?$/.exec(r[0] || "");
    if (!m || !/^\d+$/.test(r[2] || "") || !/^\d+$/.test(r[3] || "")) continue;
    out[r[0]] = { sheet: r[1], first: Number(r[2]), last: Number(r[3]) };
  }
  return out;
}

test("a. three documents, no template: one sheet of three blocks, each with its own labels; the switch gives three sheets without a new extraction", async ({ page }) => {
  const errors = watchConsole(page);
  page.on("dialog", d => d.accept());
  let uploads = 0;
  page.on("request", r => { if (r.method() === "POST" && /\/api\/extract\/upload/.test(r.url())) uploads++; });
  await login(page);
  await page.goto("/extract");
  await addFiles(page, Object.entries(THREE).map(([name, lines]) =>
    ({ name, mimeType: "application/pdf", buffer: makePdfPages([lines]) })));
  // one-page files: no picker
  await expect(page.getByRole("group", { name: /^Pages of/ })).toHaveCount(0);
  await startAndWait(page, "INV-9001");
  expect(uploads).toBe(1);

  const sw = page.getByTestId("sheets-switch").getByRole("switch");
  await expect(sw).toBeVisible();
  await expect(sw).not.toBeChecked();                       // off by default
  await expect(page.getByTestId("sheets-switch")).toContainText("Off: all documents on one sheet, each with its own columns. On: one sheet for each document.");
  await shot(page, "toggle_off.png");
  const one = await download(page, /^Download Excel/);
  expect(one.sheets).toContain("All documents");
  expect(one.sheets).toContain("Layout check");
  for (const n of Object.keys(THREE)) expect(one.sheets).not.toContain(n.replace(".pdf", ""));
  const blocks = blocksOf(one);
  expect(Object.keys(blocks).sort()).toEqual(Object.keys(THREE).sort());
  const sheet = one.rows["All documents"];
  for (const [name, b] of Object.entries(blocks)) {
    expect(b.sheet).toBe("All documents");
    const mine = sheet.slice(b.first - 1, b.last).flat().join(" ");
    for (const l of LABELS[name]) expect(mine, `${name} holds ${l}`).toContain(l);
    for (const [other, labels] of Object.entries(LABELS)) if (other !== name)
      for (const l of labels) expect(mine, `${name}'s block must not hold ${other}'s ${l}`).not.toContain(l);
  }
  // one empty row after every block, the last included
  const order = Object.values(blocks).sort((x, y) => x.first - y.first);
  for (let i = 1; i < order.length; i++) expect(order[i].first).toBe(order[i - 1].last + 2);
  expect(sheet.length).toBeLessThanOrEqual(order[order.length - 1].last + 1);

  await sw.check();
  await expect(sw).toBeChecked();
  await shot(page, "toggle_on.png");
  const many = await download(page, /^Download Excel/);
  for (const n of Object.keys(THREE)) expect(many.sheets).toContain(n.replace(".pdf", ""));
  expect(many.sheets).not.toContain("All documents");
  for (const [name, labels] of Object.entries(LABELS)) for (const l of labels) expect(many.text[name.replace(".pdf", "")]).toContain(l);
  // Organized follows the same switch
  await page.getByLabel("Layout").selectOption("organized");
  const org = await download(page, /Download Organized/);
  for (const n of Object.keys(THREE)) expect(org.sheets).toContain(n.replace(".pdf", ""));
  await sw.uncheck();
  const orgOne = await download(page, /Download Organized/);
  expect(orgOne.sheets).toContain("All documents");
  expect(uploads).toBe(1);                                  // no new extraction
  // remembered for the browser
  await sw.check();
  await page.reload();
  await expect(page.getByTestId("sheets-switch").getByRole("switch")).toBeChecked({ timeout: 60000 });
  await page.getByTestId("sheets-switch").getByRole("switch").uncheck();
  expect(bad(errors)).toEqual([]);
});

test("e. per-file choice in a batch of two files", async ({ page }) => {
  const errors = watchConsole(page);
  page.on("dialog", d => d.accept());
  await login(page);
  await page.goto("/extract");
  const mk = w => makePdfPages([1, 2, 3].map(n => [`Letter page ${n}`, FILLER, `Marker: ${w}${n}`]));
  await addFiles(page, [
    { name: "first.pdf", mimeType: "application/pdf", buffer: mk("AWORD") },
    { name: "second.pdf", mimeType: "application/pdf", buffer: mk("BWORD") },
  ]);
  await expect(page.getByRole("group", { name: /^Pages of/ })).toHaveCount(2, { timeout: 60000 });
  await page.getByRole("group", { name: "Pages of first.pdf" }).getByLabel("Page 2", { exact: true }).uncheck();
  await startAndWait(page, "AWORD1");
  await expect(page.getByTestId("page-choice")).toHaveText("Read first.pdf: pages 1, 3 of 3");
  await page.getByTestId("sheets-switch").getByRole("switch").check();
  await page.getByLabel("Layout").selectOption("as_printed");
  const wb = await download(page, /Download Organized/);
  expect(wb.sheets).toContain("first");
  expect(wb.sheets).toContain("second");
  expect(wb.text["first"]).toContain("AWORD1");
  expect(wb.text["first"]).toContain("AWORD3");
  expect(wb.text["first"]).not.toContain("AWORD2");
  for (const n of [1, 2, 3]) expect(wb.text["second"]).toContain(`BWORD${n}`);
  expect(wb.text["Layout check"]).toContain("Page 2 of 3 was not selected and was not read.");
  await page.getByTestId("sheets-switch").getByRole("switch").uncheck();
  expect(bad(errors)).toEqual([]);
});
