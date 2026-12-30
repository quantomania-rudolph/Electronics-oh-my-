"""B2 independent structure/evidence oracles; each poison is intentional.

Expected outcomes are based on declared endpoint incidence and registry identity,
not any calculation from the graph implementation. "Gold" means valid contract
shape, not electrically safe/qualified hardware. Most gold cases intentionally
remain provisional or incomplete, and the assertions preserve that distinction.
"""
import copy
import unittest
from b2_fixtures import (source_backed, base_registry_data, two_terminals, switch_modes,
    parallel_sources, mock_graph, mock_registry, header, inventory, port, net, ring,
    assumption, q, requirement, rebind, RegistrySnapshot)
from component_graph import ComponentGraph


class Gold(unittest.TestCase):
    def test_g01_shared_bus_is_one_hyperedge(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('drive_rail','normal'),('fuse.b','motor.VM','power.VIN'))
        self.assertEqual(m.port_net('motor.VM','normal'),'drive_rail')
        self.assertEqual(m.port_net('power.VIN','normal'),'drive_rail')

    def test_g02_series_fuse_has_distinct_terminals(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('unfused','normal'),('battery.pos','fuse.a'))
        self.assertEqual(m.port_net('fuse.a','normal'),'unfused')
        self.assertEqual(m.port_net('fuse.b','normal'),'drive_rail')

    def test_g03_shared_return_not_pairwise_paths(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('return','normal'),
            ('battery.neg','embedded.GND','logic.gnd','motor.GND','motor.PGND','power.GND'))

    def test_g04_distinct_logic_rail(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('logic_rail','normal'),('embedded.VDD','logic.vdd'))
        self.assertEqual(m.port_net('embedded.VDD','normal'),'logic_rail')
        self.assertEqual(m.port_net('power.VIN','normal'),'drive_rail')

    def test_g05_directed_signal_explicit(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('enable','normal'),('control.en','motor.EN'))
        self.assertEqual(m.port_net('control.en','normal'),'enable')
        self.assertEqual(m.port_net('embedded.SCL','normal'),'clock')

    def test_g06_optional_nc_is_not_connected(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        self.assertIsNone(m.port_net('embedded.SDA','normal'))
        self.assertEqual(m.coverage('normal')['ports']['embedded.SDA'],'optional_nc')

    def test_g07_provisional_topology_stays_incomplete(self):
        s,g=source_backed(); c=ComponentGraph.from_data(s,g).coverage('normal')
        self.assertIs(c['incomplete'], True)
        self.assertEqual(c['nets']['drive_rail'],'provisional')
        self.assertEqual(c['ports']['motor.VM'],'connected')
        self.assertEqual(c['inventory']['motor'],'declared')

    def test_g08_basic_source_load_return(self):
        s,g=two_terminals(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('rail','normal'),('sink.p','source.p'))
        self.assertEqual(m.incident_ports('gnd','normal'),('sink.n','source.n'))

    def test_g09_power_bidirectional_regen_explicit(self):
        s,g=two_terminals(); g['ports']['sink.p']['role']='bidirectional'
        g['ports']['source.p']['role']='bidirectional'; g['nets']['rail']['orientation']='bidirectional'
        g['nets']['rail']['source_model']=assumption('regen')
        m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.coverage('normal')['source_models']['rail'],'provisional')
        self.assertIs(m.coverage('normal')['incomplete'],True)

    def test_g10_source_overlap_explicit_model(self):
        s,g=parallel_sources(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('rail','normal'),('reserve.p','sink.p','source.p'))
        self.assertEqual(m.coverage('normal')['source_models']['rail'],'provisional')

    def test_g11_mode_switch_legal_nonoverlap(self):
        s,g=switch_modes(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.port_net('switch.p','normal'),'left_net')
        self.assertEqual(m.port_net('switch.p','recovery'),'right_net')

    def test_g12_inactive_port_is_explicit(self):
        s,g=switch_modes(); m=ComponentGraph.from_data(s,g)
        self.assertIsNone(m.port_net('left.p','recovery'))
        c=m.coverage('recovery')
        self.assertEqual(c['ports']['left.p'],'inactive')
        self.assertEqual(c['inventory']['left'],'inactive')
        self.assertEqual(c['nets']['left_net'],'inactive')

    def test_g13_unknown_inventory_is_incomplete(self):
        s,g=mock_graph(('unknown',)); g['port_inventory']['unknown']={'status':'unknown','rationale':'Pin declaration missing.'}
        c=ComponentGraph.from_data(s,g).coverage('normal')
        self.assertEqual(c['inventory']['unknown'],'unknown'); self.assertIs(c['incomplete'],True)

    def test_g14_mechanical_cycle_not_causal_cycle(self):
        s,g=ring(); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.incident_ports('ca','normal'),('a.x','c.y'))
        self.assertEqual(m.port_net('a.y','normal'),'ab')

    def test_g15_physical_power_ring_legal(self):
        s,g=ring('power'); m=ComponentGraph.from_data(s,g)
        self.assertEqual(m.port_net('b.y','normal'),'bc')

    def test_g16_shared_resource_many_endpoints(self):
        s,g=mock_graph(('a','b','c')); g['ports']={cid+'.p':port(cid,'passive','shared_resource') for cid in ('a','b','c')}
        g['nets']={'share':net('share',['a.p','c.p','b.p'],'shared_resource')}
        self.assertEqual(ComponentGraph.from_data(s,g).incident_ports('share','normal'),('a.p','b.p','c.p'))

    def test_g17_return_plus_passive_low_side_shunt(self):
        s,g=mock_graph(('source','sink','shunt'))
        g['ports']={'source.p':port('source','source',return_port='source.n'), 'source.n':port('source','return'),
                    'sink.p':port('sink','load',return_port='sink.n'), 'sink.n':port('sink','return'),
                    'shunt.a':port('shunt','passive'), 'shunt.b':port('shunt','passive')}
        g['nets']={'rail':net('rail',['source.p','sink.p']), 'low_a':net('low_a',['sink.n','shunt.a']), 'low_b':net('low_b',['source.n','shunt.b'])}
        m=ComponentGraph.from_data(s,g); self.assertEqual(m.port_net('sink.n','normal'),'low_a')
        self.assertEqual(m.port_net('source.n','normal'),'low_b')

    def test_g18_fact_linked_not_hardware_proof(self):
        s,g=source_backed(); g['nets']['drive_rail']['source']={'kind':'fact','id':'motor.vm'}
        c=ComponentGraph.from_data(s,g).coverage('normal')
        self.assertEqual(c['nets']['drive_rail'],'fact_linked'); self.assertIs(c['incomplete'],True)

    def test_g19_endpoint_order_canonical_digest(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g); t=copy.deepcopy(g)
        t['nets']['drive_rail']['endpoints'].reverse(); t['nets']['enable']['endpoints'].reverse()
        t['subsystems']['motion'].reverse()
        self.assertEqual(m.digest,ComponentGraph.from_data(s,t).digest)

    def test_g20_snapshot_input_detached(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g); old=m.digest
        g['nets']['drive_rail']['endpoints'].clear()
        self.assertEqual(m.incident_ports('drive_rail','normal'),('fuse.b','motor.VM','power.VIN'))
        self.assertEqual(m.digest,old)

    def test_g21_mode_order_canonical_digest(self):
        s,g=switch_modes(); m=ComponentGraph.from_data(s,g); t=copy.deepcopy(g)
        t['ports']['switch.p']['scenarios'].reverse()
        self.assertEqual(m.digest,ComponentGraph.from_data(s,t).digest)

    def test_g22_project_scope_valid(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'project','id':'roof_fixture'})
        s,g=source_backed(d); self.assertEqual(ComponentGraph.from_data(s,g).port_net('motor.VM','normal'),'drive_rail')

    def test_g23_subsystem_scope_valid(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'subsystem','id':'motion'})
        s,g=source_backed(d); self.assertEqual(ComponentGraph.from_data(s,g).port_net('motor.VM','normal'),'drive_rail')

    def test_g24_part_class_scope_valid(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'part_class','id':'DRV8876'})
        s,g=source_backed(d); self.assertEqual(ComponentGraph.from_data(s,g).port_net('motor.VM','normal'),'drive_rail')

    def test_g25_port_scope_valid(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'port','id':'motor','port':'motor.VM'})
        s,g=source_backed(d); self.assertEqual(ComponentGraph.from_data(s,g).port_net('motor.VM','normal'),'drive_rail')

    def test_g26_coverage_mutation_does_not_modify_graph(self):
        s,g=source_backed(); m=ComponentGraph.from_data(s,g)
        c=m.coverage('normal'); c['ports']['motor.VM']='bogus'
        self.assertEqual(m.coverage('normal')['ports']['motor.VM'],'connected')

    def test_g27_snapshot_registry_change_invalidates_graph(self):
        d=base_registry_data(); s,g=source_backed(d); m=ComponentGraph.from_data(s,g)
        d['components']['control']['label']='new control label'; t=RegistrySnapshot.from_data(d)
        g['registry_digest']=t.digest
        self.assertNotEqual(m.digest,ComponentGraph.from_data(t,g).digest)


