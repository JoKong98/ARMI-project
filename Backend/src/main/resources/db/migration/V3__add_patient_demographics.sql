ALTER TABLE patients
    ADD COLUMN age SMALLINT,
    ADD COLUMN sex VARCHAR(10);

UPDATE patients
SET age = 65, sex = 'MALE'
WHERE name = '김범석'
  AND age IS NULL;

ALTER TABLE patients
    ALTER COLUMN age SET NOT NULL,
    ALTER COLUMN sex SET NOT NULL;
