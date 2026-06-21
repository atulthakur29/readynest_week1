# 🧹 Data Cleaning Dashboard

A powerful, browser-based **interactive data cleaning and profiling tool** built with **Flask + Vanilla JS**. Upload your messy datasets and clean them visually — no coding required.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📂 **File Upload** | Supports CSV, Excel (`.xlsx`/`.xls`), and JSON files |
| 🎯 **Demo Dataset** | Built-in dirty dataset to explore all features instantly |
| 🔍 **Data Profiling** | Per-column stats: nulls, uniques, min/max, top values |
| 🚨 **Quality Alerts** | Auto-detects duplicates, missing values, outliers & formatting issues |
| 📊 **Quality Score** | Live 0–100 score reflecting the cleanliness of your data |
| 🧽 **Cleaning Operations** | Trim whitespace, fix case, fill/drop nulls, remove duplicates, handle outliers |
| 🔢 **Type Conversion** | Convert columns to numeric, date, string, or boolean |
| ➕ **Derived Columns** | Create new columns via arithmetic between existing ones |
| 🔎 **Find & Replace** | Exact or substring replacement across any column |
| ↩️ **Undo / Redo** | Full action history with undo/redo support |
| 📥 **Export** | Download cleaned data as CSV or Excel |
| 🔭 **Data Visualizer** | Visual charts for column distributions |

---

## 🛠️ Tech Stack

- **Backend**: Python 3, Flask, Pandas, NumPy
- **Frontend**: Vanilla HTML5, CSS3, JavaScript (ES6+)
- **Charts**: Built-in visualizer (`visualizer.js`)

---

## 🚀 Getting Started

### Prerequisites

```bash
pip install flask pandas numpy openpyxl
```

### Run Locally

```bash
python app.py
```

Then open your browser at: [http://localhost:5000](http://localhost:5000)

---

## 📁 Project Structure

```
data-cleaning-dashboard/
│
├── app.py                  # Flask backend — all API routes & cleaning logic
├── test_cleaner.py         # Unit tests for cleaning operations
│
├── templates/
│   └── index.html          # Main UI (single-page app)
│
├── static/
│   ├── style.css           # Full stylesheet & design system
│   ├── app.js              # Core frontend logic & API calls
│   └── visualizer.js       # Column distribution charts
│
└── README.md
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serve the main UI |
| `POST` | `/api/load-demo` | Load the built-in dirty demo dataset |
| `POST` | `/api/upload` | Upload a CSV / Excel / JSON file |
| `POST` | `/api/grid` | Get paginated, searchable, sortable grid data |
| `POST` | `/api/clean` | Apply a cleaning operation |
| `POST` | `/api/undo` | Undo last operation |
| `POST` | `/api/redo` | Redo last undone operation |
| `GET` | `/api/export/csv` | Export current data as CSV |
| `GET` | `/api/export/excel` | Export current data as Excel |

---

## 🧹 Supported Cleaning Operations

- **Remove Duplicates** — across all columns or specific subset
- **Handle Missing Values** — drop rows, fill with mean / median / mode / constant
- **Text Standardization** — trim, lowercase, uppercase, title case, remove special chars
- **Outlier Treatment** — remove or cap using IQR method
- **Type Conversion** — cast columns to numeric, date, string, or boolean
- **Drop / Rename Columns**
- **Derived Columns** — arithmetic operations between columns
- **Find & Replace** — exact match or substring replacement

---

## 🧪 Running Tests

```bash
python test_cleaner.py
```

---

## 📸 Screenshots

> Upload your CSV → see quality alerts → apply fixes → export clean data.

---

## 📄 License

MIT License — free to use and modify.

---

## 👤 Author

**Atul Thakur** — [@atulthakur29](https://github.com/atulthakur29)
