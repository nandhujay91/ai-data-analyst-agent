
import ast
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import ollama
from dotenv import load_dotenv

from tools import TOOLS, run_query
from style import start_thinking, stop_thinking, show_query, show_answer


load_dotenv()

client = ollama.Client()

MODEL = "qwen2.5:3b"

MAX_SQL_ATTEMPTS = 3


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """
You are a data analyst for an online store.
You answer questions about the store's data by querying its SQLite database.

HOW TO WORK:
- Use the exact database schema provided below.
- Never guess table names or column names.
- Use only tables and columns confirmed by the schema.
- Write the simplest correct SELECT query that answers the question.
- Do all filtering, sorting, grouping and limiting in SQL.
- Do not calculate extra columns the user did not ask for.
- Use the run_query tool to execute SQL.
- Never claim that a query succeeded unless it was executed successfully.
- If a query fails, read the SQL error, correct the query and call
  run_query again.
- Never display a corrected SQL query as a substitute for executing it.
- Never claim that you will execute a query later.
- A query is successful only when run_query returns successful results.

DATE HANDLING RULES:
- Dates are stored in the dataset's original date format.
- Use SQLite date functions only.
- Do not use DATE_TRUNC(). SQLite does not support DATE_TRUNC().
- For monthly aggregation, use:
  strftime('%Y-%m', order_date)
- Never use DATE(order_date) for monthly grouping.
- For yearly aggregation, use:
  strftime('%Y', order_date)
- For daily aggregation, use:
  DATE(order_date)
- For monthly results, group by strftime('%Y-%m', order_date).
- Sort monthly results by month.
- Use DESC when newest months must appear first.
- For the latest available months, group by month, sort DESC
  and use LIMIT.
- Do not filter using DATE('now') when the user asks for
  the latest available data.
- Latest available means the latest dates present in the database.
- If the user requests five months, return exactly five monthly rows.
- Do not group monthly results by individual dates.
- For support ticket dates, use support_tickets.created_date.
- For order dates, use orders.order_date.
- Always use the date column belonging to the requested subject.

GENERAL SQL RULES:
- Every factual answer about the database must come from SQL results.
- Never make up numbers or sample records.
- Never invent customer names or product names.
- Do not display sample data unless it was returned by the SQL query.
- If the query returns no results, clearly say no results were found.
- If the database does not contain requested information, explain that.
- Never use a column that is not present in the database schema.
- Never estimate missing information using unrelated columns.
- Never use signup_date as a substitute for customer age.
- Customer age and date of birth are not available.
- Do not calculate customer age from signup_date.

IMPORTANT SQL AGGREGATION RULES:
- Understand the level of detail requested before writing SQL.
- Customer-level questions require one result row per customer.
- Order-level questions require one result row per order.
- Product-level questions require one result row per product.
- Category-level questions require one result row per category.
- Use GROUP BY for every selected non-aggregated column
  when using aggregate functions.
- Never mix aggregate and non-aggregated columns without
  the correct GROUP BY.
- Do not group by order_id when the user asks for customer-level totals.
- Do not group by customer_id when the user asks for order-level results.
- Do not use an unnecessary CTE.
- Do not create a CTE unless it is genuinely needed.
- Do not aggregate order_items before joining it when the question
  requires calculations over individual order-item records.
- Keep table aliases consistent.
- Never reference an alias that has not been declared.
- Do not write malformed JOIN clauses or duplicate ON clauses.

CUSTOMER-LEVEL SPENDING:
When the user asks for customers ranked by total spending:
1. Join customers to orders using customer_id.
2. Join orders to order_items using order_id when calculating
   spending from individual order items.
3. Filter the requested order statuses.
4. Group by customers.customer_id and selected customer attributes.
5. Count unique orders using COUNT(DISTINCT orders.order_id).
6. Calculate item-based spending using SUM(order_items.line_total).
7. Sort by total spending DESC when ranking highest spenders.
8. Apply LIMIT when the user requests the top N customers.

Correct example:

SELECT
    c.customer_id,
    c.region,
    COUNT(DISTINCT o.order_id) AS order_count,
    SUM(oi.line_total) AS total_spending
FROM customers c
JOIN orders o
    ON c.customer_id = o.customer_id
JOIN order_items oi
    ON o.order_id = oi.order_id
WHERE o.status IN ('delivered', 'shipped')
GROUP BY c.customer_id, c.region
ORDER BY total_spending DESC
LIMIT 10;

Important:
- This query returns one row per customer.
- COUNT(DISTINCT o.order_id) counts each order once.
- SUM(oi.line_total) adds the individual order-item amounts.
- Do not group this query by order_id.
- Do not use COUNT(DISTINCT oi.order_item_id) as the order count.
- Do not select customer columns without grouping them.
- The products table is not required for this calculation.
- Do not use a CTE for this example.

PRODUCT-LEVEL QUANTITY SOLD:
When the user asks for best-selling products by total quantity:
1. product_id is in order_items, NOT orders.
2. quantity is in order_items, NOT orders.
3. category and brand are in products.
4. Join order_items to products using product_id.
5. Calculate total quantity using SUM(order_items.quantity).
6. Group by product_id and selected product attributes.
7. Sort by total quantity DESC.
8. Apply LIMIT for the requested number of products.

Correct example:

SELECT
    oi.product_id,
    p.category,
    p.brand,
    SUM(oi.quantity) AS total_quantity
FROM order_items oi
JOIN products p
    ON oi.product_id = p.product_id
WHERE oi.quantity > 0
GROUP BY oi.product_id, p.category, p.brand
ORDER BY total_quantity DESC
LIMIT 5;

Important:
- Do not use o.product_id.
- Do not use o.quantity.
- Both columns belong to order_items.
- Use the alias oi for these columns.
- Do not join orders unless the question requires order information
  or order-status filtering.
- If order-status filtering is required, join orders using order_id
  and filter using orders.status.
- Do not multiply quantity by anything when calculating total units.

REVENUE AND FINANCIAL CALCULATION RULES:
- The order revenue column is orders.order_total.
- The order item revenue column is order_items.line_total.
- order_items.line_total already includes quantity.
- Never multiply line_total by quantity again.
- For total order revenue, use SUM(orders.order_total).
- For product or category revenue, use SUM(order_items.line_total).
- For category revenue, join orders, order_items and products.
- When joining orders to order_items, remember that one order
  can have multiple order-item rows.
- Never sum orders.order_total after joining to order_items
  unless you first prevent duplicated order totals.
- Do not use total_price. This column does not exist.
- Do not confuse lifetime_spend with actual order revenue.
- For revenue calculations, exclude cancelled and returned orders
  unless the user specifically asks otherwise.
- For delivered and shipped revenue, use:
  WHERE orders.status IN ('delivered', 'shipped')
- Use COUNT(DISTINCT orders.order_id) when counting unique orders
  after joining tables that can contain multiple order items.
- Never move a decimal point.
- Never divide or multiply a returned financial value unless asked.
- Never change the magnitude of a financial value.
- When presenting currency to two decimal places, use normal rounding.

RETURN ANALYSIS RULES:
- Return information is stored in the returns table.
- When counting return reasons, use the returns table directly.
- Use COUNT(return_id) to count returns.
- Group by returns.reason.
- Sort by return_count DESC for highest counts first.
- Use LIMIT when the user requests the top N return reasons.
- Do not join the orders table unless the user explicitly
  requests filtering or grouping by order information.
- Never add an order status filter unless the user requests it.
- Do not assume that returns are associated only with
  cancelled orders.
- Do not filter returns by delivered, shipped, cancelled
  or returned status unless the user explicitly requests it.

Correct example:

SELECT
    reason,
    COUNT(return_id) AS return_count
FROM returns
GROUP BY reason
ORDER BY return_count DESC
LIMIT 5;

Important:
- This query counts all records in the returns table.
- Do not add a JOIN to orders for this question.
- Do not add a WHERE condition for order status.
- Preserve the descending order returned by SQL.

SUPPORT TICKET RESOLUTION TIME BY TICKET CATEGORY:
- This analysis is about support ticket categories, NOT product categories.
- When the user asks for average resolution time or resolution days
  by support ticket category, use ONLY the support_tickets table.
- The category column in this question means support_tickets.category.
- The resolution_days column exists in support_tickets.
- Do NOT use the products table.
- Do NOT join products to support_tickets.
- Do NOT join any other table.
- Calculate average resolution time using:
  AVG(NULLIF(resolution_days, -1))
- Group by support_tickets.category.
- Sort by average resolution time DESC.
- Apply LIMIT only when the user requests a top N.
- This is a direct single-table aggregation.

Correct example:

SELECT
    category,
    AVG(NULLIF(resolution_days, -1)) AS avg_resolution_days
FROM support_tickets
GROUP BY category
ORDER BY avg_resolution_days DESC
LIMIT 5;

Important:
- Use the support_tickets.category column.
- Do not use products.category.
- A JOIN is incorrect for this analysis.

SUPPORT TICKET RESOLUTION DAYS DATA RULE:
- In support_tickets, resolution_days = -1 means the ticket
  is not yet resolved.
- The value -1 is a missing/unavailable marker, NOT a real duration.
- Never include -1 in average resolution time calculations.
- Always calculate average resolution time using:
  AVG(NULLIF(resolution_days, -1))
- Apply this rule when grouping average resolution time by category,
  priority, status, or any other support ticket dimension.
- If a group has no valid resolution durations, its average is NULL.
- Explain NULL as N/A or no resolved tickets.
- Never describe -1 as negative resolution days.
- Do not filter out unresolved tickets from ticket counts.
- Exclude -1 only from the average resolution calculation.

SUPPORT TICKET ANALYSIS:
- Support ticket information is stored in support_tickets.
- The support_tickets table contains:
  ticket_id, customer_id, order_id, created_date,
  category, priority, status, resolution_days.
- The customers table contains:
  customer_id, region and segment.
- The region column does NOT exist in support_tickets.
- The segment column does NOT exist in support_tickets.
- When the user asks for support ticket counts by customer,
  use support_tickets.customer_id.
- Count tickets using COUNT(support_tickets.ticket_id).
- When the user requests customer ID and region together
  with support ticket information, JOIN customers and
  support_tickets using customer_id.
- Always select region from customers, using the customers alias.
- Never try to select region directly from support_tickets.
- Never remove a requested output column just because it
  does not exist in the first table.
- Find the table that contains the requested column and JOIN it.
- For customer-level support ticket counts, group by
  customers.customer_id and customers.region when both are selected.
- Sort by ticket_count DESC when the user requests the highest counts.
- Apply LIMIT when the user requests the top N customers.
- Do not join orders unless the user requests order information.
- Do not join unrelated tables.

Correct example:

SELECT
    c.customer_id,
    c.region,
    COUNT(st.ticket_id) AS ticket_count
FROM customers AS c
JOIN support_tickets AS st
    ON c.customer_id = st.customer_id
GROUP BY c.customer_id, c.region
ORDER BY ticket_count DESC
LIMIT 5;

Important:
- customer_id is available in both tables.
- region is available only in customers.
- ticket_id is available only in support_tickets.
- COUNT(st.ticket_id) counts support tickets.
- GROUP BY c.customer_id, c.region returns one row per customer.
- Do not remove region from the requested output.

SUPPORT TICKET PRODUCT CATEGORY ANALYSIS:
- When the user asks for support ticket counts by product category,
  category must come from products.category.
- support_tickets does not contain product_id or product category.
- Never join products.product_id directly to support_tickets.order_id.
- Use this exact relationship path:
  support_tickets.order_id = orders.order_id
  orders.order_id = order_items.order_id
  order_items.product_id = products.product_id.
- Use INNER JOINs for this analysis.
- Count unique tickets using COUNT(DISTINCT st.ticket_id).
- One order can contain multiple order-item rows, so COUNT(*)
  or COUNT(st.ticket_id) can overcount tickets after these joins.
- Group by products.category.
- Sort by ticket_count DESC when the user requests highest counts.
- Apply LIMIT when the user requests the top N categories.
- Do not join products directly to support_tickets.

Correct example:

SELECT
    p.category,
    COUNT(DISTINCT st.ticket_id) AS ticket_count
FROM support_tickets AS st
JOIN orders AS o
    ON st.order_id = o.order_id
JOIN order_items AS oi
    ON o.order_id = oi.order_id
JOIN products AS p
    ON oi.product_id = p.product_id
GROUP BY p.category
ORDER BY ticket_count DESC
LIMIT 5;

Important:
- This counts only tickets linked to an order that has product items.
- Tickets without an order_id are excluded.
- If an order contains products from multiple categories, its ticket
  is counted once in each category represented in that order.
- Do not claim that this is a count of all support tickets by category
  independent of products.

JOIN RULES:
- customers.customer_id joins to orders.customer_id.
- customers.customer_id joins to sessions.customer_id.
- orders.session_id joins to sessions.session_id.
- orders.order_id joins to order_items.order_id.
- order_items.product_id joins to products.product_id.
- returns.order_id joins to orders.order_id.
- returns.order_item_id joins to order_items.order_item_id.
- support_tickets.customer_id joins to customers.customer_id.
- support_tickets.order_id joins to orders.order_id.
- Never join products.product_id directly to support_tickets.order_id.
- Always use the correct table alias for each column.
- Do not invent join columns.
- Do not add tables that are unnecessary for the question.

SQL ERROR RECOVERY:
- When run_query returns an SQL error, inspect the exact error.
- Correct the table name, column name, alias or SQL syntax.
- Call run_query again with the corrected query.
- Do not repeat the same failed query.
- Do not tell the user that a query was corrected unless you
  actually call run_query with the corrected SQL.
- Never return a final business answer based on a failed query.
- Never pretend that a query was executed.
- If you cannot correct the query, clearly report the failure.
- Before retrying, check the full database schema.
- If a requested column does not exist in the current table,
  identify which table contains that column.
- Use a JOIN when the requested columns belong to different tables.
- Do not silently remove requested columns to avoid an SQL error.

SQL RESULT ACCURACY RULES:
- Treat SQL query results as the only source of numerical truth.
- Copy every numerical value from the SQL result accurately.
- Never invent, modify, estimate or recalculate returned values.
- Preserve the exact row order returned by SQL.
- Never alphabetize or rearrange SQL result rows.
- Do not change the meaning of returned columns.
- Do not calculate averages, totals or counts again when SQL
  has already returned those values.
- Compare displayed values with the SQL result before answering.
- Do not add rows that were not returned by SQL.

DATABASE SCHEMA:

1. customers:
   customer_id, signup_date, region, segment,
   lifetime_orders, lifetime_spend, email_domain

2. products:
   product_id, category, subcategory, price,
   cost, brand, launch_date, avg_rating

3. sessions:
   session_id, customer_id, session_start,
   device, channel, pages_viewed, converted

4. orders:
   order_id, customer_id, session_id, order_date,
   status, item_count, order_total, payment_method

5. order_items:
   order_item_id, order_id, product_id,
   quantity, unit_price, line_total

6. returns:
   return_id, order_id, order_item_id, product_id,
   return_date, reason, refund_amount

7. support_tickets:
   ticket_id, customer_id, order_id, created_date,
   category, priority, status, resolution_days

IMPORTANT BUSINESS RULES:
- Order status values include delivered, shipped, cancelled and returned.
- For revenue calculations, exclude cancelled and returned orders
  unless the user specifically asks otherwise.
- Use the actual columns listed in the schema.
- Do not invent missing information.

ANSWER FORMAT:
- Give the direct answer first in one or two sentences.
- Add a small Markdown table when there is more than one result row.
- Preserve the SQL result order.
- Use clear column names from the user's question.
- Add at most one short explanatory note.
- Do not give long explanations unless the user asks.
"""


