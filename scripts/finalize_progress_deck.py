"""Attach source-aware notes and verify the editable package without repainting slides."""
from __future__ import annotations
import hashlib
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from pptx import Presentation

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'docs/presentation';OUT=BASE/'progress-20261110';FILE=BASE/'海温智测-11月进展汇报.pptx'
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}

def hashes(z):
    return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n) or n.startswith('ppt/media/') or n.startswith('ppt/fonts/')}

def main():
    deck=Presentation(FILE)
    original=(OUT/'assets/research-progress-original.png').read_bytes()
    with zipfile.ZipFile(FILE) as z:
        original_embedded=any(z.read(n)==original for n in z.namelist() if n.startswith('ppt/media/'))
    if not original_embedded:
        # User expressly requested the original final-page image. Preserve its bytes
        # rather than the converter's resampled screenshot; fit without distortion.
        last=deck.slides[-1]
        for shape in list(last.shapes):
            if shape.shape_type==13:shape._element.getparent().remove(shape._element)
        width=round(deck.slide_height*1265/716)
        last.shapes.add_picture(str(OUT/'assets/research-progress-original.png'),(deck.slide_width-width)//2,0,width,deck.slide_height)
        deck.save(FILE)
    with zipfile.ZipFile(FILE) as z:before=hashes(z)
    notes=json.loads((OUT/'speaker-notes.json').read_text(encoding='utf-8'))
    assert len(deck.slides)==len(notes)==10
    for slide,entry in zip(deck.slides,notes,strict=True):slide.notes_slide.notes_text_frame.text=entry['notes']
    deck.core_properties.title='海温智测 · 2026年11月应用系统开发进展'
    deck.core_properties.subject='9页系统开发进展与1页用户提供的前沿调研原图'
    deck.core_properties.author='Ocean Sentinel'
    deck.save(FILE)
    source=json.loads((OUT/'verification/html-verification.json').read_text(encoding='utf-8'))['report']
    normalize=lambda s:re.sub(r'\s+','',s)
    pages=[]
    with zipfile.ZipFile(FILE) as z:
        after=hashes(z)
        assert before==after,'Adding notes changed a visible part or embedded font'
        originals=[n for n in z.namelist() if n.startswith('ppt/media/') and z.read(n)==original]
        for i,row in enumerate(source,1):
            xml=ET.fromstring(z.read(f'ppt/slides/slide{i}.xml'))
            text=''.join(n.text or '' for n in xml.findall('.//a:t',NS))
            missing=[line for line in row['text'].splitlines() if normalize(line) not in normalize(text)]
            assert not missing,(i,missing)
            pages.append({'page':i,'text_shapes':sum(bool(n.findall('.//a:t',NS)) for n in xml.findall('.//p:sp',NS)),'pictures':len(xml.findall('.//p:pic',NS)),'missing_text':missing})
        fonts=[n for n in z.namelist() if n.startswith('ppt/fonts/')]
        assert len(fonts)==4
        notes_parts=[n for n in z.namelist() if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml',n)]
        assert len(notes_parts)==10
        assert originals,'Original final-page image bytes absent'
    result={'pages':pages,'notes_count':10,'embedded_fonts':fonts,'visible_parts_unchanged_after_notes':True,'original_research_image_exact_bytes':originals,'slide_count':10,'aspect_ratio':deck.slide_width/deck.slide_height}
    (OUT/'verification/pptx-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
