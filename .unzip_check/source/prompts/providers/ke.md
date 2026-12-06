# If the bill is K-Electric (KE)
- Digital layout with Urdu headings beside English ones. Names, numbers and addresses are under grey boxes.
- Tariff and Sanc Load are in the "Customer Information" box at top right (tariff like A1-R). The bill month and issue date are printed near the top left; the reading date is inside the "Bill Calculation" box.
- Four summary cards: Amount Due, Current Month (units and amount), Previous Dues, Due Date. Use the Due Date card for due_date.
- "Electricity You Have Used" lists meter rows (Previous Reading, Current Reading, Units, MDI). Net-metering bills have several rows (off-peak, peak, import).
- "Bill Calculation" is a table of Units / Rate / Amount: fixed, variable (energy slabs), Uniform Quarterly Adjustment (can be negative and can appear twice), FCA (fpa, with its month) and Additional Surcharge (PHL) are CHARGES. A grey "Electricity Charges" row is the charges subtotal. Electricity Duty, Sales Tax and MUCT (KMC) follow; the grey "Taxes and Duties" row is the taxes subtotal. "Electricity Charges for current month" is the current bill.
- Below that: Opening Balance, Payments/Adjustment, Previous Dues, Remaining Dues, Current Bill Amount, Amount Payable within Due Date, Late Payment Surcharge (5%) / (10%), and two amounts after the due date (use the highest for payable_after_due_date). Previous Dues is the arrears.
- The usage history is a bar chart of about 13 months with units printed inside each bar (oldest to newest, current month in black); "Billing & Payment History" shows only the last 3 months with billed amount and payment.
- A bottom bar prints the energy charges and taxes amounts with their percent split.
