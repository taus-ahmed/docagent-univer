"""Generate answer key for mobile_vendor_list_8pg.pdf"""
import pdfplumber, sys, io, re

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

COLS = [
    ('INVOICE',     36,    94),
    ('P.O.',        94,   161),
    ('INV DATE',   161,   246),
    ('CHECK RUN',  246,   288),
    ('CHECK #',    288,   364),
    ('INVOICE NET',364,   436),
    ('PAID AMOUNT',436,   486),
    ('DUE DATE',   486,   529),
    ('TYPE',       529,   550),
    ('STS',        550,   566),
    ('DESCR',      566,   700),
]
COL_NAMES = [n for n, lo, hi in COLS]

SKIP_TEXTS = {
    'city of mobile', 'vendor invoice list',
    'report generated:', 'user:', 'program id:',
    '** end of report'
}
IS_DATE = re.compile(r'\d{2}/\d{2}/\d{4}')
IS_NUM  = re.compile(r'^-?[\d,]+\.?\d*$')


def col_of(x):
    for name, lo, hi in COLS:
        if lo <= x < hi:
            return name
    return None


def classify_line(ln):
    ln.sort(key=lambda w: w['x0'])
    full = ' '.join(w['text'] for w in ln).lower().strip()
    for t in SKIP_TEXTS:
        if full.startswith(t):
            return 'skip', {}
    lw = set(w['text'].lower() for w in ln)
    if len(lw & {'invoice', 'run', 'type', 'sts', 'descr'}) >= 3:
        return 'header', {}
    if 'check date:' in full:
        date_ws = [w for w in ln if w['x0'] > 90]
        date = date_ws[0]['text'] if date_ws else ''
        return 'check_date', {'CHECK DATE': date}
    # assign columns
    by_col = {}
    for w in ln:
        c = col_of(w['x0'])
        if c:
            by_col.setdefault(c, []).append(w['text'])
    parts = {c: ' '.join(v) for c, v in by_col.items()}
    invdate_val = parts.get('INV DATE', '')
    # group line: has INVOICE but INV DATE is not a real date
    if 'INVOICE' in parts and not IS_DATE.match(invdate_val.strip()):
        inv_parts = parts.get('INVOICE', '').split()
        if inv_parts and inv_parts[0].isdigit():
            vname_parts = inv_parts[1:]
            for col in ('P.O.', 'INV DATE', 'CHECK RUN', 'CHECK #',
                        'INVOICE NET', 'PAID AMOUNT', 'DUE DATE', 'TYPE', 'STS', 'DESCR'):
                if parts.get(col, ''):
                    vname_parts.append(parts[col])
            return 'group', {'id': inv_parts[0], 'name': ' '.join(vname_parts).strip()}
        # subtotal: number only
        all_text = ' '.join(parts.values()).strip()
        clean = all_text.replace(',', '').replace('-', '')
        if IS_NUM.match(clean):
            return 'subtotal', {'amount': all_text}
    elif 'INVOICE' not in parts:
        all_text = ' '.join(parts.values()).strip()
        clean = all_text.replace(',', '').replace('-', '')
        if all_text and IS_NUM.match(clean):
            return 'subtotal', {'amount': all_text}
    return 'row', parts


def flush_row(r):
    return (f'row: {r["INVOICE"]} | {r["P.O."]} | {r["INV DATE"]} | '
            f'{r["CHECK RUN"]} | {r["CHECK #"]} | {r["INVOICE NET"]} | '
            f'{r["PAID AMOUNT"]} | {r["DUE DATE"]} | {r["TYPE"]} | '
            f'{r["STS"]} | {r["DESCR"]} | {r.get("CHECK DATE","")}')


pdf_path = 'local_docs/DocAgent_testdocs/invoice/mobile_vendor_list_8pg.pdf'
print('# file: invoice/mobile_vendor_list_8pg.pdf')
print('# half: dev')
print('# 90 invoice rows; CHECK DATE is a sub-line under each invoice row.')

row_count = 0
with pdfplumber.open(pdf_path) as pdf:
    for page_num, page in enumerate(pdf.pages, 1):
        ws = page.extract_words(keep_blank_chars=False, use_text_flow=False)
        ws.sort(key=lambda w: (round(w['top']), w['x0']))
        lines = []
        for w in ws:
            if lines and abs(w['top'] - lines[-1][0]['top']) <= 2.0:
                lines[-1].append(w)
            else:
                lines.append([w])

        print(f'## page {page_num}')
        if page_num == 1:
            print('text: City of Mobile')
            print('text: VENDOR INVOICE LIST')
            print('table: INVOICE | P.O. | INV DATE | CHECK RUN | CHECK # | INVOICE NET | '
                  'PAID AMOUNT | DUE DATE | TYPE | STS | DESCR | CHECK DATE')
        else:
            print('exclude: City of Mobile')
            print('exclude: VENDOR INVOICE LIST')
            print('continued: INVOICE | P.O. | INV DATE | CHECK RUN | CHECK # | INVOICE NET | '
                  'PAID AMOUNT | DUE DATE | TYPE | STS | DESCR | CHECK DATE')

        buffered_row = None
        for ln in lines:
            kind, data = classify_line(ln)
            if kind in ('skip', 'header'):
                pass
            elif kind == 'check_date':
                if buffered_row:
                    buffered_row['CHECK DATE'] = data['CHECK DATE']
                    print(flush_row(buffered_row))
                    row_count += 1
                    buffered_row = None
            elif kind == 'group':
                if buffered_row:
                    print(flush_row(buffered_row))
                    row_count += 1
                    buffered_row = None
                print(f'group: {data["id"]}')
                print(f'group: {data["name"]}')
            elif kind == 'subtotal':
                if buffered_row:
                    print(flush_row(buffered_row))
                    row_count += 1
                    buffered_row = None
                print(f'# subtotal: {data["amount"]}')
            elif kind == 'row':
                if buffered_row:
                    print(flush_row(buffered_row))
                    row_count += 1
                parts = data
                if parts.get('INVOICE') and IS_DATE.match(parts.get('INV DATE', '').strip()):
                    buffered_row = {
                        'INVOICE':     parts.get('INVOICE', ''),
                        'P.O.':        parts.get('P.O.', ''),
                        'INV DATE':    parts.get('INV DATE', ''),
                        'CHECK RUN':   parts.get('CHECK RUN', ''),
                        'CHECK #':     parts.get('CHECK #', ''),
                        'INVOICE NET': parts.get('INVOICE NET', ''),
                        'PAID AMOUNT': parts.get('PAID AMOUNT', ''),
                        'DUE DATE':    parts.get('DUE DATE', ''),
                        'TYPE':        parts.get('TYPE', ''),
                        'STS':         parts.get('STS', ''),
                        'DESCR':       parts.get('DESCR', ''),
                    }
                else:
                    buffered_row = None
        # flush at end of page
        if buffered_row:
            print(flush_row(buffered_row))
            row_count += 1
            buffered_row = None

print(f'# Total rows: {row_count}')
