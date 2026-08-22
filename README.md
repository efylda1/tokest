# tokest

Estimates token counts for every text file under a directory and reports
per-file totals ranked by size. Heuristics are pluggable approximations:
`chars4`, `words`, `bytes4`, and the default `heuristic-v1`.

```sh
tokest docs/ --model heuristic-v1
tokest . --json --cache .tokest.sqlite
```

`--list-models` prints the registered heuristics with a one-line description,
and `--exclude` drops paths by substring. Tests:
`python -m unittest discover -s tests`.
