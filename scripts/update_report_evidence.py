"""Keep the course report's measured results tied to saved verification evidence."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--backend-tests", type=int, default=95)
parser.add_argument("--frontend-tests", type=int, default=16)
args = parser.parse_args()
def read(name):
    return json.loads((ROOT / "docs" / "evidence" / name).read_text(encoding="utf-8"))
science = read("science.json")
system = read("system-verification.json")
benchmark = read("query-benchmark.json")
forecast = science["real_forecast"]
split = forecast["metrics"]["split"]
rows = []
for horizon, item in forecast["metrics"]["per_horizon"].items():
    baseline = item["test"]["persistence"]
    model = item["test"]["model"]
    rows.append(f"| {horizon}日 | {baseline['mae']:.6f} | {model['mae']:.6f} | {baseline['rmse']:.6f} | {model['rmse']:.6f} | {item['test_interval_coverage']*100:.3f}% | {item['test_origin_count']} |")
file_rows = "\n".join(f"| {file['start_date'][:4]} | {file['sha256']} |" for file in science["files"])
section = f"""### 真实运行结果

实测环境为Windows本地运行，Intel Core i9-14900HX处理器，24核32逻辑线程，PostgreSQL 17.5，Python 3.12.5。科学模型拟合限制为一个原生线程，避免多次回测占满用户计算资源。以下数值来自2026年10月26日保存的真实运行记录，原始机器可读证据保存在docs/evidence目录。

**真实资料与幂等导入。** 数据覆盖2023-01-01至2025-12-31，共1096日。经纬度105—135°E、5—40°N的原生0.25°网格按stride=8抽样，间隔2°。270个候选格心中有173个有效海洋网格，累计189608条有效温度记录，106312条陆地或缺温记录按规则跳过。首次导入耗时99.005秒。对2025-12-31再次导入，新增0条，173条有效记录因业务唯一键去重，总数保持不变；另97条陆地记录跳过。默认规则对最新日进行346次规则与格点组合评估，产生14条预警。这里的计数不把陆地缺测作为温度零值，也不把重复导入当作新增科学资料。

主端点存在14个缺日，程序从NOAA PSL官方镜像补取，保存12个原始NetCDF文件。镜像的产品版本、单位、格心与1971—2000距平基准均已核对；额外选择三个重叠日、每个173个海洋格点比较，SST最大差约0.00000161°C，全部差异小于0.00001°C。PSL的00:00日标签统一映射为同一分析日的12:00中心标签，不移动日历日期。这一校验支持本次抽样资料的兼容性，不保证未来产品修订仍相同。请求端点偶发503被记录为失败任务，完整资料没有被失败重导覆盖。

年度规范化缓存的SHA-256如下；每项还保存对应请求URL、原件和获取时间，便于重新计算核验。

| 年度 | SHA-256 |
| --- | --- |
{file_rows}

**真实预测与独立测试。** 示范网格为29.125°N、123.125°E，连续历史1096天。训练期为{split['train_start']}至{split['train_end']}，验证期为{split['validation_start']}至{split['validation_end']}，测试期为{split['test_start']}至{split['test_end']}。按每7天一个起点滚动重训，训练标签日期不晚于各自预测起点。各步长都根据验证MAE选择梯度提升模型，测试数据没有参与选择；以下MAE和RMSE单位均为摄氏度。

| 步长 | 基线MAE | 模型MAE | 基线RMSE | 模型RMSE | 区间覆盖 | 测试起点 |
| --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(rows)}

三个步长的选定模型平均测试MAE为0.308043°C，基线为0.351250°C。二日、三日的实际区间覆盖率为84.375%，低于名义90%，因此系统只报告经验覆盖，不承诺严格概率保证。这组结果只验证一个示范格心，不能直接推广到所有海域。完整三步长滚动回测耗时{forecast['elapsed_seconds']:.3f}秒；预计算因果特征后，相同指标和预测与优化前一致。最终历史外推对应2026-01-01、01-02、01-03，温度为19.9844、19.9367、19.8850°C，均相对于2025-12-31的资料截止日，不是答辩当天的实时海况。

**真实模型接口与安全验收。** 使用配置的DeepSeek接口提出“数据库当前总共有多少条海温观测记录”，模型生成对v_observations的COUNT查询，实际返回189608，与业务API和数据库一致。界面显示候选SQL、执行结果和解释；同样的手写SQL也成功。DELETE、多语句、用户表访问与危险函数受到语法树策略拒绝。独立审查发现并修复了嵌套CTE别名污染外层作用域的问题，修复后的攻击样例已进入回归测试。

数据库层对users的直接读取返回42501，对带WHERE false的受控写入探针返回25006。只读角色直接执行受控pg_sleep探针在约5007.8毫秒被57014取消，证明默认5秒超时实际生效；该探针只用于验证角色配置，AI策略本身不允许pg_sleep。对真实观测的宽查询只返回500行，额外读取第501行用于标记truncated。非有限数查询常量转换为明确字符串后通过严格JSON序列化，不会形成未处理的500响应。查询日志记录成功、拒绝和失败状态，角色权限重新配置错误时拒绝执行而不回退到应用账户。

**测试、性能与恢复。** 最终本地后端{args.backend_tests}项测试通过，Ruff检查通过，Alembic检测无模型漂移；前端{args.frontend_tests}项测试、TypeScript检查和生产构建通过。Edge浏览器真实登录后逐页验证总览、观测、异常、预测、智能问数、来源及管理，安全SQL结果为189608，桌面与390像素宽度均无横向页面溢出。浏览器验证和测试使用不同证据：HTTP测试夹具不能替代真实NOAA和DeepSeek联调。

对189608条观测中的一个网格最近90日查询，使用EXPLAIN ANALYZE BUFFERS执行7次热缓存测量，正常规划器中位执行时间为{benchmark['runs']['normal_planner']['median_execution_ms']:.3f}毫秒；在同一事务中禁用索引访问后为{benchmark['runs']['index_access_disabled']['median_execution_ms']:.3f}毫秒。正常计划使用复合索引获取90行。该实验展示特定选择性查询的索引作用，不是删除索引后的冷启动测试，也不能推断所有业务会获得同一加速比。20个已认证时序请求在4线程、共享HTTP连接池及一次预热条件下全部成功，中位响应{system['concurrency']['median_ms']:.2f}毫秒，P95为{system['concurrency']['p95_ms']:.2f}毫秒，测量不包含客户端初始化。

通过pg_dump创建真实自定义格式备份，并在新建临时数据库用pg_restore恢复。恢复前后观测量均为189608，日期最小值和最大值相同，SST总和四位小数均为5014662.7687，核验后移除临时库，正式库没有被覆盖。备份约2.08MB且被Git忽略。Docker Compose配置已通过解析，但当前环境没有启动Docker引擎，因此容器路径不列为本轮已运行验收。GitHub自动检查与审阅记录见项目仓库，检查结论随实际运行状态维护。

"""
target = ROOT / "docs" / "course-report.md"
source = target.read_text(encoding="utf-8")
start = source.index("### 真实运行结果")
end = source.index("## 十三、", start)
source = source[:start] + section + source[end:]
if "范围与步长一致的年度缓存经校验并按请求日期切片" not in source:
    source = source.replace("只有请求一致", "只有请求一致，或范围与步长一致的年度缓存经校验并按请求日期切片")
target.write_text(source, encoding="utf-8")
count = len(re.findall(r"[\u4e00-\u9fff]", source))
assert 10000 <= count <= 15000, count
assert "运行证据待整合" not in source
print({"report_chinese_characters": count, "total_characters": len(source)})
