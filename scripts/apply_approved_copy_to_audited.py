"""Apply only the eight accepted text edits to the already audited HTML copy."""
from __future__ import annotations
import hashlib,html,json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'docs/presentation/huashu-v2/文案检查-2026-11-09'
SOURCE=ROOT/'.local/deck-redesign/海温智测-视觉重构版.audited.html'

def compact(s):return re.sub(r'\s+','',s)

def main():
    accepted=json.loads((DIR/'逐条复核与拟改清单.json').read_text(encoding='utf-8'))['proposed_changes']
    source=SOURCE.read_text(encoding='utf-8');before_hash=hashlib.sha256(source.encode()).hexdigest()
    applied=[]
    for change in accepted:
        old=compact(change['before']);new=compact(change['suggested'])
        matches=[m for m in re.finditer(r'<p\b[^>]*>(.*?)</p>',source,re.S) if compact(html.unescape(m[1]))==old]
        assert len(matches)==1,(change['id'],len(matches))
        match=matches[0]
        replacement=match[1].replace('；','。') if change['rule']=='F/分号' else html.escape(change['suggested'])
        assert compact(html.unescape(replacement))==new
        source=source[:match.start(1)]+replacement+source[match.end(1):]
        applied.append({**change,'status':'已按用户授权应用','authorized_reply':'按建议改'})
    assert len(applied)==8
    SOURCE.write_text(source,encoding='utf-8')
    (DIR/'已执行修改清单.json').write_text(json.dumps({'date':'2026-11-09','authorization':'按建议改',
        'scope':'Eight approved visible text edits only. HTML attributes, layout and notes are untouched.',
        'source':str(SOURCE),'before_sha256':before_hash,'after_sha256':hashlib.sha256(source.encode()).hexdigest(),
        'changes':applied},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Applied exactly eight approved edits to audited HTML; layout and notes unchanged.')

if __name__=='__main__':main()
