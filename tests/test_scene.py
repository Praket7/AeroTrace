import copy
import json
import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]

from scripts.build_scene import (BROWSER_OUTPUT, LOW_SUN_BROWSER_OUTPUT, MANIFEST, OUTPUT,
                                 asset_provenance_hash, debug_report, generate, generate_browser,
                                 material_map_paths, resolve_material_uri, low_sun_variant,
                                 resolve_sdf_texture_uri, _sdf_texture_uri, seeded_variant, validate,
                                 _canonicalize_numbers, SPHERICAL_COORDINATES)
from scripts.project_scene_landmarks import project

class SceneTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(MANIFEST.read_text())
        self.objects = {o['id']: o for o in self.data['objects']}

    def test_daylight_export_and_invalid_direction(self):
        lighting = self.data['lighting']
        root = ET.fromstring(generate(self.data))
        direction = [float(x) for x in root.find('./world/light/direction').text.split()]
        self.assertEqual(direction, lighting['direction_world_enu'])
        self.assertEqual(json.loads(generate_browser(self.data))['lighting'], lighting)
        broken = copy.deepcopy(self.data)
        broken['lighting']['direction_world_enu'] = [0, 0, 1]
        with self.assertRaises(ValueError): validate(broken)

    def test_generated_numbers_use_documented_canonical_precision(self):
        # Differences below half a nanounit collapse; geometry-scale changes remain visible.
        self.assertEqual(_canonicalize_numbers({'fx': 554.2562584220409}),
                         _canonicalize_numbers({'fx': 554.2562584220499}))
        self.assertNotEqual(_canonicalize_numbers({'x_m': 1.000000001}),
                            _canonicalize_numbers({'x_m': 1.000000002}))
        exported = json.loads(generate_browser(self.data))
        self.assertEqual(exported['validation_camera']['intrinsics_px']['fx'], 554.256258422)

    def test_native_world_declares_validation_camera_in_metric_frame(self):
        camera = self.data['gazebo_sensor']
        root = ET.fromstring(generate(self.data))
        self.assertEqual(root.attrib['version'], '1.8')
        plugins = {p.attrib['name']: p.attrib['filename'] for p in root.findall('./world/plugin')}
        self.assertEqual(plugins, {
            'gz::sim::systems::Physics': 'gz-sim-physics-system',
            'gz::sim::systems::UserCommands': 'gz-sim-user-commands-system',
            'gz::sim::systems::SceneBroadcaster': 'gz-sim-scene-broadcaster-system',
            'gz::sim::systems::Sensors': 'gz-sim-sensors-system',
            'gz::sim::systems::Imu': 'gz-sim-imu-system',
            'gz::sim::systems::AirPressure': 'gz-sim-air-pressure-system',
            'gz::sim::systems::NavSat': 'gz-sim-navsat-system',
            'gz::sim::systems::Magnetometer': 'gz-sim-magnetometer-system',
        })
        plugin = root.find("./world/plugin[@name='gz::sim::systems::Sensors']")
        self.assertEqual(plugin.findtext('render_engine'), 'ogre2')
        sensor = root.find(f"./world/model[@name='{camera['id']}']/link/sensor")
        self.assertEqual(sensor.attrib['type'], 'camera')
        self.assertEqual(sensor.findtext('topic'), camera['topic'])
        self.assertEqual(float(sensor.findtext('update_rate')), camera['update_rate_hz'])
        for actual, expected in zip([float(v) for v in sensor.findtext('pose').split()], camera['pose_m_rpy']):
            self.assertAlmostEqual(actual, expected, delta=5.1e-10)
        self.assertEqual(sensor.findtext('./camera/image/format'), 'R8G8B8')
        self.assertEqual(int(sensor.findtext('./camera/image/width')), camera['width_px'])
        self.assertEqual(int(sensor.findtext('./camera/image/height')), camera['height_px'])

    def test_generated_world_declares_px4_reference_origin_and_enu_orientation(self):
        root = ET.fromstring(generate(self.data))
        coordinates = root.find('./world/spherical_coordinates')
        self.assertIsNotNone(coordinates)
        self.assertEqual(coordinates.findtext('surface_model'), 'EARTH_WGS84')
        self.assertEqual(coordinates.findtext('world_frame_orientation'), 'ENU')
        self.assertEqual(coordinates.findtext('latitude_deg'), '47.397971057728974')
        self.assertEqual(coordinates.findtext('longitude_deg'), '8.546163739800146')
        self.assertEqual(float(coordinates.findtext('elevation')), 0.0)
        self.assertEqual(SPHERICAL_COORDINATES['world_frame_orientation'], 'ENU')

    def test_major_perimeter_obstacles_have_collision_and_clearance(self):
        required = {
            'traffic_barrier_0', 'traffic_barrier_1', 'traffic_barrier_2',
            'pallet_crate_0', 'pallet_crate_1', 'service_pipe_rack_0',
        }
        objects = {obj['id']: obj for obj in self.data['objects']}
        self.assertTrue(required <= objects.keys())
        lo, hi = self.data['clearance_fixture']['min_m'], self.data['clearance_fixture']['max_m']
        sdf = ET.fromstring(generate(self.data))
        for name in sorted(required):
            obj = objects[name]
            self.assertTrue(obj['collision'], name)
            self.assertEqual(obj['collision_role'], 'obstacle')
            intersects = all(c + s / 2 >= a and c - s / 2 <= b
                             for c, s, a, b in zip(obj['center_m'], obj['size_m'], lo, hi))
            self.assertFalse(intersects, name)
            model = sdf.find(f"./world/model[@name='{name}']")
            self.assertIsNotNone(model.find('./link/collision'), name)
            visual = model.find('./link/visual/geometry/box/size').text
            collision = model.find('./link/collision/geometry/box/size').text
            self.assertEqual(visual, collision, name)
        for obj in self.data['objects']:
            if obj['id'].endswith('_stripe') or obj['id'].endswith('_top') or obj['id'] in {
                    'service_pipe_rack_0_pipe_low', 'service_pipe_rack_0_pipe_high'}:
                self.assertFalse(obj['collision'], obj['id'])

    def test_native_camera_rejects_invalid_topic_and_clipping(self):
        for key, value in (('topic', 'camera'), ('near_clip_m', 0),
                           ('far_clip_m', 0.05), ('width_px', 0)):
            broken = copy.deepcopy(self.data)
            broken['gazebo_sensor'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(broken)

    def test_low_sun_changes_only_direction_and_label(self):
        variant = low_sun_variant(self.data)
        self.assertEqual(variant['lighting']['preset'], 'low-sun-v1')
        self.assertEqual(variant['lighting']['direction_world_enu'], [-0.5, 0.3, -0.15])
        root = ET.fromstring(generate(variant))
        self.assertEqual(root.find('./world/light/direction').text, '-0.5 0.3 -0.15')
        browser = json.loads(generate_browser(variant))
        self.assertEqual(browser['lighting']['preset'], 'low-sun-v1')
        self.assertEqual(browser['lighting']['direction_world_enu'], [-0.5, 0.3, -0.15])
        self.assertEqual(browser['lighting']['observer'], self.data['lighting']['observer'])
        variant['lighting']['preset'] = self.data['lighting']['preset']
        variant['lighting']['direction_world_enu'] = self.data['lighting']['direction_world_enu']
        self.assertEqual(variant, self.data)

    def test_low_sun_browser_export_is_current(self):
        self.assertEqual(LOW_SUN_BROWSER_OUTPUT.read_text(), generate_browser(low_sun_variant(self.data)))

    def test_seeded_variants_repeat_with_bounded_offsets_and_stable_asset_hash(self):
        first = seeded_variant(self.data, 157)
        repeated = seeded_variant(self.data, 157)
        other = seeded_variant(self.data, 158)
        self.assertEqual(first, repeated)
        self.assertNotEqual(first['variation']['object_offsets'], other['variation']['object_offsets'])
        self.assertEqual(first['variation']['asset_provenance_sha256'], asset_provenance_hash(self.data))
        self.assertEqual(first['variation']['scene_sha256'], repeated['variation']['scene_sha256'])
        self.assertEqual(json.loads(generate_browser(first))['variation'], first['variation'])
        base = {obj['id']: obj for obj in self.data['objects']}
        for obj in first['objects']:
            if base[obj['id']]['collision'] or obj['id'] in {'courtyard', 'service_lane', 'gravel_border'}:
                self.assertEqual(obj['center_m'], base[obj['id']]['center_m'])
            else:
                for before, after in zip(base[obj['id']]['center_m'], obj['center_m']):
                    self.assertLessEqual(abs(after - before), 0.25)

    def test_pbr_map_uris_are_stable_for_source_and_seeded_destinations(self):
        from scripts.scenario_preset import build as build_preset, LAYOUT
        source = material_map_paths(OUTPUT)
        repeated = material_map_paths(OUTPUT)
        seeded = material_map_paths(ROOT / 'web/public/scenarios' / LAYOUT / '42' / 'scene.sdf')
        self.assertEqual(source, repeated)
        self.assertEqual(source, seeded)
        for material in ('concrete', 'asphalt'):
            for channel in ('albedo_map', 'normal_map', 'roughness_map'):
                uri = source[material][channel]
                self.assertTrue(uri.startswith('file://'))
                self.assertTrue(resolve_material_uri(uri).is_file())
        files_a, _ = build_preset(MANIFEST.read_bytes(), LAYOUT, 42)
        files_b, _ = build_preset(MANIFEST.read_bytes(), LAYOUT, 42)
        self.assertEqual(files_a['scene.sdf'], files_b['scene.sdf'])
        sdf = ET.fromstring(files_a['scene.sdf'])
        for name, material in (('courtyard', 'concrete'), ('service_lane', 'asphalt')):
            pbr = sdf.find(f"./world/model[@name='{name}']/link/visual/material/pbr/metal")
            self.assertIsNotNone(pbr)
            self.assertEqual(resolve_sdf_texture_uri(pbr.findtext('albedo_map'),
                ROOT / 'web/public/scenarios' / LAYOUT / '42' / 'scene.sdf'),
                resolve_material_uri(source[material]['albedo_map']))
            self.assertEqual(resolve_sdf_texture_uri(pbr.findtext('roughness_map'),
                ROOT / 'web/public/scenarios' / LAYOUT / '42' / 'scene.sdf'),
                resolve_material_uri(source[material]['roughness_map']))
            self.assertEqual(pbr.find('normal_map').attrib, {'type': 'tangent'})
        self.assertIsNone(sdf.find("./world/model[@name='gravel_border']/link/visual/material/pbr"))
        for node in sdf.findall('.//pbr/metal/*'):
            if node.tag.endswith('_map'):
                self.assertTrue(resolve_sdf_texture_uri(
                    node.text, ROOT / 'web/public/scenarios' / LAYOUT / '42' / 'scene.sdf').is_file())

    def test_pbr_mapping_preserves_model_ids_and_collision_geometry(self):
        root = ET.fromstring(generate(self.data))
        expected = {obj['id']: obj for obj in self.data['objects']}
        models = {model.get('name'): model for model in root.findall('./world/model')}
        self.assertEqual(set(expected) | {self.data['gazebo_sensor']['id']}, set(models))
        for name, obj in expected.items():
            model = models[name]
            self.assertEqual(len(model.findall('./link/collision')), int(obj['collision']))
            if obj['collision']:
                visual = model.find('./link/visual/geometry/box/size').text
                collision = model.find('./link/collision/geometry/box/size').text
                self.assertEqual(visual, collision)
        self.assertEqual(generate(seeded_variant(self.data, 157)),
                         generate(seeded_variant(self.data, 157)))

    def test_seeded_variant_rejects_invalid_seed_and_clearance_collision(self):
        for seed in (True, 1.5, 2**63):
            with self.assertRaisesRegex(ValueError, 'signed 64-bit'):
                seeded_variant(self.data, seed)
        data = copy.deepcopy(self.data)
        obj = next(item for item in data['objects'] if item['id'] == 'pad')
        obj['center_m'] = [7, 0, 3]
        with self.assertRaisesRegex(ValueError, 'clearance fixture intersects'):
            seeded_variant(data, 1)

    def test_provenance_rejects_unknown_license_and_asset(self):
        for change in ('license', 'asset'):
            data = copy.deepcopy(self.data)
            if change == 'license': data['assets'][0]['license'] = 'unknown'
            else: data['objects'][0]['asset'] = 'missing'
            with self.assertRaises(ValueError): validate(data)

    def test_contract_rejects_duplicate_ids_invalid_bounds_and_references(self):
        cases = []
        data = copy.deepcopy(self.data); data['objects'][1]['id'] = data['objects'][0]['id']; cases.append(data)
        for low, high in (([0, 0, 0], [0, 1, 1]), ([1, 0, 0], [0, 1, 1]), ([0, 0, 0], [float('nan'), 1, 1]), ([0, 0, 0], [1, 1, 1])):
            data = copy.deepcopy(self.data); data['bounds_m'] = {'min': low, 'max': high}; cases.append(data)
        data = copy.deepcopy(self.data); data['objects'][0]['visual_ref'] = 'missing'; cases.append(data)
        data = copy.deepcopy(self.data); data['objects'][0]['collision_ref'] = None; cases.append(data)
        data = copy.deepcopy(self.data); del data['objects'][1]['collision_ref']; cases.append(data)
        data = copy.deepcopy(self.data); data['origin_m'] = [1, 0, 0]; cases.append(data)
        for data in cases:
            with self.subTest(data=data):
                with self.assertRaises(ValueError): validate(data)

    def test_origin_bounds_and_stable_model_ids(self):
        self.assertEqual(self.data['origin_m'], [0, 0, 0])
        self.assertEqual(self.data['bounds_m'], {'min': [-40, -30, -.2], 'max': [40, 30, 6]})
        self.assertEqual([o['id'] for o in self.data['objects']],
                         json.loads((MANIFEST.parent / 'courtyard-object-ids.json').read_text()))

    def test_scale_and_pad_orientation(self):
        self.assertEqual(self.objects['ground']['size_m'], [80, 60, .2])
        self.assertEqual(self.objects['building']['size_m'], [12, 7.7, 4])
        self.assertEqual(self.objects['pad']['size_m'][:2], [2.5, 2.5])
        self.assertGreater(self.objects['pad_orientation']['center_m'][1], 0)
        self.assertAlmostEqual(self.objects['ground']['center_m'][2] + self.objects['ground']['size_m'][2] / 2, 0)

    def test_ground_regions_and_paint_layers(self):
        validate(self.data)
        for region in self.data['ground_regions']:
            broken = copy.deepcopy(self.data)
            next(r for r in broken['ground_regions'] if r['id'] == region['id'])['bounds_xy_m'][0] -= 1
            with self.assertRaises(ValueError): validate(broken)
        self.assertEqual(self.objects['service_lane']['size_m'][0], 4)
        def top(name):
            obj = self.objects[name]
            return obj['center_m'][2] + obj['size_m'][2] / 2
        def bottom(name):
            obj = self.objects[name]
            return obj['center_m'][2] - obj['size_m'][2] / 2
        self.assertGreater(bottom('pad'), top('courtyard'))
        for name in ('pad_north', 'pad_south', 'pad_east', 'pad_west', 'pad_orientation'):
            self.assertGreaterEqual(bottom(name), top('pad') - 1e-9)
            self.assertGreater(top(name), top('pad'))
        self.assertFalse(self.objects['gravel_border']['collision'])

    def test_structural_surfaces_use_expected_pbr_maps_without_changing_collisions(self):
        root = ET.fromstring(generate(self.data))
        concrete = material_map_paths(OUTPUT)['concrete']
        asphalt = material_map_paths(OUTPUT)['asphalt']
        expected = {
            'building': concrete,
            'facade_left': concrete,
            'facade_right': concrete,
            'roof': asphalt,
        }
        for object_id, maps in expected.items():
            with self.subTest(object_id=object_id):
                model = root.find(f"./world/model[@name='{object_id}']")
                pbr = model.find('./link/visual/material/pbr/metal')
                self.assertIsNotNone(pbr)
                self.assertEqual(pbr.findtext('albedo_map'), _sdf_texture_uri(maps['albedo_map'], OUTPUT))
                self.assertEqual(pbr.findtext('normal_map'), _sdf_texture_uri(maps['normal_map'], OUTPUT))
                self.assertEqual(pbr.findtext('roughness_map'), _sdf_texture_uri(maps['roughness_map'], OUTPUT))
                self.assertEqual(pbr.find('normal_map').attrib, {'type': 'tangent'})
                self.assertEqual(pbr.findtext('metalness'), '0')
                self.assertEqual(model.find('./link/collision/geometry/box/size').text,
                                 ' '.join(str(value) for value in self.objects[object_id]['size_m']))

    def test_facade_assembly_geometry(self):
        def bounds(name, axis):
            obj = self.objects[name]
            return (obj['center_m'][axis] - obj['size_m'][axis] / 2,
                    obj['center_m'][axis] + obj['size_m'][axis] / 2)
        # The front shell leaves an opening; the door sits inside its depth.
        self.assertAlmostEqual(bounds('facade_left', 0)[1], -.8)
        self.assertAlmostEqual(bounds('facade_right', 0)[0], .8)
        self.assertAlmostEqual(bounds('door_lintel', 2)[0], 2.2)
        self.assertGreater(bounds('door', 1)[0], bounds('facade_left', 1)[0])
        self.assertLessEqual(bounds('door', 1)[1], bounds('building', 1)[0] + 1e-9)
        self.assertAlmostEqual(bounds('door_threshold', 2)[0], 0)
        self.assertLess(bounds('roof_lip_front', 1)[0], 6)
        for side in ('left', 'right'):
            conduit = 'conduit_' + side
            for suffix in ('_clamp_0_8', '_clamp_2_6', '_end'):
                part = conduit + suffix
                self.assertLessEqual(bounds(part, 1)[0], bounds(conduit, 1)[1])
                self.assertGreaterEqual(bounds(part, 1)[1], bounds('facade_left', 1)[0])
            self.assertAlmostEqual(bounds(conduit + '_elbow', 2)[0], bounds(conduit, 2)[1] - .08)

    def test_industrial_facade_and_roof_details_are_scaled_decorative_boxes(self):
        # The envelope remains the same collision-bearing building and roof.
        self.assertEqual(self.objects['building']['center_m'], [0, 10.15, 2])
        self.assertEqual(self.objects['building']['size_m'], [12, 7.7, 4])
        self.assertEqual(self.objects['roof']['center_m'], [0, 10, 4.08])
        self.assertEqual(self.objects['roof']['size_m'], [12.3, 8.3, .16])
        expected = {
            'service_door_frame_left', 'service_door_frame_right', 'service_door_header',
            'service_louver_backing', 'electrical_box_primary', 'electrical_box_secondary',
            'electrical_conduit_trunk', 'electrical_conduit_branch',
            'roof_parapet_front', 'roof_parapet_back', 'roof_parapet_left', 'roof_parapet_right',
            'roof_unit_n4_fan_grille', 'roof_unit_4_fan_grille',
            'pipe_support_west_0', 'pipe_support_west_1', 'pipe_support_west_2',
            'pipe_support_west_3', 'pipe_support_west_4',
            'building_trim_south_low', 'building_trim_south_high',
        }
        expected.update(f'service_louver_slat_{index:02d}' for index in range(1, 8))
        for unit in ('roof_unit_n4', 'roof_unit_4'):
            expected.update(f'{unit}_fan_bar_{axis}_{index}'
                            for axis in ('x', 'y') for index in range(1, 6))
        self.assertTrue(expected <= self.objects.keys())
        for name in expected:
            self.assertFalse(self.objects[name]['collision'], name)
            self.assertEqual(self.objects[name]['collision_role'], 'decorative_only')
        self.assertEqual(len(self.data['objects']), 216)
        slats = [self.objects[f'service_louver_slat_{index:02d}'] for index in range(1, 8)]
        self.assertEqual([round(obj['center_m'][2], 2) for obj in slats],
                         [1.70, 1.88, 2.06, 2.24, 2.42, 2.60, 2.78])
        for unit in ('roof_unit_n4', 'roof_unit_4'):
            grille = self.objects[f'{unit}_fan_grille']
            self.assertGreater(grille['size_m'][0], 1.0)
            self.assertGreater(grille['size_m'][1], 0.7)
            self.assertAlmostEqual(grille['center_m'][2], 4.815)
        sdf = ET.fromstring(generate(self.data))
        for name in expected:
            self.assertEqual(sdf.find(f"./world/model[@name='{name}']/link/collision"), None)

    def test_roof_and_rooftop_detail_attachment_regressions(self):
        def bounds(name, axis):
            obj = self.objects[name]
            return (obj['center_m'][axis] - obj['size_m'][axis] / 2,
                    obj['center_m'][axis] + obj['size_m'][axis] / 2)

        roof = self.objects['roof']
        roof_top = bounds('roof', 2)[1]
        for side in ('front', 'back'):
            lip = 'roof_lip_' + side
            # Catch the previously observed discontinuity between the edge lip
            # and the roof slab, including future coordinate/size edits.
            self.assertGreater(bounds(lip, 1)[1], bounds('roof', 1)[0])
            self.assertLess(bounds(lip, 1)[0], bounds('roof', 1)[1])
            self.assertGreater(bounds(lip, 2)[1], roof_top)
        for side in ('left', 'right'):
            lip = 'roof_lip_' + side
            self.assertGreater(bounds(lip, 0)[1], bounds('roof', 0)[0])
            self.assertLess(bounds(lip, 0)[0], bounds('roof', 0)[1])
            self.assertGreater(bounds(lip, 2)[1], roof_top)

        roof_units = [o for o in self.data['objects'] if o['id'].startswith('roof_unit_')
                      and '_fan_' not in o['id']]
        self.assertTrue(roof_units)
        for unit in roof_units:
            with self.subTest(unit=unit['id']):
                self.assertLessEqual(unit['center_m'][0] - unit['size_m'][0] / 2,
                                     roof['center_m'][0] + roof['size_m'][0] / 2)
                self.assertGreaterEqual(unit['center_m'][0] + unit['size_m'][0] / 2,
                                        roof['center_m'][0] - roof['size_m'][0] / 2)
                self.assertLessEqual(unit['center_m'][1] - unit['size_m'][1] / 2,
                                     roof['center_m'][1] + roof['size_m'][1] / 2)
                self.assertGreaterEqual(unit['center_m'][1] + unit['size_m'][1] / 2,
                                        roof['center_m'][1] - roof['size_m'][1] / 2)
                self.assertAlmostEqual(unit['center_m'][2] - unit['size_m'][2] / 2,
                                       roof_top, delta=.01)

    def test_decorative_overlays_do_not_add_collision_geometry(self):
        root = ET.fromstring(generate(self.data))
        models = {m.attrib['name']: m for m in root.findall('./world/model')}
        for name in ('door', 'door_handle', 'pad_north', 'pad_south', 'pad_east',
                     'pad_west', 'pad_orientation', 'gravel_border', 'joint_n12',
                     'asphalt_fleck_00'):
            with self.subTest(object=name):
                obj = self.objects[name]
                self.assertFalse(obj['collision'])
                self.assertEqual(obj['collision_role'], 'decorative_only')
                self.assertEqual(models[name].findall('./link/collision'), [])

    def test_generated_world_has_identical_visual_collision_bounds(self):
        self.assertEqual(OUTPUT.read_text(), generate(self.data))
        root = ET.parse(OUTPUT).getroot()
        models = {m.attrib['name']: m for m in root.findall('./world/model')
                  if m.attrib['name'] in self.objects}
        self.assertEqual(set(models), set(self.objects))
        for name, obj in self.objects.items():
            model = models[name]
            for actual, expected in zip([float(v) for v in model.findtext('pose').split()[:3]], obj['center_m']):
                self.assertAlmostEqual(actual, expected, delta=5.1e-10)
            visual = model.find('./link/visual/geometry/box/size').text
            collision = model.find('./link/collision/geometry/box/size')
            self.assertEqual(collision is not None, obj['collision'])
            if collision is not None: self.assertEqual(visual, collision.text)

    def test_browser_and_sdf_landmarks_and_bounds(self):
        browser = json.loads(BROWSER_OUTPUT.read_text())
        self.assertEqual(BROWSER_OUTPUT.read_text(), generate_browser(self.data))
        self.assertEqual(browser['units'], 'm')
        self.assertEqual(browser['frame'], self.data['frame'])
        boxes = {o['id']: o for o in browser['objects']}
        models = {m.attrib['name']: m for m in ET.parse(OUTPUT).getroot().findall('./world/model')
                  if m.attrib['name'] in boxes}
        self.assertEqual(set(boxes), set(models))
        for name, box in boxes.items():
            model = models[name]
            pose = [float(v) for v in model.findtext('pose').split()]
            self.assertEqual(pose[3:], [0, 0, 0])
            self.assertIsNone(model.find('link/pose'))
            self.assertIsNone(model.find('link/visual/pose'))
            size = [float(v) for v in model.findtext('link/visual/geometry/box/size').split()]
            for axis in range(3):
                for sign in (-1, 1):
                    self.assertAlmostEqual(box['center_m'][axis] + sign * box['size_m'][axis] / 2,
                                           pose[axis] + sign * size[axis] / 2, places=9)
        fixture = json.loads((MANIFEST.parent.parent / 'fixtures/scene-landmarks.json').read_text())
        self.assertEqual((fixture['units'], fixture['frame']), (browser['units'], browser['frame']))
        actual_camera = {k: browser['validation_camera'][k] for k in self.data['gazebo_sensor']}
        for key, expected in self.data['gazebo_sensor'].items():
            if isinstance(expected, list):
                for actual, source in zip(actual_camera[key], expected):
                    self.assertAlmostEqual(actual, source, delta=5.1e-10)
            elif isinstance(expected, float):
                self.assertAlmostEqual(actual_camera[key], expected, delta=5.1e-10)
            else:
                self.assertEqual(actual_camera[key], expected)
        intrinsics = browser['validation_camera']['intrinsics_px']
        self.assertAlmostEqual(intrinsics['fx'], intrinsics['fy'])
        self.assertEqual((intrinsics['cx'], intrinsics['cy']), (320, 240))
        self.assertEqual(browser['validation_camera']['projection'], 'pinhole, zero distortion')
        self.assertEqual(browser['validation_camera']['frame_axes'],
                         {'forward': '+X', 'left': '+Y', 'up': '+Z'})
        self.assertEqual(browser['landmarks'], fixture['landmarks'])
        for point in fixture['landmarks']:
            with self.subTest(landmark=point['id']):
                box = boxes[point['object']]
                pose = [float(v) for v in models[point['object']].findtext('pose').split()]
                for axis, local in enumerate(point['local_m']):
                    self.assertLessEqual(abs(local), box['size_m'][axis] / 2 + 1e-9)
                    self.assertAlmostEqual(box['center_m'][axis] + local, point['world_m'][axis], places=9)
                    self.assertAlmostEqual(pose[axis] + local, point['world_m'][axis], places=9)

    def test_validation_camera_landmark_projection_contract(self):
        fixture = json.loads((MANIFEST.parent.parent / 'fixtures/scene-landmarks.json').read_text())
        camera = self.data['gazebo_sensor']
        expected = {
            'pad_southwest_top': (477.24, 249.81),
            'pad_mark_north_end': (491.16, 235.89),
            'building_northeast_top': (409.04, 126.94),
            'door_center': (320.00, 191.46),
            'bollard_top': (207.38, 197.81),
        }
        for landmark in fixture['landmarks']:
            with self.subTest(landmark=landmark['id']):
                projected = project(landmark['world_m'], camera)
                self.assertIsNotNone(projected)
                u, v, depth = projected
                self.assertAlmostEqual(u, expected[landmark['id']][0], places=2)
                self.assertAlmostEqual(v, expected[landmark['id']][1], places=2)
                self.assertGreaterEqual(depth, camera['near_clip_m'])
                self.assertLessEqual(depth, camera['far_clip_m'])
                self.assertTrue(0 <= u < camera['width_px'] and 0 <= v < camera['height_px'])

    def test_boundary_props_roles_and_clearance(self):
        for name in ('wall_n20', 'wall_20', 'wall_south', 'wall_north',
                     'cabinet_0', 'cabinet_1', 'cabinet_2', 'cabinet_3',
                     'bollard_0', 'bollard_1'):
            self.assertEqual(self.objects[name]['collision_role'], 'obstacle')
            self.assertTrue(self.objects[name]['collision'])
        report = debug_report(self.data)
        self.assertIn('decorative_only objects have no collision geometry', report)
        self.assertIn('<td>pad</td><td>decorative_only</td>', report)
        for name in ('bollard_0', 'pad'):
            data = copy.deepcopy(self.data)
            obj = next(o for o in data['objects'] if o['id'] == name)
            obj['center_m'] = [7, 0, 3]
            with self.assertRaisesRegex(ValueError, 'clearance fixture intersects'):
                validate(data)
        data = copy.deepcopy(self.data)
        next(o for o in data['objects'] if o['id'] == 'bollard_0')['collision_role'] = 'decorative_only'
        with self.assertRaisesRegex(ValueError, 'collision role'):
            validate(data)

    def test_view_directions_and_downward_pad(self):
        validate(self.data)
        views = {v['id']: v for v in self.data['views']}
        self.assertEqual(views['downward_pad']['target_m'], [8, 0, 0])
        eye = views['downward_pad']['eye_m']
        self.assertEqual(eye[:2], [8, 0])
        # A 90-degree square field of view at 3 m includes every pad corner.
        self.assertLess(math.hypot(1.25, 1.25), eye[2] * math.tan(math.radians(45)))

if __name__ == '__main__': unittest.main()
