# Final public workstation release acceptance

Run on 2027-01-02 against checkout `cd80de317c82b375749ebcca1a8e99e1948268`.

**Decision: NOT RELEASE ACCEPTED.** Build, asset/privacy gates and component suites passed. Interactive browser acceptance and native runtime evidence remain unavailable, so this report does not close the PRD section 35 gates.

| Check | Result | Evidence |
|---|---|---|
| Locked clean dependency install | PASS | `env -i PATH="$PATH" HOME=/private/tmp/aerotrace-final-home npm ci --cache /private/tmp/aerotrace-final-npm-cache --no-audit --no-fund`; Node 24.19.0, npm 11.17.0. |
| Public build and asset provenance | PASS | `npm run build`; `python3 scripts/validate_assets.py`; 0 provenance issues. |
| Public distributable privacy | PASS | Build-integrated scan and explicit `scanPublicTree("dist/public")`; 0 findings. Privacy regression cases also pass in the web suite. |
| Python suite | PASS | `PYTHONPATH=tests:. PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py' -q`; 498 passed, 6 skipped. |
| Web suite | PASS | `node --test tests/web/*.test.mjs`; 33 passed. |
| Public demo local import validation | PASS (module-level) | Temporary synthetic local JSON accepted; unordered synthetic local JSON rejected by `validatePublicDemoBundle`. Browser UI interaction was not exercised. |
| Native browser replay | NOT TESTED | Cached Chromium revision 1248 starts then fails before page creation: Mach rendezvous bootstrap permission denied (1100), SIGTRAP; cleanup also reports `kill EPERM`. No UI assertions or screenshots. |
| 3D/WebGL browser replay | NOT TESTED | Default `npm run test:replay-browser` cannot find Playwright's pinned Chromium revision 1208. Reusing cached 1248 was blocked by the same OS launch failure. No WebGL result. |
| Native PX4/Gazebo runtime | NOT TESTED | No native mission or physical sensor capture was run in this pass. |
| Latest GitHub checks | PASS / SKIPPED | Run [53245205761](https://github.com/Praket7/AeroTrace/actions/runs/53245205761) matches this HEAD and concluded success. `fast-unit` and both scene-determinism jobs passed; `browser`, `native-integration`, and `real-data` were skipped. |

Outstanding release gaps: the public-demo import and rejection path needs a real browser interaction check; native replay and WebGL2 need a host where the pinned browser can launch; PX4/Gazebo launch, recorded mission, sensor rendering, synchronized recorded replay, perturbation comparison and evidence-bundle acceptance remain open. The synthetic walkthrough is not a rights-cleared recorded-flight demo. No physical validation is claimed.

Commands run in this pass did not change runtime code or use private recordings. The generated `dist/public` output is ignored. `git diff --check` passed.
