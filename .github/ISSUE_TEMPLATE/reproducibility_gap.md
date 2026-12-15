---
name: Reproducibility gap
about: A missing generator, unscripted manual step or unreproducible artifact
title: ''
labels: reproducibility
assignees: ''
---

Track gaps in the clean-rebuild path. See docs/REPRODUCIBILITY_GAPS.md and
docs/REBUILD_ROADMAP.md for the current list.

**Gap description**
What cannot be reproduced from a clean clone plus the pinned firmware
archives.

**Affected component**
(services.jar chain, SecSettings, vendor packaging, overlays, ...)

**Evidence**
What you observed (hashes, manifests, failing scripts). Reference the
punch-list item if one exists.

**Proposed closure**
A script, a documented manual step, or a source recovery. Note the
verification method: how would we prove the gap is closed?

**Status**
Open / in progress / closed (with the commit that closed it).
