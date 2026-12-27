# LedgerFlow Notes

## Done
- Summary report: GET /reports/summary
- Date filter: ?from=YYYY-MM-DD&to=YYYY-MM-DD
- Example: /reports/summary?from=2026-12-01&to=2026-12-31
- Bad date returns: Invalid date, use YYYY-MM-DD
- from after to returns: from must be before to
- total_balance is NOT date-filtered, income/expense/net are
- Tests: 7 passed
- Commit: 3139046 Add date range filter to summary report

## Test account (fake, local only)
- Email: test@test.com
- Password: test1234
- User id: 56
- Account id: 32 (Test Cash)
- Test data: salary income 1000, food expense 200, balance 800

## Restart checklist
1. cd ~/projects/ledgerFlow
2. source .venv/bin/activate
3. python app.py   (keep this terminal running)
4. Open a second terminal for curl commands
5. Login again to get a fresh TOKEN, old token will not survive restart of terminal

## Login command
TOKEN=$(curl -s -X POST localhost:5000/login -H "Content-Type: application/json" -d '{"email":"test@test.com","password":"test1234"}' | python3 -c "import sys,json; print(json.load(sys.stdin).get('token',''))"); echo ${#TOKEN}

## Next
- Pick next feature after summary report
