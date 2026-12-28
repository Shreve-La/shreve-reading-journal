"""Generate the Markdown to paste in Micro.blog's page editor."""
from pathlib import Path
root = Path(__file__).resolve().parent
first_year, last_year = 2025, 2100
groups = '\n\n'.join(
    f'<div data-rj-year="{year}">\n\n{{{{< bookgoals {year} >}}}}\n\n</div>'
    for year in range(first_year, last_year + 1)
)
annual = '<template id="rj-years">\n\n' + groups + '\n\n</template>'
template = (root / 'page.template.md').read_text()
assert template.count('<!-- ANNUAL_SHORTCODES -->') == 1
(root / 'books-i-read.md').write_text(template.replace('<!-- ANNUAL_SHORTCODES -->', annual))
