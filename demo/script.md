# Demo video script: "Bill Helper"

**Length: about 2 minutes 50 seconds (the limit is 3 minutes).**
**Language: very simple English. Short sentences. Talk slowly.**
Audio is optional. If you do not want to talk, just show the screen and keep the on-screen text readable.

---

## Before you start recording (5 minutes)

1. Open a terminal and start the app (see `source/HOW_TO_RUN.md`):
   - Mac / Linux: `cd source` then `.venv/bin/streamlit run app/streamlit_app.py`
   - Windows: `cd source` then `.venv\Scripts\streamlit run app\streamlit_app.py`
2. The app opens in your browser at `http://localhost:8501`.
3. **Zoom the browser to 125%** (press `Ctrl` and `+`). This keeps text easy to read in the video.
4. Have one bill photo ready on your desktop. You can use `source/samples/KESC_0008.png`.
5. Close other tabs and chat windows. Turn off notifications.
6. Start your screen recorder. Record in 1080p.

> Tip: do one practice run first. The first time a **new** bill is read, it takes about 20 to 60 seconds. The three sample bills are instant.

---

## What this app does (say this in your head, so you stay clear)

- You give it a photo of an electricity bill.
- It reads the bill for you. Two different AI readers read it, to be safe.
- It shows how much to pay and by when.
- It explains each charge in simple words.
- You can ask questions, like "How much tax am I paying?"
- It works in English and in Urdu. It works on a phone.

---

## Scene 1: Say hello and open the app (0:00 to 0:15)

**Show:** The home page. You see the big title "Understand your electricity bill in plain words."

**Say:**
> "Hello. This is Bill Helper. It helps normal people understand their electricity bill.
> It works for K-Electric, LESCO and IESCO bills."

**Point at:** the title, the line "Works with K-Electric, LESCO and IESCO bills", and the small privacy line at the bottom ("We don't keep names or account numbers").

---

## Scene 2: Add a bill (0:15 to 0:35)

**Show:** The card "Add your bill photo".

**Say:**
> "To start, I add a photo of my bill. I can upload a photo from my phone or computer.
> There is also a switch to use my camera.
> If I do not have a bill, I can tap a sample."

**Do:**
1. Point at the **Upload** button. Say: "Upload a photo here."
2. Point at the switch **Use my camera instead**. Say: "Or use the camera."
3. Open **Tips for a clear photo**. Say: "Here are three tips: put the bill flat, use bright light, and show all four corners."
4. Now **upload your bill** (or tap **Try a K-Electric sample**). The bill picture shows small on the screen.

**Say:**
> "I can see my bill picture here. Tap it, and it opens bigger."

(Tap **See larger** for one second, then close it.)

---

## Scene 3: The app reads the bill (0:35 to 0:45)

**Show:** The progress box with moving steps.

**Say:**
> "Now the app reads my bill. You can see the steps: opening the photo, reading the bill,
> and checking the numbers with a second reader. A message says when it is done."

---

## Scene 4: The most important thing, "Pay how much and by when" (0:45 to 1:05)

**Show:** The big card at the top, like "Pay Rs 3,430 by 21 Apr 2026".

**Say:**
> "The first thing I see is the money. Pay this amount, by this date.
> Below it, I see the amount if I pay late, and how much extra that is."

**Point at** the four small boxes. Say:
> "Here are four simple numbers: the units I used, this month's bill,
> the old unpaid amount, and the tax."

**Do:** Hover your mouse over one small question-mark icon (the tooltip).

**Say:**
> "If I do not understand a word, I tap the question mark. It explains in simple words."

**Point at** the green box "We read your bill twice with two different AI readers".

**Say:**
> "This green box means two AI readers read the bill and agreed on the numbers.
> If they ever disagree, the app shows a warning that says 'Please check'."

---

## Scene 5: The details (1:05 to 1:30)

**Do:** Scroll down slowly.

**Show and say each one, one sentence only:**

1. **Checks we ran** (open it): "These are the math checks the app did, in plain words."
2. **Meter readings**: "Last reading, this reading, and the units I used. A tick means it matches the bill."
3. **What you're paying for** (the colour bar): "This bar shows how my money is split: electricity, other charges and taxes."
4. **Charges** list: "Every charge on the bill is here, with its normal name."
   - **Tap one small ⓘ button.** Say: "This button explains what the charge means. For example, FCA means fuel price adjustment."
5. **Taxes and duties** list: "Taxes are in their own list, with the total at the bottom."
6. **Show all details** (open it): "Here are all the details. I can also download them."
7. **Your use over time** (bar chart): "This chart shows my units for every month. The green bar is this month. The dotted line is my average."

---

## Scene 6: Ask a question (1:30 to 2:00)

**Show:** The section "Ask about your bill".

**Say:**
> "Now I can ask questions about my bill. I can tap a question, or type my own."

**Do:**
1. Tap **How much tax am I paying?** Wait for the answer. Read the first line aloud.
2. Tap **What if I pay late?** Say: "It tells me what I pay if I am late."
3. Open **How we worked this out** under an answer.

