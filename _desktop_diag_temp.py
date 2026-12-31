from pathlib import Path
from time import monotonic
from urllib.request import urlopen
from ssl import create_default_context
import subprocess
import csv
from collections import Counter

for path in (Path(r'C:\dev\Powershell\srv\state\logs\apache-supervisor.log'), Path(r'C:\dev\Powershell\srv\state\logs\meowdoku-a-20261118-100334.log'), Path(r'C:\dev\Powershell\srv\state\logs\task-worker-20261118-100335.log')):
    print('LOG', path)
    with path.open('rb') as fh:
        fh.seek(max(0, path.stat().st_size - 30000))
        print(fh.read().decode('utf-8', 'replace')[-3000:])

ctx = create_default_context(cafile=r'C:\dev\Powershell\turing\build\meowdoku\tls\ca.crt')
for url in ('https://127.0.0.1:8766/api/lifecycle', 'https://stichka.duckdns.org:8766/api/lifecycle'):
    start = monotonic()
    try:
        with urlopen(url, context=ctx if '127.0.0.1' in url else None, timeout=8) as response:
            print('CHECK', url, response.status, round(monotonic()-start, 2), response.read(1000))
    except Exception as exc:
        print('CHECK', url, type(exc).__name__, str(exc)[:300], round(monotonic()-start, 2))

raw = subprocess.check_output(['tasklist', '/fo', 'csv', '/nh'], text=True)
rows = list(csv.reader(raw.splitlines()))
print('PROCESS_COUNT', len(rows))
print('PROCESS_NAMES', Counter(row[0] for row in rows).most_common(15))
print('TOP_MEMORY', sorted(((int(row[4].replace(',', '').replace(' K', '')), row[0], row[1]) for row in rows if len(row) >= 5 and row[4].endswith(' K')), reverse=True)[:20])
