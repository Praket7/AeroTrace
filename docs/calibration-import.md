# Camera calibration import (AT-083)

`aerotrace.calibration_import.load_calibration(path)` reads a UTF-8 JSON file and returns `{'calibration': ..., 'source_sha256': ...}`. The digest identifies the exact input bytes; preserve the returned data and digest together when attaching an import to a run. File paths are not stored. Errors raise `CalibrationError`. For example:

```python
from aerotrace.calibration_import import load_calibration
result = load_calibration('tests/fixtures/camera-calibration-synthetic.json')
print(result['calibration']['provenance'], result['source_sha256'])
```

The fixture is synthetic and is not a measured camera calibration. The version 1 contract requires exactly the fields shown in that file: positive integer image width and height in pixels; finite focal lengths and principal point in pixels, with positive focal lengths; and `opencv_brown_conrady_5` distortion coefficients in `[k1, k2, p1, p2, k3]` order. The model and pixel units follow [OpenCV's calibration model](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html). The optical frame is +x right, +y down and +z forward. Provenance requires a camera identifier, source, method, and calibration timestamp with an explicit timezone. Supply truthful provenance; it is retained as supplied, not independently verified. Unknown fields and versions, duplicate keys, malformed JSON, nonfinite values, missing provenance and unsupported models are rejected. Principal points outside the image are allowed because an off-image optical center is possible.

Validation checks the document contract, not measurement quality, coefficient monotonicity, calibration accuracy or suitability for a particular image. Intrinsics apply to the stated image resolution; image resizing requires appropriately scaled intrinsics. `aerotrace.projection.project_calibrated_points` now consumes the validated document and applies the five OpenCV Brown-Conrady coefficients in `[k1, k2, p1, p2, k3]` order. It can reject a caller-supplied image resolution that differs from the calibration. The importer result retains the original calibration provenance and exact-source SHA-256; projection does not alter either. No uncertainty is represented in this v1 schema, so no uncertainty estimate is inferred or added. ROS YAML, fisheye, rational and other formats/models are unsupported; convert only with a documented, verified mapping, and retain the original source provenance. The separate [held-out evaluation](measured-camera-evaluation.md) consumes this format; sensor, recording or UI integration remains future work.

Projection follows OpenCV's documented camera model and distortion equations: [OpenCV calib3d camera calibration and 3D reconstruction](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html). The analytical tests use hand-derived points rather than OpenCV output, providing an independent formula check. They do not validate a renderer or measured calibration.

Evidence recorded 2027-01-01 11:48 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_calibration*.py' -v` passed four tests, including synthetic value and digest preservation and malformed/unsupported cases. No physical camera, rendered image, or calibration accuracy was validated.
