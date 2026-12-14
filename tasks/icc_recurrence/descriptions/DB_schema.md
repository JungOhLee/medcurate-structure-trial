<!--
DB_schema: schema only (the baseline). Written from the CSV header lines alone, without looking at any values, as a data
team that does not know the research question would write it. Keep it task-agnostic: no hints about where a
clinical concept is recorded. `medcurate lint --task icc_recurrence` checks it against the gold variable names.
One exception (decided 2026-11-08, from an aggregate check): the imaging table's `검사결과.3` is stated to be empty.
The meaning of the other three `검사결과` columns is known (docs/design.md) but is value-level information: keep it
out of this file.
-->
Six CSV files in `{{raw_mount}}/` (read-only). All are UTF-8 with a BOM, comma-separated, with double-quoted
fields. Free-text fields may contain line breaks, so read the files with a CSV parser (for example
`pandas.read_csv`), not with line-based tools.

## Shared columns (present in every table)

| column | en | meaning |
|---|---|---|
| 연구별 환자 ID | patient_id | study-specific patient ID; the only join key across tables |
| 성별 | sex | sex |
| 생년월일 | birth_date | date of birth |
| 병원코드 | hospital_code | hospital / site code |

There is no encounter or admission ID and no time of day: rows in different tables can be linked only by patient
ID and date.

## blood_test(<approval-no>)_noname.csv: laboratory results (62 MB)

One row per test result (patient x test x date), long format.

| column | en | meaning |
|---|---|---|
| 검사시행일 | test_date | date the test was performed |
| 검사코드 | test_code | test code |
| 검사명 | test_name | test name |
| 검사결과 | result_text | result as recorded |
| 검사결과-수치값 | result_value | numeric value of the result |
| 검사결과-음성양성 | result_posneg | qualitative (negative/positive) result |

There is no unit or reference-range column.

## BMI(<approval-no>)_noname.csv: body measurements (11 KB)

| column | en | meaning |
|---|---|---|
| BMI | bmi | body-mass index |
| 몸무게 | weight | body weight |
| 키 | height | height |

There is no measurement-date column.

## image_exam(<approval-no>)_noname.csv: imaging exams and reports (13 MB)

One row per imaging exam.

| column | en | meaning |
|---|---|---|
| 검사시행일 | exam_date | exam date |
| 검사코드 | exam_code | exam code |
| 검사명 | exam_name | exam name |
| 검사결과 (x4) | report_1..4 | report text |

The header repeats `검사결과` four times; pandas reads the four columns as `검사결과`, `검사결과.1`, `검사결과.2`
and `검사결과.3`. `검사결과.3` is empty in every row.

## in_out_record(<approval-no>)_noname.csv: inpatient and outpatient clinical documents (33 MB)

One row per EMR form (document).

| column | en | meaning |
|---|---|---|
| 서식작성일 | form_date | date the form was written |
| 서식작성진료과 | form_dept | department that wrote the form |
| 서식명 | form_name | form (document) name |
| 서식내용 | form_text | form content, free text |
| 서식구분명 | form_category | form category |

## pathology(<approval-no>)_noname.csv: pathology reports (3.4 MB)

One row per pathology exam.

| column | en | meaning |
|---|---|---|
| 검사시행일 | exam_date | exam date |
| 검사코드 | exam_code | exam code |
| 검사명 | exam_name | exam name |
| 검사결과 | report_text | report, free text |

## surgery(<approval-no>)_noname.csv: operation records (7.9 MB)

One row per field of an operation-record form (entity-attribute-value); one form spans several rows.

| column | en | meaning |
|---|---|---|
| 서식작성일 | form_date | date the form was written (not necessarily the operation date) |
| 서식작성진료과 | form_dept | department |
| 서식명 | form_name | form name |
| 서식항목명 | item_name | field name within the form (the attribute) |
| 서식내용 | item_value | field content (the value), free text |
| 서식구분명 | form_category | form category |
