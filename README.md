# Personal Expense Tracker

A lightweight, responsive full-stack **Personal Expense Tracker** web application built with **Python Flask**, **SQLite**, and **vanilla HTML/CSS/JavaScript**. It stores all monetary values as integer **paise** to eliminate floating-point rounding errors and provides real-time filtering, editing, deletion with confirmation, and monthly category summaries in **INR (₹)**.

---

## Features

- **Add Expenses**: Record expenses with required title, positive INR amount (up to 2 decimal places), category (`Food`, `Transport`, `Shopping`, `Bills`, `Entertainment`, `Other`), date (defaults to today), and an optional note.
- **Expense Ledger**: Displays all expenses ordered newest date first (`date DESC, id DESC`) showing every field.
- **Edit & Delete**: Update any existing expense via an edit modal, and delete expenses safely through an explicit confirmation modal.
- **Monthly Summary**: Displays current month total spending, transaction count, top spending category, and a category-wise spending breakdown with percentages.
- **Multi-Criteria Filtering**: Combine category, From date, To date, and partial title search filters together, with validation for invalid date ranges and a one-click **Clear Filters** option.
- **Backend Validation & Persistence**: Parameterized SQLite queries, strict server-side input validation, empty/error state handling, and persistent storage in `expenses.db`.

---

## Technology Stack

- **Backend**: Python 3, Flask
- **Database**: SQLite (`sqlite3` standard library)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript (`fetch` API, `Intl.NumberFormat` for `en-IN`)
- **Testing**: `pytest`

---

## Database Schema

All data is stored in a single SQLite table `expenses` in `expenses.db`:

| Column         | Type      | Constraints / Notes                                                                 |
| -------------- | --------- | ----------------------------------------------------------------------------------- |
| `id`           | `INTEGER` | `PRIMARY KEY AUTOINCREMENT`                                                         |
| `title`        | `TEXT`    | `NOT NULL`                                                                          |
| `amount_paise` | `INTEGER` | `NOT NULL CHECK (amount_paise > 0)` (stores INR × 100 as exact integer paise)       |
| `category`     | `TEXT`    | `NOT NULL CHECK (category IN ('Food','Transport','Shopping','Bills','Entertainment','Other'))` |
| `date`         | `TEXT`    | `NOT NULL` (`YYYY-MM-DD` ISO format)                                                |
| `note`         | `TEXT`    | `NOT NULL DEFAULT ''`                                                               |
| `created_at`   | `TEXT`    | `NOT NULL DEFAULT (datetime('now'))`                                                |
| `updated_at`   | `TEXT`    | `NOT NULL DEFAULT (datetime('now'))`                                                |

Indexes:
- `idx_expenses_date` on `expenses (date DESC, id DESC)`
- `idx_expenses_category` on `expenses (category)`

---

## Folder Structure

```text
personal expense tracker/
├── app.py                  # Flask application factory, input validation, and REST API routes
├── database.py             # SQLite connection, schema initialization, and parameterized queries
├── requirements.txt        # Python dependencies (Flask, pytest)
├── expenses.db             # Auto-created SQLite database file (ignored by git)
├── README.md               # Project documentation
├── .gitignore              # Git ignore rules
├── templates/
│   └── index.html          # Main dashboard HTML template
├── static/
│   ├── style.css           # Responsive dashboard, modal, and badge styling
│   └── script.js           # Client-side state, API integration, modals, and INR formatting
└── tests/
    └── test_app.py         # Automated backend API, validation, filtering, and persistence tests
```

---

## Installation

1. Ensure Python 3.10+ is installed (or use `uv` to manage a local virtual environment).
2. Create and activate a virtual environment, then install dependencies:

   **Using standard Python (`venv` + `pip`):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   **Or using `uv`:**
   ```powershell
   uv venv .venv
   .\.venv\Scripts\Activate.ps1
   uv pip install -r requirements.txt
   ```

---

## Running Instructions

Start the Flask server from the project root:

```powershell
python app.py
```

Then open your browser and navigate to:

```text
http://127.0.0.1:5000
```

> **Note:** The SQLite database (`expenses.db`) is initialized automatically on startup and persists data across server restarts. You can override the database path via the `EXPENSE_TRACKER_DB` environment variable and the port via `PORT`.

---

## API Endpoints

| Method   | Endpoint             | Description                                                                                 |
| -------- | -------------------- | ------------------------------------------------------------------------------------------- |
| `GET`    | `/`                  | Serves the dashboard HTML page.                                                             |
| `GET`    | `/api/expenses`      | Lists expenses (newest first). Supports `?category=`, `?from_date=`, `?to_date=`, `?search=`. |
| `POST`   | `/api/expenses`      | Creates a new expense (`title`, `amount`, `category`, optional `date`, optional `note`).    |
| `GET`    | `/api/expenses/<id>` | Fetches a single expense by ID.                                                             |
| `PUT`    | `/api/expenses/<id>` | Updates an existing expense by ID.                                                          |
| `DELETE` | `/api/expenses/<id>` | Deletes an expense by ID.                                                                   |
| `GET`    | `/api/summary`       | Returns total spending and category breakdown for the current month (or `?month=YYYY-MM`). |

---

## Testing

Run the automated `pytest` suite from the project root:

```powershell
pytest -v
```
