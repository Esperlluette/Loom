# Loom

**Generic data ingestion platform for Neo4j graphs.**

Loom collects data from any source, maps it declaratively to a graph ontology, and writes it to Neo4j — without ever hardcoding a domain. Adding a new data source is a YAML file, not a Python class.

---

## How it works

```
Source (HTTP, File, WebSocket, ...)
        ↓  RawDocument (opaque envelope)
    Collector
        ↓
     Queue
        ↓
    Processor  ←  mapping.yaml (JMESPath)
        ↓  MappedRecord
    Ontology Engine  ←  schema.yaml
        ↓
      Neo4j
        ↓
  Computation Engine  ←  computations.yaml (z-score, MAD, ...)
```

Each layer has one job and a strict boundary. No module knows about its siblings.

---

## Architecture

| Module | Role |
|---|---|
| `collector/` | Fetches raw data, wraps it in a `RawDocument` envelope |
| `processor/` | Applies a YAML/JMESPath mapping, produces `MappedRecord` |
| `ontology/` | Validates and writes nodes + relationships to Neo4j |
| `graph_store/` | Abstracts all Neo4j operations |
| `computation/` | Runs derived metrics on the graph after ingestion |
| `orchestrator/` | Wires everything together, owns the asyncio event loop |

Dependency flow (one-way, no cycles):

```
orchestrator → collector, processor, ontology, computation
ontology     → graph_store
computation  → graph_store
```

---

## Packages

A **package** is a self-contained domain bundle. It lives in `packages/<name>/` and contains:

```
packages/my_package/
├── sources/          ← one YAML per data source
├── mappings/         ← one YAML per source→ontology mapping
├── schemas/          ← one YAML per node type
└── computations/     ← one YAML per derived metric (optional)
```

Loom ships with no domain knowledge. Packages are the domain.

---

## Quick start

**Requirements**
- Python 3.11+
- Neo4j 5+

**Install**

```bash
git clone https://github.com/your-handle/loom
cd loom/platform-core
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**Configure**

Create `motor.yaml` at the project root:

```yaml
neo4j: bolt://neo4j:password@localhost:7687

packages:
  - packages/my_package
```

**Run**

```bash
python -m orchestrator
```

---

## Writing a package

### 1. Source YAML

Declares where to fetch data and how.

```yaml
# packages/my_package/sources/my_source.yaml
id: my_source
type: http
url: https://api.example.com/data
event_type: data.collected
interval_seconds: 60
processor: json
mapping: mappings/my_mapping.yaml
```

Supported adapter types: `http`, `file`. More can be added — see [Extending Loom](#extending-loom).

### 2. Mapping YAML

Maps source fields to ontology fields using [JMESPath](https://jmespath.org/).

```yaml
# packages/my_package/mappings/my_mapping.yaml
target_type: MyNode
iterate: items        # optional: path to a list in the payload
maps:
  - from: id
    to: node_id
  - from: name
    to: label
  - from: value
    to: amount
```

### 3. Schema YAML

Declares the node type, its unique key, field types, and relationships.

```yaml
# packages/my_package/schemas/my_node.yaml
type: MyNode
unique_key: node_id
fields:
  node_id:
    type: integer
  label:
    type: string
  amount:
    type: float
links:
  - type: BELONGS_TO
    target: ParentNode
    target_key: parent_id
    source_field: parent_ids
    strategy: match_list
```

---

## Extending Loom

### Adding an adapter

Create `platform-core/collector/adapters/my_adapter.py`:

```python
from ..base import AbstractAdapter
from ..raw_document import RawDocument
from ..registry import register

@register("my_type")
class MyAdapter(AbstractAdapter):
    def __init__(self, config: dict) -> None:
        self._source_id = config["id"]
        # ...

    @property
    def source_id(self) -> str:
        return self._source_id

    async def run(self, queue: asyncio.Queue[RawDocument]) -> None:
        while True:
            # fetch data
            doc = RawDocument.create(source=self._source_id, type="...", data=data)
            await queue.put(doc)
```

Register it in `collector/adapters/__init__.py`:

```python
from .my_adapter import MyAdapter
```

That's it. The orchestrator picks it up automatically.

### Adding a processor

Add a class to `processor/` implementing `.process(doc, mapping) -> list[MappedRecord]`, register it in `orchestrator/consumer.py`'s `_PROCESSORS` dict.

---

## Running tests

```bash
cd platform-core
pytest tests/ -v -m "not integration"   # unit tests only
pytest tests/ -v                        # includes real network calls
```

---

## Project structure

```
loom/
├── platform-core/          ← generic engine (this repo)
│   ├── collector/
│   ├── processor/
│   ├── ontology/
│   ├── graph_store/
│   ├── computation/
│   ├── orchestrator/
│   └── tests/
├── packages/               ← domain packages (not versioned here)
│   └── example_package/
└── motor.yaml
```

---

## License

MIT — see [LICENSE](LICENSE).