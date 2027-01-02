# Seeded host mission acceptance

Host simulation evidence supplied for code revision `adf142e`, using the
`courtyard-props-v1` scene with seed `42`, PX4 `v1.16.0` and Gazebo Sim
`8.16.0`. This is a simulated-only host result.

The hold mission reached status `simulated_mission_complete`. Takeoff, hold
and landing were observed, and disarm was accepted (`disarm_accepted`). The
run recorded 209 policy decisions, 272 setpoint sends and 172 unique camera
files.

The host used a test launcher that started Gazebo in the owned partition,
exposed PX4 model resources and placed the simulated vehicle at the pad. The
stock CLI does not yet automatically prepare this custom-world launch, so this
result does not establish zero-configuration launch support.

No physical validation or photoreal acceptance was established. These results
are host simulation evidence and do not validate real-world flight or visual
fidelity.

Follow-up host simulation evidence recorded 2027-01-02 for code revision
`56aeedc`, using seed `42` and the same custom host launcher and limits as the
prior run. The mission reached `simulated_mission_complete`, and disarm was
accepted (`disarm_accepted`). The run recorded 215 policy decisions, 278
setpoint sends and 173 unique camera files.

This is a simulated-only native host result. It does not establish physical
validation or photoreal acceptance.
