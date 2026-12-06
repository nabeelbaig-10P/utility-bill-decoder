# Demo script (2:45)

Setup: zoom the browser to 125% so text stays readable. Have a test bill image ready.

Start the app:

```
cd source && .venv/bin/streamlit run app/streamlit_app.py
```

| Time | Shot | Say / show |
|---|---|---|
| 0:00-0:15 | Terminal, then browser | Run the command above. The app opens on the home page. One line on what it does: explains any utility bill in plain words. |
| 0:15-0:35 | Upload page | Upload a test bill (or pick the sample bill). Show the bill image preview. |
| 0:35-0:50 | Reading progress | Show the friendly progress while the bill is read. |
| 0:50-1:20 | Results | Hero summary (amount due, due date). Summary tiles. Charges list: hover or tap the tooltips. Point out the warning badge on any value that is uncertain. |
| 1:20-2:00 | Questions | Tap 2 suggested question pills and read the answers. Type 1 own question. Open "How we worked this out" and show the steps and estimate labels. |
| 2:00-2:20 | Language and mobile | Switch the language to Urdu. Resize the window (or use device mode) to phone width, 390 px. Show the layout still works. |
| 2:20-2:45 | Create Result Files | Open the Create Result Files page. Generate both CSVs. Show the checker ticks passing for level1.csv and level2.csv. Close with the output folder. |
