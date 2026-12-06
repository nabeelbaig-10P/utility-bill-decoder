10P App Challenge — Challenge 001 
 
 Participant Guide 
 

Challenge 001: Utility Bill Decoder 

1. The challenge 

Over one weekend, build an AI-powered app that reads an electricity bill, pulls out its details and explains them in plain language. 

Most people find their electricity bill hard to follow. It mixes tariff slabs, taxes, fuel adjustments and many line items, and each provider lays it out differently. The input is a K-Electric, LESCO or IESCO bill as a scanned image, screenshot or photo. Layouts vary: some bills are tilted or partly in Urdu, and names, addresses and ID numbers are covered with grey boxes. 

1.1 What you build 

Your project has three parts. All three are required. 

Part 

Task 

Output 

Level 1: Extraction 

Extract non-identifying billing details, readings, charges, taxes and payable amounts 

One JSON object per bill, in level1.csv 

Level 2: Explanation and questions 

Answer customer questions using the bill. Some answers need calculations or estimates 

One text answer per bill and question, in level2.csv 

The app 

A user interface where someone uploads a bill, sees the extracted details and asks questions 

A working UI, described in section 7 

Your solution generates both CSV files by running on the test bills. The app uses the same extraction and answering logic. 

2. Schedule and links 

All data is released when the challenge opens on Friday. Submissions close Sunday at 11:59 PM PKT. 

When (PKT) 

What to do 

Friday 04/12/2026 

Challenge opens. Download the training bills, test bills and CSV templates. Set up an API key for your chosen AI platform like Anthropic, OpenAI, Grok etc. 

Friday → Sunday 

Build your solution and app, then run it on the test bills to generate both CSV files. 

Sunday 06/12/2026, 11:59 PM 

Submission deadline. Late submissions aren't accepted. 

After the deadline 

Submissions are scored, reviewed and the results published. 

 

Resource 

Link 

Challenge details and bills 

app-challenge.10pearls.com 

Submission portal 

app-challenge.10pearls.com/submit 

You can resubmit until the deadline. Only your latest submission is scored. 

3. Allowed tools and AI rules 

You can use any LLM and any AI coding tool. List everything you used. 

LLMs in your solution: any model from any provider. You pay for your own usage. Free options, such as Google AI Studio's Gemini API, are fine. 

AI coding assistants: allowed, such as Claude Code, Cursor, Codex, Copilot or ChatGPT. List them in the README's AI usage section. 

OCR: local OCR libraries such as Tesseract or PaddleOCR are allowed. 

Prohibited: ready-made invoice or receipt extraction services, including Azure prebuilt-invoice, Textract AnalyzeExpense and Mindee. 

Disclosure: list every model and service in README.md. The list must match your code. 

Generated results only: your code must produce both CSV files. Results edited by hand aren't accepted. We may re-run your solution to check. 

Individual work: one submission per person. 

4. Data 

You get five training bills to build with, and 10 test bills that your submission is scored on. Everything is on the challenge site: app-challenge.10pearls.com. Bill images are .png or .jpg. 

4.1 Training data 

train/ 
└── bills/ 
    ├── IESCO_0004.jpg 
    ├── KESC_0004.png 
    ├── KESC_0008.png 
    ├── LESCO_0005.png 
    └── LESCO_0006.png 

The training data has bills only, no answers. To see what correct output looks like: 

 

Level 1: section 5.5 walks through training bill KESC_0008 and its correct JSON. 

Level 2: section 6.2 shows sample questions and good answers for the same bill. 

4.2 Test data 

test/ 
├── bills/                10 bill images 
└── csv/ 
    ├── level1.csv        columns: bill_id, json         (json is empty) 
    └── level2.csv        columns: bill_id, question_id, question, answer   (answer is empty) 

bill_id is the image file name without its extension: KESC_0002 means bills/KESC_0002.png. K-Electric file names use KESC, but the JSON provider value is KE. 

level1.csv has one row per test bill (10 rows). Your solution writes the bill's Level 1 JSON into the json column. 

level2.csv has one row per bill and question. Every bill gets the same 12 questions (Q1 to Q12), so there are 120 rows. Your solution writes its answer into the answer column. 

bill_id,json 
IESCO_0002, 
KESC_0002, 
... 

 

bill_id,question_id,question,answer 
IESCO_0002,Q1,<question 1>, 
IESCO_0002,Q2,<question 2>, 
... 

5. Level 1: Extract bill details 

For each bill, return one JSON object with the bill's details. Include every field shown below, even when its value is null. 

5.1 JSON format 

This is a type template. Replace the placeholders with values read from the bill, using numbers for numeric fields, not quoted strings. 

