# Table design | 8 databases / 35 tables

此字段契约根据前序本地 V2 DDL 整理；不是已上传的可运行 DDL。T=TEXT，I=INTEGER，R=REAL，*=主键，?=允许 NULL，其余默认 NOT NULL。日期为 ISO 8601；金额 V1 REAL，仅模拟，生产应采用最小货币单位整数或 Decimal。表粒度不得混用。

## reg.sqlite — 患者主档

### reg.pat_mst

粒度：患者。生成及业务约束：pid 顺序生成虚构标识；地区取 geo_dim；出生日期早于登记；婚姻可缺失。

| 字段 | 类型 | 约束 |
|---|---|---|
| pid | TEXT | PK |
| sex | TEXT | NOT NULL |
| birth_date | TEXT | NOT NULL |
| province | TEXT | NOT NULL |
| city | TEXT | NOT NULL |
| signup_date | TEXT | NOT NULL |
| marital_status | TEXT | NULL |

### reg.pat_id_map

粒度：患者×系统。生成及业务约束：每个系统独立源 ID；(source_system,source_pid) 唯一。

| 字段 | 类型 | 约束 |
|---|---|---|
| map_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| source_system | TEXT | NOT NULL |
| source_pid | TEXT | NOT NULL |

### reg.pat_ins

粒度：患者。生成及业务约束：pid 引用主档；模拟参保起始时间。

| 字段 | 类型 | 约束 |
|---|---|---|
| pid | TEXT | PK |
| insurance_type | TEXT | NOT NULL |
| effective_from | TEXT | NOT NULL |

### reg.geo_dim

粒度：城市。生成及业务约束：固定城市、所属省及地区组字典。

| 字段 | 类型 | 约束 |
|---|---|---|
| city | TEXT | PK |
| province | TEXT | NOT NULL |
| region_group | TEXT | NOT NULL |

## op.sqlite — 门诊

### op.mz_jz

粒度：就诊。生成及业务约束：每患者 2–7 次；医生与科室一致；按日期生成。

| 字段 | 类型 | 约束 |
|---|---|---|
| visit_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| visit_dt | TEXT | NOT NULL |
| dept_code | TEXT | NOT NULL |
| doctor_id | TEXT | NOT NULL |
| chief_complaint | TEXT | NULL |

### op.mz_zd

粒度：诊断记录。生成及业务约束：每就诊至少一条；患者和就诊一致；主诊断标记 0/1。

| 字段 | 类型 | 约束 |
|---|---|---|
| diag_id | INTEGER | PK |
| visit_id | INTEGER | NOT NULL |
| pid | TEXT | NOT NULL |
| diag_code | TEXT | NOT NULL |
| diag_dt | TEXT | NOT NULL |
| primary_flag | INTEGER | NOT NULL |

### op.mz_vitals

粒度：测量。生成及业务约束：可缺失；合成范围；SBP 不低于 DBP。

| 字段 | 类型 | 约束 |
|---|---|---|
| vital_id | INTEGER | PK |
| visit_id | INTEGER | NOT NULL |
| bmi | REAL | NULL |
| sbp | INTEGER | NULL |
| dbp | INTEGER | NULL |

### op.dept_dim

粒度：科室。生成及业务约束：固定科室字典。

| 字段 | 类型 | 约束 |
|---|---|---|
| dept_code | TEXT | PK |
| dept_name | TEXT | NOT NULL |

### op.doc_dim

粒度：医生。生成及业务约束：虚构医生；引用科室。

| 字段 | 类型 | 约束 |
|---|---|---|
| doctor_id | TEXT | PK |
| dept_code | TEXT | NOT NULL |
| professional_title | TEXT | NOT NULL |

## ip.sqlite — 住院

### ip.zy_ry

粒度：住院人次。生成及业务约束：少量患者住院；出院日期不早于入院；在院可空。

| 字段 | 类型 | 约束 |
|---|---|---|
| admission_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| admit_dt | TEXT | NOT NULL |
| discharge_dt | TEXT | NULL |
| dept_code | TEXT | NOT NULL |
| discharge_status | TEXT | NOT NULL |

### ip.zy_zd

粒度：诊断。生成及业务约束：住院患者一致；主诊断标记 0/1。

| 字段 | 类型 | 约束 |
|---|---|---|
| diag_id | INTEGER | PK |
| admission_id | INTEGER | NOT NULL |
| pid | TEXT | NOT NULL |
| diag_code | TEXT | NOT NULL |
| primary_flag | INTEGER | NOT NULL |

