import copy
import math
import unittest
from aerotrace.schema import ValidationError, validate, enu_to_ned, ned_to_enu, enu_flu_to_ned_frd

STAMP = dict(sim_time_ns=100, source_clock='gazebo', source_time_ns=100, arrival_utc='2026-12-31T12:00:00Z', alignment_uncertainty_ns=0)
def record(kind, **kwargs):
    return dict(type=kind, schema_version=1, **kwargs)

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            record('run', run_id='r', scene_id='s', code_revision='abc', px4_version='1', gazebo_version='1', world_sha256='a'*64, policy_id='p', started_utc='2026-12-31T12:00:00Z', simulation_clock='gazebo', vehicle_parameters={}, camera_configuration={}, perturbation_schedule=[], random_seeds={'scene': 42}, machine={}),
            record('scene', scene_id='s', world_frame='enu', length_unit='m', world_sha256='a'*64),
            record('frame', run_id='r', frame_id='f', camera_frame='camera', capture=copy.deepcopy(STAMP), delivery=copy.deepcopy(STAMP), artifact='frames/f.png', role='delivered'),
            record('pose', run_id='r', stamp=STAMP, reference_frame='enu', body_frame='flu', position_m=[1,2,3], orientation_xyzw=[0,0,0,1]),
            record('action', run_id='r', stamp=STAMP, policy_id='p', input_frame_id='f', reference_frame='ned', velocity_m_s=[1,0,0], yaw_rate_rad_s=0),
            record('event', run_id='r', stamp=STAMP, event_id='timeout', severity='warning', message='Timeout')]
    def test_valid_records(self):
        for item in self.records:
            with self.subTest(kind=item['type']): self.assertEqual(validate(item), item)
    def test_invalid_records(self):
        cases = []
        for item in self.records:
            bad = copy.deepcopy(item); bad['schema_version'] = 2; cases.append(bad)
            bad = copy.deepcopy(item); bad['extra'] = 1; cases.append(bad)
        for index, key, value in [(0,'world_sha256','bad'), (1,'length_unit','ft'), (2,'role','live'), (3,'orientation_xyzw',[0,0,0,0]), (4,'velocity_m_s',[0,float('nan'),0]), (5,'severity','fatal')]:
            bad = copy.deepcopy(self.records[index]); bad[key] = value; cases.append(bad)
        bad = copy.deepcopy(self.records[2]); bad['delivery']['sim_time_ns'] = 99; cases.append(bad)
        bad = copy.deepcopy(self.records[3]); bad['stamp']['sim_time_ns'] = None; cases.append(bad)
        bad = copy.deepcopy(self.records[3]); bad['stamp']['arrival_utc'] = '2026-02-30T12:00:00Z'; cases.append(bad)
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(ValidationError): validate(bad)
    def test_unaligned_stamp(self):
        item = copy.deepcopy(self.records[3]); item['stamp']['sim_time_ns'] = None; item['stamp']['alignment_uncertainty_ns'] = None
        validate(item)
    def test_translation_and_inverse(self):
        self.assertEqual(enu_to_ned([11,22,33], [10,20,30]), [2,1,-3])
        self.assertEqual(ned_to_enu([2,1,-3], [10,20,30]), [11,22,33])
    def test_orientation_identity_and_yaw(self):
        s = math.sqrt(.5)
        for actual, expected in [(enu_flu_to_ned_frd([0,0,0,1]), [0,0,s,s]), (enu_flu_to_ned_frd([0,0,s,s]), [0,0,0,1])]:
            self.assertAlmostEqual(abs(sum(a*b for a, b in zip(actual, expected))), 1.0)
    def test_transform_rejects_nonfinite(self):
        with self.assertRaises(ValidationError): enu_to_ned([0,0,float('inf')], [0,0,0])
    def test_oversized_integers_rejected_in_vectors_and_quaternions(self):
        for value in (10**400, -(10**400)):
            for index, field in ((3, 'position_m'), (3, 'orientation_xyzw'), (4, 'velocity_m_s')):
                item = copy.deepcopy(self.records[index]); item[field][0] = value
                with self.subTest(value=value, field=field), self.assertRaises(ValidationError): validate(item)
            with self.subTest(value=value, transform='position'), self.assertRaises(ValidationError): enu_to_ned([value,0,0], [0,0,0])
            with self.subTest(value=value, transform='orientation'), self.assertRaises(ValidationError): enu_flu_to_ned_frd([value,0,0,1])

if __name__ == '__main__': unittest.main()
