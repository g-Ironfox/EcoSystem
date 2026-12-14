# AgLang interpreter

`aglang/` is copied from the local `D:\AgLang` repository at commit
`9bdae224b28906e6e76113f876539c85598c6e28`. It contains only the Python
interpreter package, not the upstream virtual environment, tests, or examples.

The NPC image puts this directory on `PYTHONPATH` so `import aglang` and
`python -m aglang` are available. The NPC runtime imports the vendored package directly.
