
import tkinter as tk
from tkinter import filedialog, messagebox
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.widgets import RangeSlider
from scipy.optimize import curve_fit
import numpy as np

# Arps models
def arps_exponential(t, qi, di):
    return qi * np.exp(-di * t)

def arps_harmonic(t, qi, di):
    return qi / (1 + di * t)

def arps_hyperbolic(t, qi, di, b):
    return qi / (1 + b * di * t)**(1 / b)

class DCAGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("DCA Forecast Tool")
        self.root.geometry("520x700")
        self.df = None

        tk.Button(root, text="Load Production File", command=self.load_file).pack(pady=5)
        tk.Button(root, text="Fit Decline Curve (Auto Detect)", command=self.fit_decline_model).pack(pady=5)
        tk.Button(root, text="Plot Rate vs Cumulative", command=self.plot_rate_cumulative).pack(pady=5)

        tk.Label(root, text="Manual Parameter Adjustment").pack(pady=10)
        self.qi_var = tk.DoubleVar(value=0)
        self.di_var = tk.DoubleVar(value=0)
        self.b_var = tk.DoubleVar(value=1)
        for label, var in [("Qi", self.qi_var), ("Di", self.di_var), ("b", self.b_var)]:
            tk.Label(root, text=f"{label}").pack()
            tk.Entry(root, textvariable=var).pack()

        tk.Button(root, text="Plot with Manual Values", command=self.plot_manual_curve).pack(pady=10)

        self.yscale = tk.StringVar(value="linear")  # Force linear

    def load_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv"), ("Excel Files", "*.xlsx")])
        if not file_path:
            return
        try:
            if file_path.endswith('.csv'):
                self.df = pd.read_csv(file_path)
            else:
                self.df = pd.read_excel(file_path)
            self.df['Date'] = pd.to_datetime(self.df['Date'])
            self.df['Time'] = (self.df['Date'] - self.df['Date'].min()).dt.days / 30
            messagebox.showinfo("Data Loaded", f"{file_path} loaded successfully!")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load file:\n{str(e)}")

    def fit_decline_model(self):
        if self.df is None:
            messagebox.showerror("No Data", "Please load a file first.")
            return
        try:
            t = self.df['Time'].values
            q = self.df['Rate_bbl_per_day'].values
            t_forecast = np.linspace(0, max(t) + 24, 100)

            popt, _ = curve_fit(arps_hyperbolic, t, q, bounds=(0, [1e5, 1, 1]))
            qi, di, b = popt
            self.qi_var.set(qi)
            self.di_var.set(di)
            self.b_var.set(b)

            if b == 0:
                decline_type = "Exponential"
                q_forecast = arps_exponential(t_forecast, qi, di)
            elif b == 1:
                decline_type = "Harmonic"
                q_forecast = arps_harmonic(t_forecast, qi, di)
            else:
                decline_type = "Hyperbolic"
                q_forecast = arps_hyperbolic(t_forecast, qi, di, b)

            self.plot_with_error_bands(t, q, t_forecast, q_forecast, f"Fitted ({decline_type})", "red")
        except Exception as e:
            messagebox.showerror("Fit Error", f"Model fitting failed:\n{str(e)}")

    def plot_manual_curve(self):
        try:
            if self.df is None:
                raise ValueError("No production data loaded.")

            t_actual = self.df['Time'].values
            q_actual = self.df['Rate_bbl_per_day'].values
            t = np.linspace(0, 120, 100)

            qi = self.qi_var.get()
            di = self.di_var.get()
            b = self.b_var.get()

            if b < 0 or b > 1:
                messagebox.showwarning("Invalid b value", "b must be between 0 and 1.\n0 = Exponential\n1 = Harmonic\n0 < b < 1 = Hyperbolic")
                return

            if b == 0:
                q_forecast = arps_exponential(t, qi, di)
                decline_type = "Exponential"
            elif b == 1:
                q_forecast = arps_harmonic(t, qi, di)
                decline_type = "Harmonic"
            else:
                q_forecast = arps_hyperbolic(t, qi, di, b)
                decline_type = "Hyperbolic"

            self.plot_with_error_bands(t_actual, q_actual, t, q_forecast, f"Manual {decline_type}", "green")
        except Exception as e:
            messagebox.showerror("Manual Plot Error", f"Could not plot manually:\n{str(e)}")

    def plot_with_error_bands(self, t_actual, q_actual, t_forecast, q_forecast, label, color, error_pct=0.1):
        fig, ax = plt.subplots()
        plt.subplots_adjust(bottom=0.3)

        ax.scatter(t_actual, q_actual, label="Actual", color='blue')

        q_forecast = np.array(q_forecast)
        lower = q_forecast * (1 - error_pct)
        upper = q_forecast * (1 + error_pct)

        ax.fill_between(t_forecast, lower, upper, color=color, alpha=0.2, label=f"{label} ±{int(error_pct * 100)}%")
        ax.plot(t_forecast, q_forecast, color=color, label=label)

        ax.text(0.02, 0.02, f"±{int(error_pct * 100)}% error", transform=ax.transAxes, fontsize=10, color='gray',
                verticalalignment='bottom', horizontalalignment='left')

        ax.set_xlabel("Time (months)")
        ax.set_ylabel("Rate (bbl/day)")
        ax.set_title(f"Rate vs Time - {label}")
        ax.grid()
        ax.legend()
        ax.set_yscale("linear")  # Force linear

        ax.set_xlim(0, max(t_forecast))
        ax.set_ylim(0, max(max(q_actual), max(q_forecast)) * 1.1)

        ax_time = plt.axes([0.2, 0.2, 0.65, 0.03])
        ax_rate = plt.axes([0.2, 0.15, 0.65, 0.03])

        time_slider = RangeSlider(ax_time, "Time (Months)", 0, max(t_forecast), valinit=(0, max(t_forecast)))
        rate_slider = RangeSlider(ax_rate, "Rate", 0, max(max(q_actual), max(q_forecast)) * 1.1,
                                  valinit=(0, max(max(q_actual), max(q_forecast)) * 1.1))

        def update(val):
            t_min, t_max = time_slider.val
            r_min, r_max = rate_slider.val
            ax.set_xlim(t_min, t_max)
            ax.set_ylim(r_min, r_max)
            fig.canvas.draw_idle()

        time_slider.on_changed(update)
        rate_slider.on_changed(update)

        tick_locs = np.arange(0, max(t_forecast) + 1, 6)
        ax.set_xticks(tick_locs)
        ax.set_xticklabels([str(int(x)) for x in tick_locs])

        plt.show()

    def plot_rate_cumulative(self):
        if self.df is None:
            messagebox.showerror("No Data", "Please load a file first.")
            return
        try:
            q = self.df['Rate_bbl_per_day'].values
            Np = self.df['Cumulative_bbl'].values
            plt.figure()
            plt.plot(Np, q, 'o-')
            plt.xlabel("Cumulative Production (Np)")
            plt.ylabel("Rate (bbl/day)")
            plt.title("Rate vs Cumulative Production")
            plt.grid()
            plt.show()
        except Exception as e:
            messagebox.showerror("Plot Error", f"Could not generate plot:\n{str(e)}")

if __name__ == "__main__":
    root = tk.Tk()
    app = DCAGUI(root)
    root.mainloop()
