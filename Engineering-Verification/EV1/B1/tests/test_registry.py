"""Independent gold/poison obligations for the B1 registry contract."""
import copy
from decimal import Decimal, localcontext
import hashlib
import json
import unittest

from registry import (RegistrySnapshot, assertion_digest, canonical_digest,
                      quantity_bounds, quantity_evidence_status, quantity_availability, validate_registry,
                      verify_evidence_blob)
from fixtures import (DOCUMENTS, SOURCE_ROWS, add_request, approve, empty,
                      independent_assertion, q, requirement, source_registry,
                      with_definitions, with_requirement)


class Gold(unittest.TestCase):
    def test_g01_empty_contract(self):
        validate_registry(empty())

    def test_g02_three_source_sectors(self):
        d=source_registry(); validate_registry(d)
        self.assertEqual(len(d['components']),3)
        for key, row in SOURCE_ROWS.items():
            self.assertEqual(quantity_bounds(d['quantities']['q.'+key]),tuple(Decimal(s) for s in row[2:4]))

    def test_g03_exact_source_ids_and_hashes(self):
        d=source_registry()
        for key, vals in DOCUMENTS.items():
            self.assertEqual(d['documents'][key]['sha256'],vals[-1])
        for key in d['facts']:
            self.assertEqual(independent_assertion(d,key),assertion_digest(d,key))

    def test_g04_reviewed_and_absolute_stress_distinct(self):
        s=RegistrySnapshot.from_data(source_registry())
        self.assertEqual(quantity_evidence_status(s,'q.power.vin'),'admitted_supplier_rating')
        self.assertEqual(quantity_evidence_status(s,'q.power.abs'),'admitted_limited_evidence')

    def test_g05_requirement_demand_exploratory(self):
        s=RegistrySnapshot.from_data(with_requirement())
        self.assertEqual(quantity_evidence_status(s,'q.demand'),'exploratory')

    def test_g06_unknown_open(self):
        s=RegistrySnapshot.from_data(add_request(source_registry()))
        self.assertIsNone(quantity_bounds(s.data['quantities']['q.unknown']))
        self.assertEqual(quantity_evidence_status(s,'q.unknown'),'unknown')

    def test_g07_unknown_sent(self):
        validate_registry(add_request(source_registry(),'sent'))

    def test_g08_profile_reference(self):
        d=with_requirement()
        d['profiles']={'profile.normal':dict(label='Normal fixture',revision=1,scenario_ids=['normal'],requirement_ids=['demand'])}
        validate_registry(d)

    def test_g09_component_and_relation_definition(self):
        validate_registry(with_definitions())

    def test_g10_repeatable_digest(self):
        d=source_registry()
        self.assertEqual(canonical_digest(d),canonical_digest(copy.deepcopy(d)))

    def test_g11_normalized_decimal_equivalence(self):
        d=empty(); d['quantities']['q1']=q('V','1','1',key='q1')
        d2=copy.deepcopy(d); d2['quantities']['q1'].update(lower='1.000',upper='1.000')
        self.assertEqual(canonical_digest(d),canonical_digest(d2))

    def test_g12_normalized_set_order(self):
        d=source_registry()
        d2=copy.deepcopy(d); d2['scenarios']['normal']['component_ids'].reverse()
        d2['components']['motor']['states']['normal']['quantity_ids'].reverse()
        self.assertEqual(canonical_digest(d),canonical_digest(d2))

    def test_g13_value_change_changes_digest(self):
        d=with_requirement(); d2=copy.deepcopy(d)
        d2['quantities']['q.demand']['upper']='16'
        self.assertNotEqual(canonical_digest(d),canonical_digest(d2))

    def test_g14_snapshot_detached_deeply(self):
        d=source_registry(); s=RegistrySnapshot.from_data(d)
        d['quantities']['q.motor.vm']['upper']='999'
        self.assertEqual(s.data['quantities']['q.motor.vm']['upper'],'37')
        with self.assertRaises(TypeError): s.data['quantities']['q.motor.vm']['upper']='5'
        self.assertIsInstance(s.data['scenarios']['normal']['component_ids'],tuple)

    def test_g15_json_roundtrip(self):
        d=source_registry()
        self.assertEqual(RegistrySnapshot.from_json(json.dumps(d)).digest,canonical_digest(d))

    def test_g16_milliamp_conversion(self):
        d=empty(); d['quantities']['q1']=q('A','0.300','0.300',key='q1',
                 original=dict(unit='mA',lower='300',upper='300'))
        validate_registry(d)

    def test_g17_absolute_celsius_conversion(self):
        d=empty(); d['quantities']['q1']=q('K','273.15','273.15',key='q1',
                 original=dict(unit='degC',lower='0',upper='0'))
        validate_registry(d)

    def test_g18_delta_celsius_conversion(self):
        d=empty(); d['quantities']['q1']=q('K','10','10',kind='delta',key='q1',
                 original=dict(unit='degC',lower='10',upper='10'))
        validate_registry(d)

    def test_g19_explicit_evidence_byte_lock(self):
        blob=b'Independent synthetic evidence payload'
        verify_evidence_blob({'sha256':hashlib.sha256(blob).hexdigest()},blob)

    def test_g20_different_uncertainty_identity_equal_bounds(self):
        d=empty(); d['quantities']['a']=q('V','1','2',key='a')
        d['quantities']['b']=q('V','1','2',key='b')
        validate_registry(d)
        self.assertNotEqual(d['quantities']['a']['uncertainty']['symbol'],
                            d['quantities']['b']['uncertainty']['symbol'])

    def test_g21_explicit_revision_rebind(self):
        d=source_registry(); old=canonical_digest(d)
        d['documents']['drv8876']['revision']='synthetic-r2'
        # This is a revision-state mutation fixture, not a manufactured source claim.
        for fid in ('motor.vm','motor.peak'):
            d['facts'][fid]['revision']=2
            d['components']['motor']['locks']['drv8876']['facts'][fid]=approve(d,fid)
        d['components']['motor']['locks']['drv8876']['revision']='synthetic-r2'
        self.assertNotEqual(canonical_digest(d),old)

    def test_g22_nondefault_decimal_context_invariance(self):
        d=empty();d['quantities']['q1']=q('A','0.123456789','0.123456789', key='q1',
                 original=dict(unit='mA',lower='123.456789',upper='123.456789'))
        normal=canonical_digest(d)
        with localcontext() as ctx:
            ctx.prec=3
            self.assertEqual(canonical_digest(d),normal)

    def test_g23_availability_present_not_review_status(self):
        d=source_registry()
        # Remove all uses of the assertion so it can remain unadmitted.
        del d['facts']['motor.vm']['admission']
        del d['components']['motor']['locks']['drv8876']['facts']['motor.vm']
        st=d['components']['motor']['states']['normal']
        st['fact_ids'].remove('motor.vm'); st['quantity_ids'].remove('q.motor.vm')
        d['quantities']['q.motor.vm']['availability']=dict(state='present',rationale='Original PDF retrieved.')
        s=RegistrySnapshot.from_data(d)
        self.assertEqual(quantity_availability(s,'q.motor.vm'),'present')
        self.assertEqual(quantity_evidence_status(s,'q.motor.vm'),'unadmitted')

    def test_g24_availability_unbound(self):
        d=add_request(source_registry())
        d['quantities']['q.unknown']['availability']=dict(state='available_unbound',request_id='req.unknown',
            rationale='Candidate physical report not yet reviewed.',candidate_source='Candidate existing test report')
        s=RegistrySnapshot.from_data(d)
        self.assertEqual(quantity_availability(s,'q.unknown'),'available_unbound')
        self.assertEqual(quantity_evidence_status(s,'q.unknown'),'unknown')

    def test_g25_explicit_missing_state(self):
        d=add_request(source_registry())
        d['quantities']['q.unknown']['availability']=dict(state='missing_request_needed',
            request_id='req.unknown',rationale='Vendor has not published the value.')
        s=RegistrySnapshot.from_data(d)
        self.assertEqual(quantity_availability(s,'q.unknown'),'missing_request_needed')

    def test_g26_provisional_pending_never_admitted(self):
        d=add_request(source_registry(),'sent')
        d['quantities']['q.unknown']=q('V','12','14',key='provisional')
        d['quantities']['q.unknown']['availability']=dict(state='request_sent_pending',
            request_id='req.unknown',rationale='Provisional envelope while awaiting reply.')
        s=RegistrySnapshot.from_data(d)
        self.assertEqual(quantity_availability(s,'q.unknown'),'request_sent_pending')
        self.assertEqual(quantity_evidence_status(s,'q.unknown'),'exploratory')

    def test_g27_implicit_lookup_states(self):
        for status,expected in [('open','missing_request_needed'),('sent','request_sent_pending'),('replied','request_sent_pending')]:
            with self.subTest(status=status):
                s=RegistrySnapshot.from_data(add_request(source_registry(),status))
                self.assertEqual(quantity_availability(s,'q.unknown'),expected)

    def test_g28_frozen_assertion_digest(self):
        d=source_registry();s=RegistrySnapshot.from_data(d)
        self.assertEqual(assertion_digest(s.data,'motor.vm'),independent_assertion(d,'motor.vm'))

    def test_g29_snapshot_direct_constructor_validates(self):
        d=source_registry()
        self.assertEqual(RegistrySnapshot(d).digest,canonical_digest(d))

