"""Flask application and REST API for the Personal Expense Tracker."""

from __future__ import annotations

import os
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from database import (
    CATEGORIES,
    DEFAULT_DB_PATH,
    create_expense,
    delete_expense,
    get_expense,
    get_monthly_summary,
    init_db,
    list_expenses,
    update_expense,
)

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")
MAX_TITLE_LENGTH = 120
MAX_NOTE_LENGTH = 500
MAX_AMOUNT_PAISE = 10_000_000_00  # INR 1,00,00,000.00


def parse_iso_date(value: Any, field_name: str = "Date") -> tuple[str | None, str | None]:
    """Validate a YYYY-MM-DD calendar date string."""
    if not isinstance(value, str):
        return None, f"{field_name} must be a valid YYYY-MM-DD string."
    cleaned = value.strip()
    if not DATE_PATTERN.match(cleaned):
        return None, f"{field_name} must be in YYYY-MM-DD format."
    try:
        date.fromisoformat(cleaned)
    except ValueError:
        return None, f"{field_name} is not a valid calendar date."
    return cleaned, None


def parse_amount_paise(raw_amount: Any) -> tuple[int | None, str | None]:
    """Parse an INR amount into positive integer paise without float inaccuracy."""
    if raw_amount is None or isinstance(raw_amount, bool):
        return None, "Amount is required and must be a positive number."

    raw_str = str(raw_amount).strip()
    if not raw_str:
        return None, "Amount is required and must be a positive number."

    try:
        dec = Decimal(raw_str)
    except InvalidOperation:
        return None, "Amount must be a valid number."

    if not dec.is_finite():
        return None, "Amount must be a finite number."

    if dec <= 0:
        return None, "Amount must be greater than zero."

    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        return None, "Amount cannot have more than 2 decimal places."

    amount_paise = int((dec * 100).to_integral_exact())
    if amount_paise <= 0:
        return None, "Amount must be at least 0.01 INR."
    if amount_paise > MAX_AMOUNT_PAISE:
        return None, "Amount exceeds the maximum supported limit."

    return amount_paise, None


