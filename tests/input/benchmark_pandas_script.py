"""Count the fruit sold at a market stand, like a short data analysis script."""

import numpy as np
import pandas as pd

sales = pd.DataFrame(
    {
        "fruit": ["apple", "banana", "cherry", "apple", "banana"],
        "baskets": [3, 5, 2, 4, 1],
        "price": np.array([1.5, 0.5, 3.0, 1.5, 0.5]),
    }
)
sales["total"] = sales["baskets"] * sales["price"]
by_fruit = sales.groupby("fruit").agg(
    baskets=("baskets", "sum"), total=("total", "sum")
)
best = by_fruit.sort_values("total", ascending=False).head(2)
weights = np.random.default_rng(seed=7).normal(loc=150, scale=20, size=len(sales))
sales = sales.assign(weight=weights).merge(by_fruit, on="fruit", suffixes=("", "_all"))
sales.loc[sales["weight"] > 150, "heavy"] = True
print(best.to_string())
print(sales.describe())
print(np.mean(weights))
print(sales.pivot_table(index="fruit", values="total"))