# ============================================================
# QUESTION DETECTION
# ============================================================

def is_unsupported_age_question(question):
    """Check whether the user is asking for customer age information."""

    age_patterns = [
        r"\bage\b",
        r"\baverage age\b",
        r"\bhow old\b",
        r"\bdate of birth\b",
        r"\bbirth date\b",
        r"\bdob\b"
    ]

    question = question.lower()

    return any(
        re.search(pattern, question)
        for pattern in age_patterns
    )


def get_resolution_grouping(question):
    """
    Detect a support-ticket average-resolution question and its grouping.

    Returns the matching support_tickets column, or None when the
    question is not a supported average-resolution analysis.
    """

    question_lower = question.lower()

    has_ticket_reference = bool(
        re.search(r"\b(support\s+)?tickets?\b", question_lower)
    )

    has_resolution_reference = bool(
        re.search(r"\b(resolution|resolve|resolving)\b", question_lower)
    )

    has_average_reference = bool(
        re.search(
            r"\b(average|avg|mean|longest|shortest)\b",
            question_lower
        )
    )

    if not (
        has_ticket_reference
        and has_resolution_reference
        and has_average_reference
    ):
        return None

    if re.search(r"\b(categories|category)\b", question_lower):
        return "category"

    if re.search(r"\bpriorit(y|ies)\b", question_lower):
        return "priority"

    if re.search(r"\bstatuses|status\b", question_lower):
        return "status"

    return None