def validate_expense_payload(data: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate create/update expense JSON payload."""
    if not isinstance(data, dict):
        return None, "Invalid request payload. Expected a JSON object."

    raw_title = data.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        return None, "Title is required."
    title = raw_title.strip()
    if len(title) > MAX_TITLE_LENGTH:
        return None, f"Title cannot exceed {MAX_TITLE_LENGTH} characters."

    amount_paise, amount_err = parse_amount_paise(data.get("amount"))
    if amount_err is not None:
        return None, amount_err

    raw_category = data.get("category")
    if not isinstance(raw_category, str) or raw_category.strip() not in CATEGORIES:
        allowed = ", ".join(CATEGORIES)
        return None, f"Category must be one of: {allowed}."
    category = raw_category.strip()

    raw_date = data.get("date")
    if raw_date is None or (isinstance(raw_date, str) and not raw_date.strip()):
        expense_date = date.today().isoformat()
    else:
        expense_date, date_err = parse_iso_date(raw_date, "Date")
        if date_err is not None:
            return None, date_err

    raw_note = data.get("note")
    if raw_note is None:
        note = ""
    elif isinstance(raw_note, str):
        note = raw_note.strip()
    else:
        return None, "Note must be text."

    if len(note) > MAX_NOTE_LENGTH:
        return None, f"Note cannot exceed {MAX_NOTE_LENGTH} characters."

    return {
        "title": title,
        "amount_paise": amount_paise,
        "category": category,
        "date": expense_date,
        "note": note,
    }, None


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Application factory for the Personal Expense Tracker."""
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.environ.get("EXPENSE_TRACKER_DB", DEFAULT_DB_PATH),
    )
    if test_config is not None:
        app.config.update(test_config)

    init_db(app.config["DATABASE"])

    @app.route("/", methods=["GET"])
    def index() -> str:
        return render_template("index.html", categories=CATEGORIES)

    @app.route("/api/expenses", methods=["GET"])
    def api_list_expenses():
        category = request.args.get("category", "").strip()
        from_date = request.args.get("from_date", "").strip()
        to_date = request.args.get("to_date", "").strip()
        search = request.args.get("search", "").strip()

        if category and category not in CATEGORIES:
            return jsonify({"error": f"Invalid category filter: {category}."}), 400

        parsed_from = None
        if from_date:
            parsed_from, err = parse_iso_date(from_date, "From date")
            if err:
                return jsonify({"error": err}), 400

        parsed_to = None
        if to_date:
            parsed_to, err = parse_iso_date(to_date, "To date")
            if err:
                return jsonify({"error": err}), 400

        if parsed_from and parsed_to and parsed_from > parsed_to:
            return (
                jsonify({"error": "From date cannot be later than To date."}),
                400,
            )

        expenses = list_expenses(
            app.config["DATABASE"],
            category=category or None,
            from_date=parsed_from,
            to_date=parsed_to,
            search=search or None,
        )
        total_paise = sum(item["amount_paise"] for item in expenses)

        return jsonify(
            {
                "expenses": expenses,
                "count": len(expenses),
                "total_paise": total_paise,
                "total_amount": round(total_paise / 100.0, 2),
            }
        )

    @app.route("/api/expenses", methods=["POST"])
    def api_create_expense():
        payload = request.get_json(silent=True)
        validated, err = validate_expense_payload(payload)
        if err is not None or validated is None:
            return jsonify({"error": err or "Invalid expense payload."}), 400

        created = create_expense(
            app.config["DATABASE"],
            title=validated["title"],
            amount_paise=validated["amount_paise"],
            category=validated["category"],
            expense_date=validated["date"],
            note=validated["note"],
        )
        return jsonify({"expense": created}), 201

    @app.route("/api/expenses/<int:expense_id>", methods=["GET"])
    def api_get_expense(expense_id: int):
        expense = get_expense(app.config["DATABASE"], expense_id)
        if expense is None:
            return jsonify({"error": "Expense not found."}), 404
        return jsonify({"expense": expense})

    @app.route("/api/expenses/<int:expense_id>", methods=["PUT"])
    def api_update_expense(expense_id: int):
        payload = request.get_json(silent=True)
        validated, err = validate_expense_payload(payload)
        if err is not None or validated is None:
            return jsonify({"error": err or "Invalid expense payload."}), 400

        updated = update_expense(
            app.config["DATABASE"],
            expense_id=expense_id,
            title=validated["title"],
            amount_paise=validated["amount_paise"],
            category=validated["category"],
            expense_date=validated["date"],
            note=validated["note"],
        )
        if updated is None:
            return jsonify({"error": "Expense not found."}), 404
        return jsonify({"expense": updated})

    @app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
    def api_delete_expense(expense_id: int):
        deleted = delete_expense(app.config["DATABASE"], expense_id)
        if not deleted:
            return jsonify({"error": "Expense not found."}), 404
        return jsonify({"message": "Expense deleted."})

    @app.route("/api/summary", methods=["GET"])
    def api_summary():
        month_param = request.args.get("month", "").strip()
        if month_param:
            if not MONTH_PATTERN.match(month_param):
                return jsonify({"error": "Month must be in YYYY-MM format."}), 400
            try:
                date.fromisoformat(f"{month_param}-01")
            except ValueError:
                return jsonify({"error": "Month is not a valid calendar month."}), 400
            target_month = month_param
        else:
            target_month = date.today().strftime("%Y-%m")

        summary = get_monthly_summary(app.config["DATABASE"], target_month)
        return jsonify(summary)

    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException):
        if request.path.startswith("/api/"):
            return jsonify({"error": error.description}), error.code or 500
        return error

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)
