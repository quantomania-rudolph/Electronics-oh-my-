"""B1 registry-contract fixtures; synthetic review attestations, real source rows.

The documents were read in the staged PDFs and their SHA-256 hashes independently
recomputed. The role names, scenarios, reviewer IDs and admission records below
are *test data*, not real approvals or a claim of electrical design qualification.
"""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json

DOCUMENTS = {
    'drv8876': ('DRV8876', 'DRV8876PWPR', 'SLVSDS7B',
                '0e7682bd43a3366f7de81c7bec3e1ce719d88e2fd9b6396997873fd25ecb591a'),
    'tps54302': ('TPS54302', 'TPS54302DDCR', 'SLVSDG6C',
                 'd81679ba6ba0a366e372ff8184c4e4b6c20383bdad41c90d636b75d097ae51b8'),
    'ads1115': ('ADS1115', 'ADS1115IDGSR', 'SBAS444E',
                'eefff4d412ce2dcd7e659f47238edc9b2fa02e5971f2625af730502033701834'),
}
# Source: exact document printed pages and section rows. These are separate
# component ratings, never claims that the illustrative system is physically safe.
SOURCE_ROWS = {
    'motor.vm': ('drv8876', 'VM', '4.5', '37', 'V', 'recommended',
                 '§6.3 p4 VM row', 'Recommended operating temperature range; bare IC.'),
    'motor.peak': ('drv8876', 'IOUT_peak', '0', '3.5', 'A', 'recommended',
                   '§6.3 p4 IOUT row note 1', 'Peak output only; thermal/power limits apply.'),
    'power.vin': ('tps54302', 'VIN', '4.5', '28', 'V', 'recommended',
                  '§5.3 p4 VIN row', 'Recommended operating conditions; bare IC.'),
    'power.abs': ('tps54302', 'VIN', '-0.3', '30', 'V', 'absolute_maximum',
                  '§5.1 p4 VIN row', 'Stress rating only; not functional operation.'),
    'embedded.vdd': ('ads1115', 'VDD', '2', '5.5', 'V', 'recommended',
                     '§5.3 p4 Power supply row', 'Supply VDD to GND; not input-pin rating.'),
}

def empty():
    return dict(schema_version=1, quantities={}, documents={}, facts={}, components={},
                requirements={}, scenarios={}, definitions={}, information_requests={})

def q(unit='V', lo='0', hi='0', kind='absolute', *, key='q', source=None, original=None):
    source = source or dict(type='assumption', id='assume.'+key, rationale='Illustrative fixture.')
    d = dict(unit=unit, lower=lo, upper=hi, kind=kind, source=source)
    if lo is not None and hi is not None and Decimal(lo) != Decimal(hi):
        d['uncertainty'] = dict(symbol='symbol.'+key, realization='real.'+key,
                                basis='Independent fixture envelope.')
    if original is not None:
        d['original'] = original
    return d

def _number_key(value):
    # Independent implementation of canonical decimal normalization.
    decimal = Decimal(value)
    rendered = format(decimal, 'f')
    return (rendered.rstrip('0').rstrip('.') if '.' in rendered else rendered) if decimal else '0'

def _canonical(obj, quantity=False):
    if isinstance(obj, dict):
        return {name: (_number_key(item) if quantity and name in ('lower','upper') and item is not None
                       else _canonical(item, quantity and name == 'original'))
                for name,item in obj.items()}
    if isinstance(obj, list):
        return sorted(obj)
    return obj

def _digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                             separators=(',',':')).encode('utf-8')).hexdigest()

def independent_assertion(data, fact_id):
    fact = data['facts'][fact_id]
    context = {}
    for scenario_id in fact['scenario_ids']:
        scenario = data['scenarios'][scenario_id]
        conditions = {}
        for cid in scenario['condition_ids']:
            value = data['quantities'][cid]
            provenance = None
            source = value['source']
            if source['type'] == 'fact':
                evidence = data['facts'][source['id']]
                provenance = {'fact':_canonical({k:v for k,v in evidence.items() if k!='admission'}),
                              'document':_canonical(data['documents'][evidence['document_id']])}
            elif source['type'] == 'model':
                provenance = _canonical(data['documents'][source['id']])
            elif source['type'] == 'request':
                provenance = _canonical(data['information_requests'][source['id']])
            conditions[cid] = {'quantity':_canonical(value, True),'provenance':provenance}
        context[scenario_id] = {'scenario':_canonical(scenario),'conditions':conditions}
    return _digest({'domain':'ev1-registry-assertion-v1',
                    'fact_id':fact_id,
                    'assertion':_canonical({k:v for k,v in fact.items() if k!='admission'}),
                    'quantity':_canonical(data['quantities'][fact['quantity_id']], True),
                    'document':_canonical(data['documents'][fact['document_id']]),
                    'scenario_context':context})

