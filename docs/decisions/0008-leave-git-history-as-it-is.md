---
title: "Leave git history as it is"
type: decision
audience: developer
status: accepted
date: 2027-01-02
---
A later commit removed one name from this repo's files. The git history is not rewritten to remove it from earlier commits.

## Context

Rewriting published history changes every later commit id. Clones, tags, pins and links that use those ids would stop matching, and the change cannot be undone from those copies.

## Decision

- The removal stays as an ordinary commit on top of the history.
- The history is not rewritten or force-pushed for this.
- This record covers this one removal. The name is not written here.

## Consequences

Earlier commits still hold the removed name. The current files do not.

## Where to read more

See the [decision index](index.md).
