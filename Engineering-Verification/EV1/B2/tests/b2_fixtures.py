"""Independent physical-topology test oracles (not complete circuit designs).

Three device interface selections are grounded in original staged PDFs:
DRV8876PWPR SLVSDS7B, p3 Pin Functions, VM=PWP 11, GND=15, PGND=9,
EN/IN1=1; TPS54302DDCR SLVSDG6C p3 Table 4-1 VIN=3,GND=1;
ADS1115IDGSR SBAS444E p3 Table 4-1 VDD=8,GND=3,SCL=10,SDA=9.
See B1 fixture's exact document identities/hashes and table ratings. Each is a
partial abstract interface selection, NOT a complete IC/board pin inventory.
Battery, fuse, logic source, controller, mechanics, alternate modes, wires and
connection choices are expressly synthetic authored test assumptions. A rating
linked as graph evidence records that rating's reference, not a wiring proof.
No claim of safe design, correct voltages, internal fuse connectivity or op mode.
"""
from copy import deepcopy
from fixtures import source_registry, empty, state, locks_for, approve, q, requirement
from registry import RegistrySnapshot


def rebind(d):
    """Refresh synthetic approvals after fixture scenario edits, not live reviews."""
    for fid in d['facts']:
        approve(d, fid)
    for c in d['components'].values():
        fids = [fid for lock in c['locks'].values() for fid in lock['facts']]
        c['locks'] = locks_for(d, fids)
    return d


def add_component(d, key, scenarios=('normal',), part=None):
    d['components'][key] = dict(label=key, part=part or ('mock.' + key),
        variant='mock.variant', definition=None, locks={},
        states={sid: state() for sid in scenarios})
    for sid in scenarios:
        d['scenarios'][sid]['component_ids'].append(key)


def add_scenario(d, scenario, component_ids):
    d['scenarios'][scenario] = dict(label='Synthetic alternate '+scenario,
        mode=scenario, condition_ids=[], component_ids=list(component_ids))
    for cid in component_ids:
        d['components'][cid]['states'][scenario] = state()


def port(component, role, domain='power', scenarios=('normal',), required=True, return_port=None):
    p = dict(component=component, domain=domain, role=role, scenarios=list(scenarios), required=required)
    if return_port is not None:
        p['return_port'] = return_port
    return p


def assumption(key):
    return dict(kind='assumption', id='fixture.'+key, rationale='Synthetic topology choice; not hardware qualification.')


def net(key, endpoints, domain='power', scenarios=('normal',), orientation='undirected', **extra):
    return dict(domain=domain, orientation=orientation, endpoints=list(endpoints),
        scenarios=list(scenarios), source=assumption(key), **extra)


def header(snapshot):
    return dict(schema_version=1, registry_digest=snapshot.digest, project_id='roof_fixture',
        subsystems={}, part_classes={}, port_inventory={}, ports={}, nets={})


def inventory(graph, snapshot):
    graph['port_inventory'] = {cid: dict(status='declared', rationale='Declared abstract interface fixture.')
                               for cid in snapshot.data['components']}
    graph['part_classes'] = {}
    for cid, record in snapshot.data['components'].items():
        graph['part_classes'].setdefault(record['part'], []).append(cid)


def base_registry_data():
    d = source_registry()
    for cid in ('battery','fuse','logic','control'):
        add_component(d, cid)
    return rebind(d)


