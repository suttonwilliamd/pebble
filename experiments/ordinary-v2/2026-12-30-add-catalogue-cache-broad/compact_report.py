#!/usr/bin/env python3
"""Losslessly remove identical audit maps repeated in every matched synthetic row."""
import argparse, hashlib, json, pathlib
P=pathlib.Path
COMMON=('batch','staged_audit','commit_audit','stage_physical','committed_physical','commit_id')
def pack(raw):
    d=json.loads(raw); sample=d['rows'][0]['pair']['base']
    common={k:sample[k] for k in COMMON}
    for row in d['rows']:
        for pair in row['pair'].values():
            for k in COMMON:
                assert json.dumps(pair.pop(k))==json.dumps(common[k])
    return {'original_sha256':hashlib.sha256(raw).hexdigest(),
            'common_pair_fields':common,'report':d}
def unpack(d):
    common=d['common_pair_fields']; report=d['report']
    for row in report['rows']:
        for name, pair in row['pair'].items():
            row['pair'][name]={'measurement':pair['measurement'],**common,'io':pair['io']}
    raw=(json.dumps(report,indent=2)+'\n').encode()
    assert hashlib.sha256(raw).hexdigest()==d['original_sha256']
    return raw
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('operation',choices=['pack','unpack']);p.add_argument('source',type=P);p.add_argument('destination',type=P);a=p.parse_args()
    if a.operation=='pack':
        raw=a.source.read_bytes();d=pack(raw)
        assert unpack(json.loads(json.dumps(d)))==raw
        a.destination.write_text(json.dumps(d,separators=(',',':'))+'\n')
    else:
        a.destination.write_bytes(unpack(json.loads(a.source.read_bytes())))
