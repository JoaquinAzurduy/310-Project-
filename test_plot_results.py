from benchmark import write_csv
from plot_results import METHODS, ms_label, plot, read_rows, size_label, style


def fake_rows(method, build_ms, slope_ms_per_k):
    return [{"method": method, "n_recipes": n, "repeats": 3, "n_queries": 20,
             "build_ms": build_ms * n / 1000, "query_ms": slope_ms_per_k * n / 1000,
             "query_ms_min": 0.9 * slope_ms_per_k * n / 1000,
             "query_ms_max": 1.1 * slope_ms_per_k * n / 1000}
            for n in (10_000, 1_000, 100_000)]  # out of order on purpose


def test_read_rows_groups_and_sorts(tmp_path):
    path = tmp_path / "r.csv"
    write_csv(fake_rows("brute_force", 0, 0.2) + fake_rows("inverted_index", 1, 0.1), path)
    rows = read_rows([path])
    assert set(rows) == {"brute_force", "inverted_index"}
    assert [r["n_recipes"] for r in rows["brute_force"]] == [1_000, 10_000, 100_000]
    assert rows["inverted_index"][0]["query_ms"] == 0.1


def test_plot_writes_png_from_several_csvs(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    write_csv(fake_rows("brute_force", 0, 0.2) + fake_rows("inverted_index", 1, 0.1), a)
    write_csv(fake_rows("lsh", 2, 0.05), b)
    out = tmp_path / "figs" / "combined.png"
    plot([a, b], out, "test")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_colors_follow_the_method():
    assert style("lsh", ["brute_force", "lsh"]) == METHODS["lsh"]
    name, color = style("set_cover", ["brute_force", "set_cover"])
    assert name == "Set cover" and color.startswith("#")


def test_axis_labels():
    assert [size_label(n) for n in (1_000, 200_000, 1_000_000)] == ["1K", "200K", "1M"]
    assert [ms_label(t) for t in (0.1, 10, 2000)] == ["0.1 ms", "10 ms", "2 s"]
