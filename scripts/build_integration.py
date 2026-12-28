"""Generate Micro.blog page source using the GitHub Pages base URL."""
import argparse
from pathlib import Path
from urllib.parse import urlparse
p=argparse.ArgumentParser()
p.add_argument('base_url',help='HTTPS address of published web directory, without trailing slash')
p.add_argument('--output',type=Path,default=Path('integration.md'))
a=p.parse_args()
base=a.base_url.rstrip('/')
u=urlparse(base)
if u.scheme!='https' or not u.hostname or any(c in base for c in '\"\'<> \n'):raise ValueError('HTTPS base URL required')
groups='\n\n'.join(f'<div data-rj-year="{y}">\n\n{{{{< bookgoals {y} >}}}}\n\n</div>' for y in range(2025,2101))
page=f'''<section id="rj-journal" data-manifest="{base}/reading-data.json" aria-label="Illustrated reading bookshelf" hidden>
  <div class="rj-heading"><div class="rj-year"><label for="rj-year">Reading year</label><select id="rj-year" aria-label="Reading year"></select></div><span id="rj-count" aria-live="polite"></span></div>
  <div id="rj-shelves" class="rj-shelves" role="list"></div>
</section>

<section id="rj-pages" aria-labelledby="rj-pages-title" hidden>
  <h2 id="rj-pages-title">Pages read</h2>
  <div id="rj-page-years" role="list"></div>
</section>

{{{{< bookshelf shelf="finishedreading" variant="grid" >}}}}

<div id="rj-calendar" hidden>

{{{{< bookcalendar view="list" >}}}}

</div>

<template id="rj-years">

{groups}

</template>

<link rel="stylesheet" href="{base}/reading-journal.css">
<script defer src="{base}/reading-journal.js"></script>
'''
a.output.write_text(page)
