from pathlib import Path
import json
import pandas as pd

out = Path("outputs")
out.mkdir(exist_ok=True)


def save(name, data):
    (out / (name + ".json")).write_text(
        json.dumps(data, indent=2, default=lambda x: x.item()) + "\n"
    )


def table(name, cols, rows):
    df = pd.DataFrame(rows, columns=cols.split())
    df.to_csv(out / (name + ".csv"), index=False)
    return df