class Poison(unittest.TestCase):
    def reject(self,s,g):
        with self.assertRaises(ValueError): ComponentGraph.from_data(s,g)

    def test_p01_unknown_component_port(self):
        s,g=source_backed(); g['ports']['motor.VM']['component']='missing'; self.reject(s,g)
    def test_p02_missing_inventory_component(self):
        s,g=source_backed(); del g['port_inventory']['motor']; self.reject(s,g)
    def test_p03_inventory_nonexistent_component(self):
        s,g=source_backed(); g['port_inventory']['ghost']={'status':'unknown','rationale':'orphan'}; self.reject(s,g)
    def test_p04_declared_inventory_no_ports(self):
        s,g=mock_graph(('x',)); self.reject(s,g)
    def test_p05_dangling_endpoint(self):
        s,g=source_backed(); g['nets']['drive_rail']['endpoints'].append('ghost'); self.reject(s,g)
    def test_p06_duplicate_endpoints(self):
        s,g=source_backed(); g['nets']['drive_rail']['endpoints'].append('motor.VM'); self.reject(s,g)
    def test_p07_single_endpoint_net(self):
        s,g=source_backed(); g['nets']['unfused']['endpoints']=['battery.pos']; self.reject(s,g)
    def test_p08_duplicate_net_membership_same_mode(self):
        s,g=source_backed(); g['nets']['unfused']['endpoints'].append('motor.VM'); self.reject(s,g)
    def test_p09_wrong_domain_port(self):
        s,g=source_backed(); g['ports']['motor.EN']['domain']='mechanical'; self.reject(s,g)
    def test_p10_wrong_domain_net(self):
        s,g=source_backed(); g['nets']['clock']['domain']='power'; self.reject(s,g)
    def test_p11_bad_domain_value(self):
        s,g=source_backed(); g['ports']['motor.EN']['domain']='made_up'; self.reject(s,g)
    def test_p12_bad_role_value(self):
        s,g=source_backed(); g['ports']['motor.EN']['role']='teleport'; self.reject(s,g)
    def test_p13_required_unconnected(self):
        s,g=source_backed(); del g['nets']['enable']; self.reject(s,g)
    def test_p14_optional_false_not_truthy_string(self):
        s,g=source_backed(); g['ports']['embedded.SDA']['required']='false'; self.reject(s,g)
    def test_p15_return_declaration_missing(self):
        s,g=two_terminals(); del g['ports']['source.p']['return_port']; self.reject(s,g)
    def test_p16_return_wrong_component(self):
        s,g=two_terminals(); g['ports']['source.p']['return_port']='sink.n'; self.reject(s,g)
    def test_p17_return_wrong_role(self):
        s,g=two_terminals(); g['ports']['source.n']['role']='passive'; self.reject(s,g)
    def test_p18_return_unknown_port(self):
        s,g=two_terminals(); g['ports']['source.p']['return_port']='ghost'; self.reject(s,g)
    def test_p19_return_open_even_if_marked_optional(self):
        s,g=two_terminals(); del g['nets']['gnd']; g['ports']['source.n']['required']=False; g['ports']['sink.n']['required']=False; self.reject(s,g)
    def test_p20_return_mixed_with_positive(self):
        s,g=two_terminals(); del g['nets']['gnd']; g['nets']['rail']['endpoints']+=['source.n','sink.n']; self.reject(s,g)
    def test_p21_multiple_sources_without_model(self):
        s,g=parallel_sources(); del g['nets']['rail']['source_model']; self.reject(s,g)
    def test_p22_overlap_model_not_grounded(self):
        s,g=parallel_sources(); g['nets']['rail']['source_model']={'kind':'assumption','id':'foo'}; self.reject(s,g)
    def test_p23_inactive_endpoint_in_mode(self):
        s,g=switch_modes(); g['nets']['left_net']['scenarios'].append('recovery'); self.reject(s,g)
    def test_p24_port_outside_component_activation(self):
        s,g=switch_modes(); g['ports']['left.p']['scenarios'].append('recovery'); self.reject(s,g)
    def test_p25_unknown_scenario(self):
        s,g=source_backed(); g['ports']['motor.VM']['scenarios']=['ghost']; self.reject(s,g)
    def test_p26_duplicate_scenario(self):
        s,g=source_backed(); g['nets']['drive_rail']['scenarios']=['normal','normal']; self.reject(s,g)
    def test_p27_directed_power_rejected(self):
        s,g=two_terminals(); g['nets']['rail'].update(orientation='directed',tails=['source.p'],heads=['sink.p']); self.reject(s,g)
    def test_p28_directed_partition_incomplete(self):
        s,g=source_backed(); g['nets']['enable']['heads']=[]; self.reject(s,g)
    def test_p29_directed_partition_overlap(self):
        s,g=source_backed(); g['nets']['enable']['heads'].append('control.en'); self.reject(s,g)
    def test_p30_directed_role_reversal(self):
        s,g=source_backed(); g['nets']['enable']['tails']=['motor.EN']; g['nets']['enable']['heads']=['control.en']; self.reject(s,g)
    def test_p31_directed_endpoint_outside_net(self):
        s,g=source_backed(); g['nets']['enable']['tails']=['control.clk']; self.reject(s,g)
    def test_p32_assumption_without_reason(self):
        s,g=source_backed(); del g['nets']['drive_rail']['source']['rationale']; self.reject(s,g)
    def test_p33_fact_not_incident_component(self):
        s,g=source_backed(); g['nets']['drive_rail']['source']={'kind':'fact','id':'embedded.vdd'}; self.reject(s,g)
    def test_p34_unknown_fact(self):
        s,g=source_backed(); g['nets']['drive_rail']['source']={'kind':'fact','id':'fake'}; self.reject(s,g)
    def test_p35_stale_registry_revision(self):
        s,g=source_backed(); g['registry_digest']='0'*64; self.reject(s,g)
    def test_p36_bad_project_scope(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'project','id':'wrong'})
        s,g=source_backed(d); self.reject(s,g)
    def test_p37_bad_subsystem_scope(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'subsystem','id':'wrong'})
        s,g=source_backed(d); self.reject(s,g)
    def test_p38_bad_part_class_scope(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'part_class','id':'wrong'})
        s,g=source_backed(d); self.reject(s,g)
    def test_p39_bad_port_scope(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'port','id':'motor','port':'motor.fake'})
        s,g=source_backed(d); self.reject(s,g)
    def test_p40_port_belongs_to_different_component(self):
        d=base_registry_data(); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'port','id':'motor','port':'power.VIN'})
        s,g=source_backed(d); self.reject(s,g)
    def test_p41_subsystem_inactive_for_requirement(self):
        d=mock_registry(('a','b'),{'normal':['a'],'recovery':['b']}); d['quantities']['q.req']=q(key='req'); d['requirements']['r']=requirement('q.req',{'level':'subsystem','id':'reserve'})
        s=RegistrySnapshot.from_data(d); g=header(s); inventory(g,s)
        g['port_inventory']['a']={'status':'unknown','rationale':'none available'}; g['port_inventory']['b']={'status':'unknown','rationale':'none available'}
        g['subsystems']={'reserve':['b']}; self.reject(s,g)
    def test_p42_declared_inventory_not_active(self):
        d=mock_registry(('a','b'),{'normal':['a','b'],'recovery':['a']}); s=RegistrySnapshot.from_data(d); g=header(s);inventory(g,s)
        g['ports']={'a.p':port('a','passive','signal',required=False),'b.p':port('b','passive','signal',required=False)};self.reject(s,g)
    def test_p43_unknown_graph_version(self):
        s,g=source_backed(); g['schema_version']=99;self.reject(s,g)
    def test_p44_extra_causal_dependency_field(self):
        s,g=source_backed();g['relations']={'infer':'all'}; self.reject(s,g)
    def test_p45_bad_query_never_silently_none(self):
        s,g=source_backed();m=ComponentGraph.from_data(s,g)
        with self.assertRaises(ValueError):m.port_net('ghost','normal')
        with self.assertRaises(ValueError):m.incident_ports('ghost','normal')
        with self.assertRaises(ValueError):m.coverage('ghost')
    def test_p46_malformed_endpoints_scalar(self):
        s,g=source_backed();g['nets']['drive_rail']['endpoints']='motor.VM';self.reject(s,g)


if __name__=='__main__': unittest.main()
