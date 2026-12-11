"""Schema registry plus curated synthetic business metadata (no row access)."""
from medsql.data.schema import TABLES, LINKS, REGISTRY
from medsql.provenance import digest

DOMAIN_TERMS={
"reg":"患者 主档 人数 城市 地区 年龄 参保 上海 杭州 南京 苏州 北京 广州",
"op":"门诊 就诊 接诊 科室 医生 诊断 糖尿病",
"ip":"住院 入院 出院 病区 再入院 住院天数",
"rx":"药品 药房 处方 开方 发药 库存 效期 二甲双胍 MET",
"lab":"检验 结果 异常 血糖 空腹 糖化 HBA1C GLU LDL CRP",
"fin":"收费 账单 金额 支付 理赔 费用 医保",
"fu":"随访 入组 计划 项目 依从性 评分 完成",
"dicts":"疾病 编码 诊断 疾病组 非妊娠 糖尿病 同义词 指标",
}
TABLE_TERMS={
"reg.pat_mst":"患者 主档 城市 地区 年龄 出生日期 人数",
"reg.pat_id_map":"患者 标识 映射 来源系统",
"reg.pat_ins":"参保 类型 保险 医保 患者",
"reg.geo_dim":"城市 省份 区域 字典",
"op.mz_jz":"门诊 就诊 人次 日期 医生 科室 接诊",
"op.mz_zd":"门诊 诊断 疾病 编码 首次 糖尿病 去重 患者",
"op.mz_vitals":"体征 血压 BMI",
"op.dept_dim":"科室 编码 名称",
"op.doc_dim":"医生 编号 职称 接诊",
"ip.zy_ry":"住院 入院 出院 天数 再入院 患者",
"ip.zy_zd":"住院 主诊断 疾病 编码",
"ip.zy_bed":"病区 床位 住院 分配",
"ip.zy_proc":"住院 操作 日期",
"ip.ward_dim":"病区 科室 容量 床位",
"rx.rp_rx":"处方 开方 日期 门诊 患者 二甲双胍",
"rx.rp_item":"处方 条目 药品 编码 二甲双胍 MET 剂量",
"rx.rp_disp":"发药 成功 取消 完成 处方 条目",
"rx.yp_dim":"药品 通用名 分类 编码 二甲双胍",
"rx.yp_inv":"库存 数量 批次 效期 到期 药品",
"lab.lab_ord":"检验 申请 患者 门诊",
"lab.lab_res":"检验 结果 异常 最新 连续 血糖 日期 编码",
"lab.lab_dim":"检验 项目 单位 参考 范围",
"lab.lab_qc":"检验 复核 结果",
"fin.fee_order":"账单 收费 金额 费用 月 患者",
"fin.fee_pay":"支付 已支付 金额 账单",
"fin.claim":"理赔 批准 拒绝 金额 账单",
"fin.payer_dim":"付款方 医保 商保",
"fu.care_prog":"随访 项目 名称 糖尿病",
"fu.fu_plan":"随访 计划 入组 患者 项目 日期",
"fu.fu_event":"随访 事件 完成 比例 日期",
"fu.fu_adherence":"依从性 评分 最新 月",
"dicts.diag_dim":"诊断 疾病 编码 非妊娠 糖尿病 疾病组",
"dicts.diag_group_dim":"疾病组 分组 名称",
"dicts.drug_synonym":"药品 同义词 通用名",
"dicts.metric_def":"业务 指标 统计 口径 粒度",
}
RULES=[
({"op.mz_jz","op.mz_zd"},"门诊人次按 visit_id，患者人数按 DISTINCT pid；诊断记录不等于就诊人次。"),
({"op.mz_zd","dicts.diag_dim"},"非妊娠糖尿病：is_diabetes=1 AND is_gdm=0；首次观察门诊诊断须在全部可用历史取 MIN 再过滤年份，不等于一生首次。"),
({"rx.rp_rx","rx.rp_item","rx.rp_disp"},"处方、处方条目与发药是不同粒度；成功发药 status=COMPLETED；无法从处方或发药证明实际服药。二甲双胍 drug_code=MET。"),
({"lab.lab_res","lab.lab_ord"},"异常 flag 为 H/L；结果同日按 result_id 确定先后，参考值仅模拟。"),
({"fin.fee_order","fin.fee_pay","fin.claim"},"账单、支付和理赔分别聚合；已批准理赔 status=APPROVED；避免明细 JOIN 膨胀。"),
({"fu.fu_plan","fu.fu_event","fu.fu_adherence"},"随访事件完成 status=COMPLETED；依从性同月按 check_id 排序；评分是模拟值。"),
({"ip.zy_ry","ip.zy_zd"},"住院人次按 admission_id；已出院 discharge_status=DISCHARGED。"),
]
VALUES={"rx.rp_item":{"drug_code":["MET","INS","ARB","STA","AMX"]},"lab.lab_res":{"test_code":["HBA1C","GLU","LDL","CRP"],"flag":["H","L","N"]},"dicts.diag_dim":{"diag_code":["E11","E10","O24","I10","J06","E78"],"diag_group":["DM","PREG","CVD","RESP"]},"fu.fu_plan":{"prog_id":["DM","HTN"]}}
def scope(allowed=None):
    full={t:[f["name"] for f in fields] for t,fields in TABLES.items()}
    if allowed is None: return full
    if not isinstance(allowed,dict) or not set(allowed)<=set(full): raise ValueError("unknown ACL table")
    for t,cols in allowed.items():
        if not isinstance(cols,(list,tuple,set)) or not set(cols)<=set(full[t]): raise ValueError("unknown ACL column")
    return {t:[c for c in full[t] if c in allowed[t]] for t in sorted(allowed) if allowed[t]}

def catalog_version():
    return digest({"registry":REGISTRY,"terms":TABLE_TERMS,"domains":DOMAIN_TERMS,"rules":[[sorted(ts),r] for ts,r in RULES],"values":VALUES})
def describe(t,cols):
    fields=[{"name":f["name"],"type":f["type"],"pk":f["pk"],"nullable":f["nullable"]} for f in TABLES[t] if f["name"] in cols]
    return {"table":t,"fields":fields,"description":TABLE_TERMS[t],"values":{c:v for c,v in VALUES.get(t,{}).items() if c in cols}}
