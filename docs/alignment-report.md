# Versioned alignment report

`aerotrace.alignment_report.export_alignment_report` exports schema
`aerotrace.alignment-report` version 1 as a JSON-safe object. It combines an
estimated affine clock mapping with its original explicitly paired anchors,
signed residuals, rejected anchor indices, conditional uncertainty bound and
inclusive source/target validity windows. Extrapolation is forbidden. It also
records a validated rigid frame transform in metres, both frame and origin
identities, handedness, rotation, translation and caller-provided scalar
provenance (such as method and source).

`import_alignment_report` validates the exact version-1 field set, units,
anchor ordering, validity coverage, residual inventory and rigid transform.
Callers can pass expected source/target clock names and frame/origin identities;
a mismatch is rejected. This makes compatibility an explicit integration-time
check rather than guessing that similarly shaped mappings are interchangeable.
Unknown schema versions and fields are rejected so consumers do not silently
ignore semantics they do not understand.

Residuals are observed minus fitted target time, consistent with the existing
estimator and [NIST's least-squares residual definition](https://www.itl.nist.gov/div898/handbook/pmd/section1/pmd141.htm).
The report preserves the estimator's conditional bound and its limitations: it
is not a confidence interval and does not establish anchor provenance,
synchronization, or validity between anchors. The frame transform follows the
repository's explicit point convention `p_target = R p_source + t`; frame names
and origin identities must be checked by the caller. PX4 documents its NED/FRD
conventions and conversion requirements in its [ROS 2 guide](https://docs.px4.io/v1.16/en/ros2/user_guide).

Evidence recorded 2027-01-01: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v
tests.test_alignment_report` passed 7 constructed tests. They cover JSON
round-trip, preserved provenance/windows/residuals, incompatible clock/frame/
origin declarations, tampered validity, unsupported versions and estimates,
contradictory fit/residual/uncertainty fields, invalid provenance, and an
outlier-aware refit. Import recomputes the ordinary least-squares fit from
declared inliers and validates the serialized residuals and conditional
uncertainty against the anchors. Schema v1 does not carry the estimator's
residual threshold, so import cannot recover the exact original cutoff; it
does recompute the robust candidate residuals and rejects an outlier partition
that no integer cutoff could produce. No recorded paired clocks, measured transform, simulator run or
physical validation was supplied. This is an export/validation utility, not an
integration with a recorder or replay consumer; those consumers must call the
import validator with their expected identities and preserve their source
provenance.
