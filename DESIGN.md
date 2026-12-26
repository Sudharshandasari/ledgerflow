<!-- 1. Problem
How can we Store Users Personal/Business Expense and Financial Records?

2. Scope
To Build LedgerFlow API for Personal/Business Expense and Financial Records System.


3. Actors
users, Administrator


4. Functional requirements
users, Accounts, Transactions, Categories, Reports.

5. Non-functional requirements
security, reliability, Testing, Authorization.

6. Entities
Personal/Business Expense and financial Records

7. Relationships
one to one , one-many , many-many. Means API can have user-to-user, one user have many projects, one projects can have many tasks, many users to many tasks or projects.

8. Database schema
tables user tables and Accounts table , income, expense , user , register

9. API endpoints
user_login, Register, Expenses

10. Authentication
who are you?

11. Authorization
You are the owner of this Account? or valid user for this Account.


12. Application architecture
Route, Validation, services, database, responses, middleware

13. Request lifecycle
client request(HTTP) -> Flask Route -> validation -> services -> database -> service -> route -> response -> client

14. Validation strategy
Validation Checks Is the Request Input is Valid or Not that call by Flask Route the Flask Route

15. Error strategy
apply status code : 400,403,401,500 all are Error response , but 200 is a success code response.

16. Transaction boundaries
if user transaction statement statisfies the query will be commit or else it rollback or undo the statement.

17. Testing strategy
by doing pytest.

18. Configuration / environments
psycopg, linux, wsl, and psql

19. Major failure scenarios
if user enter invalid input, enter invalid password it throws 403 unauthorized error, Error according to not valid to statement.

20. Design trade-offs
Client Request -> Flask route -> Validation -> business logic -> JWT -> Bcrypt -> psycopg -> postgresql -> header -> verify token -> database -> services -> route -> response -> client. -->


WHY?
→ Problem - Users feel difficult to store their account and expense records Safely.
→ Scope - 

WHO?
→ Actors

WHAT?
→ Functional requirements
→ Non-functional requirements

WHAT EXISTS?
→ Entities
→ Relationships

HOW IS DATA STORED?
→ Database schema

HOW DOES CLIENT INTERACT?
→ API
→ Authentication
→ Authorization

HOW DOES THE SYSTEM WORK?
→ Architecture
→ Request lifecycle

HOW DOES IT HANDLE REALITY?
→ Validation
→ Errors
→ Transactions

HOW DO WE KNOW IT WORKS?
→ Testing

HOW WILL IT SURVIVE?
→ Configuration
→ Failure scenarios
→ Trade-offs