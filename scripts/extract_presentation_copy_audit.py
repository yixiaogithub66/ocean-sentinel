"""Read-only PPT copy snapshot with page/shape/line traceability; no deck changes."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from pptx import Presentation

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'docs/presentation/海温智测-视觉重构版.pptx'
OUT=ROOT/'docs/presentation/huashu-v2/文案检查-2026-11-09'

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    prs=Presentation(SOURCE);lines=[];records=[]
    for page,slide in enumerate(prs.slides,1):
        lines.extend([f'# {page:02d}',''])
        for shape in slide.shapes:
            if not shape.has_text_frame or not shape.text.strip():continue
            text=shape.text.replace('\v','\n')
            # SQL is explicitly protected; other original text blocks remain verbatim.
            sql=page==8 and 500 <= shape.top/prs.slide_height*1080 < 756 and shape.left/prs.slide_width*1920<1000
            if sql:lines.append('```sql')
            start=len(lines)+1;lines.extend(text.splitlines());end=len(lines)
            if sql:lines.append('```')
            lines.append('')
            records.append({'page':page,'shape_id':shape.shape_id,'text':text,'original_text':shape.text,
                'line_start':start,'line_end':end,'x':round(shape.left/prs.slide_width*1920,1),
                'y':round(shape.top/prs.slide_height*1080,1),'sql_protected':sql})
    (OUT/'原始可见文案.md').write_text('\n'.join(lines).rstrip()+'\n',encoding='utf-8')
    sources={}
    for name in ['海温智测-视觉重构版.pptx','海温智测-视觉重构版.html','海温智测-视觉重构版.pdf']:
        p=SOURCE.parent/name;sources[name]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    obj={'source':str(SOURCE),'date':'2026-11-09','slide_count':len(prs.slides),'native_text_boxes':len(records),
         'scope':'All visible native text boxes, preserving soft line breaks; notes and raster UI text excluded. SQL fenced, no new prose inserted.',
         'source_hashes':sources,'text_boxes':records}
    (OUT/'文案定位与原件校验.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'slides':len(prs.slides),'text_boxes':len(records),'lines':len(lines)},ensure_ascii=False))

if __name__=='__main__':main()
