# Data inventory

Templates decide what gets processed: `test/csv/level1.csv` has 10 rows, `test/csv/level2.csv` has 120 rows
(10 bills x 12 questions). Every template `bill_id` has an image and every test image is in the templates.
Train has 5 bills (no answers). The challenge guide's "10 test bills" matches the folder.

| bill_id | split | provider (JSON) | file | pixels | rotation / tilt | notes |
|---|---|---|---|---|---|---|
| KESC_0004 | train | KE | png | 1653x2339 | none | Net-metering customer (type "NM"), 4 meter registers, Rs 0 due, big negative arrears |
| KESC_0008 | train | KE | png | 1653x2339 | none | Guide's worked example; plain domestic bill |
| LESCO_0005 | train | LESCO | png | 1080x1198 | slight tilt, phone photo of paper | Net-metering connection, amounts with `CR` suffix, negative units in history, "NOT TO BE PAID" printed in the after-due field |
| LESCO_0006 | train | LESCO | png | 720x790 | tilt + glare, photo on grass | Commercial tariff, low resolution, two printed late amounts (Upto / After) |
| IESCO_0004 | train | IESCO | jpg | 698x985 | none (screenshot) | Low resolution, printed energy/tax percentages, "Total FPA" line |
| IESCO_0002 | test | IESCO | jpg | 910x1339 | - | |
| IESCO_0003 | test | IESCO | png | 1653x2339 | - | |
| IESCO_0005 | test | IESCO | png | 1700x2200 | - | |
| KESC_0002, 0003, 0005, 0006 | test | KE | png | 1653x2339 | - | digital KE layout |
| LESCO_0001 | test | LESCO | png | 1654x2339 | - | |
| LESCO_0002 | test | LESCO | png | 2382x3368 | - | |
| LESCO_0008 | test | LESCO | png | 1653x2337 | - | |

No EXIF orientation tags were present in any file.

## Layout notes

### KE (K-Electric, file prefix KESC)
- Clean digital PDF-style render, Urdu headings next to English ones. Grey boxes hide name, address, contract/consumer/meter/invoice numbers.
- Top right "Customer Information": Sanc Load, Conn Load, Tariff (e.g. A1-R), Customer Type (STAR / NM).
- Header: Bill Month (e.g. Apr-26) and Issue Date (dd-Mon-yyyy). "Reading Date" is printed inside the Bill Calculation block.
- Four summary cards: Amount Due (with within / after amounts), Current Month (units = amount), Previous Dues / Remaining Dues, Due Date (e.g. 21st Apr 2026).
- "Electricity You Have Used": one row per register with Previous Reading, Current Reading, Units, MDI. Net-metering bills have several rows (off-peak, peak, import).
- "Bill Calculation" table (Units, Rate, Amount): Fixed Charges, Variable (slab) lines, Uniform Quarterly Adjustment (can be negative, can appear twice), FCA with its month, Additional Surcharge (PHL). A grey "Electricity Charges" subtotal row, then Electricity Duty, Sales Tax, MUCT (KMC) and a grey "Taxes and Duties" subtotal, then "Electricity Charges for current month".
- Below: Opening Balance, Payments/Adjustment, Previous Dues, Remaining Dues, Current Bill Amount, Amount Payable within Due Date, Late Payment Surcharge (5%) and (10%), Amount Payable from ... with 5% LPS, Amount Payable after ... with 10% LPS. Net-metering bills add a "Net Metering Benefit" and "Outstanding Balance".
- Late amounts: two after-date amounts, the highest is the 10% one.
- "13 Month Usage History": bar chart, units as vertical text inside bars, current month in black. Oldest to newest, 13 bars.
- "Billing & Payment History": only the last 3 months (billed amount, pay date, payment).
- Bottom bar: printed percentage split (energy % / taxes %) with the amounts.
- Bottom tear-off repeats due date and amounts.

### LESCO
- Phone photos of paper bills (tilt, glare, shadow, low resolution). Mixed English and Urdu.
- Header blocks: Consumer Detail (grey boxes over ids, name, address), SAN LOAD, MDI, TARIFF (e.g. A-1b(03), A-2a(04)), TARIFF CATEGORY (Domestic / Commercial). Right column: BILL MONTH (e.g. JUL 2026), READING DATE, ISSUE DATE (dd MON yy), DUE DATE, PAYABLE WITHIN DUE DATE, LP SURCHARGE, PAYABLE AFTER DUE DATE.
- Meter Info: MF, PREVIOUS READING, PRESENT READING, UNITS (several rows when net-metered, the text "NET METERING CONNECTION" appears).
- "Bill Charges Breakdown": only subtotals - Total Electricity Charges, Subsidies, Net Electricity Charges, Taxes, Current Bill, Grand Total, plus Arrears, Installment, Adjustments. No itemised charge or tax lines, so `charges` and `taxes` are expected to be `[]` with the totals filled in.
- `CR` suffix = credit (negative). Arrears may be printed as `39411 / 2` style.
- Two late amounts under "Upto" and "After" dates.
- "Bill History": 12 months in two side-by-side columns (MONTH, STATUS, UNITS, BILL, PAYMENT). Net-metered bills show negative units. Columns overlap in photos.
- Some cells are blank or under grey boxes (use null).

### IESCO
- Same WAPDA/PITC layout as LESCO (Consumer Detail, Meter Info, Bill Charges Breakdown, Bill History) but with a blue/green theme and often screenshot or compressed jpg input at low resolution.
- Printed percentages next to "Net Electricity Charges 84.76 %" and "Taxes 15.24 %".
- Extra lines: Arrears, Installment, Adjustments, W.E Credit, Lock Open Credit, Total FPA.
- LP SURCHARGE and PAYABLE AFTER DUE DATE with two dates (Till / After).
- Bill History: 12 months in two columns, month labels like Sep25, STATUS column with markers ("EX").
- Bottom tear-off repeats bill month, due date, amounts.

## Cross-provider variations to remember
- The set of fields printed varies; many are blank or grey-boxed. Never infer them.
- Sections decide charge vs tax. Combined or subtotal-only bills give empty lists.
- The word "KESC" in a file name maps to provider `KE`.
