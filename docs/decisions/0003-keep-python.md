---
title: "Write the body app and host in Python"
type: decision
audience: developer
status: accepted
date: 2026-12-08
---
The Reachy body app and host stay in Python, behind the body's existing interface, so optional hardware and AI features stay unloaded when they are off.

## Context

Reachy Mini Wireless runs a Raspberry Pi Compute Module 4 with limited memory. Pollen's own software is Python.

## Decision

Keep Python. Put the robot adapter behind the existing body interface.

## Consequences

An optional feature that is off costs no memory and is not imported.

## Where to read more

See the [decision index](index.md) and [how it fits together](how-it-works.md).