class Poison(unittest.TestCase):
    def reject(self,d):
        with self.assertRaises(ValueError): validate_registry(d)

    def test_p01_unknown_schema_version(self):
        d=empty(); d['schema_version']=2; self.reject(d)

    def test_p02_bool_schema_version(self):
        d=empty(); d['schema_version']=True; self.reject(d)

    def test_p03_missing_table(self):
        d=empty(); del d['documents']; self.reject(d)

    def test_p04_unknown_table(self):
        d=empty(); d['silent_ignored']={}; self.reject(d)

    def test_p05_inverted_bounds(self):
        d=empty(); d['quantities']['q1']=q('V','2','1'); self.reject(d)

    def test_p06_nonfinite_decimal(self):
        for value in ('NaN','Infinity','-Infinity'):
            with self.subTest(value=value):
                d=empty(); d['quantities']['q1']=q()
                d['quantities']['q1']['lower']=value; self.reject(d)

    def test_p07_number_not_string(self):
        d=empty(); d['quantities']['q1']=q(); d['quantities']['q1']['lower']=1; self.reject(d)

    def test_p08_single_missing_bound(self):
        d=empty(); d['quantities']['q1']=q(); d['quantities']['q1']['upper']=None; self.reject(d)

    def test_p09_unknown_without_request(self):
        d=empty();d['quantities']['q1']=q(lo=None,hi=None);self.reject(d)

    def test_p10_unknown_request_closed(self):
        self.reject(add_request(source_registry(),'closed'))

    def test_p11_source_wrong_part(self):
        d=source_registry(); d['facts']['motor.vm']['part']='TPS54302'
        self.reject(d)

    def test_p12_source_wrong_variant(self):
        d=source_registry(); d['facts']['motor.vm']['variant']='DRV8876PWPR.A'
        self.reject(d)

    def test_p13_stale_document_revision(self):
        d=source_registry(); d['documents']['drv8876']['revision']='r2'
        self.reject(d)

    def test_p14_stale_fact_review(self):
        d=source_registry(); d['facts']['motor.vm']['conditions']='Different conditions'
        self.reject(d)

    def test_p15_self_review(self):
        d=source_registry(); d['facts']['motor.vm']['admission']['reviewer']='fixture.author'
        self.reject(d)

    def test_p16_wrong_rating_class(self):
        d=source_registry(); d['facts']['motor.vm']['rating']='model_derived'
        self.reject(d)

    def test_p17_evidence_wrong_hash(self):
        with self.assertRaises(ValueError):
            verify_evidence_blob({'sha256':hashlib.sha256(b'original').hexdigest()},b'tampered')

    def test_p18_stale_lock_digest(self):
        d=source_registry(); d['components']['motor']['locks']['drv8876']['facts']['motor.vm']='0'*64
        self.reject(d)

    def test_p19_state_fact_bypasses_lock(self):
        d=source_registry(); del d['components']['motor']['locks']['drv8876']['facts']['motor.vm']
        self.reject(d)

    def test_p20_state_quantity_bypasses_fact(self):
        d=source_registry(); d['components']['motor']['states']['normal']['fact_ids'].remove('motor.vm')
        self.reject(d)

    def test_p21_inactive_component_state(self):
        d=source_registry(); d['scenarios']['normal']['component_ids'].remove('motor')
        self.reject(d)

    def test_p22_scope_invalid_component(self):
        d=with_requirement();d['requirements']['demand']['scope']['id']='nonexistent';self.reject(d)

    def test_p23_rating_cannot_be_requirement(self):
        d=with_requirement(); d['requirements']['demand']['quantity_id']='q.motor.vm';self.reject(d)

    def test_p24_missing_required_role(self):
        d=with_definitions();del d['components']['motor']['states']['normal']['bindings']['supply'];self.reject(d)

    def test_p25_missing_definition_invariant(self):
        d=with_definitions();del d['components']['motor']['states']['normal']['obligations']['invariants']['inv.voltage'];self.reject(d)

    def test_p26_definition_stale_revision(self):
        d=with_definitions();d['definitions']['type.motor']['revision']=2;self.reject(d)

    def test_p27_original_unit_mismatch(self):
        d=empty();d['quantities']['q1']=q('V','1','1',original=dict(unit='mA',lower='1000',upper='1000'));self.reject(d)

    def test_p28_conversion_mismatch(self):
        d=empty();d['quantities']['q1']=q('V','1','1',original=dict(unit='mV',lower='1',upper='1'));self.reject(d)

    def test_p29_absolute_temperature_below_zero(self):
        d=empty();d['quantities']['q1']=q('K','-1','-1');self.reject(d)

    def test_p30_shared_uncertainty_inconsistent(self):
        d=empty();d['quantities']['a']=q('V','1','2',key='a');d['quantities']['b']=q('V','1','2',key='b')
        d['quantities']['b']['uncertainty']['symbol']=d['quantities']['a']['uncertainty']['symbol'];self.reject(d)

    def test_p31_duplicate_json_key(self):
        with self.assertRaises(ValueError): RegistrySnapshot.from_json('{"schema_version":1,"schema_version":1}')

    def test_p32_json_nonfinite_syntax(self):
        with self.assertRaises(ValueError): RegistrySnapshot.from_json('{"schema_version":NaN}')

    def test_p33_malformed_nested_record(self):
        d=source_registry();d['facts']['motor.vm']=None
        self.reject(d)

    def test_p34_duplicate_request_key(self):
        d=add_request(source_registry());d['information_requests']['req.duplicate']=copy.deepcopy(d['information_requests']['req.unknown'])
        self.reject(d)

    def test_p35_duplicate_scenario_component(self):
        d=source_registry();d['scenarios']['normal']['component_ids'].append('motor');self.reject(d)

    def test_p36_unknown_claimed_present(self):
        d=add_request(source_registry())
        d['quantities']['q.unknown']['availability']=dict(state='present',rationale='False status.')
        self.reject(d)

    def test_p37_unbound_missing_candidate(self):
        d=add_request(source_registry())
        d['quantities']['q.unknown']['availability']=dict(state='available_unbound',
            request_id='req.unknown',rationale='Candidate claim not identified.')
        self.reject(d)

    def test_p38_pending_not_sent(self):
        d=add_request(source_registry(),'open')
        d['quantities']['q.unknown']['availability']=dict(state='request_sent_pending',
            request_id='req.unknown',rationale='Request has not been sent.')
        self.reject(d)

    def test_p39_pending_missing_request_link(self):
        d=add_request(source_registry(),'sent')
        d['quantities']['q.unknown']['availability']=dict(state='request_sent_pending',
            request_id='req.missing',rationale='Wrong request.')
        self.reject(d)

    def test_p40_stale_scenario_mode_review(self):
        d=source_registry();d['scenarios']['normal']['mode']='overheated'
        self.reject(d)

    def test_p41_stale_scenario_condition_review(self):
        d=source_registry()
        d['quantities']['temperature']=q('K','298.15','298.15',key='temperature')
        d['scenarios']['normal']['condition_ids']=['temperature']
        for f in d['facts']: approve(d,f)
        for c in d['components'].values():
            for lock in c['locks'].values():
                for fid in lock['facts']:
                    lock['facts'][fid]=d['facts'][fid]['admission']['assertion_digest']
        validate_registry(d)
        d['quantities']['temperature'].update(lower='373.15',upper='373.15')
        self.reject(d)

    def test_p42_invalid_direct_snapshot_constructor(self):
        d=empty();d['schema_version']=-1
        with self.assertRaises(ValueError): RegistrySnapshot(d)

if __name__=='__main__':
    unittest.main()
