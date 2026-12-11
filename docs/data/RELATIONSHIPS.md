# Relationship contracts

库内 FK 由 SQLite 检查；跨库引用由显式审计维护。所有边均按业务语义验证，不能仅凭同名字段自动 JOIN。

| Child → Parent | Keys | Cardinality / constraint |
|---|---|---|
| reg.pat_id_map → reg.pat_mst | pid | N:1 |
| reg.pat_ins → reg.pat_mst | pid | 0..1:1 |
| reg.pat_mst → reg.geo_dim | city | N:1; province agrees |
| op.mz_jz, ip.zy_ry, rx.rp_rx, lab.lab_ord, fin.fee_order, fu.fu_plan → reg.pat_mst | pid | N:1 |
| op.doc_dim → op.dept_dim | dept_code | N:1 |
| op.mz_jz → op.doc_dim / op.dept_dim | doctor_id / dept_code | N:1; doctor department matches |
| op.mz_zd / op.mz_vitals → op.mz_jz | visit_id | N:1; redundant pid agrees where present |
| ip.zy_zd / ip.zy_bed / ip.zy_proc → ip.zy_ry | admission_id | N:1; bed at most one per admission |
| ip.zy_bed → ip.ward_dim | ward_code | N:1; dept and capacity |
| ip.zy_ry / ip.ward_dim → op.dept_dim | dept_code | N:1 |
| op.mz_zd / ip.zy_zd / fu.care_prog → dicts.diag_dim | diag_code | N:1 |
| rx.rp_rx / lab.lab_ord / fin.fee_order → op.mz_jz | visit_id | optional N:1; pid agrees |
| fin.fee_order → ip.zy_ry | admission_id | optional N:1; pid agrees |
| rx.rp_item → rx.rp_rx / rx.yp_dim | rx_id / drug_code | N:1 |
| rx.rp_disp → rx.rp_item | item_id | N:1 |
| rx.yp_inv / dicts.drug_synonym → rx.yp_dim | drug_code | N:1 |
| lab.lab_res → lab.lab_ord / lab.lab_dim | order_id / test_code | N:1 |
| lab.lab_qc → lab.lab_res | result_id | N:1 |
| fin.fee_pay / fin.claim → fin.fee_order | fee_id | N:1 |
| fin.claim → fin.payer_dim | payer_code | N:1 |
| fu.fu_plan → fu.care_prog | prog_id | N:1 |
| fu.fu_event / fu.fu_adherence → fu.fu_plan | plan_id | N:1 |
| dicts.diag_dim → dicts.diag_group_dim | diag_group | N:1 |

Join planner must preserve intended grain. Preaggregate payments and claims separately before joining; use EXISTS for membership, MIN over complete observed history before year filtering; COUNT DISTINCT pid for persons, COUNT visit_id for encounters. An absent prescription is not evidence of no actual medication use.
