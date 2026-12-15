"""
backtester.py

A simple Windows-ready trading backtester GUI written in Python using
PySimpleGUI + matplotlib + pandas.

Features:
- Load a CSV of trades (or paste) containing columns like:
  DateTime, Asset, Direction, Size, EntryPrice, ExitPrice, StopLoss,
  TakeProfit, Fees (Column names are flexible; the app offers a mapping
  dialog if names differ.)
- Calculates per-trade P&L, R:R, risk amount, cumulative P&L, win/loss
  metrics, average gain/loss, win rate, max drawdown, expectancy.
- Displays an equity curve chart and a bar chart of trade P&L.
- Allows filtering by asset (and can be extended to timeframe/tags).
- Export results to CSV and save charts as PNG.

How to run (Windows):
1. Install Python 3.8+
2. pip install pandas matplotlib pysimplegui
3. python backtester.py

Notes:
- If you want an executable (.exe), use pyinstaller:
  pyinstaller --onefile backtester.py
"""

import math
from typing import Dict, Tuple

import pandas as pd
import matplotlib
matplotlib.use("TkAgg")  # Ensure Tk backend for PySimpleGUI
import matplotlib.pyplot as plt
import PySimpleGUI as sg
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# -------------------- Utility functions --------------------

def compute_trade_metrics(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, float]]:
    df = df.copy()

    # Ensure core columns
    required = ["Direction", "Size", "EntryPrice", "ExitPrice"]
    for column_name in required:
        if column_name not in df.columns:
            raise ValueError(f"Missing required column: {column_name}")

    # Normalize direction
    df["Direction"] = df["Direction"].astype(str).str.lower().str.strip()

    def pnl_row(row: pd.Series) -> float:
        try:
            size = float(row["Size"])
            entry_price = float(row["EntryPrice"])
            exit_price = float(row["ExitPrice"])
            fees = float(row.get("Fees", 0) or 0)
        except Exception:
            return float("nan")

        if row["Direction"] in ["short", "s", "-1", "sell"]:
            pnl_value = (entry_price - exit_price) * size - fees
        else:
            pnl_value = (exit_price - entry_price) * size - fees
        return pnl_value

    df["P&L"] = df.apply(pnl_row, axis=1)

    # Risk amount (if StopLoss column exists)
    if "StopLoss" in df.columns:
        def risk_row(row: pd.Series) -> float:
            try:
                size = float(row["Size"])
                entry_price = float(row["EntryPrice"])
                stop_loss = float(row["StopLoss"])
            except Exception:
                return float("nan")
            risk_price = abs(entry_price - stop_loss)
            return risk_price * size

        df["RiskAmount"] = df.apply(risk_row, axis=1)
    else:
        df["RiskAmount"] = float("nan")

    # R:R
    def rr_row(row: pd.Series) -> float:
        risk_amount = row.get("RiskAmount", float("nan"))
        pnl_value = row.get("P&L", float("nan"))
        if pd.isna(risk_amount) or risk_amount == 0:
            return float("nan")
        return pnl_value / risk_amount

    df["R:R"] = df.apply(rr_row, axis=1)

    # Cumulative P&L and equity curve
    df["CumulativeP&L"] = df["P&L"].cumsum()

    # Win/Loss
    df["Win"] = df["P&L"] > 0

    # Basic stats
    total_trades = len(df.dropna(subset=["P&L"]))
    wins = int(df["Win"].sum())
    losses = int(total_trades - wins)
    win_rate = (wins / total_trades * 100.0) if total_trades > 0 else float("nan")
    avg_win = df[df["P&L"] > 0]["P&L"].mean()
    avg_loss = df[df["P&L"] <= 0]["P&L"].mean()
    gross_profit = df[df["P&L"] > 0]["P&L"].sum()
    gross_loss = df[df["P&L"] <= 0]["P&L"].sum()

    # Max drawdown
    equity = df["CumulativeP&L"].fillna(method="ffill").fillna(0)
    rolling_max = equity.cummax()
    drawdown = rolling_max - equity
    max_drawdown = drawdown.max() if len(drawdown) > 0 else 0

    expectancy = (
        (avg_win if not math.isnan(avg_win) else 0) * (win_rate / 100.0)
        + (avg_loss if not math.isnan(avg_loss) else 0) * (1 - win_rate / 100.0)
    )

    stats: Dict[str, float] = {
        "Total Trades": total_trades,
        "Wins": int(wins),
        "Losses": int(losses),
        "Win Rate (%)": round(win_rate, 2) if not math.isnan(win_rate) else float("nan"),
        "Avg Win": round(avg_win, 2) if not math.isnan(avg_win) else float("nan"),
        "Avg Loss": round(avg_loss, 2) if not math.isnan(avg_loss) else float("nan"),
        "Gross Profit": round(gross_profit, 2),
        "Gross Loss": round(gross_loss, 2),
        "Max Drawdown": round(max_drawdown, 2),
        "Expectancy": round(expectancy, 4),
    }

    return df, stats


# -------------------- Matplotlib helper for PySimpleGUI --------------------

def draw_figure(canvas, figure):
    figure_canvas_agg = FigureCanvasTkAgg(figure, canvas)
    figure_canvas_agg.draw()
    figure_canvas_agg.get_tk_widget().pack(side="top", fill="both", expand=1)
    return figure_canvas_agg


