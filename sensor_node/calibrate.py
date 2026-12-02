"""Two-point pH + single-point DO calibration helper.   python -m sensor_node.calibrate
Dip the pH probe in pH 4.00 and pH 7.00 buffers when prompted; DO is calibrated in air-saturated
water at a known temperature (enter the saturation value from a DO table). Writes calibration.json.
Turbidity keeps its default curve; recalibrate against NTU standards if you have them."""
import json

from .pi_node import CAL_PATH, load_cal, median_voltage, open_adc


def ask(msg):
    input(f"\n{msg}  Press Enter when the reading is stable... ")


def main():
    cal, ch = load_cal(), open_adc()
    ask("Place pH probe in pH 4.00 buffer.")
    v4 = median_voltage(ch[0], 40)
    ask("Place pH probe in pH 7.00 buffer.")
    v7 = median_voltage(ch[0], 40)
    slope = (7.00 - 4.00) / (v7 - v4)
    cal["ph"] = {"slope": slope, "intercept": 7.00 - slope * v7}

    ask("Place DO probe in air-saturated water.")
    vdo = median_voltage(ch[2], 40)
    sat = float(input("Saturation DO for this water temperature (mg/L, from a DO table): "))
    cal["do"] = {"slope": sat / vdo, "intercept": 0.0}
    cal.pop("_note", None)
    CAL_PATH.write_text(json.dumps(cal, indent=2))
    print("Saved", CAL_PATH)


if __name__ == "__main__":
    main()
