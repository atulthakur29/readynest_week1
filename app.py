import os
import io
import json
import numpy as np
import pandas as pd
from flask import Flask, request, jsonify, render_template, send_file, session

app = Flask(__name__)
app.secret_key = "data_cleaning_dashboard_secret_key"

# Global state store for local running application
# Storing: dataset_state = { "df": pd.DataFrame, "original_df": pd.DataFrame, "history": list, "redo_stack": list, "filename": str }
class AppState:
    def __init__(self):
        self.df = None
        self.original_df = None
        self.column_types = {}
        self.history = []  # Elements: {"df_json": str, "types": dict, "action": str}
        self.redo_stack = [] # Elements: {"df_json": str, "types": dict, "action": str}
        self.filename = ""

    def load_new_dataframe(self, df, filename):
        self.filename = filename
        self.original_df = df.copy()
        self.df = df.copy()
        self.infer_types()
        # Clean stacks
        self.history = [{"df_json": self.df.to_json(orient="split", date_format="iso"), "types": self.column_types.copy(), "action": f"Uploaded {filename}"}]
        self.redo_stack = []

    def apply_action(self, new_df, action):
        # Save current state to history
        self.history.append({
            "df_json": self.df.to_json(orient="split", date_format="iso"),
            "types": self.column_types.copy(),
            "action": action
        })
        self.df = new_df.copy()
        self.infer_types()
        self.redo_stack = [] # Clear redo stack

    def undo(self):
        if len(self.history) > 1:
            current = {
                "df_json": self.df.to_json(orient="split", date_format="iso"),
                "types": self.column_types.copy(),
                "action": self.history[-1]["action"]
            }
            self.redo_stack.append(current)
            
            # Pop last item from history to restore
            prev_state = self.history.pop() # This was the state BEFORE the current one was applied, wait.
            # Actually, history[-1] is the state resulting from the previous action.
            # Let's restore the state currently at history[-1]
            restore_state = self.history[-1]
            
            self.df = pd.read_json(io.StringIO(restore_state["df_json"]), orient="split")
            self.column_types = restore_state["types"].copy()
            return restore_state["action"]
        return None

    def redo(self):
        if self.redo_stack:
            next_state = self.redo_stack.pop()
            self.history.append(next_state)
            self.df = pd.read_json(io.StringIO(next_state["df_json"]), orient="split")
            self.column_types = next_state["types"].copy()
            return next_state["action"]
        return None

    def infer_types(self):
        self.column_types = {}
        if self.df is None:
            return
        for col in self.df.columns:
            series = self.df[col]
            non_null = series.dropna()
            if non_null.empty:
                self.column_types[col] = "string"
                continue

            # Check if boolean first
            unique_vals = non_null.unique()
            if len(unique_vals) <= 2 and all(x in [True, False, 1, 0, 'True', 'False', 'true', 'false', 'Yes', 'No', 'yes', 'no'] for x in unique_vals):
                self.column_types[col] = "boolean"
                continue

            # Check if numeric
            try:
                # Replace currency indicators if string
                if non_null.dtype == 'object' or pd.api.types.is_string_dtype(non_null):
                    # Strip spaces, commas, and currency symbols
                    test_series = non_null.astype(str).str.replace(r'[\$,\s]', '', regex=True)
                    converted = pd.to_numeric(test_series, errors='coerce')
                else:
                    converted = pd.to_numeric(non_null, errors='coerce')
                
                if not converted.isna().any():
                    self.column_types[col] = "number"
                    continue
            except:
                pass

            # Check if datetime
            try:
                if pd.api.types.is_datetime64_any_dtype(series):
                    self.column_types[col] = "date"
                    continue
                
                # Check for standard date pattern before parsing
                if non_null.astype(str).str.contains(r'[-/:]').any():
                    converted = pd.to_datetime(non_null, errors='coerce')
                    if not converted.isna().any():
                        self.column_types[col] = "date"
                        continue
            except:
                pass

            self.column_types[col] = "string"

state = AppState()