def build_window():
    sg.theme("SystemDefault")

    left_col = [
        [sg.Button("Load CSV", key="-LOAD-"), sg.Button("Map Columns", key="-MAP-")],
        [sg.Text("Filter Asset"), sg.Input(key="-FILTER-ASSET-", size=(20, 1)), sg.Button("Apply Filter", key="-APPLY-FILTER-")],
        [sg.Text("Imported file:"), sg.Text("", key="-FILENAME-")],
        [sg.Multiline("", size=(40, 12), key="-PREVIEW-")],
        [sg.Button("Export Results CSV", key="-EXPORT-"), sg.Button("Save Chart PNG", key="-SAVE-CHART-")],
        [sg.Button("Exit")],
    ]

    right_col = [
        [sg.Frame("Statistics", [[sg.Multiline("", size=(40, 8), key="-STATS-")]])],
        [sg.Frame("Charts", [[sg.Canvas(key="-CANVAS-")]])],
    ]

    layout = [[sg.Column(left_col), sg.VSeparator(), sg.Column(right_col)]]
    window = sg.Window("Trading Backtester - Simple", layout, finalize=True, resizable=True)
    return window


def main():
    # Column mapping defaults
    col_map = {
        "DateTime": None,
        "Asset": None,
        "Direction": "Direction",
        "Size": "Size",
        "EntryPrice": "EntryPrice",
        "ExitPrice": "ExitPrice",
        "StopLoss": "StopLoss",
        "TakeProfit": "TakeProfit",
        "Fees": "Fees",
        "Tags": "Tags",
    }

    current_df = None
    filtered_df = None
    fig_agg = None

    window = build_window()

    # -------------------- Event loop --------------------
    while True:
        event, values = window.read()
        if event == sg.WIN_CLOSED or event == "Exit":
            break

        if event == "-LOAD-":
            filename = sg.popup_get_file(
                "Select CSV file", file_types=(("CSV Files", "*.csv"),), no_window=True
            )
            if not filename:
                continue
            window["-FILENAME-"].update(filename)
            try:
                df = pd.read_csv(filename)
            except Exception as e:
                sg.popup_error("Failed to read CSV:", str(e))
                continue

            current_df = df
            preview_text = df.head(20).to_string()
            window["-PREVIEW-"].update(preview_text)

            sg.popup(
                "File loaded. If column names differ from defaults, click Map Columns to adjust."
            )

        if event == "-MAP-":
            if current_df is None:
                sg.popup("Load a CSV first.")
                continue
            cols = list(current_df.columns)
            mapping_layout = []
            for key, value in col_map.items():
                mapping_layout.append(
                    [
                        sg.Text(key),
                        sg.Combo(
                            cols,
                            default_value=value if value in cols else None,
                            key=f"-MAP-{key}-",
                        ),
                    ]
                )
            mapping_layout.append([sg.Button("Save"), sg.Button("Cancel")])
            map_window = sg.Window("Map Columns", mapping_layout, modal=True)
            mevent, mvals = map_window.read()
            if mevent == "Save":
                for key in col_map.keys():
                    selected = mvals.get(f"-MAP-{key}-")
                    if selected:
                        col_map[key] = selected
                sg.popup("Column mapping saved.")
            map_window.close()

        if event == "-APPLY-FILTER-":
            if current_df is None:
                sg.popup("Load a CSV first.")
                continue
            asset = values["-FILTER-ASSET-"].strip()
            df = current_df.copy()
            # Rename mapped columns
            rename_map = {v: k for k, v in col_map.items() if v}
            df = df.rename(columns=rename_map)

            if asset:
                if "Asset" in df.columns:
                    df = df[
                        df["Asset"].astype(str).str.contains(asset, case=False, na=False)
                    ]
                else:
                    sg.popup("No Asset column found after mapping.")
            try:
                processed_df, stats = compute_trade_metrics(df)
            except Exception as e:
                sg.popup_error("Error computing metrics:", str(e))
                continue

            filtered_df = processed_df

            # Update stats box
            stats_lines = "\n".join([f"{k}: {v}" for k, v in stats.items()])
            window["-STATS-"].update(stats_lines)

            # Draw charts
            if fig_agg:
                try:
                    fig_agg.get_tk_widget().destroy()
                except Exception:
                    pass

            fig = plt.figure(figsize=(6, 4))
            ax = fig.add_subplot(211)
            ax.plot(processed_df["CumulativeP&L"].fillna(0).values)
            ax.set_title("Equity Curve (Cumulative P&L)")
            ax.set_ylabel("P&L")

            ax2 = fig.add_subplot(212)
            ax2.bar(range(len(processed_df)), processed_df["P&L"].fillna(0).values)
            ax2.set_title("Per-Trade P&L")
            ax2.set_ylabel("P&L")

            canvas_elem = window["-CANVAS-"]
            canvas = canvas_elem.TKCanvas
            fig_agg = draw_figure(canvas, fig)

        if event == "-EXPORT-":
            if filtered_df is None:
                sg.popup("No results to export. Apply filter / compute first.")
                continue
            out_file = sg.popup_get_file(
                "Save results CSV", save_as=True, file_types=(("CSV", "*.csv"),), no_window=True
            )
            if not out_file:
                continue
            try:
                filtered_df.to_csv(out_file, index=False)
                sg.popup("Exported successfully.")
            except Exception as e:
                sg.popup_error("Failed to save CSV:", str(e))

        if event == "-SAVE-CHART-":
            if fig_agg is None:
                sg.popup("No chart to save. Generate charts first.")
                continue
            out_file = sg.popup_get_file(
                "Save chart PNG", save_as=True, file_types=(("PNG", "*.png"),), no_window=True
            )
            if not out_file:
                continue
            try:
                fig = fig_agg.figure
                fig.savefig(out_file)
                sg.popup("Chart saved.")
            except Exception as e:
                sg.popup_error("Failed to save chart:", str(e))

    window.close()


if __name__ == "__main__":
    main()