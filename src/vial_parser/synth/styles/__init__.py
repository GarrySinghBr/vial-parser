"""Layout styles. Each module exposes STYLE, build(seed) and render(report, path)."""

from . import de_befund, ontario_grid, uk_hospital, us_columns

STYLES = {m.STYLE: m for m in (ontario_grid, us_columns, de_befund, uk_hospital)}