{ 
  "provider": "KE | LESCO | IESCO", 
  "tariff": "string", 
  "sanctioned_load_kw": "number", 
  "bill_month": "YYYY-MM", 
  "reading_date": "YYYY-MM-DD", 
  "issue_date": "YYYY-MM-DD", 
  "due_date": "YYYY-MM-DD", 
  "previous_reading": "number", 
  "current_reading": "number", 
  "units_consumed": "number", 
  "charges": [ 
    { "type": "energy | fixed | fpa | quarterly_adjustment | surcharge | meter_rent | subsidy | other", 
      "amount": "number" } 
  ], 
  "total_charges": "number", 
  "taxes": [ 
    { "type": "gst | electricity_duty | income_tax | municipal_tax | other_tax", "amount": "number" } 
  ], 
  "total_taxes": "number", 
  "current_bill": "number", 
  "arrears": "number", 
  "payable_within_due_date": "number", 
  "payable_after_due_date": "number" 
} 

5.2 General rules 

Extract values as printed. Don't recalculate, round or correct bill amounts. 

Amounts are numbers in PKR. Remove currency labels and commas: Rs. 19,964 becomes 19964. 

Credits and subsidies are negative. 38209CR becomes -38209. 

Use the required date formats. 22nd Sep 2026 becomes 2026-09-22; MAR 2026 becomes 2026-03. 

Use null for unavailable values: not printed, blank, covered by a grey box, or unreadable. A correct null is scored as correct. Don't guess. Use [] for an empty list. 

Exclude personal identifiers. Don't return names, addresses, CNIC, account, reference, consumer or meter numbers. 

5.3 What to return for each field 

Field 

What to return 

provider 

One of KE, LESCO or IESCO 

tariff 

The tariff code exactly as printed, such as A1-R or A-1a(01) 

sanctioned_load_kw 

Sanctioned load in kW, labelled Sanc Load, S.Load or San Load 

bill_month 

The billing month as YYYY-MM 

reading_date, issue_date, due_date 

The printed dates as YYYY-MM-DD. The due date is the last date to pay without a late surcharge 

previous_reading, current_reading 

The printed meter readings 

units_consumed 

The units billed for the current month, as printed 

charges 

One entry per line in the charges section. Skip blank lines and lines printed as 0. Keep separate entries when the same type appears more than once 

total_charges 

The printed charges subtotal, or null if none is printed 

taxes 

One entry per line in the tax or government section. Classify a line by its section, not its name. If only a combined tax amount is printed, return [] and put the amount in total_taxes 

total_taxes 

The printed tax subtotal, or null if none is printed 

current_bill 

The printed amount for this month's bill 

arrears 

Previous dues carried forward. Keep the printed sign; null if blank 

payable_within_due_date 

The amount payable by the due date 

payable_after_due_date 

The amount payable after the due date. If several late amounts are shown, use the highest 

5.4 Charge and tax types 

The section a line is printed in decides whether it goes in charges or taxes. 

Charge type 

Use for 

energy 

Cost of units used, such as Variable Upto … Units, Cost of Electricity or Energy Charges 

fixed 

Fixed charges 

fpa 

Fuel price adjustment, both FPA and FCA 

quarterly_adjustment 

Quarterly tariff adjustment, such as QTA or Uniform Quarterly Adjustment 

surcharge 

Surcharges, such as Additional Surcharge (PHL) or F.C Surcharge 

meter_rent 

Meter rent or service rent 

subsidy 

Government subsidy or relief lines, recorded as negative 

other 

Any other charge line 

 

Tax type 

Use for 

gst 

Sales tax or GST, including GST on FPA 

electricity_duty 

Electricity duty, often labelled ED 

income_tax 

Income tax 

municipal_tax 

Municipal or local charges printed under taxes, such as KE MUCT (KMC) 

other_tax 

Any other tax line, such as extra tax, further tax or TV fee 

5.5 How the JSON looks in level1.csv 

Write each bill's JSON on a single line. Inside the quoted CSV cell, every quotation mark is doubled: 

bill_id,json 
KESC_0008,"{""provider"":""KE"",""tariff"":""A1-R"",""sanctioned_load_kw"":3, ... }" 

6. Level 2: Answer user questions 

Your solution answers 12 user questions about each test bill in plain English, using only information on the bill. That's 120 answers in total, one for every row in level2.csv. 

6.1 Answer rules 

Get the numbers right. Averages, differences, counts, percentages and estimates are checked against the bill. Using code for calculations is recommended. 

Ground each answer in the bill. Don't use outside tariff or rate information. If the bill doesn't show a value you need, say so instead of guessing. 

Label estimates. Say a value is an estimate and explain how you calculated it. 

Explain ambiguous interpretations. If a question has more than one reasonable meaning, state the one you used or answer both. 

Exclude personal identifiers. 

Answer in English, even when parts of the bill are in Urdu. 

6.2 Sample questions and answers 

These examples use training bill KESC_0008. The test questions in level2.csv are different, but the same rules apply. 

Question 

Good answer 

How much of my bill is taxes? 

Taxes and duties total PKR 569.62 out of your current bill of PKR 3,430.24, or about 16.6%. The bill shows a split of 83.39% energy charges and 16.61% taxes. The tax lines are sales tax (PKR 520.21), electricity duty (PKR 29.41) and MUCT (KMC) (PKR 20.00). 

How many months in my history went above 200 units? 

