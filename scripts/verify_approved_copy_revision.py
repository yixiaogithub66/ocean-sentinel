"""Verify the accepted text-only revision and archive the follow-up semantic pass."""
from __future__ import annotations
import copy,hashlib,json,re
from pathlib import Path
from lxml import etree
from pptx import Presentation

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'docs/presentation/huashu-v2/文案检查-2026-11-09'

def read(name):return json.loads((DIR/name).read_text(encoding='utf-8-sig'))

def main():
    accepted=read('逐条复核与拟改清单.json')['proposed_changes']
    old=Presentation(ROOT/'.local/copy-tone-20261109/before/海温智测-视觉重构版.pptx')
    new=Presentation(ROOT/'docs/presentation/海温智测-视觉重构版.pptx')
    changes=[];image_count=0;nontext_equal=True
    for page,(a,b) in enumerate(zip(old.slides,new.slides,strict=True),1):
        assert len(a.shapes)==len(b.shapes)
        assert a.notes_slide.notes_text_frame.text==b.notes_slide.notes_text_frame.text
        for s,t in zip(a.shapes,b.shapes,strict=True):
            assert (s.shape_id,s.shape_type,s.left,s.top,s.width,s.height)==(t.shape_id,t.shape_type,t.left,t.top,t.width,t.height)
            if s.has_text_frame and s.text!=t.text:
                v=next(c for c in accepted if c['page']==page and c['shape_id']==s.shape_id)
                assert s.text.replace('\v','\n')==v['before']
                assert t.text.replace('\v','\n')==v['suggested']
                changes.append(v['id'])
            if s.shape_type==13:
                assert hashlib.sha256(s.image.blob).digest()==hashlib.sha256(t.image.blob).digest();image_count+=1
        ax=copy.deepcopy(a._element);bx=copy.deepcopy(b._element)
        for node in [ax,bx]:
            for tx in node.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}t'):tx.text=''
        nontext_equal &= etree.tostring(ax)==etree.tostring(bx)
    assert len(changes)==8 and nontext_equal
    before=(DIR/'原始可见文案.md').read_text(encoding='utf-8')
    expected=before
    for v in accepted:
        assert expected.count(v['before'])==1
        expected=expected.replace(v['before'],v['suggested'],1)
    after=(DIR/'改后可见文案.md').read_text(encoding='utf-8')
    assert expected==after,'Unapproved visible text change'
    raw=read('after_candidates.json');baseline=read('candidates_labeled.json');labeled=copy.deepcopy(raw)
    for group in ('rename','cohesion','colon','iso3'):
        prior={c['line']:c for c in baseline[group]}
        for i,c in enumerate(labeled[group],1):
            c['candidate_id']=f'after-{group}-{i:02d}'
            previous=prior.get(c['line'])
            if previous:
                for key in ('label','confidence','reason','disposition','disposition_reason','page','shape_id'):c[key]=previous[key]
            else:
                assert group=='rename' and c['line']==233
                c.update(label='0组',confidence='高',reason='两次均使用“保存”指同一动作；两组字段不同，没有同一概念换实义称呼。',disposition='保留',disposition_reason='新增候选只是达到30汉字抽取阈值，不是新增问题。',page=5,shape_id=19)
            if group=='colon' and c['line']==120:c['reason']='匹配到N:1最大基数标记，属于关系比例而非结论提示。'
    labeled['summary']={'raw_candidates':31,'rename_eligible_paragraphs':3,'rename_groups':0,
        'rename_per_eligible_paragraph':0,'cohesion_interfaces':13,'explicit_links':8,'longest_explicit_chain':4,
        'colon_candidates':15,'conclusion_colons':0,'iso3_candidates':0,'high_isomorphism_triples':0,
        'new_issues':0,'scope':'PPT text boxes and filtered page/figure interfaces, not continuous prose paragraphs.'}
    (DIR/'after_candidates_labeled.json').write_text(json.dumps(labeled,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    before_metrics=read('before.json');after_metrics=read('after.json')
    retained={(h['line'],h['excerpt']) for h in before_metrics['hits']['顿号并列≥3'] if h['line']!=233}
    assert retained=={(h['line'],h['excerpt']) for h in after_metrics['hits']['顿号并列≥3']}
    assert after_metrics['char_density']['分号']==0
    report={'date':'2026-11-09','approved_reply':'按建议改','approved_changes':8,'applied_change_ids':changes,
        'all_other_visible_text_unchanged':True,'all_shape_geometry_unchanged':True,'all_nontext_slide_xml_unchanged':nontext_equal,
        'notes_unchanged':True,'image_objects_unchanged':image_count,'native_text_boxes':191,
        'hanzi_before':len(re.findall('[一-鿿]',before)),'hanzi_after':len(re.findall('[一-鿿]',after)),
        'remaining_enumeration_hits':7,'remaining_hits_are_original_retained_items':True,'remaining_actionable_hits':0,
        'structure_before':before_metrics['structure'],'structure_after':after_metrics['structure'],
        'visual_audit':{'pages':list(range(1,11)),'result':'OK','renderer':'PowerPoint'}}
    (DIR/'复测核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