**Say:**
> "Under every answer I can see how the app worked it out. It uses only my bill."

4. Click the typing box. Type: **How much will I save if I use 50 fewer units?** Press Enter.

**Say:**
> "I can also type my own question. This answer says 'Estimate'. That means it is a good guess, not a printed number.
> The app always tells me how it calculated the guess."

5. Point at the small line **Based only on this bill**.

**Say:**
> "The answers use only my bill. The app does not guess outside information."

---

## Scene 7: Urdu and phone (2:00 to 2:20)

**Do:**
1. Click **اردو** at the top. The page turns to Urdu and reads right to left.

**Say:**
> "The app also works in Urdu. Everything flips to right-to-left. Answers to questions stay in English."

2. Click **English** to go back.
3. Make the browser narrow like a phone: press `F12`, click the small phone icon (device toolbar), choose width 390.
   (If you do not want to do this, just drag the browser window to be thin.)

**Say:**
> "It also works well on a phone. Everything fits the small screen, and the buttons are big."

(Close the phone view.)

---

## Scene 8: Compare two bills (2:20 to 2:30)

**Do:** Open the menu at the top (**Bill Helper**), click **Compare Bills**.
Choose **K-Electric sample** for Bill A and **LESCO sample** for Bill B.

**Say:**
> "I can compare two bills. It shows what changed: how much more to pay, how many fewer units,
> and the tax difference, with arrows up and down."

---

## Scene 9: Make the result files (2:30 to 2:50)

**Do:** Open the menu **For judges**, click **Create Result Files**.
Leave the three folders as they are. Keep the tick on **Use saved readings**. Click **Create result files**.

**Say:**
> "This page is for the challenge. It reads a whole folder of bills and creates the two result files:
> level1 dot csv, and level2 dot csv."

**Show:** The summary table, then the list of green ticks, then the two **Download** buttons.

**Say:**
> "The green ticks mean the files pass all the checks. I can download both files here."

---

## Scene 10: Say goodbye (2:50 to 2:55)

**Show:** The home page or the **Help** page (menu **Bill Helper** then **Help**).

**Say:**
> "The Help page explains everything in simple words. Thank you for watching."

**Stop recording.**

---

## Quick list of every feature (so you do not forget any)

| Feature | Where you see it | Simple meaning |
|---|---|---|
| Upload a bill | Home page, "Add your bill photo" | Choose a photo from your phone or computer |
| Camera | Switch "Use my camera instead" | Take the photo now |
| Samples | Buttons "Try a ... sample" | Try the app without a bill |
| Photo tips | "Tips for a clear photo" | How to take a good photo |
| Progress steps | While reading | Shows what the app is doing |
| Pay amount and date | Big card at the top | How much to pay and by when |
| Late amount | Under the big card | How much you pay if late |
| Four number boxes | Under the big card | Units, this month's bill, old unpaid amount, tax |
| Question-mark tooltips | Next to the boxes | A simple explanation of each word |
| Two-reader banner | Green box | Two AI readers agreed |
| "Please check" warning | Only when readers disagree | Compare that number with your paper bill |
| Checks we ran | Expander | Math checks in plain words |
| Meter readings | Details section | Last reading, this reading, units |
| Money split bar | "What you're paying for" | Electricity, other charges, taxes |
| Charges and taxes lists | Details section | Every line, with the ⓘ explanation button |
| Show all details and download | Expander | Every detail, saved as a file |
| Usage chart | "Your use over time" | Units for each month, with the average line |
| Suggested questions | "Ask about your bill" | Tap to ask |
| Typing box | Bottom of the page | Ask your own question |
| How we worked this out | Under each answer | The steps behind the answer |
| Estimate badge | On guessed answers | This is a guess, with the method shown |
| Start over | Bottom button | Try another bill |
| Urdu | Top: "اردو" | The page in Urdu, right to left |
| Phone view | Narrow screen | Works on small screens |
| Compare Bills | Menu | Two bills side by side |
| Create Result Files | Menu "For judges" | Makes level1.csv and level2.csv |
| Help | Menu | Questions and answers in simple words |
| Error messages | If a photo is bad or the service is down | A short message and one button to try again |

---

## If something goes wrong while recording

- **The reading takes long (over 1 minute):** just wait, then cut the waiting part when you edit. Or use a sample bill, which is instant.
- **A message says "The reading service is busy":** wait one minute and press **Try again**. (This happens when the AI service is very busy.)
- **A message says "This app isn't fully set up yet":** the key file is missing. See `source/HOW_TO_RUN.md`, step "Add your keys".
- **Text looks small in the video:** zoom the browser more (`Ctrl` and `+`).

## After recording

1. Save the video as `demo/demo.mp4` (up to 3 minutes).
2. Rebuild the submission zip: in the `source` folder, run `.venv/bin/python -m tools.package_submission` (Windows: `.venv\Scripts\python -m tools.package_submission`).