# HELPER: Generate Dirty Demo Dataset
def generate_dirty_data():
    np.random.seed(42)
    rows = 200
    
    # 1. Customer ID (with duplicates)
    cust_ids = [f"CUST-{1000 + i}" for i in range(180)]
    # Add duplicates
    cust_ids = cust_ids + cust_ids[:20]
    
    # 2. Name (with missing values, leading/trailing spaces, case issues)
    first_names = ["John", "Jane", " Michael", "Emma ", "david", "Sarah", "James", "Emily", "robert", "Olivia"]
    last_names = ["Smith", "Doe", "Johnson", "Brown", "miller", "Davis", "Wilson", "Taylor", "jones", "White"]
    names = []
    for i in range(rows):
        if i % 15 == 0:
            names.append(None)
        else:
            n = f"{np.random.choice(first_names)} {np.random.choice(last_names)}"
            if i % 8 == 0:
                n = n.upper()
            elif i % 9 == 0:
                n = n.lower()
            names.append(n)

    # 3. Email (with duplicates, wrong formatting, nulls)
    emails = []
    for i, name in enumerate(names):
        if name is None or i % 18 == 0:
            emails.append(None)
        else:
            clean_name = "".join(c for c in name if c.isalnum()).lower()
            if i % 25 == 0:
                emails.append(f"{clean_name}@invalid-domain")
            else:
                emails.append(f"{clean_name}@example.com")
    
    # 4. Age (with outliers, missing, text entries)
    ages = []
    for i in range(rows):
        if i % 12 == 0:
            ages.append(np.nan)
        elif i == 45:
            ages.append(250)  # Extreme outlier
        elif i == 112:
            ages.append(-15)  # Negative outlier
        else:
            ages.append(float(np.random.randint(18, 75)))
            
    # 5. Join Date (with missing, different formats, invalid entries)
    dates = []
    for i in range(rows):
        if i % 20 == 0:
            dates.append(None)
        elif i % 7 == 0:
            dates.append(f"{np.random.randint(1, 12)}/{np.random.randint(1, 28)}/2023") # MM/DD/YYYY
        else:
            dates.append(f"2023-{np.random.randint(1, 12):02d}-{np.random.randint(1, 28):02d}") # YYYY-MM-DD

    # 6. Purchase Amount (with currency symbols, commas, nulls)
    purchases = []
    for i in range(rows):
        if i % 10 == 0:
            purchases.append(np.nan)
        else:
            amt = np.random.uniform(5.0, 5000.0)
            if i % 3 == 0:
                purchases.append(f"${amt:,.2f}") # e.g. $1,250.50
            else:
                purchases.append(amt)

    # 7. Segment (inconsistent case, typo)
    segments = ["Retail", "Corporate", "Home Office", "retail", "corporate", "HomeOffice", "Retial"]
    segs = [np.random.choice(segments) for _ in range(rows)]
    for i in range(rows):
        if i % 25 == 0:
            segs[i] = None

    # 8. Active Status (binary)
    status_vals = [True, False, "Yes", "No", 1, 0]
    active = [np.random.choice(status_vals) for _ in range(rows)]

    df = pd.DataFrame({
        "Customer ID": cust_ids,
        "Full Name": names,
        "Email": emails,
        "Age": ages,
        "Join Date": dates,
        "Amount Spent": purchases,
        "Segment": segs,
        "Is Active": active
    })
    return df

# PROFILER UTILITIES
def calculate_quality_score(df):
    if df is None or df.empty:
        return 0
    total_cells = df.size
    null_cells = df.isna().sum().sum()
    null_pct = null_cells / total_cells if total_cells > 0 else 0
    
    # Duplicates check
    dup_rows = df.duplicated().sum()
    dup_pct = dup_rows / len(df) if len(df) > 0 else 0
    
    # Outlier estimation (only on numeric cols)
    outlier_count = 0
    numeric_cols = 0
    for col in df.columns:
        try:
            numeric_series = pd.to_numeric(df[col], errors='coerce').dropna()
            if not numeric_series.empty and pd.api.types.is_numeric_dtype(numeric_series):
                numeric_cols += 1
                q1 = numeric_series.quantile(0.25)
                q3 = numeric_series.quantile(0.75)
                iqr = q3 - q1
                if iqr > 0:
                    outliers = ((numeric_series < (q1 - 1.5 * iqr)) | (numeric_series > (q3 + 1.5 * iqr))).sum()
                    outlier_count += outliers
        except:
            pass
            
    total_numeric_cells = numeric_cols * len(df)
    outlier_pct = outlier_count / total_numeric_cells if total_numeric_cells > 0 else 0

    # Weights: 50% non-null, 30% non-duplicate, 20% non-outliers
    score = (1.0 - null_pct) * 50 + (1.0 - dup_pct) * 30 + (1.0 - outlier_pct) * 20
    return max(0, min(100, int(score)))

