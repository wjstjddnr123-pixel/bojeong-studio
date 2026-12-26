"""Claude Code statusLine. Keep only numeric limits, never message or session data."""
import json,sys,tempfile,os
from pathlib import Path
data=json.load(sys.stdin).get('rate_limits') or {}
filtered={}
for key in ('five_hour','seven_day'):
    item=data.get(key) or {}
    if type(item.get('used_percentage')) in (int,float) and type(item.get('resets_at')) in (int,float):
        filtered[key]={k:item[k]for k in ('used_percentage','resets_at')}
if filtered:
    out=Path(sys.argv[1])
    with tempfile.NamedTemporaryFile(mode='w',dir=out.parent,delete=False)as f:json.dump(filtered,f)
    os.replace(f.name,out)
    print('   '.join(('5h' if k=='five_hour' else '7d')+' '+str(round(v['used_percentage']))+'%' for k,v in filtered.items()))
