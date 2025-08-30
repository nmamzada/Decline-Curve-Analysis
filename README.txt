
DCA GUI Tool (Arps Decline Curve Analyzer)

HOW TO USE:
1. Open terminal or IDE with Python GUI support (Tkinter + Matplotlib).
2. Run: python dca_gui.py
3. Load the included sample_data.xlsx or your own file.
4. Use 'Fit Decline Curve' to auto-model, or adjust Qi, Di, b manually.
5. b must be between 0 and 1 (0 = exponential, 1 = harmonic, between = hyperbolic).
6. Use sliders under the plot for interactive zooming.

Dependencies:
- pandas
- numpy
- matplotlib
- scipy
- tkinter (standard with Python)
