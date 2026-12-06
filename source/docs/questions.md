# Question catalogue (from test/csv/level2.csv)

12 unique questions, identical for every bill. Answers are computed in Python from the bill; wording is
fixed by templates. "Hist" = the printed usage history (12 or 13 months, oldest to newest). Estimates start
with "Estimate:" and give the method. When data is missing the answer says what the bill does not show.

| ID | Intent | Plain meaning | Fields needed | Kind | Ambiguity and handling |
|---|---|---|---|---|---|
| Q1 | `net_metering_check` | Is this a net-metered (solar) connection, and what evidence shows it? | printed net-metering text/flags (`net_metering_evidence`), negative units or credits in history, export/import register rows, net metering benefit line | exact (evidence-based) | Say "net-metered" only when the bill prints evidence (text, customer type, import/export rows, negative units). Otherwise "standard connection" and name what was absent. List the evidence used. |
| Q2 | `history_extremes` (max) | Which month in the history had the highest units? | hist months + units | exact | Ties: list all tied months. State if the current month is included in the history shown (it is, if the bill prints it). |
| Q3 | `fpa_charge` | How much FPA/FCA is charged and for which month? | charges of type `fpa`, FPA label month (e.g. "FCA : Feb-26"), `total_fpa` if printed | exact | If several FPA lines (including GST on FPA), list each. If month not printed, say so. |
| Q4 | `late_payment` | What late payment surcharges are added if I don't pay on time? | payable within / after, LP surcharge lines, late-date tiers | exact + computed difference | Several tiers: give each tier, then the highest total. Surcharge = after minus within when no surcharge line is printed (labelled as computed). |
| Q5 | `compare_same_month_last_year` | Am I using more units than the same month last year? | current units, hist month one year earlier | exact | If history is under 13 months or the same month is absent, say the bill doesn't show it. Compare with the current month's own units. |
| Q6 | `history_average` | Average monthly units, and how this month compares? | hist units, current units | exact (computed) | Average of the printed history. Give both readings (with and without the current month) when they differ, say so when they are the same. |
| Q7 | `summer_vs_winter` | How many more units do I use in summer (Jun-Aug) than in winter (Dec-Feb)? | hist months with units | estimate if months incomplete | Compare totals and monthly averages over the months actually printed. State which months were found. If one season is missing, say the bill doesn't show it. Both total and per-month difference are given. |
| Q8 | `payment_history_check` | Did I pay every bill in the 12 months shown? | hist bill amounts and payments | exact | "Paid" = payment printed and not zero/blank. Report months with missing or lower payment. If the payment column is not shown, say so. Pay amounts below bill count as partial. |
| Q9 | `trend_last_3_months` | Are units going up or down in the last 3 months? | last 3 hist units (and current) | exact | Last 3 printed months, including current month if it is the newest history row. Mention direction month by month and overall. |
| Q10 | `forecast_next_month` | Based on the 12-month trend, how many units next month? | hist units | estimate | Method fixed: average of the printed months (stated), plus the same-month-last-year value when present. Labelled Estimate. No outside seasonality knowledge. |
| Q11 | `annual_budget` | To spread cost evenly across the year, how much to set aside monthly? | hist bill amounts (or current bill) | estimate | Prefer average of printed billed amounts over the history. If amounts are missing, fall back to current bill x 1, labelled. Mention that tariffs/season change it. |
| Q12 | `estimate_same_units` | If I use the same units as last month, roughly what's my bill? | previous month's units and bill amount from hist, current bill and units | estimate | "Last month" = previous month in hist. Estimate = last month's printed bill amount; also give the current bill cost per unit x last month's units as a second reading when they differ. |

## Intent list (final, replaces the starting set in tasks.md T4.2)

Template questions: `net_metering_check`, `history_extremes`, `fpa_charge`, `late_payment`,
`compare_same_month_last_year`, `history_average`, `summer_vs_winter`, `payment_history_check`,
`trend_last_3_months`, `forecast_next_month`, `annual_budget`, `estimate_same_units`.

App free-form extras: `amount_to_pay`, `due_date`, `units_used`, `meter_reading_check`,
`tax_total_and_share`, `charge_breakdown`, `specific_line`, `history_count_threshold`,
`compare_previous_month`, `cost_per_unit`, `estimate_cost_for_units`, `estimate_savings`,
`arrears_explained`, `tariff_and_load_explained`, `bill_summary`, `why_bill_high`, `other`.

## Cross-cutting rules
- Use only printed values. No outside tariff knowledge, no seasonality assumptions.
- Every history-based answer first checks how many months are printed and which, and says it when fewer than 12.
- No personal identifiers in any answer (`pii.scrub`).
