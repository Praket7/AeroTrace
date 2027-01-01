# Gazebo topic discovery

`python3 scripts/discover_gazebo_topics.py` lists topics currently advertised
on the local Gazebo Transport network, calls `gz topic -i` for each name, and
prints publisher message types. It marks image and odometry topics whose
publisher type is respectively `gz.msgs.Image` or `gz.msgs.Odometry`.
Unsupported, mixed-type, missing-info and malformed-info entries remain visible
with a status. Topic names are taken from runtime discovery; no model suffix or
camera/pose name is assumed. Gazebo Transport defines named message channels
and exposes topic-list and topic-info APIs [1].

To receive and validate one message from each chosen topic, explicitly opt in:

```sh
python3 scripts/discover_gazebo_topics.py --probe \
  --camera-topic /actual/camera/topic \
  --pose-topic /actual/odometry/topic
```

The probe requires distinct, currently advertised topic names with exactly the
expected publisher message types. It validates one JSON `gz.msgs.Image` with
the existing bounded image parser and one `gz.msgs.Odometry` pose with finite
position components and a unit quaternion. It does not establish topic frame
semantics, camera calibration, source-clock mapping, sensor rate, persistent
delivery, PX4 alignment or physical behavior. Discovery alone does not receive
samples.

At 2027-01-01 15:36 UTC, `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_gazebo_topics tests.test_gazebo_camera tests.test_preflight`
passed 19 tests. Constructed cases cover valid discovery and samples, malformed
and empty listings, duplicate topic names, malformed publisher info, absent
topics, duplicate camera/pose selection, wrong message types, malformed image
JSON and invalid odometry pose values. These tests mock the CLI and are not live
simulator evidence.

The real command `python3 scripts/discover_gazebo_topics.py --timeout 5`
returned `Gazebo returned an empty topic listing`; therefore no actual camera
or pose names or message types were available on this host, and the live probe
was not run. Earlier host inspection also found no active Gazebo route. Run
discovery while the pinned camera SITL is active, save its actual output with
Gazebo/PX4 versions, then run `--probe` with the discovered image and odometry
topics. That remains necessary evidence for P0-01.

## Primary source

[1] [Gazebo Transport 13: Nodes and Topics](https://gazebosim.org/api/transport/13/nodestopics.html)
