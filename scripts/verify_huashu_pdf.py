from pathlib import Path
import json,re
from html.parser import HTMLParser
import pypdfium2 as pdfium

class Texts(HTMLParser):
    def __init__(self):super().__init__();self.inside=False;self.values=[];self.part=''
    def handle_starttag(self,tag,attrs):
        if tag=='p' and 'data-edit-id' in dict(attrs):self.inside=True;self.part=''
    def handle_data(self,data):
        if self.inside:self.part+=data
    def handle_endtag(self,tag):
        if tag=='p' and self.inside:self.values.append(self.part);self.inside=False

root=Path.cwd();pdf=pdfium.PdfDocument(root/'docs/presentation/海温智测-视觉重构版.pdf')
assert len(pdf)==10
pages=[]
for i,p in enumerate(pdf):
    actual=re.sub(r'\s+','',p.get_textpage().get_text_range())
    source=Texts();source.feed((root/f'docs/presentation/huashu-v2/slides/{i+1:02d}.html').read_text(encoding='utf-8'))
    # PDF extraction interleaves neighboring columns; compare each authored line.
    missing=[line for s in source.values for line in s.splitlines() if re.sub(r'\s+','',line) not in actual]
    assert not missing,(i+1,missing)
    pages.append({'page':i+1,'text_preserved':True,'text_length':len(actual)})
    if i in (0,5,9):p.render(scale=0.7).to_pil().save(root/f'.local/deck-redesign/screens/pdf-{i+1:02d}.png')
(root/'docs/presentation/huashu-v2/pdf-verification.json').write_text(json.dumps({'pages':pages,'count':len(pdf)},indent=2),encoding='utf-8')
print('PDF: ten pages, every authored text line preserved and searchable.')