def generate_quality_alerts(df):
    alerts = []
    if df is None or df.empty:
        return alerts
    
    # 1. Duplicates
    dup_rows = df.duplicated().sum()
    if dup_rows > 0:
        alerts.append({
            "type": "warning",
            "category": "Duplicates",
            "message": f"Found {dup_rows} exact duplicate rows.",
            "action": "remove_duplicates",
            "impact": "High"
        })
        
    # 2. Missing Values per column
    for col in df.columns:
        null_count = df[col].isna().sum()
        if null_count > 0:
            pct = (null_count / len(df)) * 100
            alerts.append({
                "type": "info" if pct < 5 else "warning",
                "category": "Missing Values",
                "column": col,
                "message": f"Column '{col}' has {null_count} missing values ({pct:.1f}%).",
                "action": "handle_missing",
                "impact": "Medium" if pct < 15 else "High"
            })
            
    # 3. Outliers per column
    for col in df.columns:
        try:
            numeric_series = pd.to_numeric(df[col], errors='coerce').dropna()
            if not numeric_series.empty and len(numeric_series) >= 4:
                q1 = numeric_series.quantile(0.25)
                q3 = numeric_series.quantile(0.75)
                iqr = q3 - q1
                if iqr > 0:
                    outliers = ((numeric_series < (q1 - 1.5 * iqr)) | (numeric_series > (q3 + 1.5 * iqr))).sum()
                    if outliers > 0:
                        alerts.append({
                            "type": "info",
                            "category": "Outliers",
                            "column": col,
                            "message": f"Column '{col}' contains {outliers} potential outliers outside bounds [{q1 - 1.5 * iqr:.1f}, {q3 + 1.5 * iqr:.1f}].",
                            "action": "handle_outliers",
                            "impact": "Medium"
                        })
        except:
            pass
            
    # 4. Inconsistent Text spacing
    for col in df.columns:
        if df[col].dtype == 'object' or pd.api.types.is_string_dtype(df[col]):
            # Check if strings have whitespace padding
            str_series = df[col].dropna().astype(str)
            padded = str_series.str.len() != str_series.str.strip().str.len()
            padded_count = padded.sum()
            if padded_count > 0:
                alerts.append({
                    "type": "info",
                    "category": "Formatting",
                    "column": col,
                    "message": f"Column '{col}' contains {padded_count} values with leading or trailing whitespace.",
                    "action": "standardize_text",
                    "impact": "Low"
                })
                
    return alerts

def get_profile_data(df):
    if df is None:
        return {}
    
    col_profiles = {}
    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        non_null_count = len(df) - null_count
        unique_count = int(series.nunique())
        
        profile = {
            "name": col,
            "type": state.column_types.get(col, "string"),
            "null_count": null_count,
            "null_pct": float(f"{(null_count / len(df)) * 100:.1f}") if len(df) > 0 else 0,
            "unique_count": unique_count,
            "unique_pct": float(f"{(unique_count / non_null_count) * 100:.1f}") if non_null_count > 0 else 0,
        }
        
        # Calculate summary statistics based on type
        # Check if type is number
        if profile["type"] == "number":
            try:
                num_series = pd.to_numeric(series, errors='coerce')
                profile["stats"] = {
                    "min": float(num_series.min()) if not np.isnan(num_series.min()) else None,
                    "max": float(num_series.max()) if not np.isnan(num_series.max()) else None,
                    "mean": float(num_series.mean()) if not np.isnan(num_series.mean()) else None,
                    "median": float(num_series.median()) if not np.isnan(num_series.median()) else None,
                    "std": float(num_series.std()) if not np.isnan(num_series.std()) else None
                }
            except Exception as e:
                profile["stats"] = {}
        elif profile["type"] == "date":
            try:
                date_series = pd.to_datetime(series, errors='coerce')
                profile["stats"] = {
                    "min": str(date_series.min()) if pd.notna(date_series.min()) else None,
                    "max": str(date_series.max()) if pd.notna(date_series.max()) else None,
                }
            except:
                profile["stats"] = {}
        else:
            # Categorical frequency
            freq = series.value_counts().head(5).to_dict()
            profile["stats"] = {
                "top_values": [{"value": str(k), "count": int(v)} for k, v in freq.items()]
            }
        col_profiles[col] = profile
        
    return col_profiles

# ROUTE: Homepage
@app.route("/")
def index():
    return render_template("index.html")

