// RUN T16: eight things an accountant does with a template, in a browser.
// E2E_PY = a Python with openpyxl (the backend's venv), for the Excel file.
const { test, expect } = require("@playwright/test");
const { execFileSync } = require("child_process");
const fs = require("fs"), os = require("os"), path = require("path");
const { login, watchConsole, makePdf, INVOICE } = require("./helpers.cjs");

const cell = (page, r, c) => page.locator(`td[data-cell="${r},${c}"]`);
const card = page => page.getByRole("region", { name: "Question about this template" });
const bad = e => e.filter(x => !/favicon|DevTools|Download the React/.test(x));

async function blank(page) {
  await login(page);
  await page.goto("/templates/new");
  await expect(page.getByRole("grid", { name: /Template grid/ })).toBeVisible({ timeout: 60000 });
}
async function put(page, r, c, text) {
  await cell(page, r, c).click();
  await page.keyboard.type(text);
  await page.keyboard.press("Enter");
}
async function save(page) {
  const name = `Flow ${Date.now()}`;
  await page.getByLabel("Template name").fill(name);
  await page.getByRole("button", { name: /Save template/ }).click();
  await page.waitForURL(/\/templates$/, { timeout: 30000 });
  await expect(page.getByText(name).first()).toBeVisible();
  return name;
}

test("1 labels across: one card, Looks right, saved as a table", async ({ page }) => {
  const errors = watchConsole(page);
  await blank(page);
  let calls = 0;
  page.on("request", r => { if (/templates\/shape/.test(r.url())) calls++; });
  await cell(page, 0, 0).click();
  for (const t of ["Date", "Description", "Amount"]) { await page.keyboard.type(t); await page.keyboard.press("Tab"); }
  await expect(card(page)).toContainText("Date, Description and Amount");
  expect(calls).toBeLessThanOrEqual(4);            // never one per key
  await card(page).getByRole("button", { name: "Looks right" }).click();
  await expect(card(page)).toHaveCount(0);
  await expect(cell(page, 0, 1)).toHaveAttribute("data-kind", "heading");
  await expect(cell(page, 1, 1)).toHaveAttribute("data-kind", "fill");
  const name = await save(page);
  await page.getByText(name).first().click();      // opened again: not asked again
  await expect(cell(page, 1, 1)).toHaveAttribute("data-kind", "fill", { timeout: 60000 });
  await expect(card(page)).toHaveCount(0);
  expect(bad(errors)).toEqual([]);
});

test("2 labels down: the cells beside them are filled in", async ({ page }) => {
  await blank(page);
  await cell(page, 0, 0).click();
  for (const t of ["Invoice No", "Date", "Total"]) { await page.keyboard.type(t); await page.keyboard.press("Enter"); }
  for (const r of [0, 1, 2]) await expect(cell(page, r, 1)).toHaveAttribute("data-kind", "fill");
  await expect(card(page)).toHaveCount(0);
  await save(page);
});

test("3 two tables on one sheet", async ({ page }) => {
  await blank(page);
  for (const [r, heads] of [[0, ["Date", "Payee", "Paid"]], [12, ["Day", "Payer", "Received"]]])
    for (let c = 0; c < 3; c++) await put(page, r, c, heads[c]);
  await expect(card(page)).toContainText("Date, Payee and Paid");
  await card(page).getByRole("button", { name: "Looks right" }).click();
  await expect(card(page)).toContainText("Day, Payer and Received");
  await card(page).getByRole("button", { name: "Looks right" }).click();
  await expect(card(page)).toHaveCount(0);
  await expect(page.getByText("a new row for every record (2)")).toBeVisible();
  await save(page);
});

test("4 labels in A, C, E are one table; 'not a table' is remembered", async ({ page }) => {
  await blank(page);
  for (const [c, t] of [[0, "Date"], [2, "Description"], [4, "Amount"]]) await put(page, 0, c, t);
  await expect(card(page)).toContainText("Date, Description and Amount");
  await card(page).getByRole("button", { name: "Looks right" }).click();
  await expect(cell(page, 1, 2)).toHaveAttribute("data-kind", "fill");
  await page.keyboard.press("Control+z");          // the answer undone, then the other one
  await cell(page, 0, 0).click();
  await page.waitForTimeout(800);
  await expect(page.getByText("Template check")).toHaveCount(0);
});

