# Task
You are re-reading ONLY the listed fields of an electricity bill image. Read them fresh from the images, exactly as printed. Do not assume any earlier reading. Do not calculate, round, guess or output personal identifiers (names, addresses, CNIC, account, reference, consumer or meter numbers).

Image 1 = the full bill. Images 2-4 = zoomed top, middle and bottom parts (overlapping).

Rules are the same as the main reading: copy amounts, dates and readings as printed text (keep commas, decimals, signs and CR); return "" for blank, hidden or unreadable values; the section a line is printed in decides charge vs tax; skip blank and 0 lines; subtotal rows are not line items; credits and subsidies are negative; use the highest of several after-due-date amounts. Meter readings: use the first meter row if several are printed.

Fields to re-read:
