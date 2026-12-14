DROP VIEW IF EXISTS yearly_summary;
CREATE VIEW yearly_summary AS
SELECT 2020 AS year, SUM(Tot_Spndng_2020), SUM(Tot_Clms_2020), SUM(Tot_Dsg_Unts_2020), COUNT(*)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
UNION ALL
SELECT 2021, SUM(Tot_Spndng_2021), SUM(Tot_Clms_2021), SUM(Tot_Dsg_Unts_2021), COUNT(*)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
UNION ALL
SELECT 2022, SUM(Tot_Spndng_2022), SUM(Tot_Clms_2022), SUM(Tot_Dsg_Unts_2022), COUNT(*)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
UNION ALL
SELECT 2023, SUM(Tot_Spndng_2023), SUM(Tot_Clms_2023), SUM(Tot_Dsg_Unts_2023), COUNT(*)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
UNION ALL
SELECT 2024, SUM(Tot_Spndng_2024), SUM(Tot_Clms_2024), SUM(Tot_Dsg_Unts_2024), COUNT(*)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall';

DROP VIEW IF EXISTS drug_spending_changes;
CREATE VIEW drug_spending_changes AS
SELECT Brnd_Name AS brand_name,
       Gnrc_Name AS generic_name,
       Tot_Spndng_2020 AS spending_2020,
       Tot_Spndng_2024 AS spending_2024,
       Tot_Spndng_2024 - Tot_Spndng_2020 AS spending_change_usd,
       CASE WHEN Tot_Spndng_2020 > 0
            THEN 100.0 * (Tot_Spndng_2024 / Tot_Spndng_2020 - 1.0)
            ELSE NULL END AS spending_change_pct,
       Tot_Dsg_Unts_2020 AS dosage_units_2020,
       Tot_Dsg_Unts_2024 AS dosage_units_2024,
       Avg_Spnd_Per_Dsg_Unt_Wghtd_2020 AS weighted_unit_spending_2020,
       Avg_Spnd_Per_Dsg_Unt_Wghtd_2024 AS weighted_unit_spending_2024,
       CASE
           WHEN Avg_Spnd_Per_Dsg_Unt_Wghtd_2020 > 0
             AND Avg_Spnd_Per_Dsg_Unt_Wghtd_2024 IS NOT NULL
           THEN 100.0 * (
               Avg_Spnd_Per_Dsg_Unt_Wghtd_2024 /
               Avg_Spnd_Per_Dsg_Unt_Wghtd_2020 - 1.0
           )
           ELSE NULL
       END AS unit_spending_change_pct
FROM cms_drug_spending
WHERE Mftr_Name = 'Overall';

DROP VIEW IF EXISTS data_quality;
CREATE VIEW data_quality AS
SELECT 'source_rows' AS check_name, CAST(COUNT(*) AS TEXT) AS check_value
FROM cms_drug_spending
UNION ALL
SELECT 'overall_drug_rows', CAST(COUNT(*) AS TEXT)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
UNION ALL
SELECT 'duplicate_overall_drug_keys', CAST(COUNT(*) AS TEXT)
FROM (
    SELECT Brnd_Name, Gnrc_Name
    FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
    GROUP BY Brnd_Name, Gnrc_Name HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'overall_rows_missing_2024_spending', CAST(COUNT(*) AS TEXT)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall' AND Tot_Spndng_2024 IS NULL
UNION ALL
SELECT 'overall_rows_missing_2024_unit_average', CAST(COUNT(*) AS TEXT)
FROM cms_drug_spending WHERE Mftr_Name = 'Overall'
  AND Avg_Spnd_Per_Dsg_Unt_Wghtd_2024 IS NULL;
