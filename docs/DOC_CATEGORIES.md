# Document catalogue for DocAgent (accounting, finance, bookkeeping, tax, global)

Idea: ~170 document types collapse into 8 SHAPES. The engine must be built per shape, not per document.
Every shape gets 5+ blind test files (never used while fixing). A shape passes only if blind files pass.

## The 8 shapes
S1 Boxed form: fixed boxes with numbers (tax forms, government forms)
S2 Transaction statement: header + long dated table + balances (bank, card, brokerage)
S3 Financial statement: label + several amount columns, subtotals, totals, side-by-side sections
S4 Pay / earnings document: side-by-side blocks (earnings, deductions, taxes, YTD)
S5 Commercial document: header fields + line items + tax + total (invoice, PO, receipt)
S6 Report / register / ledger: very long tables, many pages, repeated headers
S7 Narrative with figures: letters, contracts, notices, reports with a few key numbers
S8 Scan / photo / handwritten: any shape above, but image only (needs OCR + second reader)
Every shape can also arrive as S8. Scans are a condition, not a separate document type.

## 1. Banking and cards (S2, S8)
Bank statement (personal, business, savings, current, joint); credit card statement; debit card statement; prepaid card statement; loan statement; mortgage statement; line of credit statement; overdraft notice; bank reconciliation; deposit slip; cheque image; cheque register; wire transfer confirmation; ACH/direct debit mandate; standing order list; foreign exchange confirmation; letter of credit; bank guarantee; SWIFT message printout; merchant processor statement (Stripe, PayPal, Square); payment gateway settlement report; e-wallet statement; crypto exchange statement; crypto wallet transaction export

## 2. Sales and purchases (S5, S6, S8)
Sales invoice; purchase invoice; proforma invoice; tax invoice (VAT, GST); credit note; debit note; purchase order; sales order; quotation; delivery note; goods received note; packing list; bill of lading; airway bill; commercial invoice (customs); statement of account (supplier/customer); receipt (retail, restaurant, fuel, hotel, taxi); expense report; petty cash voucher; payment voucher; remittance advice; recurring invoice schedule; subscription invoice; utility bill (electricity, water, gas, telecom, internet); rent invoice; freight invoice; medical bill; insurance premium invoice; credit card receipt slip; e-invoice (XML/PDF hybrid); timesheet invoice

## 3. Financial statements and management reports (S3, S6)
Balance sheet; income statement / P&L; cash flow statement; statement of changes in equity; statement of retained earnings; trial balance; adjusted trial balance; general ledger; sub-ledger; chart of accounts; journal entries; accounts receivable ageing; accounts payable ageing; inventory valuation; fixed asset register; depreciation schedule; budget vs actual; forecast; cash flow forecast; consolidated statements; segment report; notes to accounts; audit report; management accounts pack; board financial pack; KPI dashboard printout; loan amortisation schedule; lease schedule; prepayment schedule; accruals schedule; bank covenant compliance report; cost sheet; bill of materials costing; project profitability report

## 4. Payroll and HR finance (S4, S6)
Pay stub / payslip; salary slip (UAE, India, UK, US formats); payroll register; payroll summary; wage sheet; overtime sheet; leave balance statement; end of service / gratuity calculation; bonus statement; commission statement; expense reimbursement; provident fund statement; pension statement; employee benefits statement; WPS (UAE Wages Protection) file/printout; timesheet; employment contract salary schedule; offer letter compensation page

## 5. Tax forms - US (S1, S3)
W-2; W-4; W-9; 1099-NEC; 1099-MISC; 1099-K; 1099-INT; 1099-DIV; 1099-B; 1099-R; 1099-G; 1099-S; 1098 (mortgage); 1098-T; 1098-E; 1040 and schedules (A, B, C, D, E, SE); 1120 / 1120-S / 1065; K-1; 941; 940; 8949; 4562; 5498; 1095-A/B/C; W-8BEN; Form 4868; state returns; sales tax returns; property tax bill; IRS notices (CP series); IRS transcript

## 6. Tax and government - rest of world (S1, S3, S7)
UAE VAT return (FTA); UAE corporate tax return; UAE e-invoice; excise tax return; customs declaration (UAE, GCC); Saudi ZATCA e-invoice and VAT return; Oman, Bahrain, Qatar, Kuwait VAT; UK VAT return; UK Self Assessment (SA100); UK P60, P45, P11D; UK PAYE RTI; UK Companies House accounts; Canada T4, T4A, T5, GST/HST return, T2; Australia BAS, PAYG summary, ATO notices; India GST (GSTR-1, 3B), TDS (Form 16, 26AS), ITR; EU VAT return; EU intrastat; Intra-community invoice; Germany USt-VA; France TVA CA3; Singapore GST F5, IRAS forms; Hong Kong profits tax; Pakistan FBR returns; Philippines BIR forms; South Africa SARS VAT201; Mexico CFDI; Brazil NF-e; certificate of tax residency; withholding tax certificate; tax clearance certificate

## 7. Trade, customs, logistics (S5, S6, S1)
Customs bill of entry; import/export declaration; certificate of origin; packing list; shipping invoice; container manifest; freight forwarder invoice; port charges invoice; warehouse receipt; inventory count sheet; stock transfer note; goods return note; delivery order

## 8. Investments and insurance (S2, S3, S1)
Brokerage statement; mutual fund statement; fund fact sheet; capital gains statement; dividend notice; trade confirmation; margin statement; retirement account statement (401k, IRA, ISA, SIPP); annuity statement; insurance policy schedule; insurance claim statement; premium notice; medical insurance EOB; pension valuation; bond statement; options statement; real estate investment statement; crowdfunding statement

## 9. Business and legal-financial (S7, S3, S8)
Loan agreement (key terms and schedule); lease agreement (rent schedule); service contract (fees schedule); purchase agreement (price table); shareholder agreement (cap table); cap table; share certificate; board resolution with figures; engagement letter (fees); audit confirmation letter; legal invoice; court judgment (amounts); settlement statement (real estate closing / HUD-1 / closing disclosure); mortgage application; loan application; personal financial statement; business plan financials; grant award letter; grant budget; donation receipt; non-profit financial statement; charity annual return; trade licence; VAT registration certificate

## 10. Bookkeeping working papers (S6, S8)
Cash book; day book; purchase day book; sales day book; petty cash book; bank book; ledger folio; handwritten ledger; shop daily sales sheet; expense log (spreadsheet/photo); mileage log; receipt bundle (many receipts on one page); WhatsApp/phone photos of receipts and bills; vendor list; customer list; price list; stock list; fixed asset list; payroll input sheet; bank feed export CSV/PDF; accountant's query list

## 11. Industry specific (S5, S6, S3)
Construction progress claim (AIA G702/G703); retention schedule; variation order; real estate rent roll; tenant ledger; property management statement; hotel folio; restaurant daily report (Z report); POS end of day report; fuel station daily report; school fee statement; hospital bill; clinic statement; agriculture produce settlement; transport trip settlement; oil and gas joint interest billing; telecom itemised bill; utilities consumption report; e-commerce marketplace settlement (Amazon, Noon); ad platform invoice (Google, Meta); SaaS usage invoice; cloud billing (AWS, Azure) invoice

## Count: 267 entries (counted), some with variants inside the entry.
## Not in scope: non-English documents (owner decision: English only).