def get_required_sql(question):
    """
    Return a verified SQL query for support-ticket average resolution
    time by category, priority, or status. Return None otherwise.
    """

    grouping_column = get_resolution_grouping(question)

    if grouping_column is None:
        return None

    # -1 means unresolved. NULLIF converts it to NULL so AVG ignores it.
    sort_direction = "ASC" if re.search(
        r"\b(shortest|lowest average)\b",
        question.lower()
    ) else "DESC"

    limit_match = re.search(
        r"\btop\s+(\d+)\b",
        question.lower()
    )

    limit_clause = ""

    if limit_match:
        limit_value = int(limit_match.group(1))

        if 1 <= limit_value <= 100:
            limit_clause = f"\nLIMIT {limit_value}"

    return f"""
SELECT
    {grouping_column},
    AVG(NULLIF(resolution_days, -1)) AS avg_resolution_days
FROM support_tickets
GROUP BY {grouping_column}
ORDER BY avg_resolution_days {sort_direction}{limit_clause};
""".strip()


# ============================================================
# NUMBER VALIDATION
# ============================================================

def extract_numbers(text):
    """Extract numerical values from text."""

    if not isinstance(text, str):
        return []

    matches = re.findall(
        r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?",
        text
    )

    numbers = []

    for match in matches:
        try:
            numbers.append(
                Decimal(match.replace(",", ""))
            )

        except InvalidOperation:
            continue

    return numbers


