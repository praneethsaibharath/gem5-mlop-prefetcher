#!/usr/bin/env python3
"""Add only kit-owned files plus a marked block in prefetch/SConscript."""
import argparse
from pathlib import Path
import re
import shutil

p = argparse.ArgumentParser()
p.add_argument('gem5', type=Path)
a = p.parse_args()
kit = Path(__file__).resolve().parents[1]
root = a.gem5.expanduser().resolve()
folder = root / 'src/mem/cache/prefetch'
queued = folder / 'queued.hh'
if not queued.is_file():
    p.error('Not a gem5 source root: queued.hh is absent')
text = queued.read_text()
if not re.search(r'calculatePrefetch\s*\([^;]*const CacheAccessor\s*&', text, re.S):
    p.error('Unsupported callback API. This kit targets v24.1.0.3 / the three-argument callback.')
marker = '# BEGIN MLOP_STUDY_KIT'
block = "\n" + marker + "\nSimObject('MLOPPrefetcher.py', sim_objects=['MLOPPrefetcher'])\nSource('mlop.cc')\n# END MLOP_STUDY_KIT\n"
scon = folder / 'SConscript'
scon_text = scon.read_text()
if marker not in scon_text and 'MLOPPrefetcher' in scon_text:
    p.error('Another MLOP registration exists; refusing to mix implementations')
for name in ('mlop_core.hh', 'mlop.hh', 'mlop.cc', 'MLOPPrefetcher.py'):
    target = folder / name
    source = kit / 'src' / name
    if target.exists() and target.read_bytes() != source.read_bytes():
        p.error(f'{target} differs. Preserve/review it before installing this version.')
backup = folder / 'SConscript.before_mlop_kit'
if marker not in scon_text and backup.exists():
    p.error(f'Existing backup {backup}; inspect before retrying')
for name in ('mlop_core.hh', 'mlop.hh', 'mlop.cc', 'MLOPPrefetcher.py'):
    shutil.copy2(kit / 'src' / name, folder / name)
if marker not in scon_text:
    shutil.copy2(scon, backup)
    scon.write_text(scon_text + block)
print(f'Installed in {folder}. Rebuild gem5 next. Re-running with identical files is safe.')
