"""Render all exported PDF pages and compare searchable text with HTML."""
from pathlib import Path
import json,re
import pypdfium2 as pdfium
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/presentation/progress-20261110/verification'
doc=pdfium.PdfDocument(ROOT/'docs/presentation/海温智测-11月进展汇报.pdf')
assert len(doc)==10
src=json.loads((OUT/'html-verification.json').read_text(encoding='utf-8'))['report']
norm=lambda s:re.sub(r'\s+','',s)
report=[]
for i,page in enumerate(doc):
    text=page.get_textpage().get_text_range()
    missing=[line for line in src[i]['text'].splitlines() if norm(line) not in norm(text)]
    # PDF text reading order can interleave same-row columns; compare also the
    # character multiset so interleaving is reported without calling it missing.
    from collections import Counter
    absent=dict((Counter(norm(src[i]['text']))-Counter(norm(text))))
    assert not absent,(i+1,absent)
    assert tuple(round(x) for x in page.get_size())==(1440,810)
    page.render(scale=1).to_pil().save(OUT/f'pdf-{i+1:02}.png')
    report.append({'page':i+1,'size_pt':page.get_size(),'text_chars':len(text),'missing_characters':absent,'reading_order_fragment_differences':missing})
(OUT/'pdf-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