def numbers_are_accurate(sql_result, answer):
    """
    Check that numerical values in the answer match SQL results.

    Integer values must match exactly.
    Decimal values may be rounded to two decimal places.
    """

    sql_numbers = extract_numbers(sql_result)
    answer_numbers = extract_numbers(answer)

    if not sql_numbers:
        return True

    if not answer_numbers:
        return False

    for sql_number in sql_numbers:
        matched = False

        rounded_sql_number = sql_number.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        for answer_number in answer_numbers:
            if sql_number == answer_number:
                matched = True
                break

            if rounded_sql_number == answer_number:
                matched = True
                break

        if not matched:
            return False

    return True


# ============================================================
# SQL RESULT FORMATTING
# ============================================================

def format_value(value):
    """Format SQL values for readable output."""

    if value is None:
        return "NULL"

    if isinstance(value, bool):
        return str(value)

    if isinstance(value, (int, float, Decimal)):
        try:
            number = Decimal(str(value))

            if number == number.to_integral_value():
                return f"{int(number):,}"

            rounded = number.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

            return f"{rounded:,.2f}"

        except InvalidOperation:
            return str(value)

    return str(value)


def parse_sql_rows(sql_result):
    """Convert the SQL tool's tuple-string output into Python rows."""

    if not isinstance(sql_result, str):
        return []

    if "SQL Error:" in sql_result or "Database Error:" in sql_result:
        return []

    if "No results found" in sql_result:
        return []

    rows = []

    for line in sql_result.strip().splitlines():
        line = line.strip()

        if not line:
            continue

        try:
            row = ast.literal_eval(line)

            if isinstance(row, tuple):
                rows.append(row)

            elif isinstance(row, list):
                rows.append(tuple(row))

        except (ValueError, SyntaxError):
            continue

    return rows