def approve(data, fact_id):
    fact=data['facts'][fact_id]
    fact['admission'] = dict(status='admitted', reviewer='fixture.reviewer',
                             rationale='Synthetic structural acceptance for this test only.',
                             assertion_digest=independent_assertion(data,fact_id))
    return fact['admission']['assertion_digest']

def locks_for(data, fact_ids):
    locks={}
    for fid in fact_ids:
        fact=data['facts'][fid]
        did=fact['document_id']
        doc=data['documents'][did]
        locks.setdefault(did,dict(revision=doc['revision'],sha256=doc['sha256'],facts={}))
        locks[did]['facts'][fid] = fact['admission']['assertion_digest']
    return locks

def obligations(): return {'relationships':{}, 'invariants':{}}

def state(facts=(), quantities=(), bindings=None):
    return dict(fact_ids=list(facts), quantity_ids=list(quantities), bindings=bindings or {},
                obligations=obligations())

def source_registry():
    d=empty()
    d['scenarios']['normal']=dict(label='Normal operation: fixture only', mode='normal',
                                  condition_ids=[], component_ids=['motor','power','embedded'])
    for did,(part,variant,rev,digest) in DOCUMENTS.items():
        d['documents'][did]=dict(evidence_type='manufacturer',identity=part+' datasheet',
            revision=rev,sha256=digest,origin=f'https://www.ti.com/lit/ds/symlink/{did}.pdf',
            language='en',limitations='Document-backed rating only; not hardware qualification.',
            part=part,variant=variant)
    for fid,(did,prop,lo,hi,unit,rating,locator,conditions) in SOURCE_ROWS.items():
        part,variant,*_=DOCUMENTS[did]
        qid='q.'+fid
        d['quantities'][qid]=q(unit,lo,hi,key=fid,kind='signed' if fid=='power.abs' else 'absolute',
                              source=dict(type='fact',id=fid))
        d['facts'][fid]=dict(revision=1,document_id=did,locator=locator,
                             original_text=f'{prop}: {lo} to {hi} {unit}',property=prop,
                             quantity_id=qid,part=part,variant=variant,rating=rating,
                             conditions=conditions,scenario_ids=['normal'],author='fixture.author')
        approve(d,fid)
    for comp,did in [('motor','drv8876'),('power','tps54302'),('embedded','ads1115')]:
        fids=[fid for fid in SOURCE_ROWS if fid.startswith(comp+'.')]
        part,variant,*_=DOCUMENTS[did]
        d['components'][comp]=dict(label=comp, part=part,variant=variant,definition=None,
                                   locks=locks_for(d,fids),states={'normal':state(fids,['q.'+fid for fid in fids])})
    return d

def add_request(d, status='open'):
    d['information_requests']['req.unknown']=dict(question='Missing vendor rating',
        owner='fixture.author',severity='critical',status=status,quantity_ids=['q.unknown'],
        blocked_ids=['motor'],dedupe_key='rating.unknown',component_id='motor')
    if status in ('replied','closed'):
        d['information_requests']['req.unknown']['resolution']='Illustrative reply, rating unresolved.'
    d['quantities']['q.unknown']=q('V',None,None,key='unknown',source={'type':'request','id':'req.unknown'})
    return d

def requirement(qid='q.demand', scope=None):
    return dict(statement='Illustrative demand only',revision=1,
        scope=scope or dict(level='component',id='motor'),scenario_ids=['normal'],
        quantity_id=qid,comparator='within',severity='critical',owner='fixture.author',
        source='User design estimate (fixture)',definition=None,obligations=obligations())

def with_requirement():
    d=source_registry()
    d['quantities']['q.demand']=q('V','12','15',key='demand')
    d['requirements']['demand']=requirement()
    return d

def with_definitions():
    d=source_registry()
    role=dict(dimension='voltage',kind='absolute',direction='input',required=True)
    rel=dict(kind='relation',revision=1,author='fixture.author',description='Identity template',
             roles={'supply':role,'output':dict(role,direction='output')},
             relationships=[],invariants=[])
    inv=dict(kind='invariant',revision=1,author='fixture.author',description='Required rating check',
             roles={'supply':role},relationships=[],invariants=[])
    typ=dict(kind='component_type',revision=1,author='fixture.author',description='Motor driver type',
             roles={'supply':role},relationships=['rel.identity'],invariants=['inv.voltage'])
    d['definitions'].update({'rel.identity':rel,'inv.voltage':inv,'type.motor':typ})
    c=d['components']['motor']; c['definition']=dict(id='type.motor',revision=1)
    s=c['states']['normal']; s['bindings']['supply']='q.motor.vm'
    s['obligations']={'relationships':{'rel.identity':dict(revision=1,status='bound',target_id='relation.motor')},
                      'invariants':{'inv.voltage':dict(revision=1,status='bound',target_id='check.motor')}}
    return d
