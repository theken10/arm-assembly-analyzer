# Testing

Run all tests from the repository root:

```bash
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

Tests cover:
- line parsing, comments, labels, directives, and nested operands
- broad instruction classification and summary counts
- approximate register read/write extraction
- empty-input review hints
- JSON and CSV report serialization

The CI workflow runs the unit tests and compile check on pushes and pull requests.
