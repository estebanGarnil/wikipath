<div align="center">

# Wikipath

Interactive exploration of Wikipedia articles and their connections.

[Explore Wikipath](https://explorewikipath.com) · [Report a bug](https://github.com/estebanGarnil/wikipath/issues) · [Source code](https://github.com/estebanGarnil/wikipath)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.x-092E20?logo=django)
![Vue](https://img.shields.io/badge/Vue.js-3-4FC08D?logo=vuedotjs&logoColor=white)
![Neo4j](https://img.shields.io/badge/Neo4j-5.26-008CC1?logo=neo4j&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

</div>

<!-- Add a full-width application screenshot here after deployment.
![Wikipath overview](docs/screenshots/overview.webp)
-->

## Overview

Wikipath is a website for exploring French Wikipedia through the links between its articles. Users can read articles, display their connections in an interactive graph and keep track of the paths they follow. The website also includes solo challenges and two-player games based on navigation between articles.

The project uses a local copy of Wikipedia's article data and hyperlinks. PostgreSQL stores the articles and application data, while Neo4j stores the graph of connections between pages. A semantic preprocessing pipeline calculates similarity scores used to order outgoing links.

## Features

### Interactive exploration

- Search for Wikipedia articles with suggestions and typo-tolerant title matching.
- Read articles directly within the application and follow internal hyperlinks.
- Explore incoming and outgoing connections in an interactive D3.js graph.
- Discover related articles through semantic ranking of outgoing links.
- Visualize navigation paths as a tree, including branches created during an exploration.

### Exploration history and statistics

- Create an account and keep track of your explorations.
- Revisit previous journeys and visualize their structure.
- Explore aggregate page-visit and link-traversal statistics to see how users navigate the network.

### Solo challenges

Navigate from a starting article to a target article by following Wikipedia links. The application records moves and maintains a leaderboard for each challenge.

### Real-time duels

Compete with another player in a Wikipedia navigation challenge. The multiplayer system includes game creation, joining a duel, player readiness, synchronized game state, move tracking and game expiration. Django Channels and Redis provide the WebSocket infrastructure for real-time updates.

## Screenshots

Screenshots will be added after the initial public deployment.

<!--
### Article reader and interactive graph
![Article reader and graph](docs/screenshots/exploration.webp)

### Exploration history and journey tree
![Journey tree](docs/screenshots/journey.webp)

### Navigation statistics
![Statistics](docs/screenshots/statistics.webp)

### Solo challenges
![Solo challenges](docs/screenshots/solo.webp)

### Multiplayer duels
![Multiplayer duels](docs/screenshots/duel.webp)
-->

## From Wikipedia dumps to Wikipath

The source data comes from the monthly database dumps published by [Wikimedia](https://dumps.wikimedia.org/). The data goes through several stages of extraction, database import and semantic processing before it can be used by the website.

```mermaid
flowchart TD
    A[Monthly Wikimedia dumps] --> B[Extraction and preprocessing]
    B --> C[Article content and metadata]
    B --> D[Pages and internal hyperlinks]
    C --> E[(SQLite intermediate dataset)]
    E --> F[(PostgreSQL)]
    D --> G[(Neo4j)]
    E --> H[Text preparation and embeddings]
    D --> H
    H --> I[(SQLite vectors)]
    I --> J[Semantic similarity scoring]
    J --> G
    F --> K[Django API]
    G --> K
    K --> L[Interactive web application]
```

### Phase 1 — Data acquisition

The starting point is a monthly Wikipedia dump: a snapshot of the encyclopedia's underlying data, published by Wikimedia. These files provide the raw material for extracting article content, page identifiers and the internal links that connect articles.

The initial compressed Wikipedia dump used for this project was approximately **11 GB**.

The dump is processed locally. The website serves data from the imported snapshot; updates depend on subsequent imports.

### Phase 2 — Extraction and preparation

The raw data is transformed into intermediate datasets suitable for database imports and semantic processing. The extraction produces two datasets:

- **Article data:** Wikipedia page identifiers, titles, revision identifiers, timestamps and compressed wikitext, stored in an intermediate SQLite database.
- **Graph data:** pages and directed internal hyperlinks, represented as node and relationship data for Neo4j.

The Wikipedia `page_id` is the common identifier throughout the pipeline. It allows the application to associate an article's content with its corresponding graph node.

The extraction stage took approximately **one hour** on the workstation described below.

### Phase 3 — Building the knowledge graph

Wikipedia is modeled as a directed graph. Every page becomes a `Page` node, and an internal hyperlink from one page to another becomes a `LINKS_TO` relationship.

```cypher
(:Page)-[:LINKS_TO]->(:Page)
```

For example, if the article about astronomy contains a link to astrophysics, the graph contains a directed relationship from Astronomy to Astrophysics. The reverse connection exists only if a corresponding hyperlink is present.

Neo4j is used to retrieve incoming and outgoing links for a given page. These queries supply the graph displayed in the interface and the connections available during navigation.

### Phase 4 — Article storage and search

Article content is transferred from SQLite to PostgreSQL using PostgreSQL's bulk `COPY` mechanism. The import is transactional and refuses to overwrite an already populated article table.

Article text is stored as compressed wikitext. PostgreSQL also provides indexed, normalized title search with `pg_trgm` and `unaccent`, supporting suggestions and tolerance for spelling differences. The reader layer handles article rendering and navigation.

The backend retrieves article content from PostgreSQL using the same page identifier as in Neo4j.

### Phase 5 — Semantic enrichment

To estimate how closely linked articles are related in meaning, the preprocessing pipeline prepares their text and encodes it using `multilingual-e5-small`.

The resulting vectors are stored in SQLite. Similarity scores are then imported into Neo4j as the `semantic_score` property of existing relationships. The API uses these precomputed scores to order existing outgoing links by semantic similarity.

Encoding and score import can resume from previously completed batches. See [Semantic analysis](#semantic-analysis) for more details.

### Phase 6 — Integration with the web application

Django exposes article search, rendering and graph neighborhoods through its REST API. The Vue frontend progressively retrieves graph data and uses D3.js to display connections interactively. Graph neighborhoods are loaded in pages as the user explores them.

The same underlying network supports exploration histories, navigation statistics, solo challenges and real-time duels. PostgreSQL stores application state, while Redis and Django Channels support real-time communication.

### Dataset scale and processing benchmarks

The initial dataset import and offline processing produced the following results:

| Metric | Initial dataset |
| --- | ---: |
| Initial Wikipedia dump | ~11 GB |
| Graph nodes | 2,777,420 |
| Directed relationships | 235,185,848 |
| Graph properties (initial import) | 11,109,680 |
| Articles imported into PostgreSQL | 2.77 million |
| Neo4j data size (uncompressed) | ~14–15 GB |
| Neo4j data size (compressed) | ~9 GB |
| Data extraction time | ~1 hour |
| Preprocessing time, including semantic enrichment | ~15 hours |

### Processing hardware

The extraction and semantic processing were carried out on the following computer:

| Component | Hardware |
| --- | --- |
| CPU | AMD Ryzen 7 5800 |
| GPU | NVIDIA GeForce RTX 3070 |
| RAM | 16 GB |

The GPU was used to generate article embeddings. Intermediate vectors were stored in SQLite and processed in batches to limit memory usage. Similarity scores were then calculated for the relationships in the graph.

The figures correspond to the initial dataset. Processing times and storage sizes are approximate; the preprocessing time includes semantic enrichment.

The original raw extraction pipeline and database snapshots are not included in this repository. The retained source code documents the graph schema, article import and semantic enrichment stages.

## Architecture

```mermaid
flowchart TD
    U[Browser] --> F[Vue 3 / D3.js]
    F -->|HTTP REST / WebSocket| N[Nginx - production]
    N --> B[Django REST Framework / Channels / Daphne]
    B --> P[(PostgreSQL)]
    B --> G[(Neo4j)]
    B --> R[(Redis - channel layer)]
    B --> C[(Redis - production cache)]
    T[Game timer] --> P
    T --> R
    S[Offline semantic processing] -->|Vector import and scoring| G
```

The application separates article storage, graph traversal and real-time communication into dedicated components:

| Component | Responsibility |
| --- | --- |
| Vue / D3.js | Interactive interface, graph visualization and game experience |
| Django REST Framework | HTTP API, application logic and persistence |
| Django Channels / Daphne | ASGI and real-time WebSocket communication |
| PostgreSQL | Articles, accounts, explorations, statistics and games |
| Neo4j | Directed graph, neighboring articles and semantic link scores |
| Redis | Channel layer and, in production, a separate cache instance |
| Game timer | Background process responsible for expiring duels |
| Nginx | Production frontend delivery and reverse proxy |

Django queries PostgreSQL for article content and application state, and Neo4j for graph neighborhoods. The shared `page_id` connects the two datasets.

## Technology stack

| Area | Technologies |
| --- | --- |
| Frontend | Vue 3, JavaScript, Vite, D3.js, CSS |
| Backend | Python 3.12, Django 5.x, Django REST Framework |
| Real-time | Django Channels, Daphne, WebSockets, Redis 7 |
| Relational database | PostgreSQL 16, pg_trgm, unaccent |
| Graph database | Neo4j 5.26 Community Edition, Cypher |
| Semantic processing | multilingual-e5-small, Python, NumPy, SQLite |
| Infrastructure | Docker, Docker Compose, Nginx |

## Semantic analysis

The `multilingual-e5-small` model converts prepared article text into numerical vectors (embeddings). Comparing the vectors of linked articles gives a score representing their semantic similarity.

The offline pipeline prepares article text, computes vector representations, stores intermediate results in SQLite and imports semantic scores into Neo4j. Outgoing links can then be ranked using the `semantic_score` relationship property.

```mermaid
flowchart LR
    A[Article text] --> B[Text preparation]
    B --> C[Multilingual E5 embeddings]
    C --> D[(SQLite vectors)]
    D --> E[Similarity scoring and import]
    E --> F[(Neo4j semantic scores)]
```

Scores are calculated during preprocessing and stored on the corresponding `LINKS_TO` relationships. The graph API reads these values when returning sorted neighborhoods.

See the [semantic processing documentation](tools/semantic/README.md) for the implementation details of the offline pipeline.

## Repository structure

```text
wikipath/
├── backend/
│   ├── apps/
│   │   ├── accounts/       # Authentication and accounts
│   │   ├── articles/       # Article storage, search and data imports
│   │   ├── core/           # Shared infrastructure and health endpoint
│   │   ├── explorations/   # Journeys and navigation statistics
│   │   ├── games/          # Solo challenges, duels and WebSockets
│   │   ├── graph/          # Neo4j queries and graph API
│   │   └── reader/         # Article rendering and navigation
│   ├── config/             # Django configuration and settings
│   └── manage.py
├── frontend/
│   ├── src/                # Vue components, styles and client logic
│   └── nginx/              # Production proxy configuration
├── database/
│   └── neo4j/              # Graph database documentation
├── tools/
│   └── semantic/           # Offline semantic processing pipeline
├── docker-compose.yml      # Local development
└── compose.production.yml # Production infrastructure
```

## API

The backend exposes a REST API under `/api/` and uses Django session authentication with CSRF protection for authenticated operations.

Selected endpoints:

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/health/` | Application health |
| GET | `/api/articles/?q=astronomie` | Search articles |
| GET | `/api/articles/suggest/?q=astro` | Article suggestions |
| GET | `/api/articles/{page_id}/` | Article metadata |
| GET | `/api/articles/{page_id}/content/` | Article content |
| GET | `/api/articles/{page_id}/render/` | Rendered article |
| GET | `/api/graph/pages/{page_id}/` | Graph node |
| GET | `/api/graph/pages/{page_id}/neighbors/` | Paginated graph neighborhood |
| GET | `/api/explorations/` | Exploration history |
| GET | `/api/explorations/statistics/` | Link statistics |
| GET | `/api/explorations/page-statistics/` | Page statistics |
| GET | `/api/games/challenges/` | Available challenges |
| POST | `/api/games/solo/` | Create solo game |
| GET | `/api/games/challenges/{challenge_id}/leaderboard/` | Challenge leaderboard |
| POST | `/api/games/duels/` | Create duel |
| POST | `/api/games/duels/join/` | Join duel |
| GET | `/api/games/duels/{game_id}/state/` | Duel state |
| GET | `/api/auth/me/` | Current account |
| POST | `/api/auth/login/` | Sign in |
| POST | `/api/auth/register/` | Register |

The API routes are grouped by Django application. Graph neighborhood responses include nodes, edges, pagination information and semantic scores when available.

## Testing

The repository includes backend tests covering article processing, graph neighborhoods, navigation, solo games, leaderboards, duel concurrency and expiration, and WebSocket behavior. Frontend tests cover navigation and game-state utilities.

Multiplayer tests include simultaneous player actions, session handling and game expiration.

## Production deployment

The public website address is **[explorewikipath.com](https://explorewikipath.com)**.

The dedicated [production Compose configuration](compose.production.yml) includes:

- Separate production images for the backend and frontend.
- Daphne as the ASGI application server and Nginx as the reverse proxy.
- Isolated database networking and persistent database volumes.
- Separate Redis instances for real-time communication and caching.
- Database initialization, migrations, static file collection and health checks.
- Container memory limits, log rotation and non-root backend execution.

The production architecture separates public ingress from internal application and database networks. The external edge network connects Nginx to the public reverse proxy, which is responsible for HTTPS termination. Database services remain on an internal network and use persistent volumes.

The production configuration also separates Redis used for real-time communication from the evictable application cache, and uses a dedicated background service to expire duels independently of incoming HTTP requests.

## Feedback

Feedback, bug reports and suggestions about the website are welcome through [GitHub Issues](https://github.com/estebanGarnil/wikipath/issues).

## Credits and licensing

Wikipath is an independent personal project developed by [Esteban Garnil](https://github.com/estebanGarnil).

- Article content and hyperlinks originate from [Wikipedia](https://www.wikipedia.org/) and its contributors. See [Wikipedia's copyright information](https://en.wikipedia.org/wiki/Wikipedia:Copyrights) and [Wikimedia database dumps](https://dumps.wikimedia.org/).
- Semantic embeddings use the [multilingual-e5-small model](https://huggingface.co/intfloat/multilingual-e5-small).
- Wikipedia content remains subject to its applicable licenses and attribution requirements. Third-party dependencies and media retain their respective licenses.

Wikipath is not affiliated with or endorsed by the Wikimedia Foundation.

No software license is currently included in this repository. Public access to the source code does not itself grant permission to redistribute or modify it beyond applicable rights.

---

<div align="center">

[explorewikipath.com](https://explorewikipath.com)

</div>