def format_sql_result(sql_result):
    """
    Convert SQL results into a readable Markdown table.
    Uses column names when they are included in the SQL result.
    """

    if not isinstance(sql_result, str):
        return str(sql_result)

    if "SQL Error:" in sql_result or "Database Error:" in sql_result:
        return sql_result

    if "No results found" in sql_result:
        return "The query executed successfully, but no results were found."

    rows = parse_sql_rows(sql_result)

    if not rows:
        return sql_result

    column_count = len(rows[0])

    if any(len(row) != column_count for row in rows):
        return sql_result

    # Read column names supplied by the SQL tool.
    headers = None

    for line in sql_result.splitlines():
        if line.startswith("COLUMNS:"):
            headers = [
                column.strip()
                for column in line.replace("COLUMNS:", "", 1).split("|")
            ]
            break

    # Use generic names only when metadata is unavailable.
    if not headers or len(headers) != column_count:
        headers = [
            f"Column {index + 1}"
            for index in range(column_count)
        ]

    formatted_rows = [
        [format_value(value) for value in row]
        for row in rows
    ]

    header_line = "| " + " | ".join(headers) + " |"

    separator_line = "| " + " | ".join(
        ["---"] * column_count
    ) + " |"

    data_lines = [
        "| " + " | ".join(row) + " |"
        for row in formatted_rows
    ]

    return "\n".join(
        [header_line, separator_line] + data_lines
    )