# ROUTE: Load Demo Dataset
@app.route("/api/load-demo", methods=["POST"])
def load_demo():
    try:
        df = generate_dirty_data()
        state.load_new_dataframe(df, "demo_dirty_dataset.csv")
        
        preview_data = get_preview_data(state.df)
        return jsonify({
            "success": True,
            "filename": state.filename,
            "summary": {
                "rows": len(state.df),
                "columns": len(state.df.columns),
                "quality_score": calculate_quality_score(state.df)
            },
            "preview": preview_data,
            "column_types": state.column_types,
            "alerts": generate_quality_alerts(state.df),
            "profile": get_profile_data(state.df),
            "history": [h["action"] for h in state.history],
            "history_index": len(state.history) - 1
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ROUTE: File Upload
@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file uploaded"}), 400
    
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"success": False, "error": "Empty filename"}), 400
        
    filename = file.filename
    ext = os.path.splitext(filename)[1].lower()
    
    try:
        if ext == ".csv":
            # Read first few bytes to guess delimiter/encoding
            content_bytes = file.read(2048)
            file.seek(0)
            
            # Detect separator
            sep = ","
            try:
                content_str = content_bytes.decode("utf-8")
                if content_str.count("\t") > content_str.count(",") and content_str.count("\t") > content_str.count(";"):
                    sep = "\t"
                elif content_str.count(";") > content_str.count(","):
                    sep = ";"
            except:
                pass
                
            df = pd.read_csv(file, sep=sep)
        elif ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file)
        elif ext == ".json":
            df = pd.read_json(file)
        else:
            return jsonify({"success": False, "error": f"Unsupported file type '{ext}'. Please upload CSV, Excel, or JSON."}), 400
            
        state.load_new_dataframe(df, filename)
        
        preview_data = get_preview_data(state.df)
        return jsonify({
            "success": True,
            "filename": state.filename,
            "summary": {
                "rows": len(state.df),
                "columns": len(state.df.columns),
                "quality_score": calculate_quality_score(state.df)
            },
            "preview": preview_data,
            "column_types": state.column_types,
            "alerts": generate_quality_alerts(state.df),
            "profile": get_profile_data(state.df),
            "history": [h["action"] for h in state.history],
            "history_index": len(state.history) - 1
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to parse file: {str(e)}"}), 500

# HELPER: Get Paginated/Structured Preview data
def get_preview_data(df, limit=100):
    if df is None:
        return {"columns": [], "rows": [], "total_rows": 0}
    
    # Replace NaN/NaT with None for JSON serialization compatibility
    clean_df = df.head(limit).replace({np.nan: None, pd.NaT: None})
    
    # Ensure all datetime objects are converted to strings
    for col in clean_df.columns:
        if pd.api.types.is_datetime64_any_dtype(clean_df[col]):
            clean_df[col] = clean_df[col].dt.strftime('%Y-%m-%d %H:%M:%S').replace({'NaT': None})
            
    rows = clean_df.to_dict(orient="records")
    return {
        "columns": list(df.columns),
        "rows": rows,
        "total_rows": len(df)
    }

# ROUTE: Get Paginated Grid
@app.route("/api/grid", methods=["POST"])
def get_grid():
    if state.df is None:
        return jsonify({"success": False, "error": "No data loaded"}), 400
        
    req = request.json or {}
    page = int(req.get("page", 1))
    per_page = int(req.get("per_page", 25))
    search_query = req.get("search", "")
    sort_col = req.get("sort_column", "")
    sort_dir = req.get("sort_direction", "asc") # asc or desc
    
    df_temp = state.df.copy()
    
    # Apply global search across all columns if search_query is present
    if search_query:
        search_query = str(search_query).lower()
        mask = np.column_stack([df_temp[col].astype(str).str.lower().str.contains(search_query, na=False) for col in df_temp.columns])
        df_temp = df_temp[mask.any(axis=1)]
        
    # Apply sorting
    if sort_col in df_temp.columns:
        df_temp.sort_values(by=sort_col, ascending=(sort_dir == "asc"), inplace=True)
        
    total_rows = len(df_temp)
    
    # Paginate
    start = (page - 1) * per_page
    end = start + per_page
    paginated_df = df_temp.iloc[start:end].replace({np.nan: None, pd.NaT: None})
    
    # Ensure datetime strings
    for col in paginated_df.columns:
        if pd.api.types.is_datetime64_any_dtype(paginated_df[col]):
            paginated_df[col] = paginated_df[col].dt.strftime('%Y-%m-%d %H:%M:%S').replace({'NaT': None})
            
    rows = paginated_df.to_dict(orient="records")
    
    return jsonify({
        "success": True,
        "columns": list(state.df.columns),
        "rows": rows,
        "total_rows": total_rows,
        "page": page,
        "per_page": per_page
    })

# ROUTE: Apply Data Cleaning Operations
@app.route("/api/clean", methods=["POST"])
def clean_data():
    if state.df is None:
        return jsonify({"success": False, "error": "No data loaded"}), 400
        
    params = request.json or {}
    action = params.get("action")
    column = params.get("column")
    
    df_new = state.df.copy()
    log_msg = ""
    
    try:
        # 1. REMOVE DUPLICATES
        if action == "remove_duplicates":
            cols_input = params.get("columns", [])
            initial_count = len(df_new)
            if cols_input:
                # Check column existence
                cols_to_check = [c for c in cols_input if c in df_new.columns]
                df_new.drop_duplicates(subset=cols_to_check, keep='first', inplace=True)
                log_msg = f"Removed duplicate rows based on columns: {', '.join(cols_to_check)}"
            else:
                df_new.drop_duplicates(keep='first', inplace=True)
                log_msg = "Removed exact duplicate rows across all columns"
            dropped = initial_count - len(df_new)
            log_msg += f" (dropped {dropped} rows)."
            
        # 2. HANDLE MISSING VALUES
        elif action == "handle_missing":
            method = params.get("method") # drop_row, fill_constant, fill_mean, fill_median, fill_mode
            val = params.get("value")
            
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
                
            null_count = df_new[column].isna().sum()
            
            if method == "drop_row":
                df_new.dropna(subset=[column], inplace=True)
                log_msg = f"Dropped {null_count} rows containing missing values in column '{column}'."
            else:
                if method == "fill_constant":
                    fill_val = val
                    if state.column_types.get(column) == "number":
                        fill_val = pd.to_numeric(val, errors='coerce')
                    df_new[column] = df_new[column].fillna(fill_val)
                    log_msg = f"Filled missing values in column '{column}' with constant '{val}'."
                elif method == "fill_mean":
                    numeric_series = pd.to_numeric(df_new[column], errors='coerce')
                    mean_val = numeric_series.mean()
                    if pd.isna(mean_val):
                        return jsonify({"success": False, "error": f"Cannot compute mean for column '{column}'"}), 400
                    df_new[column] = df_new[column].fillna(mean_val)
                    log_msg = f"Filled missing values in column '{column}' with its mean ({mean_val:.2f})."
                elif method == "fill_median":
                    numeric_series = pd.to_numeric(df_new[column], errors='coerce')
                    median_val = numeric_series.median()
                    if pd.isna(median_val):
                        return jsonify({"success": False, "error": f"Cannot compute median for column '{column}'"}), 400
                    df_new[column] = df_new[column].fillna(median_val)
                    log_msg = f"Filled missing values in column '{column}' with its median ({median_val:.2f})."
                elif method == "fill_mode":
                    mode_vals = df_new[column].mode()
                    if mode_vals.empty:
                        return jsonify({"success": False, "error": f"Cannot compute mode for column '{column}'"}), 400
                    mode_val = mode_vals[0]
                    df_new[column] = df_new[column].fillna(mode_val)
                    log_msg = f"Filled missing values in column '{column}' with its mode ({mode_val})."
                    
        # 3. TEXT STANDARDIZATION
        elif action == "standardize_text":
            method = params.get("method") # trim, lower, upper, title, remove_special
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
                
            if method == "trim":
                df_new[column] = df_new[column].astype(str).str.strip().replace("nan", np.nan)
                log_msg = f"Trimmed whitespace from values in column '{column}'."
            elif method == "lower":
                df_new[column] = df_new[column].astype(str).str.lower().replace("nan", np.nan)
                log_msg = f"Converted column '{column}' to lowercase."
            elif method == "upper":
                df_new[column] = df_new[column].astype(str).str.upper().replace("nan", np.nan)
                log_msg = f"Converted column '{column}' to UPPERCASE."
            elif method == "title":
                df_new[column] = df_new[column].astype(str).str.title().replace("nan", np.nan)
                log_msg = f"Converted column '{column}' to Title Case."
            elif method == "remove_special":
                # Keeps letters, numbers, standard spaces
                df_new[column] = df_new[column].astype(str).str.replace(r'[^a-zA-Z0-9\s]', '', regex=True).replace("nan", np.nan)
                log_msg = f"Removed special characters from column '{column}'."
                
        # 4. CHANGE DATA TYPES
        elif action == "change_type":
            target_type = params.get("type") # number, string, date, boolean
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
                
            if target_type == "number":
                # Strip spaces, commas, and dollar signs
                if df_new[column].dtype == 'object' or pd.api.types.is_string_dtype(df_new[column]):
                    cleaned_series = df_new[column].astype(str).str.replace(r'[\$,\s]', '', regex=True)
                    df_new[column] = pd.to_numeric(cleaned_series, errors='coerce')
                else:
                    df_new[column] = pd.to_numeric(df_new[column], errors='coerce')
                log_msg = f"Converted column '{column}' to type Numeric."
            elif target_type == "date":
                df_new[column] = pd.to_datetime(df_new[column], errors='coerce')
                log_msg = f"Converted column '{column}' to type Datetime."
            elif target_type == "string":
                df_new[column] = df_new[column].astype(str).replace("nan", np.nan).replace("None", np.nan)
                log_msg = f"Converted column '{column}' to type String."
            elif target_type == "boolean":
                # Convert standard representation to boolean
                def parse_bool(x):
                    if pd.isna(x): return np.nan
                    val_str = str(x).lower().strip()
                    if val_str in ['true', '1', 'yes', 'y', 'active']: return True
                    if val_str in ['false', '0', 'no', 'n', 'inactive']: return False
                    return bool(x)
                df_new[column] = df_new[column].apply(parse_bool)
                log_msg = f"Converted column '{column}' to type Boolean."

        # 5. OUTLIER TREATMENT (IQR)
        elif action == "handle_outliers":
            method = params.get("method") # remove, cap
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
                
            numeric_series = pd.to_numeric(df_new[column], errors='coerce')
            q1 = numeric_series.quantile(0.25)
            q3 = numeric_series.quantile(0.75)
            iqr = q3 - q1
            
            if pd.isna(iqr) or iqr <= 0:
                return jsonify({"success": False, "error": f"Column '{column}' has insufficient numeric variation to compute IQR."}), 400
                
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr
            
            outliers_mask = (numeric_series < lower_bound) | (numeric_series > upper_bound)
            outlier_count = outliers_mask.sum()
            
            if method == "remove":
                df_new = df_new[~outliers_mask]
                log_msg = f"Removed {outlier_count} rows containing outliers in column '{column}' outside [{lower_bound:.2f}, {upper_bound:.2f}]."
            elif method == "cap":
                # Clip values
                df_new[column] = numeric_series.clip(lower=lower_bound, upper=upper_bound)
                log_msg = f"Capped {outlier_count} outliers in column '{column}' to boundary values [{lower_bound:.2f}, {upper_bound:.2f}]."
                
        # 6. DROP COLUMN
        elif action == "drop_column":
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
            df_new.drop(columns=[column], inplace=True)
            log_msg = f"Dropped column '{column}'."
            
        # 7. RENAME COLUMN
        elif action == "rename_column":
            new_name = params.get("new_name", "").strip()
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
            if not new_name:
                return jsonify({"success": False, "error": "New column name cannot be empty"}), 400
            if new_name in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{new_name}' already exists"}), 400
            df_new.rename(columns={column: new_name}, inplace=True)
            log_msg = f"Renamed column '{column}' to '{new_name}'."
            
        # 8. DERIVED COLUMN
        elif action == "derived_column":
            new_col = params.get("new_column_name", "").strip()
            colA = params.get("colA")
            op = params.get("operator") # +, -, *, /
            operand = params.get("operand_type") # column, value
            colB = params.get("colB")
            constant_val = params.get("constant_value")
            
            if not new_col:
                return jsonify({"success": False, "error": "New column name cannot be empty"}), 400
            if colA not in df_new.columns:
                return jsonify({"success": False, "error": f"Source column '{colA}' not found"}), 400
            if op not in ['+', '-', '*', '/']:
                return jsonify({"success": False, "error": "Invalid operator"}), 400
                
            valA = pd.to_numeric(df_new[colA], errors='coerce')
            
            if operand == "column":
                if colB not in df_new.columns:
                    return jsonify({"success": False, "error": f"Operand column '{colB}' not found"}), 400
                valB = pd.to_numeric(df_new[colB], errors='coerce')
                operand_desc = f"column '{colB}'"
            else:
                try:
                    valB = float(constant_val)
                    operand_desc = str(valB)
                except:
                    return jsonify({"success": False, "error": "Invalid constant numeric value"}), 400
            
            if op == '+': df_new[new_col] = valA + valB
            elif op == '-': df_new[new_col] = valA - valB
            elif op == '*': df_new[new_col] = valA * valB
            elif op == '/': df_new[new_col] = valA / valB
            
            log_msg = f"Created column '{new_col}' = '{colA}' {op} {operand_desc}."
            
        # 9. FIND AND REPLACE
        elif action == "find_replace":
            find_val = params.get("find_value", "")
            replace_val = params.get("replace_value", "")
            match_mode = params.get("match_mode", "exact") # exact, substring
            
            if column not in df_new.columns:
                return jsonify({"success": False, "error": f"Column '{column}' not found"}), 400
                
            if match_mode == "exact":
                # Convert column to matching types if possible
                if state.column_types.get(column) == "number":
                    try:
                        find_typed = float(find_val)
                        replace_typed = float(replace_val) if replace_val else np.nan
                        df_new[column] = df_new[column].replace(find_typed, replace_typed)
                    except:
                        df_new[column] = df_new[column].astype(str).replace(find_val, replace_val).replace("nan", np.nan)
                else:
                    df_new[column] = df_new[column].astype(str).replace(find_val, replace_val).replace("nan", np.nan)
                log_msg = f"Replaced exact occurrences of '{find_val}' with '{replace_val}' in column '{column}'."
            else:
                df_new[column] = df_new[column].astype(str).str.replace(find_val, replace_val, regex=False).replace("nan", np.nan)
                log_msg = f"Replaced partial matches of '{find_val}' with '{replace_val}' in column '{column}'."

        else:
            return jsonify({"success": False, "error": f"Unknown action '{action}'"}), 400
            
        # Push to state and save history
        state.apply_action(df_new, log_msg)
        
        # Return summary and update preview
        preview_data = get_preview_data(state.df)
        return jsonify({
            "success": True,
            "summary": {
                "rows": len(state.df),
                "columns": len(state.df.columns),
                "quality_score": calculate_quality_score(state.df)
            },
            "preview": preview_data,
            "column_types": state.column_types,
            "alerts": generate_quality_alerts(state.df),
            "profile": get_profile_data(state.df),
            "history": [h["action"] for h in state.history],
            "history_index": len(state.history) - 1,
            "log": log_msg
        })
        
    except Exception as e:
        return jsonify({"success": False, "error": f"Operation failed: {str(e)}"}), 500

# ROUTE: Undo Operation
@app.route("/api/undo", methods=["POST"])
def undo_action():
    if state.df is None:
        return jsonify({"success": False, "error": "No data loaded"}), 400
        
    action_undone = state.undo()
    if action_undone:
        preview_data = get_preview_data(state.df)
        return jsonify({
            "success": True,
            "summary": {
                "rows": len(state.df),
                "columns": len(state.df.columns),
                "quality_score": calculate_quality_score(state.df)
            },
            "preview": preview_data,
            "column_types": state.column_types,
            "alerts": generate_quality_alerts(state.df),
            "profile": get_profile_data(state.df),
            "history": [h["action"] for h in state.history],
            "history_index": len(state.history) - 1,
            "log": f"Undone operation: {action_undone}"
        })
    return jsonify({"success": False, "error": "Nothing to undo"}), 400

# ROUTE: Redo Operation
@app.route("/api/redo", methods=["POST"])
def redo_action():
    if state.df is None:
        return jsonify({"success": False, "error": "No data loaded"}), 400
        
    action_redone = state.redo()
    if action_redone:
        preview_data = get_preview_data(state.df)
        return jsonify({
            "success": True,
            "summary": {
                "rows": len(state.df),
                "columns": len(state.df.columns),
                "quality_score": calculate_quality_score(state.df)
            },
            "preview": preview_data,
            "column_types": state.column_types,
            "alerts": generate_quality_alerts(state.df),
            "profile": get_profile_data(state.df),
            "history": [h["action"] for h in state.history],
            "history_index": len(state.history) - 1,
            "log": f"Redone operation: {action_redone}"
        })
    return jsonify({"success": False, "error": "Nothing to redo"}), 400

# ROUTE: Chart Aggregation Engine
@app.route("/api/chart-data", methods=["POST"])
def get_chart_data():
    if state.df is None or state.df.empty:
        return jsonify({"success": False, "error": "No data loaded"}), 400
        
    req = request.json or {}
    chart_type = req.get("chart_type") # bar, line, scatter, pie, histogram
    col_x = req.get("col_x")
    col_y = req.get("col_y")
    agg_method = req.get("agg", "none") # none, sum, mean, count
    
    if col_x not in state.df.columns:
        return jsonify({"success": False, "error": f"X column '{col_x}' not found"}), 400
        
    df_temp = state.df.copy()
    
    try:
        # 1. HISTOGRAM DATA
        if chart_type == "histogram":
            # For histogram, we need numeric data divided into bins
            series = pd.to_numeric(df_temp[col_x], errors='coerce').dropna()
            if series.empty:
                return jsonify({"success": False, "error": "Selected column contains no numeric data"}), 400
                
            # Compute bins (use Sturges rule or max 15 bins)
            num_bins = min(15, int(np.sqrt(len(series))) + 2)
            counts, bin_edges = np.histogram(series, bins=num_bins)
            
            # Format labels as range strings
            labels = []
            for i in range(len(bin_edges) - 1):
                labels.append(f"{bin_edges[i]:.1f} - {bin_edges[i+1]:.1f}")
                
            return jsonify({
                "success": True,
                "labels": labels,
                "values": counts.tolist(),
                "col_x": col_x
            })
            
        # 2. SCATTER PLOT
        elif chart_type == "scatter":
            if not col_y or col_y not in df_temp.columns:
                return jsonify({"success": False, "error": "Scatter plot requires a valid Y column"}), 400
                
            val_x = pd.to_numeric(df_temp[col_x], errors='coerce')
            val_y = pd.to_numeric(df_temp[col_y], errors='coerce')
            
            points = pd.DataFrame({"x": val_x, "y": val_y}).dropna()
            
            # Sample data if too large to prevent chart rendering crashes
            if len(points) > 1000:
                points = points.sample(1000, random_state=42)
                
            chart_points = [{"x": float(r["x"]), "y": float(r["y"])} for r in points.to_dict(orient="records")]
            
            return jsonify({
                "success": True,
                "points": chart_points,
                "col_x": col_x,
                "col_y": col_y
            })
            
        # 3. BAR, LINE, PIE (WITH OPTIONAL AGGREGATIONS)
        else:
            if agg_method == "none":
                # Just draw individual rows (limit to 100 rows to prevent crashing charts)
                limit = 100
                sub_df = df_temp[[col_x]].copy()
                if col_y and col_y in df_temp.columns:
                    sub_df[col_y] = pd.to_numeric(df_temp[col_y], errors='coerce')
                    
                sub_df = sub_df.dropna().head(limit)
                
                labels = sub_df[col_x].astype(str).tolist()
                values = sub_df[col_y].tolist() if col_y in sub_df.columns else [1] * len(sub_df)
                
            else:
                # Group by and aggregate
                if not col_y or col_y not in df_temp.columns:
                    # If Y is not selected, count occurrences of X
                    grouped = df_temp.groupby(col_x).size().reset_index(name="count")
                    # Sort by size descending
                    grouped = grouped.sort_values(by="count", ascending=False).head(20)
                    labels = grouped[col_x].astype(str).tolist()
                    values = grouped["count"].tolist()
                else:
                    # Y column is present
                    df_temp[col_y] = pd.to_numeric(df_temp[col_y], errors='coerce')
                    
                    if agg_method == "sum":
                        grouped = df_temp.groupby(col_x)[col_y].sum().reset_index()
                    elif agg_method == "mean":
                        grouped = df_temp.groupby(col_x)[col_y].mean().reset_index()
                    else: # count
                        grouped = df_temp.groupby(col_x)[col_y].count().reset_index()
                        
                    # Limit to top 25 categories for clean visuals
                    grouped = grouped.dropna().sort_values(by=col_y, ascending=False).head(25)
                    labels = grouped[col_x].astype(str).tolist()
                    values = grouped[col_y].tolist()
                    
            return jsonify({
                "success": True,
                "labels": labels,
                "values": values,
                "col_x": col_x,
                "col_y": col_y or ""
            })
            
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to compile chart data: {str(e)}"}), 500

# ROUTE: Export Cleaned File
@app.route("/api/export", methods=["GET"])
def export_file():
    if state.df is None:
        return "No dataset is currently loaded.", 400
        
    export_format = request.args.get("format", "csv").lower()
    base_name = os.path.splitext(state.filename)[0]
    out_filename = f"{base_name}_cleaned"
    
    try:
        if export_format == "csv":
            buffer = io.BytesIO()
            state.df.to_csv(buffer, index=False)
            buffer.seek(0)
            return send_file(
                buffer,
                mimetype="text/csv",
                as_attachment=True,
                download_name=f"{out_filename}.csv"
            )
        elif export_format == "excel":
            buffer = io.BytesIO()
            # To write to excel, we need openpyxl
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                state.df.to_excel(writer, index=False, sheet_name="Cleaned Data")
            buffer.seek(0)
            return send_file(
                buffer,
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                as_attachment=True,
                download_name=f"{out_filename}.xlsx"
            )
        elif export_format == "json":
            # Convert DF to JSON
            json_str = state.df.to_json(orient="records", indent=2)
            buffer = io.BytesIO(json_str.encode('utf-8'))
            return send_file(
                buffer,
                mimetype="application/json",
                as_attachment=True,
                download_name=f"{out_filename}.json"
            )
        else:
            return f"Unsupported format '{export_format}'", 400
    except Exception as e:
        return f"Export failed: {str(e)}", 500

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
