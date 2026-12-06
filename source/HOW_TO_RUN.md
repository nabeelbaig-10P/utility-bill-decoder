# How to run Bill Helper (simple guide)

This guide is for anyone. You do not need to be a programmer. Follow the steps in order.

Bill Helper reads an electricity bill photo, tells you how much to pay, explains every charge in simple words,
and answers your questions. It also makes the two result files for the challenge.

---

## Quick start (if the app is already set up on your computer)

Open a terminal in the **`source`** folder, then type **one** of these lines and press Enter.

- **Mac or Linux:**
  ```
  .venv/bin/streamlit run app/streamlit_app.py
  ```
- **Windows (PowerShell or Command Prompt):**
  ```
  .venv\Scripts\streamlit run app\streamlit_app.py
  ```

Your web browser opens the app by itself. If it does not, open this address yourself:
**http://localhost:8501**

To stop the app, go back to the terminal and press `Ctrl` and `C`.

---

## Full setup on a new computer

### Step 1. Install Python 3.12
Download Python 3.12 from https://www.python.org/downloads/ and install it.
(On Windows, tick the box "Add Python to PATH" during installation.)

### Step 2. Open a terminal in the `source` folder
- Mac / Linux: open Terminal, then type `cd` and the path to the `source` folder.
- Windows: open the `source` folder in File Explorer, click the address bar, type `cmd`, press Enter.

### Step 3. Make a private Python space and install the parts the app needs
- **Mac or Linux:**
  ```
  python3.12 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt -r requirements-dev.txt
  ```
- **Windows (PowerShell):**
  ```
  py -3.12 -m venv .venv
  .venv\Scripts\Activate.ps1
  pip install -r requirements.txt -r requirements-dev.txt
  ```
  (If PowerShell says scripts are blocked, use Command Prompt and run `.venv\Scripts\activate.bat` instead.)

This can take a few minutes. It is normal.

### Step 4. Add your keys
The app uses two AI services. Each one needs a secret key (like a password).

1. In the `source` folder, make a copy of the file `.env.example` and name the copy `.env`
   - Mac / Linux: `cp .env.example .env`
   - Windows: `copy .env.example .env`
2. Open `.env` in Notepad or any text editor.
3. Replace the words after the equals sign:
   ```
   GOOGLE_API_KEY=paste-your-google-key-here
   ANTHROPIC_API_KEY=paste-your-anthropic-key-here
   ```
   - Google key: get it free at https://aistudio.google.com/apikey
   - Anthropic key: get it at https://console.anthropic.com/
4. Save the file. **Never share the `.env` file with anyone.** It is private.

You can use just one key. The app still works, but two keys are better because two readers check each other.

### Step 5. Check that everything is OK
```
python -m billdecoder.doctor
```
You will see a tick (✓) for each thing that works and a cross (✗) for each problem. A cross comes with a "fix" line
that tells you what to do. (Mac / Linux: use `.venv/bin/python -m billdecoder.doctor` if you did not activate the space.)

### Step 6. Start the app
```
streamlit run app/streamlit_app.py
```
The app opens in your browser at **http://localhost:8501**.

---

## How to use the app (3 easy steps)

1. **Add your bill.** Upload a photo, or tap one of the sample buttons (for example "Try a K-Electric sample").
   The samples work even without any keys.
2. **Read the answer.** The big card shows how much to pay and by when. Scroll down to see every charge, every tax,
   a chart of your units, and the checks the app did.
3. **Ask a question.** Tap a suggested question or type your own, for example
   "How much will I save if I use 50 fewer units?" The app shows how it worked out the answer.

Other things you can do:
- Click **اردو** at the top for Urdu. Click **English** to go back.
- Open the menu at the top and choose **Compare Bills** to compare two bills.
- Open the menu **For judges** and choose **Create Result Files** to make `level1.csv` and `level2.csv`.
- Open **Help** for questions and answers in simple words.
- Tap **Start over with another bill** at the bottom to try a new bill.

Tips for a good photo: put the bill flat, use bright light with no shadow, and show all four corners.

---

## Make the two result files for the challenge

You need the challenge folders next to `source`: `train/`, `test/bills/` and `test/csv/`.

**From the app:** open **For judges → Create Result Files** and press **Create result files**.

**From the terminal** (in the `source` folder):
```
python -m billdecoder.batch --bills ../test/bills --templates ../test/csv --out ../output
python -m billdecoder.check_submission --templates ../test/csv --out ../output
```
The first line makes `output/level1.csv` and `output/level2.csv`. The second line checks them. You should see
`PASS: 17/17 checks passed`.

The app remembers earlier readings (the "cache"), so the results are exactly the same every time and no key is needed
for the challenge bills. To read every bill fresh, add `--no-cache` to the first line (this needs your keys and takes longer).

---

## Run the tests (optional)
```
python -m pytest -q
```
All tests run offline. They do not use the internet or your keys.

## Other useful commands
| What | Command (from the `source` folder) |
|---|---|
| Read one bill and print the details | `python -m billdecoder.read_one ../train/bills/KESC_0008.png` |
| Ask one question about one bill | `python -m billdecoder.ask ../train/bills/KESC_0008.png "How much of my bill is taxes?"` |
| Measure accuracy on the training bills | `python -m eval.run_eval --split train` |
| Take screenshots of the app (needs Playwright) | `python tests/ui_screenshots.py` |
| Check every app feature in a real browser (needs Playwright) | `python tests/ui_full_check.py` |
| Make the submission zip | `python -m tools.package_submission` |

---

## Problems and fixes

| What you see | What it means | What to do |
|---|---|---|
| "This app isn't fully set up yet" | No key was found | Do Step 4. Make sure the file is named `.env` (not `.env.txt`) and is inside the `source` folder. Run the doctor command. |
| "The reading service is busy" or "We couldn't reach the reading service" | The AI service is very busy, or you hit the free limit | Wait one minute and press **Try again**. Bills you already read are saved and open instantly. |
| Doctor shows a ✗ for a Google model with the word "429" or "quota" | Your free Google limit is used up for now | The app still works with the other reader. Wait and try later, or use a paid key. |
| "We couldn't open this file" | The file is not a photo | Upload a JPG, PNG or HEIC photo. |
| "This photo is too small or blurry" | The photo is too small to read | Take the photo again in bright light and hold the phone steady. |
| "This doesn't look like an electricity bill" | The photo is not a K-Electric, LESCO or IESCO bill | Check the photo. |
| A detail says "Please check" | The two readers saw different numbers | Compare that number with your paper bill. |
| A detail says "Not shown on bill" | The bill leaves it blank, hides it, or it is not readable | This is normal. The app does not guess. |
| `streamlit` is not found | The Python space is not active | Use the full command from Quick start (it starts with `.venv`), or activate the space (Step 3). |
| The browser shows nothing at localhost:8501 | The app is not running | Look at the terminal for errors. Start the app again. |
| Port 8501 is busy | Another app uses that port | Run `streamlit run app/streamlit_app.py --server.port 8502` and open http://localhost:8502 |

---

## Your privacy
Your bill photo is sent to AI services (Google and Anthropic) to be read. The app never asks for names,
addresses or account numbers, and it does not show them in answers. Keep your `.env` file private.