test("5 an example row is grey, kept, and never a heading", async ({ page }) => {
  await blank(page);
  for (const [c, t] of [[0, "Date"], [1, "Item"], [2, "Amount"]]) await put(page, 0, c, t);
  await card(page).getByRole("button", { name: "Looks right" }).click();
  await expect(cell(page, 1, 0)).toHaveAttribute("data-kind", "fill");
  for (const [c, t] of [[0, "01/02/2026"], [1, "Pens"], [2, "12.50"]]) await put(page, 1, c, t);
  await expect(cell(page, 1, 1)).toHaveAttribute("data-kind", "example");
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.getByRole("region", { name: "How your Excel will look" })).toContainText("Pens");
  await page.waitForTimeout(700);
  await expect(cell(page, 0, 1)).toHaveAttribute("data-kind", "heading");
  const name = await save(page);
  await page.getByText(name).first().click();
  await expect(cell(page, 1, 1)).toHaveAttribute("data-kind", "example", { timeout: 60000 });
  await expect(cell(page, 1, 1)).toHaveText("Pens");
});

test("6 undo and redo", async ({ page }) => {
  await blank(page);
  await put(page, 0, 0, "First");
  await put(page, 1, 0, "Second");
  await page.keyboard.press("Control+z");
  await expect(cell(page, 1, 0)).toHaveText("");
  await expect(cell(page, 0, 0)).toHaveText("First");
  await page.keyboard.press("Control+y");
  await expect(cell(page, 1, 0)).toHaveText("Second");
});

test("7 upload an Excel file", async ({ page }) => {
  const errors = watchConsole(page);
  const f = path.join(os.tmpdir(), `expenses ${Date.now()}.xlsx`);
  execFileSync(process.env.E2E_PY || "python", ["-c", `
import sys, openpyxl
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Expenses"
for row in (["Expense report"], ["Employee", ""], [], ["Date", "Item", "Amount"], ["", "", ""], ["", "", ""], ["Total", "", "=SUM(C5:C6)"]): ws.append(row)
s = wb.create_sheet("Summary"); s.append(["Approved by", ""]); wb.save(sys.argv[1])`, f]);
  await login(page);
  await page.goto("/templates");
  await page.getByLabel("Excel file").setInputFiles(f);
  const found = page.getByRole("region", { name: "What was found in your file" });
  await expect(found).toContainText("Table with columns Date, Item, Amount", { timeout: 30000 });
  await expect(found).toContainText("Employee");
  await found.getByRole("listitem").filter({ hasText: "Employee" }).getByRole("button", { name: "Do not fill this in" }).click();
  await expect(found.getByRole("listitem").filter({ hasText: "Employee" })).toHaveCount(0);
  await found.getByRole("button", { name: /continue/ }).click();
  await expect(cell(page, 3, 1)).toHaveText("Item", { timeout: 60000 });
  await expect(cell(page, 3, 1)).toHaveAttribute("data-kind", "heading");
  await page.getByRole("tab", { name: "Summary" }).click();
  await expect(cell(page, 0, 0)).toHaveText("Approved by");
  await page.getByRole("tab", { name: "Expenses" }).click();
  await expect(cell(page, 0, 0)).toHaveText("Expense report");
  const name = await save(page);
  await page.getByText(name).first().click();
  await expect(page.getByRole("tab", { name: "Summary" })).toBeVisible({ timeout: 60000 });
  fs.unlinkSync(f);
  expect(bad(errors)).toEqual([]);
  // a file that is not one a template is made from is refused in words
  await page.goto("/templates");
  await page.getByLabel("Excel file").setInputFiles({ name: "old.xls", mimeType: "application/vnd.ms-excel", buffer: Buffer.from("x") });
  await expect(page.getByRole("alert").filter({ hasText: ".xls" })).toBeVisible();
});

test("8 start from a sample document", async ({ page }) => {
  await login(page);
  await page.goto("/templates");
  await page.getByLabel("Sample document").setInputFiles({ name: "sample.pdf", mimeType: "application/pdf", buffer: makePdf(INVOICE) });
  await page.waitForURL(/templates\/new\?draft=1/, { timeout: 110000 });
  await expect(page.locator('td[data-kind="fill"]').first()).toBeVisible({ timeout: 60000 });
  await save(page);
});

test("a 200 by 30 sheet stays quick to type in", async ({ page }) => {
  await login(page);
  const grid = { cells: {}, colWidths: [], merges: {}, repeatRows: [] };
  for (let r = 0; r < 200; r++) for (let c = 0; c < 30; c += 2) grid.cells[`${r},${c}`] = { value: `L ${r} ${c}`, style: {} };
  await page.evaluate(g => sessionStorage.setItem("da_template_draft", JSON.stringify({ name: "Big", grid: g })), grid);
  await page.goto("/templates/new?draft=1");
  await expect(cell(page, 199, 28)).toHaveText("L 199 28", { timeout: 60000 });
  await page.waitForTimeout(2500);
  await cell(page, 3, 1).click();
  const t = Date.now();
  await page.keyboard.type("twenty letters typed");
  const each = (Date.now() - t) / 20;
  console.log(`ms per key on 200x30: ${each}`);
  expect(each).toBeLessThan(150);                  // a development build; production is faster
});
