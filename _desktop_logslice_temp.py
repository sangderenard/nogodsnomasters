from pathlib import Path
for name, spans in {
    'account_content.py': ((1,100),(140,175)),
    'chat_rooms.py': ((145,245),(680,720)),
}.items():
    p=Path(r'C:\dev\Powershell\turing\examples\meowdoku')/name
    lines=p.read_text(encoding='utf-8',errors='replace').splitlines()
    for start,end in spans:
        print('FILE',name,'LINES',start,end)
        for i in range(start-1,min(end,len(lines))):
            print(i+1,lines[i][:300])
