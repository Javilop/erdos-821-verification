"""Write a provenance record for the 821 transfer and check its source identifiers."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess as sp

root = Path(__file__).resolve().parents[1]
folder = root / 'bundle'
notices = folder / 'notices821'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('stage', choices=['audit', 'produce', 'receive'])
parser.add_argument('--packet-dir', type=Path)
parser.add_argument('--run')
args = parser.parse_args()


def demand(ok, why):
    if not ok:
        raise ValueError(why)


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


record = json.loads((notices/'manifest.template.json').read_bytes())
review = record['review']
receiver = record['receiver']
for base, files in ((notices, record['companion_sha256']), (root, review['file_sha256'])):
    for name, h in files.items():
        demand(digest(base/name) == h, name)
for name, key in [(receiver['target_file'], 'target'), ('Check.lean', 'checker'),
                  ('Pack.lean', 'exporter'), ('replay.py', 'driver')]:
    demand(digest(folder/name) == receiver[key+'_sha256'], name)
print('Checked the source, checker, statement and attribution digests.')
if args.stage == 'audit':
    raise SystemExit(0)

rev = sp.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
demand(re.fullmatch('[a-f0-9]{40}', rev), 'revision')
demand(re.fullmatch('[0-9]+', args.run), 'workflow run')
packet_dir = args.packet_dir.resolve(strict=True)
packet = packet_dir/'821.lpr'
demand(packet.is_file() and not packet.is_symlink() and 0 < packet.stat().st_size <= 2**31,
       'packet size or type')
record['packet'].update(bytes=packet.stat().st_size, sha256=digest(packet))
record['description'] = ('Derived representation of proof terms for six statements from the '
                         'Erdos 821 source build. Read PROVENANCE.md for attribution and limits.')
review['original_submission_commit'] = review['commit']
review['commit'] = rev
review['source_build_record'] = review['repository'] + '/actions/runs/' + args.run
review['review_additions_license'] = ('No additional license granted here. The cited third-party '
                                      'notices apply to their respective materials.')
receiver['repository'] = review['repository']
receiver['commit'] = rev
receiver['target_file'] = 'bundle/' + receiver['target_file']
manifest = packet_dir/'manifest.json'
if args.stage == 'produce':
    for name in record['companion_sha256']:
        shutil.copyfile(notices/name, packet_dir/name)
    shutil.copyfile(notices/'manifest.template.json', packet_dir/'manifest.template.json')
    receiver['status'] = 'Awaiting the independent job'
else:
    receiver['status'] = 'Awaiting the independent job'
    demand(json.loads(manifest.read_bytes()) == record, 'different producer description')
    for name, h in record['companion_sha256'].items():
        demand(digest(packet_dir/name) == h, name)
    log = packet_dir/'receiver.txt'
    demand(log.read_text().splitlines()[-1].startswith('PASS 821 6 target(s),'), 'receiver output')
    receiver['log_sha256'] = digest(log)
    receiver['status'] = 'All six checks passed on the separate runner'
manifest.write_text(json.dumps(record, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
print(record['packet'], receiver['status'])