### ip.zy_bed

粒度：住院人次。生成及业务约束：病区匹配科室；1 至 bed_count；V1 不模拟全局床位排班。

| 字段 | 类型 | 约束 |
|---|---|---|
| admission_id | INTEGER | PK |
| ward_code | TEXT | NOT NULL |
| bed_no | INTEGER | NOT NULL |

### ip.zy_proc

粒度：操作事件。生成及业务约束：操作发生在住院期间。

| 字段 | 类型 | 约束 |
|---|---|---|
| proc_id | INTEGER | PK |
| admission_id | INTEGER | NOT NULL |
| proc_code | TEXT | NOT NULL |
| performed_dt | TEXT | NOT NULL |

### ip.ward_dim

粒度：病区。生成及业务约束：床位容量正数。

| 字段 | 类型 | 约束 |
|---|---|---|
| ward_code | TEXT | PK |
| dept_code | TEXT | NOT NULL |
| bed_count | INTEGER | NOT NULL |

## rx.sqlite — 药房

### rx.rp_rx

粒度：处方。生成及业务约束：有门诊关联时 pid 一致；处方日期不早于就诊。

| 字段 | 类型 | 约束 |
|---|---|---|
| rx_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| visit_id | INTEGER | NULL |
| rx_date | TEXT | NOT NULL |
| source | TEXT | NOT NULL |

### rx.rp_item

粒度：处方条目。生成及业务约束：引用药品与处方；数值仅教学模拟，不用于用药建议。

| 字段 | 类型 | 约束 |
|---|---|---|
| item_id | INTEGER | PK |
| rx_id | INTEGER | NOT NULL |
| drug_code | TEXT | NOT NULL |
| dose_mg | REAL | NULL |
| days_supply | INTEGER | NULL |
| qty | INTEGER | NULL |

### rx.rp_disp

粒度：发药事件。生成及业务约束：允许未发药、取消、重复事件；发药不早于处方。

| 字段 | 类型 | 约束 |
|---|---|---|
| dispense_id | INTEGER | PK |
| item_id | INTEGER | NOT NULL |
| dispense_date | TEXT | NOT NULL |
| status | TEXT | NOT NULL |

### rx.yp_dim

粒度：药品。生成及业务约束：固定模拟药品目录；单价非负。

| 字段 | 类型 | 约束 |
|---|---|---|
| drug_code | TEXT | PK |
| generic_name | TEXT | NOT NULL |
| drug_class | TEXT | NOT NULL |
| unit_price | REAL | NOT NULL |

### rx.yp_inv

粒度：库存批次。生成及业务约束：多批次与近效期；库存非负；不推导真实库存账。

| 字段 | 类型 | 约束 |
|---|---|---|
| lot_id | INTEGER | PK |
| drug_code | TEXT | NOT NULL |
| stock_qty | INTEGER | NOT NULL |
| expiry_date | TEXT | NOT NULL |
| warehouse | TEXT | NOT NULL |

## lab.sqlite — 检验

### lab.lab_ord

粒度：检验申请。生成及业务约束：可选就诊关联；患者一致。

| 字段 | 类型 | 约束 |
|---|---|---|
| order_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| visit_id | INTEGER | NULL |
| order_dt | TEXT | NOT NULL |

### lab.lab_res

粒度：结果条目。生成及业务约束：先舍入再按模拟阈值标记；结果不早于申请。

| 字段 | 类型 | 约束 |
|---|---|---|
| result_id | INTEGER | PK |
| order_id | INTEGER | NOT NULL |
| test_code | TEXT | NOT NULL |
| result_num | REAL | NOT NULL |
| result_dt | TEXT | NOT NULL |
| flag | TEXT | NOT NULL |

### lab.lab_dim

粒度：检验项目。生成及业务约束：固定教学范围；不作为临床参考。

| 字段 | 类型 | 约束 |
|---|---|---|
| test_code | TEXT | PK |
| test_name | TEXT | NOT NULL |
| unit | TEXT | NOT NULL |
| lower_bound | REAL | NOT NULL |
| upper_bound | REAL | NOT NULL |

### lab.lab_qc

粒度：复核记录。生成及业务约束：引用结果；0/1 标记。

| 字段 | 类型 | 约束 |
|---|---|---|
| qc_id | INTEGER | PK |
| result_id | INTEGER | NOT NULL |
| reviewed_flag | INTEGER | NOT NULL |

