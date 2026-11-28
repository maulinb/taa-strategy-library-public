# EWMAC forecast scalars — "table 49 of the book"

Captured 2026-11-24. Source: Carver's own example code,
`common.py` in https://github.com/robcarver17/systematictradingexamples
(mirrored in several forks; retrieved via search snippet of
raw.githubusercontent.com/valeman/systematictradingexamples/master/common.py):

```python
def ewmac_forecast_scalar(Lfast, Lslow):
    """
    Function to return the forecast scalar (table 49 of the book)
    Only defined for certain values
    """
    fsdict = dict(l2_8=10.6, l4_16=7.5, l8_32=5.3,
                  l16_64=3.75, l32_128=2.65, l64_256=1.87)
```

Identical values appear in the pysystemtrade chapter-15 config
(see `futures_chapter15_config.yaml` in this folder).

Carver, blog June 2025 ("Calculating not measuring forecast scalars
for EWMAC"): the scalars follow a square-root-of-time rule — each
doubling of the (N, 4N) horizon divides the scalar by √2 — because
the EWMAC signal is normalised by the daily standard deviation of
returns. His analytically derived seed values differ slightly from
the measured book table; the build uses the book table above, as
published in both of his codebases.
