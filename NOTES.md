
## Decision Log
- Decimal for money, never float: float rounding breaks balance
- Other user account returns 404: do not leak existence

## Error Log

## Architecture Log
- Stage 1: Flask API -> PostgreSQL, JWT ownership check on every route

## Mission 1: Filter + Pagination
- Goal: Frontend loads transactions page by page, filter by type/category/account
- Architecture: GET /transactions -> validation -> dynamic WHERE with params -> COUNT + LIMIT/OFFSET
- Verified: test_filter_and_pagination, 6 passed total
- Security: user values only in params, never f-string into SQL; user_id always in WHERE
- Decision: limit capped 100, invalid type/limit returns 400
