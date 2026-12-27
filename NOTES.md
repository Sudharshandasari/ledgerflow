
## Decision Log
- Decimal for money, never float: float rounding breaks balance
- Other user account returns 404: do not leak existence

## Error Log

## Architecture Log
- Stage 1: Flask API -> PostgreSQL, JWT ownership check on every route
