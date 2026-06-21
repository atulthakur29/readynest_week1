import unittest
import pandas as pd
import numpy as np
import io
import json
from app import calculate_quality_score, generate_quality_alerts, get_profile_data

class TestDataCleaner(unittest.TestCase):
    def setUp(self):
        # Create a mock dataframe for testing
        self.df = pd.DataFrame({
            "id": [1, 2, 2, 4, 5],
            "name": ["John Doe", "Jane Smith", "Jane Smith", "Bob  ", None],
            "age": [25.0, 30.0, 30.0, 200.0, np.nan],
            "spending": ["$100.50", "$200.00", "$200.00", "$50.00", np.nan]
        })

    def test_calculate_quality_score(self):
        score = calculate_quality_score(self.df)
        self.assertTrue(0 <= score <= 100)
        # Dirty data should have low-medium score
        self.assertLess(score, 100)

    def test_generate_quality_alerts(self):
        alerts = generate_quality_alerts(self.df)
        categories = [a["category"] for a in alerts]
        self.assertIn("Duplicates", categories)
        self.assertIn("Missing Values", categories)
        self.assertIn("Outliers", categories)
        self.assertIn("Formatting", categories)

    def test_remove_duplicates(self):
        # Exact duplicates removal
        cleaned = self.df.drop_duplicates(keep='first')
        self.assertEqual(len(cleaned), 4)

    def test_missing_values_mean(self):
        # Fill age missing values with mean of non-missing (25 + 30 + 30 + 200 = 285 / 4 = 71.25)
        numeric_series = pd.to_numeric(self.df["age"], errors='coerce')
        mean_val = numeric_series.mean()
        filled = numeric_series.fillna(mean_val)
        self.assertEqual(filled.isna().sum(), 0)
        self.assertEqual(filled.iloc[4], 71.25)

    def test_outlier_treatment_iqr(self):
        # outliers in age (200 is extreme compared to 25, 30, 30)
        # values: 25, 30, 30, 200 (excluding nan)
        numeric_series = pd.to_numeric(self.df["age"], errors='coerce').dropna()
        q1 = numeric_series.quantile(0.25)
        q3 = numeric_series.quantile(0.75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        # Check that 200 is outside
        self.assertTrue(200 > upper_bound)
        
        # Apply cap (clipping)
        clipped = numeric_series.clip(lower=lower_bound, upper=upper_bound)
        self.assertEqual(clipped.iloc[3], upper_bound)

    def test_derived_column(self):
        # Derived spending column (convert to number first)
        cleaned_spend = self.df["spending"].astype(str).str.replace(r'[\$,\s]', '', regex=True)
        spend_num = pd.to_numeric(cleaned_spend, errors='coerce')
        # Multiply spending by age
        derived = spend_num * self.df["age"]
        self.assertEqual(derived.iloc[0], 2512.5) # 100.5 * 25

    def test_text_standardization(self):
        # Trim whitespace
        trimmed = self.df["name"].astype(str).str.strip().replace("nan", np.nan).replace("None", np.nan)
        self.assertEqual(trimmed.iloc[3], "Bob")

if __name__ == "__main__":
    unittest.main()