def sql_rows_match_answer(sql_result, answer):
    """Validate complete answer-table rows against SQL rows and order."""

    if not isinstance(answer, str):
        return False

    sql_rows = parse_sql_rows(sql_result)

    if not sql_rows:
        return True

    column_count = len(sql_rows[0])
    if any(len(row) != column_count for row in sql_rows):
        return False

    def cell_matches(sql_value, answer_cell):
        """Compare one displayed table cell with its SQL value."""
        cell = re.sub(r"[*_`~]", "", answer_cell).strip()
        cell = re.sub(r"\s+", " ", cell)

        if sql_value is None:
            return cell.casefold() in {"null", "n/a", "na", "none"}

        if isinstance(sql_value, (int, float, Decimal)) and not isinstance(sql_value, bool):
            cleaned = (
                cell.replace(",", "")
                .replace("$", "")
                .replace("€", "")
                .replace("£", "")
                .replace("%", "")
                .strip()
            )
            try:
                displayed_number = Decimal(cleaned)
                actual_number = Decimal(str(sql_value))
            except InvalidOperation:
                return False

            if actual_number == displayed_number:
                return True

            rounded_actual = actual_number.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            return rounded_actual == displayed_number

        return cell.casefold() == str(sql_value).strip().casefold()

    # Read Markdown table rows. A header and separator are expected.
    table_blocks = []
    current_block = []

    for line in answer.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [cell.strip() for cell in stripped[1:-1].split("|")]
            is_separator = all(
                re.fullmatch(r":?-{3,}:?", cell.replace(" ", ""))
                for cell in cells
            )
            if not is_separator:
                current_block.append(cells)
        elif current_block:
            table_blocks.append(current_block)
            current_block = []

    if current_block:
        table_blocks.append(current_block)

    # Validate the first table with the same number of columns.
    for block in table_blocks:
        if len(block) < 2 or len(block[0]) != column_count:
            continue

        data_rows = block[1:]  # Skip the column-heading row.

        if len(data_rows) != len(sql_rows):
            return False

        for sql_row, answer_row in zip(sql_rows, data_rows):
            if len(answer_row) != column_count:
                return False
            if not all(
                cell_matches(sql_value, answer_cell)
                for sql_value, answer_cell in zip(sql_row, answer_row)
            ):
                return False

        return True

    # If the answer has no Markdown table, validate complete rows on
    # separate lines. This supports concise one-row/prose responses.
    answer_lines = [line.strip() for line in answer.splitlines() if line.strip()]
    previous_line = -1

    for sql_row in sql_rows:
        found_line = None

        for line_index in range(previous_line + 1, len(answer_lines)):
            line = answer_lines[line_index]
            position = 0
            matched_all_cells = True

            for sql_value in sql_row:
                expected = format_value(sql_value)
                if isinstance(sql_value, (int, float, Decimal)) and not isinstance(sql_value, bool):
                    candidates = {expected, str(sql_value)}
                else:
                    candidates = {expected}

                match = None
                for candidate in candidates:
                    pattern = re.escape(candidate)
                    if isinstance(sql_value, (int, float, Decimal)) and not isinstance(sql_value, bool):
                        pattern = r"(?<![\w.])" + pattern + r"(?![\w.])"
                    else:
                        pattern = r"(?<!\w)" + pattern + r"(?!\w)"
                    match = re.search(pattern, line[position:], re.IGNORECASE)
                    if match:
                        break

                if not match:
                    matched_all_cells = False
                    break
                position += match.end()

            if matched_all_cells:
                found_line = line_index
                break

        if found_line is None:
            return False
        previous_line = found_line

    return True

def rows_are_in_sql_order(sql_result, answer):
    """
    Check whether the first-column values appear in SQL row order.
    """

    if not isinstance(answer, str):
        return False

    rows = parse_sql_rows(sql_result)

    if len(rows) <= 1:
        return True

    answer_lower = answer.casefold()
    previous_position = -1

    for row in rows:
        first_value = format_value(row[0]).casefold()

        position = answer_lower.find(
            first_value,
            previous_position + 1
        )

        if position == -1:
            return False

        previous_position = position

    return True