Two of the 12 previous months exceeded 200 units: July 2025 (239) and August 2025 (203). The current month used 151 units, so the count is two whether or not the current month is included. 

7. The app 

The app is what turns your solution into something a users can use. It must run end to end from your README instructions, using the same extraction and answering logic that generates your CSV files. 

7.1 Required 

Upload a bill: select or upload a bill image, and show the image on screen. 

Show the extracted details: the Level 1 fields in a readable layout, such as summary amounts, dates, readings, and tables of charges and taxes. 

Ask questions: a user types a question about the bill and gets a Level 2-style answer. 

Generate the results: run the solution on a folder of bills to produce level1.csv and level2.csv. This can be a command or a button in the app. 

Handle errors clearly: for example an unreadable image, a missing API key or a model error. 

You can use any framework, such as Streamlit, Gradio, React, Next.js or Flask. A clear, usable UI is expected, but polish doesn't make up for wrong numbers. 

7.2 Stretch goals (optional) 

Explain each line item in plain English, in English or Urdu. 

Show a chart of the consumption history printed on the bill. 

Compare two bills side by side. 

A mobile-friendly view. 

Deploy the app to a public URL and add the link to your README. 

8. What to submit 

Submit through the portal by Sunday 11:59 PM PKT, as either a GitHub link or a ZIP file. Both must follow the structure below. 

Option 

Rules 

GitHub link 

The repo must be public. We score the last commit on your default branch before the deadline. Later commits are ignored. 

ZIP upload 

Up to [size] MB. Don't include node_modules, virtual environments, build output or your .env file. 

 

8.1 Structure 

your-submission/ 
├── output/ 
│   ├── level1.csv          10 rows: bill_id, json 
│   └── level2.csv          120 rows: bill_id, question_id, question, answer 
├── source/ 
│   ├── README.md           setup, run commands, AI usage 
│   ├── .env.example        every environment variable, with API keys as placeholders 
│   └── …                   your app and solution code 
└── demo/                   optional, encouraged 
    └── demo.mp4            up to 3 minutes 

8.2 CSV format rules 

Generate both files from the supplied templates with your solution. Results edited by hand aren't accepted. 

Keep the original column names and row order. Don't add or remove rows. 

Don't change bill_id, question_id or question. 

Save as UTF-8. Quote cells that contain commas, quotes or line breaks, using a CSV library. 

In level1.csv, keep each JSON object on one line and double every quotation mark inside the cell (section 5.6). 

Leave no json or answer cell empty. 

8.3 README.md 

Runtime version, for example "Python 3.12" or "Node.js 22", and dependencies with exact versions (requirements.txt with package==x.y.z, or package.json with package-lock.json). 

Exact commands to start the app. 

Exact commands to run the solution on a folder of bills and generate both CSV files. 

An AI usage section listing the models, APIs and services your solution uses, and the AI tools you used to write the code. Write "none" for any category you didn't use. 

Key design decisions and known limitations. 

8.4 .env.example 

List every environment variable your code reads. Use real non-secret values, such as the model provider and model name, and placeholders for API keys. Never include real keys or your .env file. 

MODEL_PROVIDER=anthropic 
MODEL_NAME=claude-haiku-4-5 
API_KEY=your-api-key-here 

8.4 LLM Trajectory with Prompts 

You will be required to provide the LLM interaction history (trajectory), AI API prompts, and coding agent prompts used during the development of your solution. 

8.6 Demo video 

Up to 3 minutes, with all on-screen content readable. Audio isn't required. Show: 

Starting the app. 

Uploading a bill, with the image visible. 

The extracted Level 1 details for that bill. 

Answers to a few questions about the same bill. 

Generating level1.csv and level2.csv for the test bills. 

Add it to demo/, or link it in your README if it's too large. 

9. How you'll be assessed 

We assess what your solution produces, how it's built, and how well you used AI to build it. 

Area 

What we look at 

Extraction accuracy 

Correct Level 1 fields across the test bills. Missing fields and invented values count against you. 

Answer quality 

Correct, specific Level 2 answers grounded in the bill, with accurate numbers and clear statements when information isn't available. 

The app 

A working, usable app that covers the required flow in section 7. 

Engineering quality 

Clean, well-organized code that handles errors gracefully. 

AI design 

Thoughtful, reliable use of AI, with the model used where it adds the most value. 

Completeness and reproducibility 

Someone else can set it up and run it from your README. 

A demo video is optional, but it helps us see your app working. 

9.1 Final checklist 

☐ Both CSV files were generated by your solution, are valid, and have no empty json or answer cells. 

☐ level1.csv has 10 rows and level2.csv has 120 rows, in the original order. 

☐ The app starts from your README commands and covers the required flow. 

☐ The README has setup commands, run commands and the AI usage section. 

☐ .env.example is included. No real API keys, secrets or .env files are. 

☐ LLM interaction history (trajectory), AI API prompts, and coding agent prompts 

☐ Your GitHub repo is accessible, or you've opened your ZIP and checked its folders. 

☐ If included, the demo plays correctly and is 3 minutes or shorter. 

☐ Submitted before Sunday 11:59 PM PKT. 