def source_backed(d=None):
    """Drawn by hand: battery->fuse leads->parallel input loads, separate logic rail.

    Fuse internal conductivity is deliberately unspecified; no cross-net causal
    edge, voltage, or conservation inference. No source is imputed to post-fuse
    conductor. Battery and logic outputs are not directly tied. Controller is an
    idealized signal source, not a power-qualified component.
    """
    d = base_registry_data() if d is None else d
    snapshot = RegistrySnapshot.from_data(d)
    g = header(snapshot)
    inventory(g, snapshot)
    g['subsystems'] = {'motion':['motor','battery','fuse'],
                       'logic':['logic','control','embedded'], 'conversion':['power']}
    g['ports'] = {
        'battery.pos':port('battery','source',return_port='battery.neg'), 'battery.neg':port('battery','return'),
        'fuse.a':port('fuse','passive'), 'fuse.b':port('fuse','passive'),
        'motor.VM':port('motor','load',return_port='motor.PGND'), 'motor.GND':port('motor','return'),
        'motor.PGND':port('motor','return'), 'motor.EN':port('motor','load','signal'),
        'power.VIN':port('power','load',return_port='power.GND'), 'power.GND':port('power','return'),
        'logic.vdd':port('logic','source',return_port='logic.gnd'), 'logic.gnd':port('logic','return'),
        'embedded.VDD':port('embedded','load',return_port='embedded.GND'), 'embedded.GND':port('embedded','return'),
        'embedded.SCL':port('embedded','load','signal'),
        # SDA intentionally outside fixture wiring; optional is a model-boundary
        # choice, not a statement that ADS1115 SDA is a manufacturer NC pin.
        'embedded.SDA':port('embedded','bidirectional','signal',required=False),
        'control.en':port('control','source','signal'), 'control.clk':port('control','source','signal'),
    }
    g['nets'] = {
        'unfused':net('unfused',['battery.pos','fuse.a']),
        'drive_rail':net('drive_rail',['fuse.b','motor.VM','power.VIN']),
        'return':net('return',['battery.neg','motor.GND','motor.PGND','power.GND','logic.gnd','embedded.GND']),
        'logic_rail':net('logic_rail',['logic.vdd','embedded.VDD']),
        'enable':net('enable',['control.en','motor.EN'],'signal',orientation='directed',tails=['control.en'],heads=['motor.EN']),
        'clock':net('clock',['control.clk','embedded.SCL'],'signal',orientation='directed',tails=['control.clk'],heads=['embedded.SCL']),
    }
    return snapshot, g


def mock_registry(components, scenarios=None):
    d = empty()
    scenarios = {'normal':list(components)} if scenarios is None else scenarios
    for sid in scenarios:
        d['scenarios'][sid] = dict(label='Synthetic mode '+sid,mode=sid,condition_ids=[],component_ids=[])
    for cid in components:
        add_component(d,cid,tuple(sid for sid,members in scenarios.items() if cid in members))
    return d


def mock_graph(components, scenarios=None):
    snap = RegistrySnapshot.from_data(mock_registry(components,scenarios))
    g = header(snap)
    inventory(g,snap)
    return snap,g


def two_terminals():
    s,g=mock_graph(('source','sink'))
    g['ports']={'source.p':port('source','source',return_port='source.n'), 'source.n':port('source','return'),
                'sink.p':port('sink','load',return_port='sink.n'), 'sink.n':port('sink','return')}
    g['nets']={'rail':net('rail',['source.p','sink.p']), 'gnd':net('gnd',['source.n','sink.n'])}
    return s,g


def switch_modes():
    s,g=mock_graph(('switch','left','right'),{'normal':['switch','left'],'recovery':['switch','right']})
    g['ports']={'switch.p':port('switch','passive','signal',('normal','recovery')),
                'left.p':port('left','passive','signal',('normal',)),
                'right.p':port('right','passive','signal',('recovery',))}
    g['nets']={'left_net':net('left_net',['switch.p','left.p'],'signal',('normal',)),
               'right_net':net('right_net',['switch.p','right.p'],'signal',('recovery',))}
    return s,g


def parallel_sources():
    s,g=mock_graph(('source','reserve','sink'))
    g['ports']={}
    for cid in ('source','reserve','sink'):
        g['ports'][cid+'.p']=port(cid,'load' if cid=='sink' else 'source',return_port=cid+'.n')
        g['ports'][cid+'.n']=port(cid,'return')
    g['nets']={'rail':net('rail',['source.p','reserve.p','sink.p'],source_model=assumption('source_choice')),
               'gnd':net('gnd',['source.n','reserve.n','sink.n'])}
    return s,g


def ring(domain='mechanical'):
    s,g=mock_graph(('a','b','c'))
    g['ports']={f'{cid}.{n}':port(cid,'passive',domain) for cid in ('a','b','c') for n in ('x','y')}
    g['nets']={'ab':net('ab',['a.y','b.x'],domain), 'bc':net('bc',['b.y','c.x'],domain),
               'ca':net('ca',['c.y','a.x'],domain)}
    return s,g