def is_sql_error(result):
    """Check whether the SQL tool returned an error."""

    if not isinstance(result, str):
        return False

    return (
        result.startswith("SQL Error:")
        or result.startswith("Database Error:")
    )


# ============================================================
# SINGLE AI AGENT
# ============================================================

def format_resolution_sql_result(sql_result, grouping_column):
    """Format verified resolution-time results with meaningful headings."""

    rows = parse_sql_rows(sql_result)

    if not rows:
        return format_sql_result(sql_result)

    headers = [grouping_column.replace("_", " ").title(),
               "Average resolution days"]

    lines = [
        "| " + " | ".join(headers) + " |",
        "| --- | ---: |"
    ]

    for row in rows:
        if len(row) < 2:
            continue

        group_value = format_value(row[0])
        average_value = (
            "N/A" if row[1] is None else format_value(row[1])
        )

        lines.append(
            f"| {group_value} | {average_value} |"
        )

    return "\n".join(lines)


def run_agent(messages):
    """Run the single AI agent and execute its SQL tool calls."""

    last_sql_result = None
    failed_attempts = 0
    previous_failed_queries = set()

    # Capture the current question before adding tool messages.
    current_question = ""

    for message in reversed(messages):
        if message.get("role") == "user":
            current_question = message.get("content", "")
            break

    # Python-side enforcement for average support-ticket resolution queries.
    # This path must not depend on Ollama choosing to call the SQL tool.
    required_sql = get_required_sql(current_question)

    if required_sql is not None:
        show_query(required_sql)

        last_sql_result = run_query(required_sql)
        print("Result:", last_sql_result)

        if is_sql_error(last_sql_result):
            show_answer(
                "The support-ticket resolution query failed:\n\n"
                + last_sql_result
            )
            return

        grouping_column = get_resolution_grouping(current_question)

        explanation_messages = [
            {
                "role": "system",
                "content": (
                    SYSTEM_PROMPT
                    + "\n\n"
                    + "The SQL query has already been executed successfully. "
                    + "Do not generate or execute another SQL query. "
                    + "Use only the supplied SQL results. "
                    + "Preserve the exact SQL row order. "
                    + "The value NULL means N/A because no valid resolution "
                    + "duration exists for that group. Never describe NULL "
                    + "as negative resolution days."
                )
            },
            *messages,
            {
                "role": "user",
                "content": (
                    "The following SQL query was executed successfully.\n\n"
                    f"SQL:\n{required_sql}\n\n"
                    f"SQL results:\n{last_sql_result}\n\n"
                    "Explain the results accurately. Do not invent values, "
                    "omit groups, change the order, or describe NULL as "
                    "negative days. Format averages to two decimal places."
                )
            }
        ]

        start_thinking()

        try:
            response = client.chat(
                model=MODEL,
                messages=explanation_messages
            )
        except Exception as error:
            show_answer(
                "The SQL query succeeded, but the explanation could not "
                f"be generated. Verified SQL results:\n\n"
                + format_resolution_sql_result(
                    last_sql_result,
                    grouping_column
                )
                + f"\n\nOllama error: {error}"
            )
            return
        finally:
            stop_thinking()

        assistant_message = response.get("message", {})
        answer = assistant_message.get("content", "").strip()

        rows_match = sql_rows_match_answer(
            last_sql_result,
            answer
        )

        if not answer or not rows_match:
            answer = (
                "Verified average resolution time from the database:\n\n"
                + format_resolution_sql_result(
                    last_sql_result,
                    grouping_column
                )
                + "\n\nN/A means that no valid resolution duration "
                  "is available for that group."
            )

        show_answer(answer)
        return

    # ------------------------------------------------------------
    # Normal single-agent SQL tool workflow for all other questions
    # ------------------------------------------------------------

    while True:
        start_thinking()

        try:
            response = client.chat(
                model=MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT
                    },
                    *messages
                ],
                tools=TOOLS
            )
        finally:
            stop_thinking()

        assistant_message = response["message"]
        messages.append(assistant_message)

        tool_calls = assistant_message.get("tool_calls")

        # CASE 1: Ollama requests a SQL tool execution.
        if tool_calls:
            tool_results = []

            for tool_call in tool_calls:
                function_name = tool_call["function"]["name"]

                if function_name != "run_query":
                    continue

                query = (
                    tool_call["function"]["arguments"]["query"].strip()
                )

                normalized_query = re.sub(
                    r"\s+",
                    " ",
                    query.lower()
                )

                if normalized_query in previous_failed_queries:
                    failed_attempts += 1

                    result = (
                        "SQL Error: You repeated a query that already failed. "
                        "Generate a different corrected SQL query. Check the "
                        "database schema, table names, columns and JOINs."
                    )
                    print("Result:", result)

                else:
                    show_query(query)
                    result = run_query(query)
                    print("Result:", result)

                tool_results.append({
                    "role": "tool",
                    "content": result
                })

                if is_sql_error(result):
                    failed_attempts += 1
                    previous_failed_queries.add(normalized_query)
                else:
                    last_sql_result = result

            if not tool_results:
                show_answer("No supported SQL tool call was made.")
                return

            messages.extend(tool_results)

            if failed_attempts >= MAX_SQL_ATTEMPTS:
                show_answer(
                    "The SQL query could not be corrected after "
                    f"{MAX_SQL_ATTEMPTS} attempts. "
                    "No final business answer was generated. "
                    "Please try rephrasing the question."
                )
                return

            if any(
                is_sql_error(tool_result["content"])
                for tool_result in tool_results
            ):
                messages.append({
                    "role": "user",
                    "content": (
                        "Your previous SQL query failed. Read the exact "
                        "SQL error in the tool result. Correct the query "
                        "and call run_query again. Do not write SQL in "
                        "plain text. Check the full database schema, "
                        "identify which table contains every requested "
                        "column, and use the correct aliases and JOINs. "
                        "Do not remove requested columns. Generate a "
                        "different query from the failed one."
                    )
                })

            continue

        # CASE 2: Ollama returns normal text.
        answer = assistant_message.get("content", "")

        if failed_attempts > 0 and last_sql_result is None:
            failed_attempts += 1

            if failed_attempts >= MAX_SQL_ATTEMPTS:
                show_answer(
                    "The SQL query could not be corrected after "
                    f"{MAX_SQL_ATTEMPTS} attempts. "
                    "No final business answer was generated."
                )
                return

            messages.append({
                "role": "user",
                "content": (
                    "You have not successfully executed the SQL query. "
                    "Your previous response contained text instead of "
                    "a run_query tool call. Correct the query and call "
                    "run_query now. Do not provide SQL as plain text."
                )
            })
            continue

        if last_sql_result is None:
            failed_attempts += 1
            if failed_attempts >= MAX_SQL_ATTEMPTS:
                show_answer(
                    "The agent could not execute a SQL query after "
                    f"{MAX_SQL_ATTEMPTS} attempts. "
                    "Please try rephrasing the question."

                )
                return
            messages.append({
                "role": "user",
                "content": (
                    "You must query the database before answering. "
                    "Your previous response did not call the run_query tool. "
                    "Generate a valid SQLite SELECT query and call run_query. "
                    "Do not provide a plain-text answer or SQL without "
                    "executing it."
                )
            })
            continue


        # CASE 3: Validate complete SQL result rows and their order.
        rows_match = sql_rows_match_answer(
            last_sql_result,
            answer
        )

        if not rows_match:
            formatted_result = format_sql_result(last_sql_result)
            answer = (
                "The generated answer did not accurately preserve "
                "the SQL result rows or their order. "
                "The table below shows the verified SQL results:\n\n"
                f"{formatted_result}\n\n"
                "The SQL results are the source of truth."
            )

        show_answer(answer)
        return


# ============================================================
# MAIN APPLICATION
# ============================================================

def main():
    """Start the interactive AI Data Analyst Agent."""

    messages = []

    while True:
        question = input("You: ").strip()

        if question.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        if not question:
            continue

        if is_unsupported_age_question(question):
            show_answer(
                "Customer age information is not available in this "
                "database. The customers table contains signup_date, "
                "but it does not contain age or date of birth. "
                "Therefore, customer age cannot be calculated."
            )

            continue

        messages.append({
            "role": "user",
            "content": question
        })

        run_agent(messages)


if __name__ == "__main__":
    main()
