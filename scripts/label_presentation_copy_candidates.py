"""Persist closed-label semantic review; preserve every raw detector candidate."""
from __future__ import annotations
import copy,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'docs/presentation/huashu-v2/文案检查-2026-11-09'

def main():
    raw=json.loads((DIR/'candidates.json').read_text(encoding='utf-8-sig'))
    labeled=copy.deepcopy(raw)
    mapping=json.loads((DIR/'文案定位与原件校验.json').read_text(encoding='utf-8'))['text_boxes']
    for group in ('rename','cohesion','colon','iso3'):
        for i,c in enumerate(labeled[group],1):
            c['candidate_id']=f'{group}-{i:02d}'
            owner=next(v for v in mapping if v['line_start']<=c['line']<=v['line_end'])
            c['page']=owner['page'];c['shape_id']=owner['shape_id']
            c['disposition']='保留';c['confidence']='高'
    for c in labeled['rename']:
        c.update(label='0组',reason='各项是不同的交付物或待开发功能，没有将同一实体换成不同实义称呼。',disposition_reason='语义阴性；不统一不同实体的名称。')
    cohesion=[
        ('明确承接','系统功能概述后列同一系统页面，围绕同一产品功能展开。'),
        ('有关但转换突然','从系统页面目录转到外键图例，话题同属系统但对象不同。'),
        ('明确承接','关系图例后说明同一关系图的设计依据。'),
        ('有关但转换突然','从图中省略的外键转到导入批次信息，内容相关但转换了对象。'),
        ('明确承接','导入批次来源记录后继续说明该次导入的提交与原记录处理。'),
        ('有关但转换突然','从导入提交转到海温与预测阅读方法，进入另一功能。'),
        ('有关但转换突然','从海温图的阅读背景转到查询性能实验，论述对象改变。'),
        ('明确承接','索引实验设置后给出同一实验的日期与适用边界。'),
        ('有关但转换突然','从索引定义转到浏览器视口检查，验证对象改变。'),
        ('明确承接','当前界面验证后明确另列历史验收记录，构成有说明的时间对照。'),
        ('明确承接','验收证据之后列出同一系统已交付内容。'),
        ('明确承接','已完成内容之后说明同一应用的适用范围。'),
        ('明确承接','单格心预测边界后列更多格心验证等后续工作。'),
    ]
    for c,(label,reason) in zip(labeled['cohesion'],cohesion,strict=True):
        c.update(label=label,reason=reason,disposition_reason='PPT页面、图例、图注与清单之间的关系；最长连环4，且没有无效连接词。为降低指标而打断功能/验证说明会破坏阅读关系。')
    defs={244:'资料事务为流程节点名称，后面说明该节点执行的操作。',254:'失败状态后说明回滚操作，不是先宣布结论再论证。',388:'索引名称之后列具体索引字段，属于定义或具体内容。'}
    for c in labeled['colon']:
        if c['line'] in defs:c.update(label='定义或解释',reason=defs[c['line']])
        else:c.update(label='标题时间比例元数据或版式用途',reason={
            49:'图注标记真实截图日期及页面目录。',112:'引出架构依据文件。',120:'匹配到1:N关系基数中的冒号，属于比例标记。',209:'引出数据库关系图的依据文件。',249:'界面完成状态与completed状态值对应。',257:'标记实测日期、导入运行编号及依据。',281:'标记图示时间窗口。',306:'标记完整序列的回测划分口径。',314:'标记回测日期、资料截止日和目标日。',411:'图注标题“真实手机界面”后描述截图所示内容。',413:'按日期另列历史验收证据。',438:'“尚未实现”是开发状态标签，列出后续事项而非论证结论。'}[c['line']])
        c['disposition_reason']='不符合结论提示冒号判据，保留日期、来源、图例和定义的组织方式。'
    run=longest=0
    for c in labeled['cohesion']:
        run=run+1 if c['label']=='明确承接' else 0;longest=max(longest,run)
    labeled['summary']={'raw_candidates':30,'rename_groups':0,'rename_eligible_paragraphs':2,'rename_per_eligible_paragraph':0,
        'cohesion_interfaces':13,'explicit_links':8,'longest_explicit_chain':longest,
        'colon_candidates':15,'conclusion_colons':0,'conclusion_colon_candidate_ratio':0,
        'iso3_candidates':0,'high_isomorphism_triples':0,'proposed_edits':0,
        'scope_caveat':'PPT text boxes are not prose paragraphs. The detector filters short blocks and may bridge slides; preserve these candidates but do not treat the chains as adjacent prose paragraphs.',
        'raw_normalization_caveat':'Detector clean_para removes underscores and asterisks. Candidate text remains untouched; final examples and editing use the PPT snapshot, preserving SQL identifiers and nullable-FK markers.'}
    assert all({k:v for k,v in c.items() if k in original}==original for g in ('rename','cohesion','colon','iso3') for original,c in zip(raw[g],labeled[g],strict=True))
    (DIR/'candidates_labeled.json').write_text(json.dumps(labeled,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(labeled['summary'],ensure_ascii=False))

if __name__=='__main__':main()
