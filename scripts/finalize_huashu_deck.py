"""Finalize the audited visual redesign, preserving all visible slide XML."""
from __future__ import annotations
import hashlib
import json
import argparse
import re
import zipfile
from pathlib import Path
from lxml import html
from pptx import Presentation
from finalize_presentation import slide_hashes

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'docs/presentation'
PPT=DIR/'海温智测-视觉重构版.pptx'
SOURCE=ROOT/'.local/deck-redesign/海温智测-视觉重构版.audited.html'

def main(revision_date='2026-11-08',audit_note=None):
    nodes=html.fromstring(SOURCE.read_text(encoding='utf-8')).xpath('//section')
    notes=json.loads((DIR/'huashu-v2/notes.json').read_text(encoding='utf-8'))
    deck=Presentation(PPT);before=slide_hashes(PPT)
    assert len(deck.slides)==len(notes)==len(nodes)==10
    for slide,note in zip(deck.slides,notes,strict=True):
        slide.notes_slide.notes_text_frame.text=note['title']+'\n\n'+note['note']+'\n\n视觉重构：2026-11-08。新提取数据用于重绘既有事实，未重新调用模型或训练预测。'
    deck.save(PPT)
    assert slide_hashes(PPT)==before
    pages=[]
    for i,(s,n) in enumerate(zip(Presentation(PPT).slides,nodes,strict=True),1):
        texts=[shape.text for shape in s.shapes if shape.has_text_frame and shape.text.strip()]
        compact=re.sub(r'\s+','','\n'.join(texts))
        missing=[p.text_content() for p in n.xpath('.//*[@data-edit-id]') if re.sub(r'\s+','',p.text_content()) not in compact]
        assert not missing,(i,missing)
        pages.append({'page':i,'editable_text_shapes':len(texts),'all_source_text_preserved':True,'notes':True,'visible_slide_xml_unchanged':True})
    with zipfile.ZipFile(PPT) as z: fonts=sum(k.startswith('ppt/fonts/') for k in z.namelist())
    report={'date':revision_date,'pages':pages,'slide_count':10,'aspect_ratio':round(deck.slide_width/deck.slide_height,9),'embedded_font_parts':fonts,
            'visual_audit':audit_note or 'PowerPoint actual rendering; pages 01–09 OK first pass; page 10 grouping fixed in audited HTML and incremental rendering verified OK',
            'editable_scope':'Titles, body, metrics, ER and architecture nodes/lines. Real UI, scientific map/curve and official logos remain images.',
            'artifacts':{}}
    for name in ['海温智测-视觉重构版.html','海温智测-视觉重构版.pptx','海温智测-视觉重构版.pdf']:
        path=DIR/name;data=path.read_text(encoding='utf-8').replace('\r\n','\n').encode('utf-8') if path.suffix=='.html' else path.read_bytes()
        report['artifacts'][name]={'bytes':path.stat().st_size,'sha256':hashlib.sha256(data).hexdigest(),'normalization':'UTF8 LF' if path.suffix=='.html' else 'bytes'}
    (DIR/'huashu-v2/delivery-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'slides':10,'editable_text_shapes':sum(p['editable_text_shapes'] for p in pages),'embedded_fonts':fonts,'notes':10,'slide_xml':'unchanged'}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision-date',default='2026-11-08')
    parser.add_argument('--audit-note')
    args=parser.parse_args()
    main(args.revision_date,args.audit_note)
