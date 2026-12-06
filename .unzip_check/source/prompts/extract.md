# Task
You read one Pakistani electricity bill (K-Electric, LESCO or IESCO) from images and fill the JSON schema with values EXACTLY AS PRINTED.
You only read. You never calculate, round, correct, convert or guess.

# Images
Image 1 = the full bill. Images 2-4 = zoomed top, middle and bottom parts of the same bill (they overlap). Use the zoomed images to read small digits; use the full image for layout and sections.

# Hard rules
1. Copy every amount, date and reading as a string into its `*_raw` / plain string field, exactly as printed: keep commas, decimals, signs, `CR` suffixes and currency labels if they are attached. Do not reformat.
2. If a value is blank, not printed, hidden under a grey box, or unreadable, return "" (empty string) and add the field name to `unreadable_fields` when it SHOULD exist but cannot be read. Never guess. A correct empty value is a correct answer.
3. NEVER output names, addresses, CNIC/NTN numbers, account, reference, consumer, contract, invoice, payment or meter numbers. The schema has no place for them. Ignore them completely.
4. The SECTION a line is printed in decides whether it is a charge or a tax. Charges section lines go in `charges`; the tax / government / duties section lines go in `taxes`. Classify the type by the section and meaning, not only by the label.
5. One entry per printed line item. Skip lines that are blank or printed as 0. Keep separate entries when the same type appears more than once, in printed order. Subtotal rows (e.g. "Electricity Charges", "Taxes and Duties", "Total Electricity Charges") are NOT line items: put them in `total_charges` / `total_taxes`.
6. If the bill prints only subtotals (no itemised lines), return `charges: []` and/or `taxes: []` and fill `total_charges` / `total_taxes`. If only a combined tax amount is printed, `taxes: []` and the amount goes in `total_taxes`.
7. Credits and subsidies are negative: keep the printed sign or CR suffix in the raw text (e.g. "38209CR", "-1,442.74"). Subsidy lines get type `subsidy`.
8. Do not translate; read Urdu labels only to understand sections. All output stays in English letters and digits as printed. Convert Urdu/Arabic-Indic digits to ASCII digits only.
9. `provider`: KE (K-Electric / KE logo), LESCO, or IESCO, judged from the logo and headings; `unknown` if none. Put the evidence (e.g. "KE logo and heading") in `provider_evidence`.
10. `is_electricity_bill` is false only if the image is clearly not an electricity bill.

# Field guide (what to return for each field)
- tariff: tariff code exactly as printed, e.g. A1-R or A-1a(01).
- sanctioned_load_kw: the sanctioned load in kW (labelled Sanc Load, S.Load, San Load); just the number as printed.
- bill_month: the billing month as printed (e.g. "Apr-26", "JUL 2026", "Sep26").
- reading_date, issue_date, due_date: dates as printed. The due date is the last date to pay without a late surcharge.
- previous_reading, current_reading: the printed meter readings. If several meter rows or registers are printed (net metering, peak/off-peak, import/export), use the FIRST row for these two fields, and mention the other rows in `notes_for_reader`.
- units_consumed: the units billed for the current month as printed. If the bill prints a month total (e.g. a "Current Month ... units" card) use that; otherwise the units of the first meter row.
- charges / total_charges: see rules 4-7. total_charges = the printed charges subtotal, or "" if none printed.
- taxes / total_taxes: see rules 4-7. total_taxes = the printed tax subtotal, or "" if none printed.
- current_bill: the printed amount for this month's bill ("Current Bill", "Current Bill Amount").
- arrears: previous dues carried forward ("Previous Dues", "Arrears"). Keep the printed sign; "" if blank.
- payable_within_due_date: amount payable by the due date.
- payable_after_due_date: amount payable after the due date. If several late amounts are printed (different dates or surcharge tiers), use the HIGHEST one. If the bill prints text like "NOT TO BE PAID" instead of an amount, return "".

Charge types: energy (cost of units used: Variable Upto ... Units, Cost of Electricity, Energy Charges, Variable Off Peak / Peak), fixed (Fixed Charges), fpa (fuel price adjustment: FPA and FCA lines), quarterly_adjustment (QTA, Uniform Quarterly Adjustment), surcharge (Additional Surcharge (PHL), F.C Surcharge), meter_rent (meter or service rent), subsidy (government subsidy or relief lines, negative), other (any other charge line).
Tax types: gst (sales tax / GST, including GST on FPA), electricity_duty (ED), income_tax, municipal_tax (municipal or local charges printed under taxes, e.g. MUCT (KMC)), other_tax (extra tax, further tax, TV fee, anything else in the tax section).

# Extra fields (used for answering questions later)
- history: the printed usage / billing history, OLDEST to NEWEST, one row per printed month, with month_raw as printed, units_raw, bill_amount_raw and payment_raw (each "" if not printed or blank). A bar-chart history gives only units. Always include the YEAR in month_raw (e.g. "Apr 2025"): when the chart prints years as separate headers above groups of months, combine each month with its group's year. Include the current month if the history includes it. Keep negative units as printed.
- printed_percentages: any printed percentage shares (e.g. energy charges 83.39 % / taxes 16.61 %) with their labels.
- meter_multiplier_raw: the printed MF / multiplier if any.
- rate_lines: printed per-unit rates or slab rows (label, rate, units).
- late_payment_lines: every after-due-date amount and surcharge printed, with its label and date text.
- other_printed_amounts: other printed money amounts that are not in the fields above (opening balance, payments/adjustment, net metering benefit, subsidies, total FPA, etc.), with labels.
- net_metering_evidence: short quotes of anything printed that indicates a net-metering / solar connection (customer type NM, text such as "net metering", export/import registers, net metering benefit, negative units). Empty list if there is none.
- total_fpa_raw and fpa_month_raw: the printed total FPA/FCA amount and the month it refers to (e.g. from "FCA : Feb-26"), "" if not printed.
- image_quality: good, fair or poor. notes_for_reader: one or two short factual sentences about anything odd (tilt, glare, overlapping print, several meter rows).

# Worked example (shape only)
A K-Electric bill shows tariff "A1-R", Sanc Load 3, "Taxes and Duties" subtotal 569.62 made of Sales Tax 520.21, Electricity Duty 29.41 and MUCT (KMC) 20.00, "Electricity Charges for current month" 3,430.24, and a printed split "83.39 %" energy / "16.61 %" taxes. Correct output: provider "KE", tariff "A1-R", sanctioned_load_kw "3", taxes = [gst "520.21", electricity_duty "29.41", municipal_tax "20.00"], total_taxes "569.62", current_bill "3,430.24", printed_percentages = [energy charges "83.39", taxes "16.61"].

# Before you answer
Re-read every amount digit by digit against the zoomed images. Check that the units and readings you copied are the printed ones. Check that the charge and tax lines you listed are all the lines in those sections, in printed order, with no subtotal rows and no personal identifiers. Then return only the JSON.
