"""Apply the small location-card spacing change to the pinned 1.1.45 source."""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
source = path.read_text()
replacements = [
    (
        'import androidx.compose.foundation.layout.height\n',
        'import androidx.compose.foundation.layout.height\nimport androidx.compose.foundation.layout.heightIn\n',
    ),
    (
        '            .padding(horizontal = 12.dp, vertical = 12.dp),\n',
        '            .heightIn(min = 48.dp)\n            .padding(horizontal = 12.dp, vertical = 9.dp),\n',
    ),
    (
        '            .padding(horizontal = 10.dp, vertical = 10.dp),\n',
        '            .heightIn(min = 48.dp)\n            .padding(horizontal = 10.dp, vertical = 7.dp),\n',
    ),
]
for old, new in replacements:
    if source.count(old) != 1:
        raise SystemExit(f'Expected one source match for {old!r}, found {source.count(old)}')
    source = source.replace(old, new, 1)
path.write_text(source)
print('Applied: location and autopilot vertical padding -3 dp per side; minimum touch height 48 dp.')
