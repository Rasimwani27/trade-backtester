# Trade Backtester

**A Windows desktop app that turns a CSV of trades into a performance report:** P&L, win rate, expectancy, risk-reward, max drawdown, an equity curve and a per-trade chart.

Python · pandas · matplotlib · PySimpleGUI · PyInstaller

## Features

- **Flexible import.** Load any CSV of trades. If your column names differ, a mapping dialog lets you match them.
- **Per-trade metrics.** P&L after fees for longs and shorts, risk amount from the stop-loss, and risk-reward.
- **Summary statistics.** Total P&L, win rate, average win and loss, expectancy and max drawdown.
- **Charts.** An equity curve and a bar chart of P&L per trade, drawn inside the app.
- **Filter and export.** Filter by asset, export results to CSV and save charts as PNG.

## Run

```bash
pip install -r requirements.txt
python backtester.py
```

Then click **Load CSV** and pick `sample_trades.csv` to see it working. The sample holds 10 made-up trades for demonstration.

## CSV format

| Column | Required | Example |
| --- | --- | --- |
| `Direction` | yes | `long` / `short` |
| `Size` | yes | `0.05` |
| `EntryPrice` | yes | `94120` |
| `ExitPrice` | yes | `95480` |
| `DateTime`, `Asset`, `StopLoss`, `TakeProfit`, `Fees` | optional | |

## Build a single .exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole backtester.py
```

The app is in `dist/backtester.exe`.

> PySimpleGUI 5 needs a free hobbyist licence key on first launch. The open-source fork [FreeSimpleGUI](https://github.com/spyoungtech/FreeSimpleGUI) works as a drop-in replacement: `pip install FreeSimpleGUI` and change the import to `import FreeSimpleGUI as sg`.

---

Built by [Rassim Muzaffar](https://rassim-muzaffar.vercel.app).
