name: Proposal
description: Refactor, enhancement, or process change (not a bug).
title: "[proposal] "
labels: ["proposal"]
body:
  - type: textarea
    id: what
    attributes:
      label: What and why
      description: The change, the problem it solves, and the expected benefit.
    validations:
      required: true
  - type: textarea
    id: scope
    attributes:
      label: Scope and risk
      description: Which files it touches, whether results could change, and how to verify.
