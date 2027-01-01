# Held-out camera evaluation (AT-093)

`scripts/evaluate_camera.py` evaluates a supplied fixed OpenCV pinhole calibration against chessboard images. It detects and refines corners, estimates a separate board pose for each image, projects the known board points, and reports observed-minus-projected `(u,v)` residuals, Euclidean RMS and maximum in pixels, and SHA-256 image hashes. OpenCV documents [pose estimation and projection](https://docs.opencv.org/4.13.0/d9/d0c/group__calib3d.html) and this [chessboard evaluation procedure](https://docs.opencv.org/4.13.0/dc/d43/tutorial_camera_calibration_square_chess.html). The board frame has origin at the first detected inner corner, +X along columns, +Y along rows, and Z=0; camera coordinates are OpenCV optical coordinates (+X right, +Y down, +Z forward). Pixels use +u right and +v down. Pose is fitted from the same held-out image corners, so these residuals assess intrinsics conditional on that fitted pose; they are not independent pose validation.

Install Python OpenCV and NumPy in the user's environment. Supply a JSON file with this shape, replacing every illustrative value with the user's data:

```json
{
  "data_kind": "measured",
  "calibration_file": "calibration.json",
  "inner_corners": [6, 5],
  "square_size_m": 0.025,
  "corner_uncertainty_px": 0.2,
  "held_out_images": ["held-out.png"]
}
```

Run `python3 scripts/evaluate_camera.py path/to/evaluation.json > report.json`. Image paths are relative to the configuration. Use unchanged images from the same camera geometry as the calibration, separate from the calibration fit; verify this separation and record acquisition timestamps and conditions in the provenance externally. The tool cannot establish independence or verify physical provenance. It rejects missing, wrong-sized or undetectable images rather than silently excluding them. The calibration file uses the [validated import format](calibration-import.md); its exact SHA-256 and provenance are included in the report. Only its five-coefficient Brown–Conrady model is supported; fisheye models are unsupported. The provided uncertainty is a user-estimated per-coordinate standard uncertainty for corner observations, reported alongside residuals, not a confidence interval or total propagated uncertainty. Calibration, target geometry and fitted-pose uncertainty are not quantified. No automatic pass threshold is asserted. Avoid committing private images or reports.

Evidence recorded 2027-01-01 12:54 UTC: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_measured_camera.py' -v` passed using a generated synthetic chessboard, including invalid input checks. `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_calibration*.py' -v` also passed four tests. OpenCV 5.0.0 and NumPy 1.26.4 were available. No measured calibration or held-out images were supplied, so no physical camera evaluation or uncertainty estimate was performed. Next run the tool on independently held-out user images and assess target, calibration and pose uncertainties and a task-specific acceptance criterion.
