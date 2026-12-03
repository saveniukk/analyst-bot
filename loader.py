import pandas as pd

ENCODINGS = ["utf-8-sig", "cp1251"]

def load_csv(path):
    """Читає CSV, самостійно визначаючи кодування та роздільник (, ; або табуляція)."""
    for encoding in ENCODINGS:
        try:
            return pd.read_csv(
                path,
                sep=None, engine="python",
                encoding=encoding,
                dtype=str,
                keep_default_na=False,
                na_values=[""],
            )
        except UnicodeDecodeError:
            pass  # це кодування не підійшло, пробуємо наступне

    raise ValueError(f"Не вдалося визначити кодування файлу {path}")