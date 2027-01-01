# Visual reference review (AT-159)

Use the generated courtyard concept in section 37.2 of the PRD as the expected composition. Capture supported views at full resolution into a private or ignored directory using these exact names: `establishing.png`, `low_approach.png`, `facade.png`, `downward_pad.png`, and `shadowed.png`. Keep observer and policy-camera captures distinguishable in the capture notes; the current report input is one image per view and must not be presented as policy input unless its provenance confirms that.

Generate a local side-by-side review page:

```sh
python3 scripts/review_visual_references.py /path/to/captures --output /path/to/review.html
```

Use `--expected` to select another expected composition image. The page pairs each available actual capture with the expected image, marks each missing input, and leaves appearance approval to a person. Review the images at full resolution and separately inspect motion for shimmer, popping, shadow consistency, and observer/policy differences. Record reviewer, capture provenance, findings, and disposition in the release-readiness entry. HTML availability is not visual approval, and a still image does not establish temporal stability.

Focused checks: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_visual_reference_review` exercises complete and missing-input reports using byte fixtures. No simulator or browser capture was available for this increment; no actual view was reviewed or approved.
