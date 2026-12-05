"""Summarize daily sensor readings, like a short data analysis script."""

import numpy as np
import pandas as pd

readings = pd.DataFrame(
    {
        "sensor": ["north", "south", "east", "north", "south"],
        "samples": [3, 5, 2, 4, 1],
        "value": np.array([1.5, 0.5, 3.0, 1.5, 0.5]),
    }
)
readings["weighted"] = readings["samples"] * readings["value"]
by_sensor = readings.groupby("sensor").agg(
    samples=("samples", "sum"), weighted=("weighted", "sum")
)
top = by_sensor.sort_values("weighted", ascending=False).head(2)
noise = np.random.default_rng(seed=7).normal(loc=0, scale=0.1, size=len(readings))
readings = readings.assign(noise=noise).merge(
    by_sensor, on="sensor", suffixes=("", "_total")
)
readings.loc[readings["noise"] > 0, "outlier"] = True
print(top.to_string())
print(readings.describe())
print(np.mean(noise))
print(readings.pivot_table(index="sensor", values="weighted"))
