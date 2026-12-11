# Task catalog — proposed independent template families

| ID | Difficulty | Business question / operation | Required tables |
|---|---:|---|---|
| REG01 | 1 | 城市患者数 | reg.pat_mst |
| REG02 | 2 | 按参保类型统计人数 | reg.pat_mst, pat_ins |
| REG03 | 3 | 各年龄段人数，以固定 as-of 日期计算 | reg.pat_mst |
| OP01 | 1 | 日期区间门诊人次 | op.mz_jz |
| OP02 | 2 | 按科室统计月门诊量 | op.mz_jz, dept_dim |
| OP03 | 3 | 医生接诊排名，确定性 tie break | op.mz_jz, doc_dim |
| OP04 | 4 | 某疾病去重患者 | op.mz_zd, dicts.diag_dim |
| OP05 | 5 | 同一患者多次门诊 | op.mz_jz |
| IP01 | 2 | 按病区住院人次 | ip.zy_ry, zy_bed |
| IP02 | 3 | 已出院患者平均住院天数 | ip.zy_ry |
| IP03 | 4 | 主诊断分组住院数 | ip.zy_zd, dicts.diag_dim |
| IP04 | 5 | 出院后指定窗口再入院 | ip.zy_ry self join |
| RX01 | 1 | 药品库存批次 | rx.yp_inv, yp_dim |
| RX02 | 3 | 各药品处方条数 | rx.rp_item, yp_dim |
| RX03 | 4 | 开方但无成功发药条目 | rx.rp_item, rp_disp |
| RX04 | 5 | 近效期库存分组 | rx.yp_inv |
| LAB01 | 2 | 指定项目检验次数 | lab.lab_res |
| LAB02 | 4 | 异常检验患者数 | lab.lab_res, lab_ord |
| LAB03 | 5 | 每患者最近一次检验结果 | lab.lab_res, lab_ord |
| LAB04 | 6 | 连续两次异常（窗口函数） | lab.lab_res, lab_ord |
| FIN01 | 2 | 每月账单金额 | fin.fee_order |
| FIN02 | 4 | 每账单已支付金额 | fin.fee_order, fee_pay |
| FIN03 | 5 | 批准理赔与支付分开汇总 | fin.claim, fee_pay, fee_order |
| FU01 | 2 | 按项目统计入组人数 | fu.fu_plan, care_prog |
| FU02 | 4 | 已完成随访比例 | fu.fu_event, fu_plan |
| FU03 | 5 | 最新依从性评分 | fu.fu_adherence, fu_plan |
| DM01 | 4 | 城市非妊娠糖尿病患者数 | op.mz_zd, reg.pat_mst, dicts.diag_dim |
| DM02 | 6 | 首次观察诊断后30天内二甲双胍处方 | op.mz_zd, dicts.diag_dim, reg.pat_mst, rx.rp_rx, rp_item |
| CROSS01 | 6 | 门诊诊断后有异常检验的患者 | op.mz_zd, lab.lab_ord, lab.lab_res |
| CROSS02 | 7 | 按城市计算患者级费用而非诊断级 | reg.pat_mst, fin.fee_order, op.mz_zd |
| CROSS03 | 7 | 慢病入组前后分期就诊次数 | fu.fu_plan, op.mz_jz |

Catalog is a proposed taxonomy, not a byte-identical export of previous local template IDs. Expand independently rather than generating many near-identical parameter variants.

## Example DM02

Define first observed outpatient non-GDM diabetes diagnosis over full available history. Prescriptions in [first_dt, first_dt+30 days); prescription is not dispensing or ingestion. Count distinct patient IDs.

```sql
WITH first_dx AS (
  SELECT z.pid, MIN(z.diag_dt) AS first_dt
  FROM op.mz_zd z JOIN dicts.diag_dim d ON d.diag_code=z.diag_code
  WHERE d.is_diabetes=1 AND d.is_gdm=0 GROUP BY z.pid
)
SELECT COUNT(DISTINCT a.pid)
FROM first_dx a JOIN reg.pat_mst p ON p.pid=a.pid
WHERE p.city=:city AND a.first_dt>=:start AND a.first_dt<:end
AND EXISTS (
 SELECT 1 FROM rx.rp_rx r JOIN rx.rp_item i ON i.rx_id=r.rx_id
 WHERE r.pid=a.pid AND i.drug_code='MET'
 AND r.rx_date>=a.first_dt AND r.rx_date<DATE(a.first_dt,'+30 days')
);
```

Unanswerable examples: actual ingestion, causal effect of drug, true lifetime first diagnosis, external hospital records absent from snapshots. Return reason, not fabricated SQL.
