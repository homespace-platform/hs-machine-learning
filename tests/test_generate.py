import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("gen", Path(__file__).parents[1] / "price/1_prepare_data/generate.py")
gen = importlib.util.module_from_spec(spec); spec.loader.exec_module(gen)


def test_generate_shape_and_zone_order():
    df = gen.generate(total=900, seed=1)
    assert len(df) == 900 and df["id"].is_unique and (df["price"] > 0).all()
    med = df[~df["is_outlier"]].groupby(["category", "zone"])["price"].median()
    for cat in ("ROOM", "APARTMENT", "HOUSE"):
        assert med[cat, "central"] > med[cat, "ring"] > med[cat, "outer"]


def test_generate_is_reproducible():
    assert gen.generate(total=300, seed=7).equals(gen.generate(total=300, seed=7))
