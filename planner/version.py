"""The planner's version. Raise it (year.month.day, with .2, .3 for a second release that day) before publishing a
release with the "Publish a release" workflow; the release is named v<VERSION>."""
VERSION = '2026.12.12.2'
# Releases are published on this repository's Releases page, which the planner reads without signing in.
REPOSITORY = 'serviledog/WKS-teacher-planner'
# CAPS ATP and POA units are downloaded from this public repository (planner/curriculum.py).
CURRICULUM = 'serviledog/WKS-planner-curriculum'
