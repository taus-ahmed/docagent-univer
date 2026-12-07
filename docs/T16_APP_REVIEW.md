# Whole-application review (run T16, phase 8)

Read from the code, not from a live deployment. Ranked by value for a one-week pilot with a paying
client after it. Size: S = a day or less, M = 2-4 days, L = a week or more. "Competitors": from the
public help pages read in phases 4 and 5 (Azure, Rossum, Nanonets, Docsumo, Docparser); "unknown" = not
checked there. Nothing here was built.

| # | Gap | What we have today | Pilot: why it matters | Paying client: why | Size | Risk | Competitors |
|---|---|---|---|---|---|---|---|
| 1 | **Backups not proven** | Written advice only; whether Railway backups are on, and any restore, is marked VERIFY. The file bucket has no copy | One bad migration loses the pilot's work | Contract question; no honest answer yet | S | low | unknown |
| 2 | **Nobody is told when the app breaks** | `/health` and `/ready` exist; no uptime checker, no error alert, logs searched by hand | A stopped job is found by the client first | Support cost | S | low | unknown |
| 3 | **Jobs live in one process** | A thread per job; a restart or deploy fails every running job (then "run again" by hand) | Do not deploy while the client works | Cannot scale past one instance | L | high | unknown |
| 4 | **No accuracy report per client** | Reviewer edits and marks are stored and audited; no page counts them. The cheque report is a script with a hand-filled CSV | The pilot ends with no number to show | Renewal argument: "97% accepted as read" | M | low | unknown |
| 5 | **Review is one document at a time** | Good inside a document: page beside values, j/k/a/c/e keys, per-value marks. No list of "all open values in this batch" | 100 files = 100 openings | Reviewer hours are the real price | M | medium | competitors have it (Rossum: queue) |
| 6 | **The same file twice** | Likely duplicates are checked inside one batch only. A file sent again next day is read, and paid for, again | Double entries in the books | Duplicate payment is the classic fraud case | M | low | unknown |
| 7 | **One failed file means running the batch again** | Locked PDFs are named and take a password at upload; a failed file is named. "Run again" re-reads every file of the job, at full cost | Likely in week one (a wrong password) | Cost and waiting | M | medium | unknown |
| 8 | **Export to accounting software** | Excel (several layouts) only | The client can start with Excel | QuickBooks/Xero/CSV with their column names is usually the first request | L | medium | competitors have it |
| 9 | **No way in but the browser** | Upload, or ONE server-wide Google Drive account for one firm. No e-mail-in, API key or webhook | Fine for a week | Volume clients forward mail | L | medium | competitors have it |
| 10 | **Cost shown is wrong** | Analytics multiplies all tokens by one fixed price (USD 0.15 per million) for another model; answers cost more than questions on the model in use | Margin looks better than it is | Pricing decisions | S | low | ours only |
| 11 | **Sign-in security** | Passwords, lockout, sign-out-everywhere, one-time first password; no second factor; lockout is kept in memory | Acceptable | Accounting firms ask for a second factor | M | medium | unknown |
| 12 | **Reconciliation needs an expert to set up** | Rules (sums, dates, totals) exist but are written into the template's data; the editor cannot edit them | We can write them for the pilot | Clients want their own checks | M | medium | unknown |
| 13 | **Onboarding takes a script and a message by hand** | Firm + admin + one-time password by script or admin call; no invitation e-mail, no guided first job. About 15 minutes for us; not timed | We do it for them | Self-service needs e-mail first | M | low | unknown |
| 14 | **Batch progress is one sentence** | "Processing document 3 of 40". No per-file state, time left, or message when done | The client keeps the page open | Large batches | S | low | unknown |
| 15 | **Phone layout** | The results and history pages reflow under 840 px; the side menu keeps its width and the template editor is for a desktop | Not needed | Approving on a phone would be a nice extra | M | low | unknown |

## What is already strong
- Firms cannot see each other: every route has a case in the isolation tests, and a new route without one fails the suite.
- Every exported value says if it is verified, and a doubtful one is coloured, with the reason in plain words (none of the help pages we read show this in the spreadsheet itself).
- Data can be hard-deleted, and kept for a set number of days only.
- Every sign-in, edit, review mark and download is in the audit log.

## Smaller things noticed
- A table template made of headings only, with several documents, writes one block per document, not one long table.
- Analytics shows small sums as "$0.500¢" (dollar and cent sign together).
- The front end has no ESLint configuration, so `npm run lint` cannot run.

## Before the pilot (our advice)
1, 2 and 10 (about two days together), then 4 in the first pilot days so the week ends with a number.
