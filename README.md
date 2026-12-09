# Python Data & Web Engineering Tools

A modular collection of Python utilities, serverless REST microservices, and automated ETL pipelines designed for scientific data integration, CMS automation, and Business Intelligence storytelling.

## Repository Structure
```text
tools/
├── api/                    # Serverless REST endpoints (Vercel-ready)
│   └── fetch_pmid_news.py  # Real-time PubMed literature feed API
├── etl/                    # (Planned) Batch data ingestion & transformation pipelines for Power BI
├── LICENSE                 # MIT License
└── README.md               # Architecture & documentation
```

---

## Module 1: Serverless REST APIs (`/api`)

### PubMed Literature Feed (`GET /api/fetch_pmid_news.py`)
Zero-dependency Python serverless microservice querying official NCBI E-utilities (`esearch` + `esummary`) to retrieve the latest peer-reviewed publications matching a target keyword in `[Title/Abstract]`.

#### Request
```http
GET /api/fetch_pmid_news?key=<keyword>&limit=<max_results>
```

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `key` | `string` | **Yes** | — | Search term queried against PubMed `[Title/Abstract]`. |
| `limit` | `integer` | No | `5` | Maximum number of recent articles returned. |

#### Configuration (Environment Variables)
- `NCBI_API_KEY`: Optional NCBI E-utilities API key (increases rate limit from 3 to 10 req/s).
- `NCBI_TOOL`: Client identifier passed to NCBI E-utilities (default: `pubmed_rest_microservice`).
- `NCBI_EMAIL`: Contact email required by NCBI API guidelines.

---

## Module 2: Scientific Data & Power BI Pipelines (`/etl` — Roadmap)
- Automated ingestion from external epidemiological and oncology databases.
- Data cleansing, normalization, and dimensional modeling via Python (`pandas` / `SQLAlchemy`).
- Scheduled dataset generation ready for automated Power BI ingestion and data storytelling.

## License
Distributed under the MIT License. See `LICENSE` for more information.

