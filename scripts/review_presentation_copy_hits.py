"""Archive proposed edits and retained hits; never write to presentation sources."""
from __future__ import annotations
import copy,hashlib,json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'docs/presentation/huashu-v2/文案检查-2026-11-09'

def main():
    raw=json.loads((DIR/'before.json').read_text(encoding='utf-8-sig'))
    snap=json.loads((DIR/'文案定位与原件校验.json').read_text(encoding='utf-8'))
    source=(DIR/'原始可见文案.md').read_text(encoding='utf-8')
    def owner(line):return next(v for v in snap['text_boxes'] if v['line_start']<=line<=v['line_end'])
    reason={10:'封面名称式副标题，列全四项产品能力；改成叙述句会改变标题体裁。',
        49:'七个页面的准确名称索引，便于与导航核对；两次命中属于同一文本框。',
        209:'三个独立依据载体组成来源清单，保留文件名用于追溯。',
        233:'普通解释句中四个追溯字段同受“保存”统领；可分成两组句法而不删字段。',
        430:'“已完成”下的交付物清单，不概括或改变清单体裁。',
        431:'与上一行同一交付清单，安全问数、分析记录、课程报告与验证证据是不同项目。',
        438:'“尚未实现”下的后续事项清单，准确披露三个不同开发方向。'}
    items=[];proposals=[]
    for i,h in enumerate(raw['hits']['顿号并列≥3'],1):
        v=owner(h['line']);edit=h['line']==233
        item={'id':f'B5-{i:02d}','rule':'5','raw_hit':copy.deepcopy(h),'page':v['page'],'shape_id':v['shape_id'],
            'full_text':v['text'],'effective':edit,'disposition':'拟改' if edit else '保留','reason':reason[h['line']]}
        items.append(item)
        if edit:proposals.append({'id':'P01','rule':'5','page':v['page'],'shape_id':v['shape_id'],'line':h['line'],'before':v['text'],
            'suggested':'每批次保存时间范围与来源URL，并保存获取时间和SHA-256，资料与运行可分别追溯。',
            'status':'建议示意，尚未改稿','reason':reason[h['line']]})
    freason={112:'依据文件与具体查证对象可分成两句；来源名称不变。',120:'连线含义与基数/可空标记分别成句，技术含义不变。',
        314:'来源文件与运行标识仍在同一图注中，各自名称可独立识别；日期与运行号保留。',
        326:'手动SQL与历史模型联调两条记录分句，日期和验证方式均保留。',402:'夹具性质与类型/构建结果可分句，不能改成外部服务实测。',
        408:'布局/脚本与导航焦点两组检查可分句，视口宽度及全部检查项保留。',435:'运行条件和预测证据范围是独立限制，保留当前、限于、一个等限定。'}
    fidx=0
    for line,text in enumerate(source.splitlines(),1):
        for m in re.finditer('；',text):
            fidx+=1;v=owner(line)
            items.append({'id':f'F-semicolon-{fidx:02d}','rule':'F/分号','raw_hit':{'line':line,'column':m.start()+1,'excerpt':'；'},
                'page':v['page'],'shape_id':v['shape_id'],'full_text':v['text'],'effective':True,'disposition':'拟改','reason':freason[line]})
            proposals.append({'id':f'P{len(proposals)+1:02d}','rule':'F/分号','page':v['page'],'shape_id':v['shape_id'],'line':line,
                'before':v['text'],'suggested':v['text'].replace('；','。'),'status':'建议示意，尚未改稿','reason':freason[line]})
    assert len(items)==15 and len(proposals)==8
    report={'scope':'Visible native PPT text only; no document content changed. Raw counts preserved, normal list/metadata uses retained with explicit reasons.',
        'raw_detection':copy.deepcopy(raw),'counts':{'enumeration':{'raw':8,'effective':1,'proposed':1,'retained':7,'literal_false_positive':0,'native_boxes':6},
        'semicolon':{'raw':7,'effective':7,'proposed':7,'retained':0},'distinct_proposed_boxes':8},
        'items':items,'proposed_changes':proposals,
        'protected_manual_checks':[{'page':8,'kind':'SQL','text':'ORDER BY observed_on;','decision':'保留ASCII SQL终止符，不计入中文分号。'},
         {'page':1,'text':'最新资料日，不是实时测量','decision':'保留真实资料时效边界；不是虚设误解的翻案句。'},
         {'page':5,'text':'270行跳过 = 173条有效重复 + 97行缺温，并非270条重复。','decision':'保留必要的统计分类解释。'},
         {'page':8,'text':'索引设计，用执行计划说话。','decision':'标题隐喻不在本轮自动改写范围；不由模型判断贴切度。'}],
        'source_unchanged':{}}
    for name,expected in snap['source_hashes'].items():
        actual=hashlib.sha256((ROOT/'docs/presentation'/name).read_bytes()).hexdigest()
        assert actual==expected['sha256'],name
        report['source_unchanged'][name]=True
    (DIR/'逐条复核与拟改清单.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report['counts'],ensure_ascii=False))

if __name__=='__main__':main()
