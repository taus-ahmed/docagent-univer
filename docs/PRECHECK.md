# Pre-check a client's documents before the meeting

`tools\precheck.py` runs a folder of documents through the whole engine on this
computer and writes one web page: which documents to open first, and why. Nothing
is saved in the app and nothing is sent anywhere except the page text and images
that go to Gemini, exactly as in a normal job.

## Before you start
- The backend environment is set up (`backend\.venv` exists) and the Gemini key is
  in the app's settings, as for running the app.
- Put the client's sample documents (PDF, PNG, JPG, TIFF, WEBP, BMP) in one folder.

## Commands (PowerShell 5.1)
Run each line from the repository folder.

```powershell
Set-Location E:\docagent-integration
# no template
backend\.venv\Scripts\python.exe tools\precheck.py --folder "C:\client\samples"
# with the client's own Excel template
backend\.venv\Scripts\python.exe tools\precheck.py --folder "C:\client\samples" --template "C:\client\their_template.xlsx"
# with a template saved in the app (its number is in the template's web address)
backend\.venv\Scripts\python.exe tools\precheck.py --folder "C:\client\samples" --template-id 12
# stop after 50 cents
backend\.venv\Scripts\python.exe tools\precheck.py --folder "C:\client\samples" --max-usd 0.50
```

The last line printed is the folder of results. Open its page:

```powershell
Get-ChildItem "C:\client\samples\precheck_*" | Sort-Object LastWriteTime | Select-Object -Last 1 | ForEach-Object { Invoke-Item (Join-Path $_.FullName "index.html") }
```

## Reading the page
| Column | Meaning |
|---|---|
| Flagged | cells a person should look at, per download |
| Readings disagree | the picture was read twice and the two readings differ; both are in the cell's comment |
| OCR pages | pages that are pictures |
| Wrong text layer | pages with a hidden or wrong text layer; they were read from the picture instead |
| Seconds per page | time on this computer |

"Open these first" lists the documents with the most doubt. Every workbook is beside
the page. About one US cent per short document; `--max-usd` is the limit.
