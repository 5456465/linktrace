# LinkTrace Relate store

Relate v1.4.0 writes this native directory store with persistent snapshots and an excerpt vector index. The directory can be inspected independently of LinkTrace.

```bash
export PATH="$HOME/.local/bin:$PATH"
relate --version
relate info --database data/relate-store
relate --database data/relate-store --read-only --mode table \
  "MATCH (c:Company)-[:FILES]->(f:Filing)-[:CONTAINS]->(n:Fact) RETURN c.name, f.title, n.fiscal_period, n.metric_id, n.value_decimal ORDER BY c.name, n.fiscal_period, n.metric_id LIMIT 20"
```

Keep the root and WAL `.cypherlite.lock` format markers and the current `wal/*.log` segment in a copy. Relate v1.4.0 needs them to recognize an existing store in read-only mode. The process-local `.cypherlite.writer` files are recreated when needed.
