# Classical marker detector

The baseline detector accepts `CameraFrame` RGB8, BGR8 or mono8 pixels, honors row stride, and returns either `Detection` or `NoDetection`. A miss includes a reason (`no_valid_marker` or `ambiguous`) and zero confidence; downstream visual correction turns it into a zero-velocity `lost` proposal. Pixel coordinates are `(u, v)` with right and down positive, and bounds are inclusive.

## Regression corpus (AT-189, 2027-01-01)

`tests/test_marker_detector.py::regression_corpus` deterministically generates seven labeled pixel cases: complete center marker, partial outline, empty frame, padded/translated RGB, mono8, clipped-at-image-edge marker and saturated-color decoy. Inputs are authored byte arrays; there are no external images, private datasets or third-party assets, so no external license or source URL applies. The corpus pins expected detector outcomes, including the deliberate limitation that a clipped marker is rejected. It is a small software regression set, not a representative camera dataset or statistical evaluation.

For a matched outline, confidence is a normalized geometric coverage margin: average occupancy of the four expected outline bands, remapped from the acceptance floor (0.35) to full occupancy (1.0), then clipped to [0, 1]. It is a shape-fit score, not a probability of correctness. Current labeled synthetic cases cover three clean translated markers and two negative frames (partial and absent): all three positives were accepted with positive bounded scores and both negatives returned explicit no-detection. This tiny fixture set does not establish statistical calibration, performance under renderer variation, or real-camera accuracy. No licensed real image set was available in this checkout; scene/material images are not marker-labeled sensor examples.

The input frame's encoding and row stride follow the ROS `sensor_msgs/Image` message fields; encoding determines channel interpretation and `step` is the full row length in bytes ([ROS 2 message definition](https://github.com/ros2/common_interfaces/blob/rolling/sensor_msgs/msg/Image.msg)). The detector does not infer camera intrinsics or physical pose from these image-space bounds.

## Manifest split evaluation

`scripts/evaluate_detector.py` reads separate [calibration](../fixtures/detector/calibration.json) and [held-out](../fixtures/detector/held-out.json) manifests. Each sample has an explicit sequence ID and label. The evaluator rejects duplicate IDs within either manifest and any calibration/held-out sequence overlap. It selects the threshold with the fewest calibration classification failures (lowest numeric threshold breaks ties), then reports each held-out prediction, detector status and failure flag, plus TP/TN/FP/FN counts. These manifests generate simple mono8 pixels from declared synthetic cases; they are not recorded camera sequences.

Evidence recorded 2027-01-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_detector_evaluation` passed 3 tests, including overlap and duplicate-ID rejection. `PYTHONDONTWRITEBYTECODE=1 python3 scripts/evaluate_detector.py` selected threshold 160 after all four candidates tied at 0/4 calibration failures; held-out results were 0/3 failures (1 TP, 2 TN, 0 FP, 0 FN). This fixture is too small to establish meaningful threshold calibration or generalization. Licensed labeled sensor data, broader sequence-level splits and renderer/recorded/physical evaluation remain unavailable.

Evidence recorded 2027-01-01: `PYTHONPATH=tests PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_marker_detector test_visual_correction` passed 8 tests. These are constructed synthetic frames only; no Gazebo image, recorded flight, or physical validation was available.

AT-189 focused evidence recorded 2027-01-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_marker_detector` passed 5 tests, including the seven-case deterministic regression corpus. The count describes test methods; the corpus test iterates seven labeled cases. No real or licensed recorded imagery was available or used.
