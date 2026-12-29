"""All use cases. To add one, create its folder and add it here."""
from finance_budget_variance.use_case import use_case as budget_variance
from finance_expense_audit.use_case import use_case as expense_audit
from supply_chain_delay.use_case import use_case as supply_chain_delay

USE_CASES = {case.key: case for case in (expense_audit, budget_variance, supply_chain_delay)}
