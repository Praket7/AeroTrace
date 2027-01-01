# AeroTrace Lab

A visual drone simulation and flight-policy debugging workstation. The goal is to make the camera frames, actions and trajectory behind a simulated flight inspectable together.

## Status

Initial implementation planning. The simulator, browser workstation and PX4 integration are not yet delivered. The design targets are in [the PRD](docs/PRD.md) and [visual references](docs/visual-references/README.md). Reference images are generated concepts and contain illustrative data.

## Planned first release

- One reproducible industrial courtyard scenario.
- A supported PX4/Gazebo software-in-the-loop integration.
- A browser observer with synchronized policy camera and telemetry.
- Recorded run replay and a controlled baseline versus input-delay comparison.
- Reproducible evidence bundles and a publicly accessible interactive demo.

## Development

Implementation and setup instructions will be added alongside the code. The initial compatibility gate must verify the native simulator and camera transport on the supported platform. A prerecorded demo will be labeled as such.

## License

MIT. Third-party assets retain their respective licenses. Record provenance before adding any assets.