## fin.sqlite — 收费

### fin.fee_order

粒度：账单。生成及业务约束：门诊/住院关联互斥或均空需明确定义；金额非负。

| 字段 | 类型 | 约束 |
|---|---|---|
| fee_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| visit_id | INTEGER | NULL |
| admission_id | INTEGER | NULL |
| bill_dt | TEXT | NOT NULL |
| total_amount | REAL | NOT NULL |
| category | TEXT | NOT NULL |

### fin.fee_pay

粒度：支付事件。生成及业务约束：可多次支付；日期不早于账单；金额非负。

| 字段 | 类型 | 约束 |
|---|---|---|
| pay_id | INTEGER | PK |
| fee_id | INTEGER | NOT NULL |
| pay_dt | TEXT | NOT NULL |
| amount | REAL | NOT NULL |
| pay_method | TEXT | NOT NULL |

### fin.claim

粒度：理赔记录。生成及业务约束：状态区分批准与拒绝；金额非负且受账单约束。

| 字段 | 类型 | 约束 |
|---|---|---|
| claim_id | INTEGER | PK |
| fee_id | INTEGER | NOT NULL |
| payer_code | TEXT | NOT NULL |
| status | TEXT | NOT NULL |
| covered_amount | REAL | NOT NULL |

### fin.payer_dim

粒度：付款方。生成及业务约束：固定付款方字典。

| 字段 | 类型 | 约束 |
|---|---|---|
| payer_code | TEXT | PK |
| payer_name | TEXT | NOT NULL |

## fu.sqlite — 随访

### fu.care_prog

粒度：项目。生成及业务约束：项目对应疾病字典。

| 字段 | 类型 | 约束 |
|---|---|---|
| prog_id | TEXT | PK |
| prog_name | TEXT | NOT NULL |
| diag_code | TEXT | NOT NULL |

### fu.fu_plan

粒度：计划。生成及业务约束：符合合成入组规则；结束不早于开始。

| 字段 | 类型 | 约束 |
|---|---|---|
| plan_id | INTEGER | PK |
| pid | TEXT | NOT NULL |
| prog_id | TEXT | NOT NULL |
| start_dt | TEXT | NOT NULL |
| planned_end_dt | TEXT | NOT NULL |

### fu.fu_event

粒度：随访事件。生成及业务约束：可完成/未完成；事件在计划期内。

| 字段 | 类型 | 约束 |
|---|---|---|
| event_id | INTEGER | PK |
| plan_id | INTEGER | NOT NULL |
| event_dt | TEXT | NOT NULL |
| channel | TEXT | NOT NULL |
| status | TEXT | NOT NULL |

### fu.fu_adherence

粒度：评分。生成及业务约束：模拟评分及周期；范围由生成配置定义。

| 字段 | 类型 | 约束 |
|---|---|---|
| check_id | INTEGER | PK |
| plan_id | INTEGER | NOT NULL |
| period | TEXT | NOT NULL |
| score | REAL | NOT NULL |

## dicts.sqlite — 医疗词典

### dicts.diag_group_dim

粒度：疾病组。生成及业务约束：固定疾病组。

| 字段 | 类型 | 约束 |
|---|---|---|
| diag_group | TEXT | PK |
| display_name | TEXT | NOT NULL |

### dicts.diag_dim

粒度：疾病编码。生成及业务约束：编码及分组；二元标记；GDM 与糖尿病定义显式配置。

| 字段 | 类型 | 约束 |
|---|---|---|
| diag_code | TEXT | PK |
| diag_name | TEXT | NOT NULL |
| diag_group | TEXT | NOT NULL |
| is_diabetes | INTEGER | NOT NULL |
| is_gdm | INTEGER | NOT NULL |

### dicts.drug_synonym

粒度：同义词。生成及业务约束：药品编码映射通用名、同义词。

| 字段 | 类型 | 约束 |
|---|---|---|
| syn_id | INTEGER | PK |
| drug_code | TEXT | NOT NULL |
| term | TEXT | NOT NULL |

### dicts.metric_def

粒度：指标。生成及业务约束：指标口径、粒度、时间与排除规则。

| 字段 | 类型 | 约束 |
|---|---|---|
| metric_id | TEXT | PK |
| metric_name | TEXT | NOT NULL |
| definition | TEXT | NOT NULL |
| grain | TEXT | NOT NULL |
